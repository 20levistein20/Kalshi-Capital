"""DVOL width study (read-only): does a Gaussian with Deribit DVOL width price Kalshi crypto ladders better than
the Kalshi book itself? Spot-independent: each Gaussian is centred on the ladder's OWN market-implied median, so
only the WIDTH is tested.

Usage (from the repo root):
  python3 pods/P3/research/dvol_width_study.py --hist <DIR>
--hist DIR: a bare git repo holding the ledger's `data` branch history; created there if missing (git init --bare
  + a blob:none fetch of origin's data branch; nothing in the repo or data/ is written). Each ledger commit's
  cache/ext.json carries the engine's Deribit DVOL fetch (BTC, ETH) with its fetch ts; a snapshot is priced with the
  latest DVOL whose fetch ts <= the snapshot ts (no look-ahead). Without --hist the script falls back to the single
  DVOL in data/cache/ext.json for every snapshot (LOOK-AHEAD: that value postdates the snapshots) and says so.

Inputs (never written): data/snaps/<day>/<HHMM>.json.gz, data/meta/settled.json, data/meta/rules.json,
data/cache/ext.json.

Outcomes. settled.json holds Kalshi `result` for only some rungs. KXBTC and KXBTCD (KXETH/KXETHD) of the same
close settle on the same number (rules.json: 60-s average of CF BRTI/ERTI before the close; checked below), so each
underlying-close gets an interval [lo, hi] for the settlement value S from every settled rung of either series;
a rung whose strike lies outside that interval has a known outcome ("inferred"). Rows are tagged direct/inferred
and the headline is also shown on direct rows only.

Fits per (snapshot, event), rungs with a two-sided book and spread <= --max-spread:
  thresholds (KXBTCD/KXETHD, `greater`/`less`): probit regression Phi^-1(P(S > K)) = a + b ln K on rungs with
    --pmin <= P <= 1 - pmin; market sigma = -1/b, median m = exp(-a/b). Needs >= --min-fit rungs, b < 0.
  brackets (KXBTC/KXETH, `between`): least squares of mid on Phi((ln cap - ln m)/s) - Phi((ln floor - ln m)/s)
    over (m, s); needs >= --min-fit two-sided brackets, one with mid >= 0.10. (Not converted to cumulative: the
    snapshot holds only a subset of brackets.)
  DVOL sigma = DVOL/100 * sqrt(tau / 1 yr), tau = close - snapshot ts (crypto trades 24/7: 365-day year).
Scored per rung: Brier of the book mid, of G(m, DVOL sigma) and, as a control, of G(m, market sigma) (the book's
own fitted curve: separates "smoothing" from "width").
"""
import argparse
import collections
import glob
import gzip
import json
import math
import os
import re
import statistics
import subprocess
from datetime import datetime, timezone
from statistics import NormalDist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SERIES = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH"}
YEAR = 365.0 * 24 * 3600
N = NormalDist()
TAU_BUCKETS = [(0, 3600, "<1h"), (3600, 6 * 3600, "1-6h"), (6 * 3600, 30 * 3600, "6-30h"), (30 * 3600, 1e12, ">30h")]


def hm(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%M")


def git(d, *a):
    return subprocess.run(["git", "-C", d, *a], capture_output=True, text=True).stdout


# ------------------------------------------------------------------ DVOL
def dvol_history(d):
    if not os.path.isdir(d):
        os.makedirs(d)
        git(d, "init", "-q", "--bare")
        url = git(ROOT, "remote", "get-url", "origin").strip()
        subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "2000", "--filter=blob:none", url,
                        "refs/heads/data:refs/heads/data"], check=False)
    obs = {}
    for h in git(d, "log", "--format=%h", "data").split():
        try:
            e = json.loads(git(d, "show", f"{h}:cache/ext.json") or "null")
        except ValueError:
            continue
        if not e:
            continue
        for und, key in (("BTC", "deribit_dvol_btc"), ("ETH", "deribit_dvol_eth")):
            try:
                ts = float(e[key]["ts"]); v = float(e[key]["data"]["result"]["index_price"])
            except (KeyError, TypeError, ValueError):
                continue
            obs[(und, ts)] = v
    out = collections.defaultdict(list)
    for (und, ts), v in obs.items():
        out[und].append((ts, v))
    return {u: sorted(v) for u, v in out.items()}


def dvol_at(hist, und, ts):
    best = None
    for t, v in hist.get(und, []):
        if t <= ts:
            best = (t, v)
        else:
            break
    return best


# ------------------------------------------------------------------ outcomes
def hour_key(event_id):            # K:KXBTCD-26DEC0823 -> ('BTC', '26DEC0823')
    s, _, k = event_id[2:].partition("-")
    return SERIES[s], k


def strike_of(mid_id, strike):
    t = strike.get("type")
    if t == "greater":
        return ("T", float(strike["floor"]))
    if t == "less":
        return ("L", float(strike["cap"]))
    if t == "between":
        return ("B", float(strike["floor"]), float(strike["cap"]))
    return None


def settlement_intervals(settled, strikes):
    """{(und, hourkey): [lo, hi, n_used, consistent]} from settled rungs of both sibling series."""
    iv = {}
    nores = []
    for mid, (res, _ts) in settled.items():
        s = mid[2:].split("-")[0]
        if s not in SERIES or mid not in strikes:
            if s in SERIES:
                nores.append(mid)
            continue
        key = hour_key(mid.rsplit("-", 1)[0])
        lo, hi, n, ok = iv.get(key, [-math.inf, math.inf, 0, True])
        st = strikes[mid]
        if st[0] == "T":
            if res >= 0.5:
                lo = max(lo, st[1])
            else:
                hi = min(hi, st[1])
        elif st[0] == "L":
            if res >= 0.5:
                hi = min(hi, st[1])
            else:
                lo = max(lo, st[1])
        elif res >= 0.5:
            lo, hi = max(lo, st[1]), min(hi, st[2])
        iv[key] = [lo, hi, n + 1, ok]
    # consistency: every settled rung must agree with the interval (incl. NO brackets)
    for mid, (res, _ts) in settled.items():
        if mid in strikes and mid[2:].split("-")[0] in SERIES:
            key = hour_key(mid.rsplit("-", 1)[0])
            o = outcome(strikes[mid], iv[key])
            if iv[key][0] > iv[key][1] or (o is not None and o != round(res)):
                iv[key][3] = False
    return iv, nores


def outcome(st, ivl):
    lo, hi = ivl[0], ivl[1]
    if st[0] == "T":
        return 1 if lo >= st[1] else (0 if hi <= st[1] else None)
    if st[0] == "L":
        return 1 if hi <= st[1] else (0 if lo >= st[1] else None)
    f, c = st[1], st[2]
    if lo >= f and hi <= c:
        return 1
    if hi < f or lo > c:
        return 0
    return None


# ------------------------------------------------------------------ fits
def probit_fit(pts, pmin, min_fit):
    xs, ys = [], []
    for k, p in pts:
        if pmin <= p <= 1 - pmin:
            xs.append(math.log(k)); ys.append(N.inv_cdf(p))
    if len(xs) < min_fit or len(set(xs)) < 2:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    if b >= 0:
        return None
    a = my - b * mx
    return -a / b, -1.0 / b, len(xs)          # (ln m, sigma, n)


def bracket_prob(f, c, lnm, s):
    return N.cdf((math.log(c) - lnm) / s) - N.cdf((math.log(f) - lnm) / s)


def bracket_fit(pts, min_fit):
    """pts: [(floor, cap, mid)]; least squares grid search over (ln m, sigma)."""
    if len(pts) < min_fit or max(p[2] for p in pts) < 0.10:
        return None
    best = max(pts, key=lambda p: p[2])
    lnm0 = math.log((best[0] + best[1]) / 2)
    width = math.log(best[1] / best[0])

    def sse(lnm, s):
        return sum((bracket_prob(f, c, lnm, s) - m) ** 2 for f, c, m in pts)
    span_m, lo_s, hi_s = 6 * width, math.log(width / 20), math.log(width * 40)
    cm, cs = lnm0, (lo_s + hi_s) / 2
    dm, ds = span_m, (hi_s - lo_s) / 2
    for _ in range(6):
        cand = [(sse(cm + i * dm / 10, math.exp(cs + j * ds / 10)), cm + i * dm / 10, cs + j * ds / 10)
                for i in range(-10, 11) for j in range(-10, 11)]
        _, cm, cs = min(cand)
        dm, ds = dm / 4, ds / 4
    return cm, math.exp(cs), len(pts)


# ------------------------------------------------------------------ main
def tau_bucket(tau):
    for lo, hi, name in TAU_BUCKETS:
        if lo <= tau < hi:
            return name
    return "?"


def mean_se(xs):
    if not xs:
        return float("nan"), float("nan")
    m = statistics.fmean(xs)
    return m, (statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else float("nan"))


def brier_table(rows, keyf, title):
    print(f"\n== {title}")
    print(f"  {'group':<14}{'rungs':>6}{'events':>7}{'Brier mkt':>10}{'Brier DVOL':>11}{'Brier fitG':>11}"
          f"{'DVOL-mkt':>10}{'(se)':>8}")
    g = collections.defaultdict(list)
    for r in rows:
        g[keyf(r)].append(r)
    for k in sorted(g, key=str):
        rs = g[k]
        d = [r["b_dv"] - r["b_mk"] for r in rs]
        m, se = mean_se(d)
        print(f"  {str(k):<14}{len(rs):>6}{len({r['event'] for r in rs}):>7}"
              f"{statistics.fmean(r['b_mk'] for r in rs):>10.4f}{statistics.fmean(r['b_dv'] for r in rs):>11.4f}"
              f"{statistics.fmean(r['b_fg'] for r in rs):>11.4f}{m:>+10.4f}{se:>8.4f}")


def event_table(rows, unitf, title):
    g = collections.defaultdict(list)
    for r in rows:
        g[unitf(r)].append(r["b_dv"] - r["b_mk"])
    per = {k: statistics.fmean(v) for k, v in g.items()}
    v = list(per.values())
    m, se = mean_se(v)
    wins = sum(1 for x in v if x < 0)
    print(f"  {title:<34} units={len(v):>3}  mean(DVOL-mkt)={m:+.4f}  sd={statistics.stdev(v) if len(v) > 1 else float('nan'):.4f}"
          f"  se={se:.4f}  t={m / se if se and se == se and se > 0 else float('nan'):+.2f}  DVOL better in {wins}/{len(v)}")
    return per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hist", help="bare git repo with the ledger data-branch history (created if missing)")
    ap.add_argument("--max-spread", type=float, default=0.10)
    ap.add_argument("--pmin", type=float, default=0.03)
    ap.add_argument("--min-fit", type=int, default=3)
    args = ap.parse_args()

    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    rules = json.load(open(os.path.join(ROOT, "data", "meta", "rules.json")))
    snaps = []
    strikes = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        ms = [m for m in d.get("markets") or [] if m.get("series") in SERIES]
        for m in ms:
            st = strike_of(m["id"], m.get("strike") or {})
            if st:
                strikes[m["id"]] = st
        snaps.append((float(d["ts"]), ms))
    snaps.sort(key=lambda r: r[0])
    print(f"snapshots: {len(snaps)} ({hm(snaps[0][0])} .. {hm(snaps[-1][0])} UTC)")

    # same-reference check for sibling inference: rule text without the strike clause must match across series
    ref = collections.defaultdict(set)
    for mid, txt in rules.items():
        s = mid[2:].split("-")[0]
        if s in SERIES and mid.rsplit("-", 1)[0] and txt:
            core = re.sub(r"(is |)(above|below|between) [0-9.\-]+", "", txt)
            ref[hour_key(mid.rsplit("-", 1)[0])].add(core.replace("Bitcoin", "").replace("Ethereum", ""))
    iv, nores = settlement_intervals(settled, strikes)
    bad = [k for k, v in iv.items() if not v[3]]
    print(f"settled crypto rungs: {sum(v[2] for v in iv.values())} over {len(iv)} underlying-closes; "
          f"inconsistent closes: {bad or 'none'}; settled rungs never seen in a snapshot: {len(nores)}")
    multi = [k for k in iv if len(ref.get(k, ())) > 1]
    print(f"underlying-closes whose sibling rule texts differ beyond the strike clause: {multi or 'none'}")

    # DVOL
    if args.hist:
        hist = dvol_history(args.hist)
        src = f"point-in-time from {sum(len(v) for v in hist.values())} ledger ext.json observations"
    else:
        e = json.load(open(os.path.join(ROOT, "data", "cache", "ext.json")))
        hist = {}
        for und, key in (("BTC", "deribit_dvol_btc"), ("ETH", "deribit_dvol_eth")):
            hist[und] = [(-1.0, float(e[key]["data"]["result"]["index_price"]))]
        src = (f"CONSTANT from data/cache/ext.json (BTC {hist['BTC'][0][1]}, ETH {hist['ETH'][0][1]}) - "
               "LOOK-AHEAD: fetched after every snapshot; rerun with --hist")
    print(f"DVOL source: {src}")

    rows, fits, used_dvol = [], [], []
    skipped = collections.Counter()
    for ts, ms in snaps:
        ev = collections.defaultdict(list)
        for m in ms:
            ev[m["event"]].append(m)
        for eid, mk in ev.items():
            series = eid[2:].split("-")[0]
            key = hour_key(eid)
            if key not in iv or not iv[key][3]:
                skipped["event not settled"] += 1
                continue
            und = SERIES[series]
            close = float(mk[0]["close"])
            tau = close - ts
            if tau <= 0:
                skipped["closed"] += 1
                continue
            dv = dvol_at(hist, und, ts)
            if not dv:
                skipped["no DVOL at/before snapshot"] += 1
                continue
            sig_dv = dv[1] / 100.0 * math.sqrt(tau / YEAR)
            used_dvol.append((und, dv[1], ts - dv[0] if dv[0] > 0 else None))
            good = []
            for m in mk:
                yb, ya, st = m.get("yb"), m.get("ya"), strikes.get(m["id"])
                if yb is None or ya is None or st is None or yb <= 0 or ya >= 1 or ya - yb > args.max_spread + 1e-9:
                    continue
                good.append((m, st, (yb + ya) / 2))
            if st_kind(good) == "B":
                pts = [(st[1], st[2], mid) for m, st, mid in good if st[0] == "B"]
                fit = bracket_fit(pts, args.min_fit)
            else:
                pts = [(st[1], mid if st[0] == "T" else 1 - mid) for m, st, mid in good if st[0] in "TL"]
                fit = probit_fit(pts, args.pmin, args.min_fit)
            if not fit:
                skipped["too few rungs to fit"] += 1
                continue
            lnm, sig_mk, nfit = fit
            lo, hi = iv[key][0], iv[key][1]
            s_est = (lo + hi) / 2 if math.isfinite(lo) and math.isfinite(hi) else (lo if math.isfinite(lo) else hi)
            fits.append(dict(ts=ts, event=eid, series=series, und=und, hour=key, tau=tau, sig_mk=sig_mk,
                             sig_dv=sig_dv, ratio=sig_mk / sig_dv, n=nfit, lnm=lnm,
                             zreal=(math.log(s_est) - lnm) / sig_mk, zreal_dv=(math.log(s_est) - lnm) / sig_dv,
                             bounded=math.isfinite(lo) and math.isfinite(hi)))
            for m, st, mid in good:
                o = outcome(st, iv[key])
                if o is None:
                    continue
                direct = m["id"] in settled

                def g(s):
                    if st[0] == "T":
                        return 1 - N.cdf((math.log(st[1]) - lnm) / s)
                    if st[0] == "L":
                        return N.cdf((math.log(st[1]) - lnm) / s)
                    return bracket_prob(st[1], st[2], lnm, s)
                p_dv, p_fg = g(sig_dv), g(sig_mk)
                rows.append(dict(ts=ts, id=m["id"], event=eid, series=series, und=und, hour=key, tau=tau, mid=mid,
                                 o=o, direct=direct, p_dv=p_dv, p_fg=p_fg, b_mk=(mid - o) ** 2,
                                 b_dv=(p_dv - o) ** 2, b_fg=(p_fg - o) ** 2, sig_dv=sig_dv,
                                 pb="tail" if mid < 0.15 or mid > 0.85 else "middle", st=st))
    print(f"(snapshot, event) pairs skipped: {dict(skipped)}")
    for und in ("BTC", "ETH"):
        vs = [v for u, v, _ in used_dvol if u == und]
        lags = [l for u, _, l in used_dvol if u == und and l is not None]
        if vs:
            print(f"  {und} DVOL used: min {min(vs):.2f} median {statistics.median(vs):.2f} max {max(vs):.2f}"
                  + (f"; DVOL age at the snapshot median {statistics.median(lags):.0f}s, max {max(lags):.0f}s" if lags else ""))
    print(f"fitted (snapshot, event) ladders: {len(fits)}; distinct events {len({f['event'] for f in fits})}; "
          f"distinct underlying-closes {len({f['hour'] for f in fits})}")

    # ---- 2. width ratio
    print("\n== 2. market sigma / DVOL sigma (one obs per fitted snapshot-event; median [p10, p90])")

    def ratio_line(name, fs):
        r = sorted(f["ratio"] for f in fs)
        if not r:
            return
        q = statistics.quantiles(r, n=10) if len(r) >= 10 else [r[0]] * 9 + [r[-1]]
        ev_med = statistics.median([statistics.median([f["ratio"] for f in fs if f["event"] == e])
                                    for e in {f["event"] for f in fs}])
        print(f"  {name:<14} n={len(r):>4} events={len({f['event'] for f in fs}):>3}  median {statistics.median(r):.2f}"
              f"  [{q[0]:.2f}, {q[-1]:.2f}]  per-event median of medians {ev_med:.2f}  share>1 {sum(x > 1 for x in r) / len(r):.0%}")
    for s in sorted(SERIES):
        ratio_line(s, [f for f in fits if f["series"] == s])
    for _, _, b in TAU_BUCKETS:
        ratio_line("tau " + b, [f for f in fits if tau_bucket(f["tau"]) == b])
    for lo, hi in ((0, 600), (600, 1800), (1800, 3600)):
        ratio_line(f"tau {lo // 60}-{hi // 60}m", [f for f in fits if lo <= f["tau"] < hi])
    ratio_line("ALL", fits)

    # ---- 3. Brier
    print(f"\nscored rungs: {len(rows)} (direct {sum(r['direct'] for r in rows)}, inferred from sibling settlement "
          f"{sum(not r['direct'] for r in rows)}); distinct markets {len({r['id'] for r in rows})}; "
          f"events {len({r['event'] for r in rows})}; underlying-closes {len({r['hour'] for r in rows})}")
    print("fitG = Gaussian(m, market sigma): the book's own smoothed curve (control). Negative DVOL-mkt = DVOL better.")
    brier_table(rows, lambda r: "ALL", "3a. Brier, all scored rungs (rung-snapshot unit)")
    brier_table([r for r in rows if r["direct"]], lambda r: "ALL direct", "3a'. direct-settled rungs only")
    brier_table(rows, lambda r: r["series"], "3b. by series")
    brier_table(rows, lambda r: tau_bucket(r["tau"]), "3c. by tau bucket")
    brier_table(rows, lambda r: f"{int(r['tau'] // 600) * 10}-{int(r['tau'] // 600) * 10 + 10}m"
                if r["tau"] < 3600 else ">=60m", "3c'. by tau (10-min) ")
    brier_table(rows, lambda r: r["pb"], "3d. by price bucket (book mid)")
    brier_table(rows, lambda r: (r["series"], r["pb"]), "3e. series x price bucket")

    print("\n== 3f. event as the unit (mean over the event's rung-snapshots of Brier(DVOL) - Brier(mkt))")
    per_ev = event_table(rows, lambda r: r["event"], "series-event (e.g. KXBTCD-26DEC0823)")
    event_table(rows, lambda r: r["hour"], "underlying-close (KXBTC+KXBTCD merged)")
    event_table([r for r in rows if r["series"] in ("KXBTCD", "KXETHD")], lambda r: r["event"], "threshold events only")
    event_table([r for r in rows if r["series"] in ("KXBTC", "KXETH")], lambda r: r["event"], "bracket events only")
    event_table([r for r in rows if r["direct"]], lambda r: r["event"], "direct-settled rungs only")
    event_table(rows, lambda r: r["hour"][1], "clock-hour (BTC+ETH, both series)")
    hours = sorted({r["hour"][1] for r in rows})
    print(f"  independent clock-hours: {len(hours)} ({hours[0]} .. {hours[-1]}); BTC and ETH in the same hour are "
          "correlated, so the effective sample is closer to this than to the event count")

    # ---- 4. falsification
    print("\n== 4. falsification: is DVOL simply always wider/narrower, and does it win only on a big realized move?")
    wider = sum(f["sig_dv"] > f["sig_mk"] for f in fits)
    print(f"  DVOL sigma > market sigma in {wider}/{len(fits)} fitted ladders ({wider / max(1, len(fits)):.0%})")
    print(f"  {'event':<22}{'snaps':>6}{'rungs':>6}{'ratio mk/dv':>12}{'z_real(mk)':>11}{'z_real(dv)':>11}"
          f"{'DVOL-mkt':>10}{'fitG-mkt':>10}")
    ev_rows = collections.defaultdict(list)
    for r in rows:
        ev_rows[r["event"]].append(r)
    ev_info = []
    for e in sorted(ev_rows, key=lambda e: (ev_rows[e][0]["hour"][1], e)):
        fs = [f for f in fits if f["event"] == e]
        rs = ev_rows[e]
        zr = statistics.median(f["zreal"] for f in fs)
        zd = statistics.median(f["zreal_dv"] for f in fs)
        rat = statistics.median(f["ratio"] for f in fs)
        dfg = statistics.fmean(r["b_fg"] - r["b_mk"] for r in rs)
        ev_info.append((e, zr, zd, rat, per_ev[e]))
        print(f"  {e[2:]:<22}{len(fs):>6}{len(rs):>6}{rat:>12.2f}{zr:>+11.2f}{zd:>+11.2f}{per_ev[e]:>+10.4f}{dfg:>+10.4f}"
              + ("" if all(f["bounded"] for f in fs) else "  (S one-sided bound)"))
    big = [x for x in ev_info if abs(x[1]) > 1.5]
    small = [x for x in ev_info if abs(x[1]) <= 1.5]
    for name, grp in (("|z_real| > 1.5 (move beyond the book's 1.5 sigma)", big), ("|z_real| <= 1.5", small)):
        v = [x[4] for x in grp]
        m, se = mean_se(v)
        print(f"  {name:<52} events={len(v):>3}  mean(DVOL-mkt)={m:+.4f} se={se:.4f}")
    for und in ("BTC", "ETH"):
        v = [x[4] for x in ev_info if x[0][2:].startswith("KX" + und)]
        m, se = mean_se(v)
        print(f"  {und + ' events':<52} events={len(v):>3}  mean(DVOL-mkt)={m:+.4f} se={se:.4f}")
    srt = sorted(ev_info, key=lambda x: x[4])
    v = [x[4] for x in srt]
    print(f"  drop the single most DVOL-favourable event ({srt[0][0][2:]}): mean {statistics.fmean(v[1:]):+.4f}; "
          f"drop the most book-favourable ({srt[-1][0][2:]}): mean {statistics.fmean(v[:-1]):+.4f}")
    print(f"  median per-event difference {statistics.median(v):+.4f} (robust to one outlier)")

    ratio_of = {(f["ts"], f["event"]): f["ratio"] for f in fits}

    def rb(r):
        x = ratio_of[(r["ts"], r["event"])]
        return ("mk<0.8dv" if x < 0.8 else "mk 0.8-1dv" if x <= 1.0 else "mk>dv") + " " + r["pb"]
    brier_table(rows, rb, "4b. by width regime (market sigma vs DVOL sigma at that snapshot) x price bucket")

    # ---- 5. width sensitivity
    print("\n== 5. width sensitivity: Brier of G(m, k x DVOL sigma) over all scored rungs (book mid for reference "
          f"{statistics.fmean(r['b_mk'] for r in rows):.4f}; fitG {statistics.fmean(r['b_fg'] for r in rows):.4f})")
    # recompute using stored centres
    centres = {(f["ts"], f["event"]): f["lnm"] for f in fits}
    line = []
    for k in (0.5, 0.7, 0.85, 1.0, 1.15, 1.3, 1.5, 2.0):
        tot = []
        for r in rows:
            lnm, st, s = centres[(r["ts"], r["event"])], r["st"], k * r["sig_dv"]
            if st[0] == "T":
                p = 1 - N.cdf((math.log(st[1]) - lnm) / s)
            elif st[0] == "L":
                p = N.cdf((math.log(st[1]) - lnm) / s)
            else:
                p = bracket_prob(st[1], st[2], lnm, s)
            tot.append((p - r["o"]) ** 2)
        line.append(f"k={k}: {statistics.fmean(tot):.4f}")
    print("  " + "  ".join(line))


def st_kind(good):
    kinds = collections.Counter(st[0] for _, st, _ in good)
    return "B" if kinds.get("B", 0) > kinds.get("T", 0) + kinds.get("L", 0) else "T"


if __name__ == "__main__":
    main()
