"""P7 quant study: is the copper MONTH-END ladder (KXCOPPERMON, event 26DEC3117, settles on the Pyth copper 1-min
close at 5:00 PM ET Dec 31 2026 = 2026-12-31 22:00Z) mispriced against the copper perp?   Research only.

Run from the repo root:  python3 -I research/notes/code/p7_coppermon_ladder_study.py > research/notes/p7-coppermon-ladder-study-2026-12-25.out.txt
Stdlib only, no network, deterministic.  Reads data/ (never writes it).  No orders, no credentials.

PROTOCOL (written before the run; anything marked ASSUMED is an assumption, not a measurement)
 * Frame = one data/snaps/<date>/<HHMM>.json.gz.  Only data stamped at or before the frame ts is used for that frame:
   30-min bars count only when the slot has ended (slot_start + 1800 <= ts: the stored bar value is the LAST tick of
   its slot, so the slot containing ts would be a look-ahead); hourly candles when their end ts <= frame ts.
 * Contract rule (rules_secondary, fetched 2026-12-25 via public get_market): "above K" on a value "rounded to the
   nearest 2 decimal places", so YES <=> round(S,2) > K <=> S >= K + 0.005.  Fits and fairs use K+0.005 (PRIMARY, "rule");
   the raw-K variant is reported next to it and enters the STRICT worst-of set.
 * Ladder fit: P(S>K) = N((u - ln K - s^2/2)/s), u = ln(implied spot S*) (driftless lognormal, the bots' prob_above
   convention), s = total log sd to the settle.  Median of the fitted distribution = S* exp(-s^2/2).  Least squares on
   rung MIDS (yb+ya)/2, rungs with 0.03 <= mid <= 0.97 only (no spread filter: month-end spreads are 8-10c).
   Leave-one-out for rung j: fit on the other usable rungs, up to 2 nearest strikes below and 2 above; if one side has
   fewer than 2 the window is filled from the other side to 4 (flag EXTRAP when j lies outside the fitted strikes);
   needs >= 3 fit rungs.  Offset in bp = 1e4 * ln(S*/perp ref).
 * Clocks: T_cal = (settle - frame ts); T_open = T_cal less scheduled closures.  ASSUMED schedule (public exchange
   calendar, not in data): weekly closure Fri 22:00Z -> Sun 23:00Z and the holiday closure 2026-12-24 18:45Z -> 12-27 23:00Z
   (the last is also what the perp showed: open flag 0 from 12-24 18:30 bar, next_open 12-27 23:00Z).  The perp traded
   Mon-Wed with no 22:00-23:00Z break (all 48 bars open), so none is assumed.  Reopen gap priced once per closure that ends
   after the last real ref quote: variance g2 = mean squared log return across closures >= 24 h in the hourly
   candles (reopen <= frame ts): gap return = ln(open of the first candle after the closure / close of the last candle before it)
   (the pure jump across the closure; the close-to-close alternative, which also contains one trading hour, is printed in section 1).
 * Model total sd  s_base^2 = sigma_b^2 * T_open_years + n_gaps * g2 ; sigma_b = realised vol of the perp REF over the
   open-only 30-min bars (engine bar_flags logic: closed and stale bars dropped, gap='exclude' so the reopen gap is not a
   30-min move; last 192 usable bars; >= 24 returns, else the 14-day hourly-candle vol, flagged C).
 * Taker economics (per rung, per frame, both sides): edge = worst model fair - ask - fee/contract - half spread,
   fee = ceil(0.07*q*p*(1-p) to the cent)/q for an order of q = min(100, displayed ask size) contracts.
   Worst-of set PRIMARY = vol x{0.75,1,1.25} (applied to s_base) x centre {ref, ladder-fit centre at that vol, LOO}, threshold K+0.005.
   STRICT adds: raw-K threshold, the 14-day-candle vol x{0.75,1,1.25}, and the LOO fit's own (centre, vol) fair.
   YES worst = min over the set; NO worst = 1 - max over the set.  Threshold for "edge": 3 cents.
 * Nothing is scored against outcomes: the event settles after 2026-12-31 22:00Z.
"""
import sys
sys.dont_write_bytecode = True
import glob, gzip, json, math, os, hashlib, datetime as dt
from statistics import NormalDist, median

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.chdir(ROOT)
ND = NormalDist()
N = ND.cdf
SERIES = "KXCOPPERMON"
PERP = "P:KXCOPPERPERP"
TKR = "KXCOPPERPERP"
SETTLE = 1798754400.0            # 2026-12-31 22:00:00Z (market close_time; rules: 5:00 PM EST)
YEAR_S = 365.0 * 86400.0
ROUND = 0.005
EDGE_MIN = 0.03
FEE_RATE = 0.07
BAR_S = 1800.0


def Z(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def ZF(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def U(y, m, d, hh, mm=0):
    return dt.datetime(y, m, d, hh, mm, tzinfo=dt.timezone.utc).timestamp()


# ASSUMED closures (see header)
CLOSURES = [(U(2026, 12, 18, 22), U(2026, 12, 20, 23)), (U(2026, 12, 24, 18, 45), U(2026, 12, 27, 23))]


def open_seconds(t0, t1=SETTLE):
    tot = max(0.0, t1 - t0)
    for a, b in CLOSURES:
        tot -= max(0.0, min(t1, b) - max(t0, a))
    return tot


# ---------------------------------------------------------------- engine logic (re-implemented; cross-checked below)
WIDE_K, WIDE_MIN_HIST, WIDE_LOOKBACK = 8.0, 8, 96


def bar_flags(rows):
    out, prev, hist = [], None, []
    for row in rows:
        op = 1 if (len(row) < 5 or row[4] is None) else int(bool(row[4]))
        key = (row[1], row[2], row[3] if len(row) > 3 else None)
        stale = 1 if (op and prev is not None and key == prev) else 0
        sp = row[3] if len(row) > 3 else None
        if op and sp:
            recent = hist[-WIDE_LOOKBACK:]
            if len(recent) >= WIDE_MIN_HIST and sp > WIDE_K * sorted(recent)[len(recent) // 2]:
                stale = 1
            elif not stale:
                hist.append(sp)
        out.append((op, stale))
        prev = key
    return out


def steps(series, bar_s, gap_bars=2.0):
    out = []
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0:
            out.append((t0, t1, math.log(b / a), (t1 - t0) > gap_bars * bar_s))
    return out


def rvol(series, bar_s, gap="exclude"):
    acc, span, n = 0.0, 0.0, 0
    for t0, t1, r, g in steps(series, bar_s):
        if g and gap == "exclude":
            continue
        acc += r * r
        span += t1 - t0
        n += 1
    if n < 3 or span <= 0:
        return None, n
    return math.sqrt(acc / span * YEAR_S), n


def fee_total(p, q):
    raw = FEE_RATE * q * max(0.0, p * (1.0 - p))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


# ---------------------------------------------------------------- data
def load():
    frames = []
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        ms = [m for m in d["markets"] if m.get("series") == SERIES]
        if not ms:
            continue
        p = d["perps"].get(PERP) or {}
        frames.append({"ts": d["ts"], "file": f, "ms": sorted(ms, key=lambda m: m["strike"]["floor"]), "perp": p})
    bars = json.load(open("data/meta/perp_bars.json"))[TKR]
    cand = json.load(open("data/cache/perp_candles.json"))["candles"][TKR]
    rules = json.load(open("data/meta/rules.json"))
    return frames, bars, cand, rules


FRAMES, BARS, CANDLES, RULES = load()
FLAGS = bar_flags(BARS)
USABLE = [(r[0], r[1], r[2]) for r, f in zip(BARS, FLAGS) if f == (1, 0)]   # (slot_start, mid, ref)


def bars_vol(t, field="ref", n=192):
    ix = 2 if field == "ref" else 1
    s = [(a, (c if ix == 2 else b)) for a, b, c in USABLE if a + BAR_S <= t][-n:]
    v, k = rvol(s, BAR_S, "exclude")
    return v, k, s


def cand_series(t):
    return [(r[0], r[4]) for r in CANDLES if r[0] <= t and r[4] is not None]


def cand_vol(t, n=336):
    s = cand_series(t)[-n:]
    return rvol(s, 3600.0, "exclude")


def candle_gaps(t):
    """closures >= 24 h in the hourly candles that reopened (first post-gap candle end) <= t: (end_prev, end_next, hours, close-to-close log ret)"""
    out = []
    rows = [r for r in CANDLES if r[0] <= t and r[4] is not None]
    for a, b in zip(rows, rows[1:]):
        gap_h = (b[0] - 3600.0 - a[0]) / 3600.0
        if gap_h >= 24.0:
            out.append((a[0], b[0], gap_h, math.log(b[1] / a[4]), math.log(b[4] / a[4])))
    return out


def gap_var(t):
    g = candle_gaps(t)
    if len(g) < 2:
        return None, len(g)
    return sum(x[3] ** 2 for x in g) / len(g), len(g)


# ---------------------------------------------------------------- ladder fits
def pabove(u, lnK, s):
    return N((u - lnK - 0.5 * s * s) / s)


def sse2(u, s, pts):
    return sum((pabove(u, lk, s) - p) ** 2 for lk, p in pts)


def nm(f, x0, step, iters=220):
    n = len(x0)
    sim = [list(x0)]
    for i in range(n):
        x = list(x0)
        x[i] += step[i]
        sim.append(x)
    fv = [f(x) for x in sim]
    for _ in range(iters):
        order = sorted(range(n + 1), key=lambda i: (fv[i], i))
        sim = [sim[i] for i in order]
        fv = [fv[i] for i in order]
        c = [sum(sim[i][j] for i in range(n)) / n for j in range(n)]
        xr = [c[j] + (c[j] - sim[-1][j]) for j in range(n)]
        fr = f(xr)
        if fr < fv[0]:
            xe = [c[j] + 2 * (c[j] - sim[-1][j]) for j in range(n)]
            fe = f(xe)
            sim[-1], fv[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < fv[-2]:
            sim[-1], fv[-1] = xr, fr
        else:
            xc = [c[j] + 0.5 * (sim[-1][j] - c[j]) for j in range(n)]
            fc = f(xc)
            if fc < fv[-1]:
                sim[-1], fv[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    sim[i] = [sim[0][j] + 0.5 * (sim[i][j] - sim[0][j]) for j in range(n)]
                    fv[i] = f(sim[i])
    i = min(range(n + 1), key=lambda i: (fv[i], i))
    return sim[i], fv[i]


def fit2(pts):
    """pts [(lnK, p)] -> (u, s, rmse) or None.  Start from the probit regression, refine with Nelder-Mead."""
    if len(pts) < 3:
        return None
    zs = [(lk, ND.inv_cdf(min(0.995, max(0.005, p)))) for lk, p in pts]
    mx = sum(a for a, _ in zs) / len(zs)
    mz = sum(b for _, b in zs) / len(zs)
    sxx = sum((a - mx) ** 2 for a, _ in zs)
    sl = sum((a - mx) * (b - mz) for a, b in zs) / sxx if sxx > 0 else 0.0
    s0 = (-1.0 / sl) if sl < -1e-9 else 0.05
    s0 = min(max(s0, 0.01), 0.5)
    ic = mz - sl * mx
    u0 = ic * s0 + 0.5 * s0 * s0
    f = lambda x: sse2(x[0], math.exp(max(-7.0, min(0.0, x[1]))), pts)
    x, v = nm(f, [u0, math.log(s0)], [0.002, 0.2])
    s = math.exp(max(-7.0, min(0.0, x[1])))
    return x[0], s, math.sqrt(v / len(pts))


def fit1(pts, s, centre_guess):
    """centre-only fit at a fixed total sd s: golden section on u after a grid scan."""
    best = None
    lo, hi = centre_guess - 0.12, centre_guess + 0.12
    grid = [lo + (hi - lo) * i / 96.0 for i in range(97)]
    vals = [sse2(u, s, pts) for u in grid]
    k = min(range(len(grid)), key=lambda i: (vals[i], i))
    a, b = grid[max(0, k - 1)], grid[min(len(grid) - 1, k + 1)]
    gr = (math.sqrt(5) - 1) / 2
    c, d = b - gr * (b - a), a + gr * (b - a)
    fc, fd = sse2(c, s, pts), sse2(d, s, pts)
    for _ in range(60):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = sse2(c, s, pts)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = sse2(d, s, pts)
    return 0.5 * (a + b)


def mid_of(m):
    if m.get("yb") is None or m.get("ya") is None:
        return None
    return 0.5 * (m["yb"] + m["ya"])


def usable(ms):
    return [m for m in ms if mid_of(m) is not None and 0.03 <= mid_of(m) <= 0.97]


def window(others, K):
    """others: usable rungs excluding the one under test (sorted by strike); up to 2 below and 2 above, filled to 4 from the other side."""
    below = [m for m in others if m["strike"]["floor"] < K]
    above = [m for m in others if m["strike"]["floor"] > K]
    lo = below[-2:]
    hi = above[:2]
    if len(lo) + len(hi) < 4:
        if len(lo) < 2:
            hi = above[:4 - len(lo)]
        elif len(hi) < 2:
            lo = below[-(4 - len(hi)):]
    w = lo + hi
    ks = [m["strike"]["floor"] for m in w]
    extrap = bool(w) and (K < min(ks) or K > max(ks))
    return w, extrap


def pts_of(ms, adj):
    return [(math.log(m["strike"]["floor"] + adj), mid_of(m)) for m in ms]


# ---------------------------------------------------------------- per-frame analysis
def ref_info(i, fr, ref_ts_by_val, run_start):
    p = fr["perp"]
    ts = fr["ts"]
    if p.get("ref_ts"):
        return (ts - p["ref_ts"]) / 3600.0, "ts", p["ref_ts"]
    if p.get("open"):
        return None, "live", ts
    if p["ref"] in ref_ts_by_val:
        return (ts - ref_ts_by_val[p["ref"]]) / 3600.0, "bkfl", ref_ts_by_val[p["ref"]]
    return (ts - run_start) / 3600.0, ">=", run_start


def analyse():
    ref_ts_by_val = {}
    for fr in FRAMES:
        if fr["perp"].get("ref_ts"):
            ref_ts_by_val[fr["perp"]["ref"]] = fr["perp"]["ref_ts"]
    out = []
    run_ref, run_start = None, None
    for i, fr in enumerate(FRAMES):
        p, ts = fr["perp"], fr["ts"]
        ref = p["ref"]
        if ref != run_ref or p.get("open"):
            run_ref, run_start = ref, ts
        age, akind, tref = ref_info(i, fr, ref_ts_by_val, run_start)
        live = bool(p.get("open"))
        t_ref = ts if live else tref
        n_gap = sum(1 for a, b in CLOSURES if b > t_ref and a < SETTLE)
        g2, ng = gap_var(ts)
        sb, nret, _ = bars_vol(ts, "ref")
        sbm, _, _ = bars_vol(ts, "mid")
        sc, nc = cand_vol(ts)
        src = "B"
        sigma = sb
        if sigma is None or nret < 24:
            sigma, src = sc, "C"
        t_open = open_seconds(ts)
        t_cal = SETTLE - ts
        s_base = math.sqrt(sigma ** 2 * t_open / YEAR_S + n_gap * (g2 or 0.0))
        s_c14 = math.sqrt(sc ** 2 * t_open / YEAR_S + n_gap * (g2 or 0.0))
        ms = fr["ms"]
        use = usable(ms)
        rec = {"i": i, "ts": ts, "ref": ref, "live": live, "age": age, "akind": akind, "tref": tref, "n_gap": n_gap, "g2": g2,
               "sb": sb, "nret": nret, "sbm": sbm, "sc": sc, "sigma": sigma, "src": src, "t_open": t_open, "t_cal": t_cal,
               "s_base": s_base, "s_c14": s_c14, "nuse": len(use), "nq": len(ms)}
        lnref = math.log(ref)
        for tag, adj in (("rule", ROUND), ("raw", 0.0)):
            fit = fit2(pts_of(use, adj))
            if fit:
                u, s, rm = fit
                rec["fit_" + tag] = {"u": u, "s": s, "rmse": rm, "off": 1e4 * (u - lnref), "med_off": 1e4 * (u - 0.5 * s * s - lnref)}
        # leave-one-out + rungs
        rungs = []
        for m in ms:
            K = m["strike"]["floor"]
            others = [x for x in use if x is not m]
            w, extrap = window(others, K)
            r = {"m": m, "K": K, "extrap": extrap, "nfit": len(w)}
            if len(w) >= 3:
                for tag, adj in (("rule", ROUND), ("raw", 0.0)):
                    pts = pts_of(w, adj)
                    fit = fit2(pts)
                    if fit:
                        u, s, rm = fit
                        r["loo_" + tag] = {"u": u, "s": s, "rmse": rm, "p": pabove(u, math.log(K + adj), s), "pts": pts}
            rungs.append(r)
        rec["rungs"] = rungs
        out.append(rec)
    return out


REC = analyse()


# ---------------------------------------------------------------- taker economics
def fairs_for_rung(rec, r):
    """returns (primary list of fair YES, strict list of fair YES) for the rung."""
    K = r["K"]
    ref = rec["ref"]
    lnref = math.log(ref)
    prim, strict = [], []
    base = {"rule": ROUND, "raw": 0.0}
    vol_sets = {"b": [(0.75, rec["s_base"]), (1.0, rec["s_base"]), (1.25, rec["s_base"])]}
    vol_sets["b"] = [m * rec["s_base"] for m in (0.75, 1.0, 1.25)]
    vol_sets["c"] = [m * rec["s_c14"] for m in (0.75, 1.0, 1.25)]
    for tag, adj in base.items():
        lk = math.log(K + adj)
        for key, ss in vol_sets.items():
            for s in ss:
                fr_ref = pabove(lnref, lk, s)
                fair_lad = None
                loo = r.get("loo_" + tag)
                if loo:
                    u = fit1(loo["pts"], s, loo["u"])
                    fair_lad = pabove(u, lk, s)
                items = [fr_ref] + ([fair_lad] if fair_lad is not None else [])
                if tag == "rule" and key == "b":
                    prim.extend(items)
                strict.extend(items)
    for tag in ("rule", "raw"):
        loo = r.get("loo_" + tag)
        if loo:
            strict.append(loo["p"])
    return prim, strict


def edges(rec, r, fairs):
    m = r["m"]
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None or not fairs:
        return None
    hs = 0.5 * (ya - yb)
    fy = min(fairs)
    fn = 1.0 - max(fairs)
    res = {}
    if 0 < ya < 0.995:
        q = int(max(1, min(100, m.get("yas") or 1)))
        fee = fee_total(ya, q) / q
        res["Y"] = {"px": ya, "q": q, "fee": fee, "fair": fy, "e_fee": fy - ya - fee, "e_all": fy - ya - fee - hs}
    na = 1.0 - yb
    if 0 < na < 0.995:
        q = int(max(1, min(100, m.get("ybs") or 1)))
        fee = fee_total(na, q) / q
        res["N"] = {"px": na, "q": q, "fee": fee, "fair": fn, "e_fee": fn - na - fee, "e_all": fn - na - fee - hs}
    return res


for rec in REC:
    rec["edges"] = []
    for r in rec["rungs"]:
        prim, strict = fairs_for_rung(rec, r)
        m = r["m"]
        seed_both = (m.get("ybs") or 0) >= 500 and (m.get("yas") or 0) >= 500
        seed_any = (m.get("ybs") or 0) >= 500 or (m.get("yas") or 0) >= 500
        rec["edges"].append({"K": r["K"], "m": m, "extrap": r["extrap"], "nfit": r["nfit"], "seed_both": seed_both, "seed_any": seed_any,
                             "prim": edges(rec, r, prim), "strict": edges(rec, r, strict), "pf": prim, "sf": strict,
                             "loo": r.get("loo_rule")})


# ================================================================ OUTPUT
def hdr(t):
    print("\n" + "=" * 110 + "\n" + t + "\n" + "=" * 110)


def f2(x, n=2):
    return "   n/a" if x is None else ("%*.*f" % (7, n, x))


print(__doc__.split("PROTOCOL")[0].strip())
print("\nfirst frame %s, last frame %s, frames with the event: %d; perp frames use P:KXCOPPERPERP" % (ZF(FRAMES[0]["ts"]), ZF(FRAMES[-1]["ts"]), len(FRAMES)))
print("data files read:", len(FRAMES), "snapshots; bars:", len(BARS), "(open 1/0, usable open-only: %d)" % len(USABLE), "; hourly candles:", len(CANDLES))

# ---- engine cross-check
hdr("0. ENGINE CROSS-CHECK (re-implementation vs engine code, read only, no bytecode written)")
try:
    sys.path.insert(0, ROOT)
    from engine.perptape import bar_flags as eb
    from engine.sdk import realized_vol_bars as erv
    from engine.fees import kalshi_fee as ekf
    ok_flags = eb(BARS) == FLAGS
    s_all = [(a, c) for a, b, c in USABLE]
    v_mine, _ = rvol(s_all, BAR_S, "exclude")
    v_eng = erv(s_all, BAR_S, "exclude")
    v_mine_t, _ = rvol(s_all, BAR_S, "time")
    v_eng_t = erv(s_all, BAR_S, "time")
    fee_ok = all(abs(ekf(p / 100.0, q) - fee_total(p / 100.0, q)) < 1e-9 for p in range(1, 100) for q in (1, 6, 10, 100, 500))
    print("bar_flags identical to engine.perptape.bar_flags:", ok_flags)
    print("realised vol of ref, all open-only bars: mine %.6f vs engine %.6f (gap=exclude); mine %.6f vs engine %.6f (gap=time)" % (v_mine, v_eng, v_mine_t, v_eng_t))
    print("taker fee identical to engine.fees.kalshi_fee for p=.01..99, q in {1,6,10,100,500}:", fee_ok)
except Exception as e:      # the study does not depend on the import
    print("engine cross-check unavailable:", type(e).__name__, e)

# ---- 1. horizon / closed hours
hdr("1. HORIZON: how much of the time to the settle is closed (ASSUMED schedule, see header)")
last = REC[-1]
print("last frame %s: T_cal %.2f h (%.3f d); perp open flag %s; next_open in frame %s" % (ZF(last["ts"]), last["t_cal"] / 3600, last["t_cal"] / 86400,
      FRAMES[-1]["perp"].get("open"), ZF(FRAMES[-1]["perp"]["next_open"]) if FRAMES[-1]["perp"].get("next_open") else None))
print("  closed %.2f h (%.1f%%), trading %.2f h (%.1f%%): closed until %s, then continuous to the settle %s" % ((last["t_cal"] - last["t_open"]) / 3600,
      100 * (1 - last["t_open"] / last["t_cal"]), last["t_open"] / 3600, 100 * last["t_open"] / last["t_cal"], ZF(CLOSURES[1][1]), ZF(SETTLE)))
print("  exactly 6 days before the settle is %s; at that time closed share of the horizon was %.1f%%" % (ZF(SETTLE - 6 * 86400),
      100 * (1 - open_seconds(SETTLE - 6 * 86400) / (6 * 86400))))
print("  Thursday 2026-12-31 08:00-09:30Z weekly maintenance window (book frozen, seen once on 12-24): NOT removed from T_open (would be -1.5 h of 95 h).")
print("  the settle minute 22:00Z is the CME daily-break time; the perp showed no 22:00-23:00Z closure Mon-Wed, the Pyth feed's behaviour at 22:00Z Dec 31 is UNVERIFIED.")
print("\n  closures >= 24 h in the hourly candles (gap = open of first candle after / close of last before; close-to-close alternative in brackets):")
for a, b, h, r, rc in candle_gaps(last["ts"]):
    print("    %s -> %s  %5.1f h closed  gap %+.3f%%  (close-to-close %+.3f%%)" % (Z(a), Z(b - 3600), h, 100 * r, 100 * rc))
g2, ng = gap_var(last["ts"])
cg = candle_gaps(last["ts"])
print("  g2 = mean squared gap return = %.3e (rms %.3f%%, n = %d closures; a rough guess from %d weekends: the largest gap is %.0f%% of g2*n; close-to-close alternative rms %.3f%%)" % (
    g2, 100 * math.sqrt(g2), ng, ng, 100 * max(x[3] ** 2 for x in cg) / sum(x[3] ** 2 for x in cg), 100 * math.sqrt(sum(x[4] ** 2 for x in cg) / len(cg))))
sb, nret, s_used = bars_vol(last["ts"], "ref")
print("\n  realised vol of the perp REF, open-only 30-min bars, bars complete at the last frame:")
print("    %d usable bars, %d returns; first %s last %s" % (len(s_used), nret, Z(s_used[0][0]), Z(s_used[-1][0])))
for nm_, fld, gp in (("ref gap=exclude (primary)", "ref", "exclude"), ("ref gap=time (bots' sdk default)", "ref", "time"), ("mid gap=exclude", "mid", "exclude")):
    ix = 2 if fld == "ref" else 1
    s_ = [(a, (c if ix == 2 else b)) for a, b, c in USABLE if a + BAR_S <= last["ts"]][-192:]
    v, k = rvol(s_, BAR_S, gp)
    print("    %-34s %.4f (%d steps)" % (nm_, v, k))
for n_ in (48, 96, 192):
    v, k, _ = bars_vol(last["ts"], "ref", n_)
    print("    ref last %3d bars gap=exclude         %.4f (%d steps)" % (n_, v, k))
print("    gap returns inside the open-only sample (the 12-24 07:30-10:00Z frozen-book window):", [(Z(a), Z(b), round(r, 5)) for a, b, r, g in steps(s_used, BAR_S) if g])
for n_ in (96, 336, 10 ** 6):
    v, k = cand_vol(last["ts"], n_)
    print("    hourly candles last %-7s closes, gap=exclude: %.4f (%d steps)" % (str(n_) if n_ < 10 ** 6 else "all(30d)", v, k))
print("    the 30-min-bar sample is %.2f days of continuous trading, mostly Mon-Wed; sampling error of a vol from ~%d returns is about %.0f%% relative (1/sqrt(2n)); the 14-day candle vol is %.0f%% higher." % (
    len(s_used) / 48.0, nret, 100 / math.sqrt(2 * nret), 100 * (cand_vol(last["ts"], 336)[0] / sb - 1)))
sigma_last = last["sigma"]
print("\n  s_base at the last frame = sqrt(sigma^2 T_open + n_gap*g2) = sqrt(%.4f^2 * %.5f y + %d*%.2e) = %.4f  (%.2f%% of price; open part %.2f%%, gap part %.2f%%)" % (
    sigma_last, last["t_open"] / YEAR_S, last["n_gap"], g2, last["s_base"], 100 * last["s_base"],
    100 * sigma_last * math.sqrt(last["t_open"] / YEAR_S), 100 * math.sqrt(last["n_gap"] * g2)))

# ---- 2. per-frame table
hdr("2. PER-FRAME LADDER FIT, LEAVE-ONE-OUT AND OFFSET VS THE PERP REF (all %d frames since the event first appears)" % len(REC))
print("""columns: UTC | nq quoted rungs | nu usable (0.03<=mid<=0.97) | O perp open flag | ref | age of ref (h): L live, ts = from ref_ts, b = ref_ts backfilled from a later frame with the
identical frozen ref (display only), >= inferred lower bound (run start) | Tcal h, Topen h | FIT on all usable rungs, rule K+0.005: off = 1e4 ln(S*/ref) bp, medoff = offset of the
fitted MEDIAN, sdT = total log sd s, sig_cal = s/sqrt(Tcal) per cal-year, sig_open = sqrt(max(s^2-ng*g2,0)/Topen) | rmse in cents | offraw = offset if K used unrounded |
LOO (rule): n fits, mean offset bp, mean s-implied sig_cal, MAE |LOO p - mid| cents | sig_b = realised ref vol used (B bars / C candles) | ratio = sig_open/sig_b""")
print("%3s %-11s %2s %2s %1s %7s %8s %6s %6s | %7s %7s %6s %6s %6s %5s %7s | %2s %7s %6s %5s | %6s %1s %5s" % (
    "i", "UTC", "nq", "nu", "O", "ref", "age_h", "Tcal", "Topen", "off_bp", "medoff", "sdT", "sigcal", "sigopn", "rmse", "offraw", "nl", "loo_off", "loosig", "MAEc", "sig_b", "S", "ratio"))
for rec in REC:
    fr = rec["file"] if False else None
    age = "L" if rec["akind"] == "live" else ("%s%.1f" % ({"ts": "", "bkfl": "b", ">=": ">="}[rec["akind"]], rec["age"]))
    row = "%3d %-11s %2d %2d %1d %7.4f %8s %6.1f %6.1f | " % (rec["i"], Z(rec["ts"]), rec["nq"], rec["nuse"], int(rec["live"]), rec["ref"], age, rec["t_cal"] / 3600, rec["t_open"] / 3600)
    fit = rec.get("fit_rule")
    if fit:
        s = fit["s"]
        sig_cal = s / math.sqrt(rec["t_cal"] / YEAR_S)
        s_open = math.sqrt(max(s * s - rec["n_gap"] * (rec["g2"] or 0), 0.0) / (rec["t_open"] / YEAR_S))
        rec["sig_cal"], rec["sig_open"] = sig_cal, s_open
        row += "%7.1f %7.1f %6.4f %6.3f %6.3f %5.3f %7.1f | " % (fit["off"], fit["med_off"], s, sig_cal, s_open, fit["rmse"] * 100, rec["fit_raw"]["off"])
    else:
        row += "%7s %7s %6s %6s %6s %5s %7s | " % ("-", "-", "-", "-", "-", "-", "-")
    lo = [r["loo_rule"] for r in rec["rungs"] if "loo_rule" in r]
    if lo:
        lo_off = sum(1e4 * (x["u"] - math.log(rec["ref"])) for x in lo) / len(lo)
        lo_sig = sum(x["s"] for x in lo) / len(lo) / math.sqrt(rec["t_cal"] / YEAR_S)
        mae = [abs(r["loo_rule"]["p"] - mid_of(r["m"])) for r in rec["rungs"] if "loo_rule" in r and mid_of(r["m"]) is not None]
        rec["loo_off"], rec["loo_sig"], rec["loo_mae"] = lo_off, lo_sig, sum(mae) / len(mae)
        row += "%2d %7.1f %6.3f %5.2f | " % (len(lo), lo_off, lo_sig, 100 * rec["loo_mae"])
    else:
        row += "%2s %7s %6s %5s | " % ("-", "-", "-", "-")
    ratio = (rec["sig_open"] / rec["sigma"]) if "sig_open" in rec and rec["sigma"] else None
    row += "%6.3f %1s %5s" % (rec["sigma"], rec["src"], "-" if ratio is None else "%.2f" % ratio)
    print(row)

# ---- 2b summaries
hdr("2b. SUMMARY OF THE FITS (frames with a full-ladder fit >= 3 usable rungs)")
fits = [r for r in REC if "fit_rule" in r]
print("frames: %d of %d have a fit (the rest have < 3 usable rungs); rungs quoted per frame: min %d median %.0f max %d" % (
    len(fits), len(REC), min(r["nq"] for r in REC), median([r["nq"] for r in REC]), max(r["nq"] for r in REC)))


def qs(v):
    v = sorted(v)
    n = len(v)
    q = lambda p: v[min(n - 1, int(p * (n - 1) + 0.5))]
    return "n=%d  min %7.1f  p10 %7.1f  median %7.1f  p90 %7.1f  max %7.1f  mean %7.1f" % (n, v[0], q(0.1), q(0.5), q(0.9), v[-1], sum(v) / n)


for lab, sel in (("all frames", fits), ("perp open (ref live)", [r for r in fits if r["live"]]), ("perp closed (ref stale)", [r for r in fits if not r["live"]]),
                 ("closed, ref >= 6 h old by ref_ts/inference", [r for r in fits if not r["live"] and r["age"] is not None and r["age"] >= 6])):
    if sel:
        print("  offset bp (rule K+0.005), full fit, %-42s %s" % (lab, qs([r["fit_rule"]["off"] for r in sel])))
        print("  offset bp (raw K),        full fit, %-42s %s" % ("", qs([r["fit_raw"]["off"] for r in sel])))
        lo = [r["loo_off"] for r in sel if "loo_off" in r]
        if lo:
            print("  offset bp (rule) mean of LOO centres, %-35s %s" % (lab, qs(lo)))
print("  sign of the rule offset: negative on %d of %d fitted frames (live: %d of %d)" % (
    sum(1 for r in fits if r["fit_rule"]["off"] < 0), len(fits), sum(1 for r in fits if r["live"] and r["fit_rule"]["off"] < 0), sum(1 for r in fits if r["live"])))
print("  1 bp of centre = %.2f cents of probability at the money for s=%.3f (density 0.4/s per unit ln)" % (100 * 1e-4 * 0.3989 / last["s_base"], last["s_base"]))

hdr("2c. IMPLIED VS REALISED VOL (per UTC day; frames with a fit; medians)")
print("sig_cal = implied vol over calendar time; sig_open = implied vol per open-year after removing the gap variance; sig_b = realised ref vol (open-only 30-min bars, gap excluded).")
print("%-6s %4s %7s %7s %7s %7s %7s %7s %7s %7s" % ("day", "n", "sigcal", "sigopen", "sig_b", "ratio", "sig_c14", "loosig", "ageh", "closed%"))
days = {}
for r in fits:
    days.setdefault(Z(r["ts"])[:5], []).append(r)
for d, rs in sorted(days.items()):
    agel = [x["age"] for x in rs if x["age"] is not None]
    print("%-6s %4d %7.3f %7.3f %7.3f %7.2f %7.3f %7.3f %7s %7.0f" % (d, len(rs), median([x["sig_cal"] for x in rs]), median([x["sig_open"] for x in rs]), median([x["sigma"] for x in rs]),
          median([x["sig_open"] / x["sigma"] for x in rs]), median([x["sc"] for x in rs]), median([x["loo_sig"] for x in rs if "loo_sig" in x] or [float("nan")]),
          ("%.1f" % median(agel)) if agel else "live", 100 * median([1 - x["t_open"] / x["t_cal"] for x in rs])))
rat = [r["sig_open"] / r["sigma"] for r in fits]
print("overall median implied(open-year)/realised(open-only bars) = %.2f over %d fitted frames (min %.2f max %.2f); with the 14-day candle vol as denominator: %.2f" % (
    median(rat), len(rat), min(rat), max(rat), median([r["sig_open"] / r["sc"] for r in fits])))
print("  note the ratio uses 'sigma' = B (bars) from %s on; frames before that use C (candles) in the denominator." % Z(next(r["ts"] for r in REC if r["src"] == "B")))
lastfit = fits[-1]
print("  last fitted frame %s: sig_cal %.3f, sig_open %.3f vs sig_b %.3f (ratio %.2f), 14d candle vol %.3f" % (Z(lastfit["ts"]), lastfit["sig_cal"], lastfit["sig_open"], lastfit["sigma"],
      lastfit["sig_open"] / lastfit["sigma"], lastfit["sc"]))

# ---- 3. taker economics
hdr("3. TAKER ECONOMICS: edge = worst model fair - ask - fee/contract - half spread (3c bar); fee rounded up per order, q = min(100, displayed ask size)")
print("PRIMARY worst-of set: vol x{.75,1,1.25} s_base x centre {ref, ladder-fit at that vol(LOO)}, K+0.005 (<=6 fairs).  STRICT adds raw K, 14-day candle vol x{.75,1,1.25}, LOO own (centre,vol).")
print("fee/contract examples (q=100): p=.50 %.2fc  p=.30 %.2fc  p=.10 %.2fc | q=10, p=.50 %.1fc | q=1 any p: 1c-2c" % (
    100 * fee_total(.5, 100) / 100, 100 * fee_total(.3, 100) / 100, 100 * fee_total(.1, 100) / 100, 100 * fee_total(.5, 10) / 10))
rows = [(rec, e) for rec in REC for e in rec["edges"]]
print("rung-frame observations: %d total; with a leave-one-out fit (>=3 fit rungs): %d; of which EXTRAP (rung outside the fit window): %d" % (
    len(rows), sum(1 for _, e in rows if e["loo"]), sum(1 for _, e in rows if e["loo"] and e["extrap"])))


def best(e, key):
    d = e[key]
    if not d:
        return None
    c = [(v["e_all"], v["e_fee"], side, v) for side, v in sorted(d.items())]
    return max(c, key=lambda x: (x[0], x[2]))


def count_table(key, label):
    print("\n%s" % label)
    print("%-44s %7s | %6s %6s %6s | %8s %8s" % ("subset (rung-frames with an LOO fit)", "n", "e>3c", "e>0", "mean", "e_fee>3c", "frames_any"))
    subsets = [("all", lambda rec, e: True), ("ref live (perp open)", lambda rec, e: rec["live"]), ("ref stale (perp closed)", lambda rec, e: not rec["live"]),
               ("interior rungs only (not EXTRAP)", lambda rec, e: not e["extrap"]), ("excluding 500x500 seed quote rung-frames", lambda rec, e: not e["seed_both"]),
               ("live, interior, no seed-size (>=500) side", lambda rec, e: rec["live"] and not e["extrap"] and not e["seed_any"]),
               ("rung 5.75 only (500x500 seed quote)", lambda rec, e: abs(e["K"] - 5.75) < 1e-9)]
    for nm_, cond in subsets:
        sel = []
        for rec, e in rows:
            if e["loo"] and cond(rec, e):
                b = best(e, key)
                if b:
                    sel.append((rec, e, b))
        if not sel:
            print("%-44s %7d" % (nm_, 0))
            continue
        n3 = sum(1 for _, _, b in sel if b[0] > EDGE_MIN)
        n0 = sum(1 for _, _, b in sel if b[0] > 0)
        nf = sum(1 for _, e, b in sel if max(v["e_fee"] for v in e[key].values()) > EDGE_MIN)
        fr_any = len({rec["i"] for rec, _, b in sel if b[0] > EDGE_MIN})
        print("%-44s %7d | %6d %6d %6.1f | %8d %8d" % (nm_, len(sel), n3, n0, 100 * sum(b[0] for _, _, b in sel) / len(sel), nf, fr_any))
    allb = [(best(e, key), rec, e) for rec, e in rows if e["loo"] and best(e, key)]
    top = sorted(allb, key=lambda x: (-x[0][0], x[1]["i"], x[2]["K"]))[:8]
    print("  top 8 by edge after fee + half spread (cents; mean column above is cents per contract):")
    for b, rec, e in top:
        v = b[3]
        print("    %s frame %3d K%.2f buy %s px %.2f q %3d fee %.2fc fair(worst) %.3f  e_fee %+.1fc e_all %+.1fc live=%d extrap=%d seed500x500=%d seed_any=%d" % (
            Z(rec["ts"]), rec["i"], e["K"], b[2], v["px"], v["q"], 100 * v["fee"], v["fair"], 100 * b[1], 100 * b[0], rec["live"], e["extrap"], e["seed_both"], e["seed_any"]))
    return allb


all_p = count_table("prim", "PRIMARY worst-of set (<=6 fairs)")
all_s = count_table("strict", "STRICT worst-of set")
print("\nspread context (all quoted rung-frames): median spread %.0fc, median half spread %.1fc; median fee/contract at the ask, q=min(100,size): %.2fc" % (
    100 * median([e["m"]["ya"] - e["m"]["yb"] for _, e in rows if e["m"].get("ya") is not None and e["m"].get("yb") is not None]),
    50 * median([e["m"]["ya"] - e["m"]["yb"] for _, e in rows if e["m"].get("ya") is not None and e["m"].get("yb") is not None]),
    100 * median([e["prim"]["Y"]["fee"] for _, e in rows if e["prim"] and "Y" in e["prim"]])))

# unconditional model-vs-mid direction (not an edge claim)
print("\nDirection check (no fee, no spread): mean over fitted rung-frames of [model YES fair (centre=ref, sigma_b, K+.005) - ladder mid], cents; per-frame means then medians:")
for lab, cond in (("ref live", lambda r: r["live"]), ("ref stale", lambda r: not r["live"])):
    vals = []
    for rec in REC:
        if not cond(rec):
            continue
        d = []
        for e in rec["edges"]:
            mid = mid_of(e["m"])
            if mid is not None and 0.03 <= mid <= 0.97:
                d.append(pabove(math.log(rec["ref"]), math.log(e["K"] + ROUND), rec["s_base"]) - mid)
        if d:
            vals.append(100 * sum(d) / len(d))
    if vals:
        print("  %-10s frames %3d  median %+.2fc  mean %+.2fc  min %+.2fc  max %+.2fc" % (lab, len(vals), median(vals), sum(vals) / len(vals), min(vals), max(vals)))

hdr("3b. THE LAST FRAME RUNG BY RUNG (%s)" % ZF(REC[-1]["ts"]))
rec = REC[-1]
print("ref %.4f (ref_ts %s, age %.2f h at the frame), perp open %s, T_cal %.1f h, T_open %.1f h, s_base %.4f, sigma_b %.4f, g2 %.2e, n_gap %d" % (
    rec["ref"], ZF(rec["tref"]), rec["age"], rec["live"], rec["t_cal"] / 3600, rec["t_open"] / 3600, rec["s_base"], rec["sigma"], rec["g2"], rec["n_gap"]))
if "fit_rule" in rec:
    f_ = rec["fit_rule"]
    print("full-ladder fit (rule): S* %.4f (%.1f bp vs ref), median %.1f bp, s %.4f -> sig_cal %.3f, sig_open %.3f, rmse %.2fc; raw-K offset %.1f bp" % (
        math.exp(f_["u"]), f_["off"], f_["med_off"], f_["s"], rec["sig_cal"], rec["sig_open"], 100 * f_["rmse"], rec["fit_raw"]["off"]))
print("%5s %9s %9s %5s | %6s %5s | %6s %6s %6s %6s | %-8s %5s %5s %5s %7s %7s %7s  flags" % ("K", "bid x sz", "ask x sz", "mid", "LOOp", "nfit", "min_p", "max_p", "ref_b", "lad_b", "best", "px", "fee_c", "hs_c", "e_fee", "e_all", "bp3c"))
for e in rec["edges"]:
    m = e["m"]
    pf = e["pf"]
    lo = e["loo"]
    b = best(e, "prim")
    lk = math.log(e["K"] + ROUND)
    ref_b = pabove(math.log(rec["ref"]), lk, rec["s_base"])
    lad_b = pf[3] if len(pf) >= 6 else None
    fl = []
    if e["seed_both"]:
        fl.append("SEED 500x500")
    elif e["seed_any"]:
        fl.append("seed-size side>=500")
    if e["extrap"]:
        fl.append("EXTRAP")
    if lo is None:
        fl.append("no LOO fit")
    zb = ND.inv_cdf(min(0.999, max(0.001, ref_b)))
    sens = ND.pdf(zb) / rec["s_base"] * 1e-4          # d fair / d bp of centre, per unit probability
    bp3 = None if b is None else (EDGE_MIN - b[0]) / sens
    print("%5.2f %4.2f x%-4.0f %4.2f x%-4.0f %5.3f | %6s %5d | %6s %6s %6.3f %6s | %-8s %5s %5s %5.1f %7s %7s %7s  %s" % (
        e["K"], m["yb"], m["ybs"], m["ya"], m["yas"], mid_of(m), "-" if lo is None else "%.3f" % lo["p"], e["nfit"],
        "-" if not pf else "%.3f" % min(pf), "-" if not pf else "%.3f" % max(pf), ref_b, "-" if lad_b is None else "%.3f" % lad_b,
        "-" if b is None else "buy " + b[2], "-" if b is None else "%.2f" % b[3]["px"], "-" if b is None else "%.2f" % (100 * b[3]["fee"]), 50 * (m["ya"] - m["yb"]),
        "-" if b is None else "%+.1f" % (100 * b[1]), "-" if b is None else "%+.1f" % (100 * b[0]), "-" if bp3 is None else "%.0f" % bp3, "; ".join(fl)))
print("(LOOp = the ladder's own leave-one-out fair for YES; min_p/max_p = worst-of set bounds, primary; ref_b = centre ref at base vol; lad_b = ladder-fit centre at base vol; e_ in cents;\nbp3c = centre shift in bp (of the true centre against the ref, in the helpful direction) that would lift the best-side edge after fee and half spread to 3c, at the base-vol density; 1 bp is worth about 0.17c at the money)")

# ---- independence
hdr("3c. HOW MANY INDEPENDENT BETS")
print("All rungs of KXCOPPERMON-26DEC3117 settle on ONE number (one 1-min close). Any strike above the settle is NO, below is YES: the %d frames x ~%.1f rungs are one Bernoulli path." % (
    len(REC), sum(r["nq"] for r in REC) / len(REC)))
print("The settled event count for this event is 0 (settles 2026-12-31 22:00Z). Independent bets available for an edge test on THIS series so far: 0; at most 1 when it settles.")
print("Frames are 30 min apart and the ref is frozen on %d of %d frames (perp closed), so frame counts overstate evidence by orders of magnitude." % (sum(1 for r in REC if not r["live"]), len(REC)))
live_days = sorted({Z(r["ts"])[:5] for r in REC if r["live"]})
print("frames with the ref live: %d on %s" % (sum(1 for r in REC if r["live"]), ", ".join(live_days)))

# ---- 4. frozen forecast
hdr("4. FROZEN FORECAST for the settle (written %s UTC from the %s frame; scored after 2026-12-31 22:00Z)" % ("2026-12-25 (script run)", ZF(REC[-1]["ts"])))
fz = REC[-1]
lnref = math.log(fz["ref"])
fc = {"made_from_frame_ts": ZF(fz["ts"]), "perp_ref": fz["ref"], "perp_ref_ts_unix": FRAMES[-1]["perp"].get("ref_ts"), "perp_ref_ts_utc": ZF(FRAMES[-1]["perp"]["ref_ts"]),
      "ref_age_h_at_frame": round((fz["ts"] - FRAMES[-1]["perp"]["ref_ts"]) / 3600, 3), "perp_open_flag": FRAMES[-1]["perp"].get("open"),
      "sigma_open_annual_bars_ref": round(fz["sigma"], 4), "sigma_source": fz["src"], "T_open_h": round(fz["t_open"] / 3600, 2), "T_cal_h": round(fz["t_cal"] / 3600, 2),
      "gap_var": fz["g2"], "n_gap": fz["n_gap"], "s_base": round(fz["s_base"], 5), "threshold": "S_settle_unrounded >= K + 0.005 (rounded to 2dp, strictly above K)",
      "drift": 0, "centre": "perp ref, no basis term", "settle_utc": ZF(SETTLE), "p_above": {}}
rule_strikes = sorted(float(k.rsplit("-T", 1)[1]) for k in RULES if k.startswith("K:KXCOPPERMON-26DEC3117-T"))
listed = [e["K"] for e in fz["edges"]]
print("ref %.4f, ref_ts %s (unix %.2f), age %.2f h at the frame; perp open flag %d (closed; reopens %s)." % (fz["ref"], fc["perp_ref_ts_utc"], fc["perp_ref_ts_unix"], fc["ref_age_h_at_frame"], fc["perp_open_flag"], ZF(CLOSURES[1][1])))
print("sigma %.4f (open-only 30-min ref bars, gap excluded) over T_open %.1f h plus %d reopen gap(s) at rms %.3f%% -> s_base %.4f (%.2f%% of price); band = x0.75 / x1.25 on s." % (
    fz["sigma"], fz["t_open"] / 3600, fz["n_gap"], 100 * math.sqrt(fz["g2"]), fz["s_base"], 100 * fz["s_base"]))
print("%6s %7s %7s %7s | %6s %6s %s" % ("K", "P(base)", "P(lo)", "P(hi)", "mid", "ask", "listed in the %s frame" % Z(fz["ts"])))
lastmk = {e["K"]: e["m"] for e in fz["edges"]}
for K in rule_strikes:
    lk = math.log(K + ROUND)
    pb = pabove(lnref, lk, fz["s_base"])
    pl, ph = pabove(lnref, lk, 0.75 * fz["s_base"]), pabove(lnref, lk, 1.25 * fz["s_base"])
    fc["p_above"]["%.2f" % K] = {"base": round(pb, 4), "vol_x0.75": round(pl, 4), "vol_x1.25": round(ph, 4)}
    if K in lastmk or 0.01 < pb < 0.99:
        m = lastmk.get(K)
        print("%6.2f %7.4f %7.4f %7.4f | %6s %6s %s" % (K, pb, pl, ph, "" if not m else "%.3f" % mid_of(m), "" if not m else "%.2f" % m["ya"], "LISTED" if m else ""))
print("(strikes with P outside 0.01-0.99 omitted from the print; all %d rules.json strikes are in the JSON line below)" % len(rule_strikes))
js = json.dumps(fc, sort_keys=True, separators=(",", ":"))
print("FROZEN_JSON " + js)
print("FROZEN_SHA256 " + hashlib.sha256(js.encode()).hexdigest())
print("Score: after the settle, compare each P with the result in data/meta/settled.json {K:KXCOPPERMON-26DEC3117-T<K>: [yes_payout, ts]} (Brier / log loss); one event = one independent bet.")

# ---- 5. caveats
hdr("5. CAVEATS PRINTED BY THE SCRIPT")
for t in [
    "Settle source: rules name 'copper' only (Pyth per the desk; not verifiable here). The perp ref is an index; basis between Pyth and the ref is unmeasured for this contract (see p7-copper-settlement-basis-2026-12-22.md: undetermined, leaning zero).",
    "ref_ts is missing from frames before 12-25 01:58Z; ages there are 'L' (perp open) or backfilled/inferred as labelled. Frames after the 12-24 18:45Z close carry a ref that is 12 h+ old: a ladder centre differing from it then is news since the close, not a mispricing.",
    "The closed-hours share and T_open rest on the ASSUMED closure schedule; the reopen gap variance rests on 4 weekend closures in 30 days of hourly candles.",
    "Quotes are 30-min snapshots (best bid/ask and size at the touch); depth beyond the touch is not in the frames. 500-lot sizes look like seed quotes.",
    "Ladder-fit vol from 3-6 rungs with 8-10c spreads is poorly determined; LOO MAE (cents) is printed per frame; do not read single-frame offsets finer than their MAE.",
]:
    print("- " + t)
