#!/usr/bin/env python3
"""P8 research: exact settlement print vs the perp's ref / mid / last at the close (2026-12-25, run A).

Run from the repo root:  python3 -I research/notes/p8-print-vs-ref-2026-12-25-A.py
Read-only. Reads data/ and research/perp_tape/ only. Deterministic (no clock, no randomness).
Primary path: own raw readers + bisect.  Verification path (section 9): engine.perptape.stitch + linear scan + Decimal.
"""
import bisect, glob, gzip, json, math, os, statistics, sys, time
from collections import Counter, defaultdict
from decimal import Decimal, getcontext

ROOT = os.getcwd()
sys.path.insert(0, ROOT)          # -I drops the cwd from sys.path; only the verification path imports engine.*
getcontext().prec = 40
MAX_AGE = 150.0
WIN = 60.0

# underlying -> (daily series, weekly series, perp, expected scale)
UND = {
    "GOLD":   ("KXGOLDD",   "KXGOLDW",   "KXGOLDPERP",    1000),
    "SILVER": ("KXSILVERD", "KXSILVERW", "KXSILVERPERP",  10),
    "BRENT":  ("KXBRENTD",  "KXBRENTW",  "KXBRENTFUTURE", 100),
    "WTI":    ("KXWTI",     "KXWTIW",    "KXWTIFUTURE",   100),
    "NATGAS": ("KXNATGASD", "KXNATGASW", "KXHHGASFUTURE", 10),
    "COPPER": ("KXCOPPERD", "KXCOPPERW", "KXCOPPERPERP",  1),
}
ORDER = list(UND)


def iso(ts):
    return time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(ts))


def jload(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return json.load(f)


# ---------------------------------------------------------------- 1. tape (primary reader)
def read_tape(tickers):
    """{ticker: sorted [[ts,bid,ask,last,ref]]}; order of precedence: recovered file, archive, live tape (first copy wins).
    Also counts conflicting duplicates (same ts, different values)."""
    out = {t: {} for t in tickers}
    conflicts = Counter()
    src_rows = Counter()

    def add(t, row, src):
        if t not in out:
            return
        ts = row[0]
        if ts in out[t]:
            if out[t][ts] != row:
                conflicts[src] += 1
            return
        out[t][ts] = row
        src_rows[src] += 1

    rec = jload(os.path.join(ROOT, "research/perp_tape/recovered-20261219-20261225.json.gz"))
    for t, rows in rec.items():
        if not t.startswith("_"):
            for r in rows:
                add(t, list(r[:5]), "recovered")
    for p in sorted(glob.glob(os.path.join(ROOT, "data/meta/perp_tape_archive/*.jsonl*"))):
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    ts, q = json.loads(ln)
                except ValueError:
                    continue
                for t, v in q.items():
                    add(t, [ts] + list(v[:4]), "archive")
    live = jload(os.path.join(ROOT, "data/meta/perp_tape.json"))
    for t, rows in live.items():
        if not t.startswith("_"):
            for r in rows:
                add(t, list(r[:5]), "live")
    return {t: [out[t][k] for k in sorted(out[t])] for t in out}, conflicts, src_rows


# ---------------------------------------------------------------- 2. observations
def build_obs(sv):
    """One observation per (underlying, close). Weeklies only if their close differs from every daily close."""
    by = defaultdict(dict)   # und -> close -> list of (series, event, v)
    for ev, rec in sv.items():
        for u, (d, w, _, _) in UND.items():
            if rec.get("series") in (d, w):
                by[u].setdefault(rec["close"], []).append((rec["series"], ev, rec["v"]))
    obs, notes = [], []
    for u in ORDER:
        d, w, tk, sc = UND[u]
        for close in sorted(by[u]):
            lst = by[u][close]
            vals = {x[2] for x in lst}
            has_daily = any(x[0] == d for x in lst)
            if not has_daily and any(x[0] == w for x in lst):
                notes.append(f"{u} {iso(close)}: only weekly {lst[0][1]} has this close (no daily at that time) -> counted as its own observation")
            if len(vals) > 1:
                notes.append(f"{u} {iso(close)}: DIFFERENT prints at the same close {lst}")
            dup = [x for x in lst if x[0] == w and has_daily]
            if dup:
                notes.append(f"{u} {iso(close)}: weekly {dup[0][1]} has the same close as the daily -> same observation, counted once"
                             + ("" if len(vals) == 1 else " (PRINTS DIFFER)"))
            pick = next((x for x in lst if x[0] == d), lst[0])
            obs.append({"u": u, "tk": tk, "close": close, "event": pick[1], "series": pick[0], "v": pick[2],
                        "also": [x[1] for x in lst if x is not pick]})
    return obs, notes


# ---------------------------------------------------------------- 3. grid step from the ladders
def grid_steps(events):
    """Modal spacing of the distinct rung floors seen in data/snaps for each event (and, as a second source,
    of the numbers in the market ids -T<strike>/-B<strike>)."""
    floors = defaultdict(set)
    idnums = defaultdict(set)
    for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
        d = jload(f)
        for m in d["markets"]:
            e = m["event"]
            if e not in events:
                continue
            s = m.get("strike")
            if s and s.get("floor") is not None:
                floors[e].add(round(s["floor"], 6))
            tail = m["id"].rsplit("-", 1)[-1]
            if tail[:1] in "TB":
                try:
                    idnums[e].add(round(float(tail[1:]), 6))
                except ValueError:
                    pass

    def mode_step(xs):
        xs = sorted(xs)
        c = Counter(round(b - a, 6) for a, b in zip(xs, xs[1:]))
        return (c.most_common(1)[0][0] if c else None), c.most_common(3)

    res = {}
    for e in events:
        res[e] = (mode_step(floors[e]), mode_step(idnums[e]), len(floors[e]))
    return res


# ---------------------------------------------------------------- stats helpers
def mean(x): return sum(x) / len(x)
def sd(x):
    if len(x) < 2: return None
    m = mean(x); return math.sqrt(sum((a - m) ** 2 for a in x) / (len(x) - 1))
def med(x):
    s = sorted(x); n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
def rms(x): return math.sqrt(sum(a * a for a in x) / len(x))


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        de = d * c
        h *= de
        if abs(de - 1) < 1e-14:
            break
    return h


def p_two_sided_cf(t, df):
    """two-sided p of Student t via the regularised incomplete beta (continued fraction)."""
    x = df / (df + t * t)
    a, b = df / 2.0, 0.5
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * betacf(a, b, x) / a
    return 1 - bt * betacf(b, a, 1 - x) / b


def p_two_sided_simpson(t, df, n=200000):
    """second method: 1 - integral_{-|t|}^{|t|} pdf, Simpson rule."""
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    pdf = lambda u: c * (1 + u * u / df) ** (-(df + 1) / 2)
    a = abs(t); h = a / n
    s = pdf(0) + pdf(a)
    for i in range(1, n):
        s += pdf(i * h) * (4 if i % 2 else 2)
    return 1 - 2 * s * h / 3


def tstat(x):
    n = len(x)
    if n < 2: return None
    s = sd(x)
    if s == 0: return None
    t = mean(x) / (s / math.sqrt(n))
    return t, n - 1, p_two_sided_cf(t, n - 1)


def fmt(v, nd=4):
    return "n/a" if v is None else f"{v:.{nd}f}"


# ================================================================= main
def main():
    out = []
    P = lambda s="": out.append(s)
    sv = jload(os.path.join(ROOT, "data/meta/settle_values.json"))
    obs, notes = build_obs(sv)
    tickers = {UND[u][2] for u in UND}
    tape, conflicts, src_rows = read_tape(tickers)
    tsl = {t: [r[0] for r in rows] for t, rows in tape.items()}

    P("P8 print vs ref/mid/last at the close - run A (paper fund, research only)")
    P("=" * 100)
    P("1. INPUTS")
    P(f"settle_values.json: {len(sv)} events; observations built from series {[UND[u][0] for u in ORDER]} + weeklies {[UND[u][1] for u in ORDER]}")
    for t in sorted(tape):
        rows = tape[t]
        P(f"tape {t:15} rows={len(rows)} first={iso(rows[0][0])} last={iso(rows[-1][0])} none_bid_or_ask={sum(1 for r in rows if r[1] is None or r[2] is None)} none_last={sum(1 for r in rows if r[3] is None)} none_ref={sum(1 for r in rows if r[4] is None)}")
    P(f"rows taken from each source (first copy wins): {dict(src_rows)}; conflicting duplicate rows (same ts, different values): {dict(conflicts) or 0}")
    for n in notes:
        P("NOTE " + n)

    # scale detection
    P()
    P("2. PERP SCALE (found by comparing the print with ref at the at-or-before row; candidates 1,10,100,1000; best = smallest median |ln(ref*s/print)|)")
    scale = {}
    for u in ORDER:
        tk = UND[u][2]
        best = None
        for s in (1, 10, 100, 1000):
            errs = []
            for o in obs:
                if o["u"] != u: continue
                i = bisect.bisect_right(tsl[tk], o["close"]) - 1
                if i >= 0 and tape[tk][i][4]:
                    errs.append(abs(math.log(tape[tk][i][4] * s / o["v"])))
            m = med(errs)
            if best is None or m < best[1]:
                best = (s, m)
        scale[u] = best[0]
        P(f"{u:7} {tk:14} scale x{best[0]:<5} (median |ln ratio|={best[1]:.4f}; expected x{UND[u][3]}) {'OK' if best[0] == UND[u][3] else 'MISMATCH'}")
    assert all(scale[u] == UND[u][3] for u in ORDER), "scale differs from the stated one"

    # grid steps
    P()
    P("3. STRIKE GRID STEP (modal spacing of distinct rung floors seen in data/snaps/*/*.json.gz for the event; second source: numbers in market ids)")
    gs = grid_steps({o["event"] for o in obs})
    step = {}
    for o in obs:
        (mf, topf), (mi, topi), nfl = gs[o["event"]]
        step[o["event"]] = mf
        P(f"{o['event']:24} step={mf} (floors seen={nfl}, spacings {topf}) | from market-id numbers: {mi} {topi}" + ("" if mf == mi else "   <-- sources differ"))

    # 4. observations
    P()
    P(f"4. PER-OBSERVATION: row at or before the close (age <= {MAX_AGE:.0f}s else skipped). d_x = print - x (perp x scaled to the print's units).")
    recs = []
    for o in obs:
        u, tk, c, v = o["u"], o["tk"], o["close"], o["v"]
        sc = scale[u]
        ts = tsl[tk]
        i = bisect.bisect_right(ts, c) - 1
        r = {"o": o, "skip": None}
        recs.append(r)
        if i < 0:
            r["skip"] = "no row at or before close"; continue
        row = tape[tk][i]
        assert row[0] <= c
        age = c - row[0]
        nxt = tsl[tk][i + 1] if i + 1 < len(ts) else None
        r.update(row=row, age=age, prev_next_gap=(nxt - row[0]) if nxt else None)
        # longest hole within +-10 minutes of the close
        w = [x for x in ts if c - 600 <= x <= c + 600]
        r["max_gap_10m"] = max((b - a for a, b in zip(w, w[1:])), default=None)
        j = i
        while j > 0 and tape[tk][j - 1][1:5] == row[1:5]:
            j -= 1
        k2 = i
        while k2 > 0 and tape[tk][k2 - 1][4] == row[4]:
            k2 -= 1
        r["quote_since"] = row[0] - tape[tk][j][0]      # seconds the whole (bid,ask,last,ref) quote has been unchanged
        r["ref_since"] = row[0] - tape[tk][k2][0]       # seconds ref has been unchanged
        if row[1] is not None and row[2] is not None and row[1] > 0:
            r["spread_bp"] = (row[2] - row[1]) / ((row[1] + row[2]) / 2) * 1e4
        if age > MAX_AGE:
            r["skip"] = f"age {age:.0f}s > {MAX_AGE:.0f}s"; continue
        ref, last = row[4], row[3]
        mid = (row[1] + row[2]) / 2 if row[1] is not None and row[2] is not None else None
        r["x"] = {"ref": ref * sc if ref is not None else None, "mid": mid * sc if mid is not None else None,
                  "last": last * sc if last is not None else None}
        r["bid"], r["ask"] = row[1] * sc, row[2] * sc
        st = step[o["event"]]
        r["d"] = {k: (v - x if x is not None else None) for k, x in r["x"].items()}
        r["dstep"] = {k: (d / st if d is not None and st else None) for k, d in r["d"].items()}
        r["dbp"] = {k: (d / v * 1e4 if d is not None else None) for k, d in r["d"].items()}
        # 60 s window
        wr = [tape[tk][j] for j in range(len(ts)) if c - WIN <= ts[j] <= c]
        r["win_n"] = len(wr)
        if len(wr) >= 3:
            wx = {"ref": [x[4] * sc for x in wr if x[4] is not None],
                  "last": [x[3] * sc for x in wr if x[3] is not None],
                  "mid": [(x[1] + x[2]) / 2 * sc for x in wr if x[1] is not None and x[2] is not None]}
            r["wx"] = {k: med(a) for k, a in wx.items()}
            r["wd"] = {k: v - x for k, x in r["wx"].items()}
            r["wdstep"] = {k: d / st for k, d in r["wd"].items()}
            r["wdbp"] = {k: d / v * 1e4 for k, d in r["wd"].items()}
    for r in recs:
        o = r["o"]
        P("-" * 100)
        P(f"{o['u']:7} {o['event']} (+{','.join(o['also']) or 'no weekly dup'}) close={iso(o['close'])} print={o['v']} step={step[o['event']]}")
        if r.get("row") is None:
            P(f"  SKIPPED: {r['skip']}"); continue
        P(f"  row ts={iso(r['row'][0])} age={r['age']:.0f}s; next row is {r['prev_next_gap']}s later; longest tape gap within +-10 min of close = {r['max_gap_10m']}s")
        if r["skip"]:
            P(f"  SKIPPED: {r['skip']}"); continue
        P(f"  quote unchanged for {r['quote_since']:.0f}s (whole bid/ask/last/ref), ref unchanged for {r['ref_since']:.0f}s; bid-ask spread {r['spread_bp']:.1f} bp of mid"
          + ("   <-- STALE/WIDE: read with care" if r["quote_since"] >= 600 or r["spread_bp"] > 50 else ""))
        P(f"  perp scaled: bid={r['bid']:.4f} ask={r['ask']:.4f} | ref={fmt(r['x']['ref'])} mid={fmt(r['x']['mid'])} last={fmt(r['x']['last'])}")
        for k in ("ref", "mid", "last"):
            P(f"  print-{k:4} = {fmt(r['d'][k], 4):>10} units = {fmt(r['dstep'][k], 4):>9} steps = {fmt(r['dbp'][k], 2):>9} bp")
        if "wd" in r:
            P(f"  60s window ({r['win_n']} rows) medians: " + "; ".join(f"print-{k} = {r['wd'][k]:.4f} u / {r['wdstep'][k]:.4f} st / {r['wdbp'][k]:.2f} bp" for k in ("ref", "mid", "last")))
        else:
            P(f"  60s window: {r['win_n']} row(s) in [close-60s, close] -> fewer than 3, no median")
    ok = [r for r in recs if not r["skip"]]
    skipped = [r for r in recs if r["skip"]]
    P()
    P(f"observations: {len(recs)} distinct (underlying, close); usable {len(ok)}; skipped {len(skipped)}: {[(r['o']['event'], r['skip']) for r in skipped]}")
    P(f"observations with >=3 rows in the 60 s window: {sum(1 for r in ok if 'wd' in r)}")

    # 5. stats
    P()
    P("5. STATISTICS on print - x (x = ref, mid, last), from the at-or-before row. 'sd' is the sample sd (n-1). RMS = root-mean-square gap.")

    def block(name, rs, units):
        """units: 'u' own units, 'st' steps, 'bp' basis points"""
        key = {"u": "d", "st": "dstep", "bp": "dbp"}[units]
        nd = 4 if units != "bp" else 2
        res = {}
        for k in ("ref", "mid", "last"):
            x = [r[key][k] for r in rs if r[key][k] is not None]
            res[k] = x
        s = f"{name:8} n={len(rs):2d} [{units:2}] "
        for k in ("ref", "mid", "last"):
            x = res[k]
            s += f"| {k}: mean={fmt(mean(x), nd)} med={fmt(med(x), nd)} sd={fmt(sd(x), nd)} rms={fmt(rms(x), nd)} "
        best = min(("ref", "mid", "last"), key=lambda k: rms(res[k]))
        P(s + f"=> closest(rms) = {best}")
        return best

    per = {}
    for u in ORDER:
        rs = [r for r in ok if r["o"]["u"] == u]
        per[u] = rs
    for units in ("u", "st", "bp"):
        P(f"-- units: {dict(u='own units of the underlying', st='fraction of the strike grid step', bp='basis points of the print')[units]}")
        for u in ORDER:
            block(u, per[u], units)
        block("POOLED", ok, units)
        block("METALS", [r for r in ok if r["o"]["u"] in ("GOLD", "SILVER", "COPPER")], units) if units != "u" else None
        block("ENERGY", [r for r in ok if r["o"]["u"] in ("BRENT", "WTI", "NATGAS")], units) if units != "u" else None
    P("(pooled rows in 'own units' mix gold dollars with copper dollars; read the steps and bp blocks for pooled.)")

    P()
    P("   sign counts of (print - ref), (print - mid), (print - last): positive / total")
    for u in ORDER + ["POOLED", "METALS", "ENERGY"]:
        rs = {"POOLED": ok, "METALS": [r for r in ok if r["o"]["u"] in ("GOLD", "SILVER", "COPPER")],
              "ENERGY": [r for r in ok if r["o"]["u"] in ("BRENT", "WTI", "NATGAS")]}.get(u) or per[u]
        P(f"   {u:7} " + " ".join(f"{k}:{sum(1 for r in rs if r['d'][k] > 0)}/{len(rs)}" for k in ("ref", "mid", "last")))

    # 6. t tests
    P()
    P("6. NULL 'mean of print - ref = 0' (two-sided Student t, cluster = the close; n is a handful, treat p-values as descriptive only)")
    P("   Each (underlying, close) is one observation; within an underlying the closes are distinct clusters, so n = observations.")
    tres = {}
    for u in ORDER:
        for units, key in (("bp", "dbp"), ("st", "dstep")):
            x = [r[key]["ref"] for r in per[u]]
            t = tstat(x)
            tres[(u, units)] = t
            P(f"   {u:7} [{units}] n={len(x)} mean={mean(x):9.4f} sd={fmt(sd(x), 4)} " + (f"t={t[0]:.3f} df={t[1]} p={t[2]:.3f}" if t else "t=n/a"))
    P("   Pooled, three clusterings (bp of print):")
    xs = [(r["o"]["close"], r["dbp"]["ref"]) for r in ok]
    t0 = tstat([x for _, x in xs])
    P(f"   (a) naive, every observation its own cluster (ignores that underlyings sharing a close time are correlated): n={len(xs)} mean={mean([x for _, x in xs]):.3f} bp t={t0[0]:.3f} df={t0[1]} p={t0[2]:.3f}")
    cl = defaultdict(list)
    for c, x in xs: cl[c].append(x)
    cm = [mean(v) for _, v in sorted(cl.items())]
    t1 = tstat(cm)
    P(f"   (b) cluster = close timestamp (observations sharing one epoch close averaged): clusters={len(cm)} sizes={[len(v) for _, v in sorted(cl.items())]} mean_of_cluster_means={mean(cm):.3f} bp t={t1[0]:.3f} df={t1[1]} p={t1[2]:.3f}")
    cd = defaultdict(list)
    for c, x in xs: cd[iso(c)[:10]].append(x)
    dm = [mean(v) for _, v in sorted(cd.items())]
    t2 = tstat(dm)
    P(f"   (c) cluster = calendar day (most conservative): clusters={len(dm)} mean={mean(dm):.3f} bp t={t2[0]:.3f} df={t2[1]} p={t2[2]:.3f}")
    # sensitivity: drop the one weekly-only close
    drop = [r for r in ok if not (r["o"]["series"].endswith("W") or r["o"]["event"].startswith("K:KXWTIW"))]
    P(f"   sensitivity: dropping weekly-only closes ({[r['o']['event'] for r in ok if r not in drop]}) leaves n={len(drop)}")
    for units, key in (("bp", "dbp"), ("st", "dstep")):
        x = [r[key]["ref"] for r in drop]
        t = tstat(x)
        P(f"      pooled(a) [{units}] mean={mean(x):.4f} sd={sd(x):.4f} t={t[0]:.3f} df={t[1]} p={t[2]:.3f}")
        for u in ("WTI",):
            xx = [r[key]["ref"] for r in drop if r["o"]["u"] == u]
            tt = tstat(xx)
            P(f"      {u} [{units}] n={len(xx)} mean={mean(xx):.4f} sd={sd(xx):.4f} t={tt[0]:.3f} df={tt[1]} p={tt[2]:.3f}")
    for nm, grp in (("METALS (gold, silver, copper)", ("GOLD", "SILVER", "COPPER")), ("ENERGY (Brent, WTI, natgas)", ("BRENT", "WTI", "NATGAS"))):
        g = [r for r in ok if r["o"]["u"] in grp]
        x = [r["dbp"]["ref"] for r in g]
        t = tstat(x)
        cg = defaultdict(list)
        for r in g: cg[r["o"]["close"]].append(r["dbp"]["ref"])
        tc = tstat([mean(v) for _, v in sorted(cg.items())])
        P(f"   {nm}: (a) n={len(x)} mean={mean(x):.3f} bp sd={sd(x):.3f} t={t[0]:.3f} df={t[1]} p={t[2]:.3f}; (b) cluster=close timestamp clusters={len(cg)} t={tc[0]:.3f} df={tc[1]} p={tc[2]:.3f}")
    # fresh-quote-only sensitivity: drop observations whose whole quote had not changed for >= 600 s (a frozen perp)
    fresh = [r for r in ok if r["quote_since"] < 600]
    stale = [r for r in ok if r["quote_since"] >= 600]
    P(f"   FROZEN-QUOTE FILTER: {len(stale)} observation(s) use a quote unchanged for >= 600 s (perp tape frozen, e.g. half-session): "
      + ", ".join(f"{r['o']['event']} ({r['quote_since']:.0f}s)" for r in stale) + f"; {len(fresh)} fresh remain")
    for nm, grp in (("POOLED fresh", ORDER), ("METALS fresh", ("GOLD", "SILVER", "COPPER")), ("ENERGY fresh", ("BRENT", "WTI", "NATGAS"))):
        g = [r for r in fresh if r["o"]["u"] in grp]
        x = [r["dbp"]["ref"] for r in g]; t = tstat(x)
        rm = {k: rms([r["dbp"][k] for r in g]) for k in ("ref", "mid", "last")}
        P(f"   {nm:13} n={len(x)} print-ref mean={mean(x):.2f} bp sd={sd(x):.2f} t={t[0]:.3f} df={t[1]} p={t[2]:.3f} | rms bp ref={rm['ref']:.2f} mid={rm['mid']:.2f} last={rm['last']:.2f} -> closest {min(rm, key=rm.get)}")
    for u in ("BRENT", "WTI", "NATGAS"):
        g = [r for r in fresh if r["o"]["u"] == u]
        x = [r["dbp"]["ref"] for r in g]; t = tstat(x)
        P(f"   {u:7} fresh only n={len(x)}: print-ref bp {[round(v, 1) for v in x]} mean={mean(x):.2f} t={t[0]:.3f} df={t[1]} p={t[2]:.3f}")
    P("   p-value cross-check, continued fraction vs Simpson integration of the pdf:")
    for (t, df) in ((t0[0], t0[1]), (t1[0], t1[1]), (t2[0], t2[1]), (2.0, 3), (1.0, 4)):
        a, b = p_two_sided_cf(t, df), p_two_sided_simpson(t, df)
        P(f"      t={t:.3f} df={df}: cf={a:.6f} simpson={b:.6f} diff={abs(a - b):.1e} {'OK' if abs(a - b) < 1e-6 else 'FAIL'}")
        assert abs(a - b) < 1e-6

    # 7. 60s medians
    P()
    P("7. 60 s window medians (rows in [close-60 s, close], need >= 3)")
    w = [r for r in ok if "wd" in r]
    if not w:
        P("   no observation has 3+ tape rows in the last 60 s (the tape is one row per ~2 min); part 2 cannot be computed from the tape for any close.")
    else:
        for r in w:
            P(f"   {r['o']['event']}: {r['win_n']} rows; print-ref={r['wd']['ref']:.4f}")
    P("   rows in window per observation: " + str({r["o"]["event"]: r["win_n"] for r in ok}))

    # 8. gold table
    P()
    P("8. GOLD CLOSES 12-21..12-24 (x1000). candle = hourly candle from data/cache/perp_candles.json; its ts convention is tested below;")
    P("   'ended' candle = last candle whose end <= close (no look-ahead); 'containing' candle = candle that spans the close (its close is AFTER the close: not usable, shown only for reference).")
    cd_ = jload(os.path.join(ROOT, "data/cache/perp_candles.json"))["candles"]["KXGOLDPERP"]
    cts = [c[0] for c in cd_]
    bars = jload(os.path.join(ROOT, "data/meta/perp_bars.json"))["KXGOLDPERP"]
    bts = [b[0] for b in bars]
    # convention check: which tape time does candle.close match: ts (candle labelled by its END) or ts+3600 (labelled by its START)?
    gt = tape["KXGOLDPERP"]; gts = tsl["KXGOLDPERP"]
    dev_ts, dev_ts3600 = [], []
    for c in cd_:
        e = c[0] + 3600
        if gts[0] + 600 < c[0] and e < gts[-1]:
            i = bisect.bisect_right(gts, e) - 1
            j = bisect.bisect_right(gts, c[0]) - 1
            if e - gts[i] <= 150 and c[0] - gts[j] <= 150:
                dev_ts3600.append(abs(c[4] - gt[i][3])); dev_ts.append(abs(c[4] - gt[j][3]))
    END = med(dev_ts) < med(dev_ts3600)
    P(f"   candle convention check over {len(dev_ts)} hours: |candle.close - tape.last| at ts: median {med(dev_ts)*1000:.2f} usd; at ts+3600: median {med(dev_ts3600)*1000:.2f} usd -> "
      + ("ts is the candle END (Kalshi end_period_ts); candle labelled H covers (H-1h, H]" if END else "ts is the candle START"))
    assert END, "convention flipped: rewrite the candle lookup"
    P("   (so: the 'ended' candle is the last one with ts <= close; the 'containing' one is the first with ts > close, which closes after the close.)")
    P(f"   {'close':20} {'print':>9} {'ref':>9} {'last':>9} {'mid':>9} | {'age':>4} | ended-candle(start->close) | containing-candle close (post-close) | 30-min bar (slot ended<=close): mid / ref")
    gold_rows = []
    for r in ok:
        o = r["o"]
        if o["u"] != "GOLD": continue
        c = o["close"]
        ie = bisect.bisect_right(cts, c) - 1                       # last candle with end ts <= close
        endc = cd_[ie]
        cont = cd_[ie + 1] if endc[0] < c else None                # next candle spans the close, ends after it
        ib = bisect.bisect_right(bts, c - 1800) - 1                # slot with ts+1800 <= c
        bar = bars[ib]
        P(f"   {iso(c):20} {o['v']:9.2f} {r['x']['ref']:9.2f} {r['x']['last']:9.2f} {r['x']['mid']:9.2f} | {r['age']:3.0f}s | {iso(endc[0] - 3600)[11:16]}->{iso(endc[0])[11:16]}: {endc[4]*1000:9.1f} (ends {c - endc[0]:.0f}s before close) | "
          + (f"{iso(cont[0] - 3600)[11:16]}->{iso(cont[0])[11:16]} candle close {cont[4]*1000:9.1f}" if cont else "none (close on the hour)") + f" | {iso(bar[0])[11:16]}-{iso(bar[0]+1800)[11:16]}: {bar[1]*1000:9.1f} / {bar[2]*1000:9.1f}")
        gold_rows.append((o["event"], o["v"], r["x"]["ref"], r["x"]["last"], r["x"]["mid"], endc[4] * 1000))
    P("   print minus candle close (ended candle): " + "; ".join(f"{e}: {p - cc:+.1f}" for e, p, _, _, _, cc in gold_rows))

    # 9. verification
    P()
    P("9. VERIFICATION (independent recomputation: engine.perptape.stitch rows, linear scan, Decimal arithmetic, statistics module)")
    from pathlib import Path
    from engine.perptape import stitch
    st2 = stitch(Path("data"), extra=["research/perp_tape"], tickers=tickers)
    same = True
    for t in sorted(tickers):
        a = {r[0]: r for r in tape[t]}; b = {r[0]: list(r[:5]) for r in st2[t]}
        if a != b:
            same = False
            P(f"   TAPE MISMATCH {t}: mine {len(a)} rows, engine stitch {len(b)} rows, differing={len({k for k in set(a)|set(b) if a.get(k)!=b.get(k)})}")
    P(f"   tape rows identical between my reader and engine.stitch for all 6 perps: {same}")
    fails = 0
    chk = {}
    for r in ok:
        o = r["o"]; tk = o["tk"]; sc = Decimal(scale[o["u"]]); c = o["close"]
        best = None
        for row in st2[tk]:                    # linear scan, no bisect
            if row[0] <= c and (best is None or row[0] > best[0]):
                best = row
        assert best[0] == r["row"][0]
        pv = Decimal(str(o["v"]))
        refd = Decimal(str(best[4])) * sc
        midd = (Decimal(str(best[1])) + Decimal(str(best[2]))) / 2 * sc
        lastd = Decimal(str(best[3])) * sc
        stp = Decimal(str(step[o["event"]]))
        for k, xd in (("ref", refd), ("mid", midd), ("last", lastd)):
            d = pv - xd
            for name, mine, theirs in (("units", r["d"][k], d), ("steps", r["dstep"][k], d / stp), ("bp", r["dbp"][k], d / pv * 10000)):
                if abs(mine - float(theirs)) > 1e-7 * max(1, abs(mine)):
                    fails += 1; P(f"   MISMATCH {o['event']} {k} {name}: {mine} vs {float(theirs)}")
        chk[o["event"]] = float(pv - refd)
    P(f"   per-observation print-ref/mid/last in units, steps, bp: {len(ok)*9} values rechecked with Decimal, mismatches={fails}")
    # stats recheck
    for u in ORDER:
        xs_ = [chk[r["o"]["event"]] for r in per[u]]
        m1, m2 = mean([r["d"]["ref"] for r in per[u]]), statistics.fmean(xs_)
        s1, s2 = sd(xs_), statistics.stdev(xs_)
        md1, md2 = med(xs_), statistics.median(xs_)
        good = abs(m1 - m2) < 1e-9 and abs(s1 - s2) < 1e-9 and abs(md1 - md2) < 1e-9
        fails += (not good)
        P(f"   {u:7} n={len(xs_)} mean {m1:.6f} vs {m2:.6f} | sd {s1:.6f} vs {s2:.6f} | median {md1:.6f} vs {md2:.6f} -> {'OK' if good else 'FAIL'}")
    allbp = [r["dbp"]["ref"] for r in ok]
    m2 = statistics.fmean(allbp); s2 = statistics.stdev(allbp); t2n = m2 / (s2 / math.sqrt(len(allbp)))
    good = abs(mean(allbp) - m2) < 1e-9 and abs(sd(allbp) - s2) < 1e-9 and abs(t0[0] - t2n) < 1e-9
    fails += (not good)
    P(f"   POOLED bp n={len(allbp)}: mean {mean(allbp):.6f} vs {m2:.6f} | sd {sd(allbp):.6f} vs {s2:.6f} | t {t0[0]:.6f} vs {t2n:.6f} -> {'OK' if good else 'FAIL'}")
    # RMS recheck (closest) via statistics
    for u in ORDER:
        for k in ("ref", "mid", "last"):
            a = rms([r["d"][k] for r in per[u]])
            b = math.sqrt(statistics.fmean([r["d"][k] ** 2 for r in per[u]]))
            if abs(a - b) > 1e-9: fails += 1
    P(f"   RMS recheck (all underlyings, all three), failures so far: {fails}")
    # gold table recheck: raw lookups
    for e, p, ref_, last_, mid_, cc in gold_rows:
        o = next(r["o"] for r in ok if r["o"]["event"] == e)
        row = max((x for x in st2["KXGOLDPERP"] if x[0] <= o["close"]), key=lambda x: x[0])
        good = abs(ref_ - row[4] * 1000) < 1e-6 and abs(last_ - row[3] * 1000) < 1e-6 and abs(mid_ - (row[1] + row[2]) * 500) < 1e-6
        # candle: independent raw search by ts+3600 <= close
        cands = [c for c in cd_ if c[0] <= o["close"]]
        good = good and abs(cands[-1][4] * 1000 - cc) < 1e-6
        fails += (not good)
        P(f"   gold {e}: ref/last/mid/candle re-read from raw rows -> {'OK' if good else 'FAIL'}")
    P(f"   TOTAL VERIFICATION FAILURES: {fails}  => {'ALL CHECKS PASS' if fails == 0 and same else 'CHECK FAILED'}")
    print("\n".join(out))
    return 0 if fails == 0 and same else 1


if __name__ == "__main__":
    raise SystemExit(main())
