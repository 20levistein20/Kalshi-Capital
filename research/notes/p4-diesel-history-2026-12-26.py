#!/usr/bin/env python3
"""PASSTHROUGH-413 - national AAA DIESEL ladders (KXDIESELD daily, KXDIESELW weekly) on the HISTORY sample.

Run from the repo root:  python3 -I -W ignore research/notes/p4-diesel-history-2026-12-26.py
(reads data/ only through engine.panel; writes nothing but stdout; paper only; no Kalshi account tools.)

PRE-DECLARED BEFORE ANY RESULT WAS PRINTED (written first, run second)
=====================================================================
Sample.  panel.history_frames (hourly CLOSING best bid/ask of the hour, SIZES = 0 so depth is UNKNOWN, no perps),
panel.history_markets (rung results), panel.prints (settlement prints; only used as inputs known at forecast time).
Independence unit = CLOSE DAY: nested rungs of one event are ONE bet. One event per close day within a series;
KXDIESELD and KXDIESELW are analysed separately (a Monday carries one of each; they are not pooled).
Horizon h in {24,12,6,3,1} hours before the event's close. The frame used is the one whose ts is nearest to
close - h and within 1860 s of it (the hourly grid); an event with no such frame is missing at that horizon
(so the 24h daily cell is expected to be EMPTY: daily rungs open ~15.6 h before the close).

(A) CALIBRATION CELLS. For each series x horizon x side {YES at ya, NO at 1-yb} x ask-cell
    [1,5) [5,10) [10,25) [25,50) [50,75) [75,90) [90,95) [95,99] cents (price you would pay), fill ASSUMED AT THE
    TOUCH, size unknown. Per rung net = payout - price - taker_fee/C with taker_fee = ceil(0.07*C*p*(1-p)) cents
    (engine.fees.kalshi_fee) at C = 30 contracts per order (same lot as PASSTHROUGH-408); D/W series have no
    maker leg here. Crossed quotes (ya < yb) and one-sided rungs are skipped (counted).
    Per close day the cell value = mean net of that day's rungs in the cell (day = unit).
    Statistic = mean over close days. Test = one-sided (H1: mean > 0) close-day SIGN-FLIP permutation (20,000
    random flips, seed 413, exact enumeration when n <= 14), computed for every cell with >= 5 close days; cells
    with fewer are listed as untested. Bonferroni: p_bonf = min(1, p * N) where N = the number of cells tested
    (printed). First/second-half split = close days before / on-or-after the median close day of that series'
    sample. A cell COUNTS as a lead only if ALL hold: n_days >= 20, p_bonf < 0.05, mean > 0 in BOTH halves.
    "Lost" = close days whose cell sum of rung nets is < 0. Caveat declared up front: a sign-flip test treats the
    day values as symmetric about 0 under H0; a high-price cell with rare large losses is skewed, so a cell with
    0 losing days is not credible however small its p (the loss count is printed for that reason).

(B) CENTRE ERROR. Ladder centre = where the rung mid (yb+ya)/2 of the YES-above-K ladder crosses 0.5, linear
    interpolation between the first (lowest-K) adjacent pair of VALID rungs (both sides quoted, 0 <= ya-yb <= 0.10)
    with mid_i >= 0.5 > mid_j and K_j-K_i <= 0.03. Print outside the ladder range (no crossing) = missing.
    error = print - centre. Naive (i) = the last published print KNOWN at the frame time: the print of the
    latest date whose settle time (panel.prints ts) is <= the frame ts (the D series supplies the daily print
    for both series). Naive (ii) = (i) + lag_days * trailing 5-day mean daily change of the known prints
    (needs 6 consecutive known prints ending at the last one). lag_days = target date - last known date.
    Report on the COMMON sample (all three available): n, RMSE, bias, sd of error in cents, by horizon.
    Paired close-day test of ladder vs each naive: d = e_naive^2 - e_ladder^2 (d > 0 means the ladder is
    better); two-sided sign-flip p on the mean of d (same permutation scheme), and the same on |e|.
    "A naive forecast beats the ladder" = mean d < 0 with p_bonf < 0.05 where N = number of paired tests run.

(C) EXTRA (only if time allows). Forecast time = the 12 h frame of each KXDIESELD event. Target = residual
    r = print - naive(ii). Regressors (one at a time): change in the KXDIESELFUTURE hourly candle close over the
    last 3, 5, 7 days as of the forecast time (candle ts + 3600 <= forecast ts; level k days earlier = the last
    candle ending <= forecast ts - k days). OLS r ~ a + b*X fitted on the first half of events, scored on the
    second half (out of sample): OOS RMSE of naive(ii) vs naive(ii)+fit. n is printed; if the second half has
    fewer than 10 events the result is declared UNTESTABLE and no inference is drawn.

POST-RUN ADDITION (added AFTER the first run, which showed one cell passing the declared LEAD rule with 0 losing
days; the declared rule is kept and printed as "LEAD(declared)"; this check is a second gate and is labelled so):
    SKEW CHECK. For every tested cell print the observed number of LOST rungs against the number expected if the
    prices were calibrated, sum(1 - price) (price = what was paid; loss prob under calibration), and for a cell
    with 0 lost rungs the nested-ladder null P(no rung of the cell loses on any of its n close days) =
    prod over days of min(price) (nested rungs lose together, so a day has a loss with probability at most the
    highest single-rung loss probability; days treated as independent). A cell is a LEAD(final) only if it is a
    LEAD(declared) AND (lost rungs >= 1 or that null p x N < 0.05).

Look-ahead guard: nothing after a frame's ts is used to build its forecast (prints by settle ts, candles by
end-of-hour); outcomes are used only as the realised payout / print.
"""
import sys, pathlib, math, time, collections, itertools, datetime, json
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

DATA = ROOT / "data"
C_LOT = 30
HORIZONS = [24, 12, 6, 3, 1]
CELLS = [(0.01, 0.05), (0.05, 0.10), (0.10, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.90), (0.90, 0.95), (0.95, 0.99)]
TOL = 1860.0
RNG = np.random.default_rng(413)
NPERM = 20000


def fmt_ts(t):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(t))


def ev_date(ev):
    s = ev.split("-")[-1]                       # 26DEC19
    return datetime.datetime.strptime(s, "%y%b%d").date()


def fee_ct(p):
    return kalshi_fee(round(p, 2), C_LOT) / C_LOT


def signflip_p(x, one_sided=True):
    """one-sided (mean >= observed) or two-sided (|mean| >= |observed|) sign-flip permutation p."""
    x = np.asarray(x, float)
    n = len(x)
    obs = x.mean()
    if n <= 14:
        signs = np.array(list(itertools.product([-1.0, 1.0], repeat=n)))
        m = (signs * x).mean(axis=1)
        cnt = (m >= obs - 1e-15).sum() if one_sided else (np.abs(m) >= abs(obs) - 1e-15).sum()
        return cnt / len(m)
    signs = RNG.choice([-1.0, 1.0], size=(NPERM, n))
    m = (signs * x).mean(axis=1)
    cnt = (m >= obs - 1e-15).sum() if one_sided else (np.abs(m) >= abs(obs) - 1e-15).sum()
    return (1 + cnt) / (1 + NPERM)


# ------------------------------------------------------------------------------------------------ load
hm = panel.history_markets(DATA)
prints = panel.prints(DATA)
EV = collections.defaultdict(dict)              # series -> event -> {"close","print","rungs":{id:(K,res)}}
for mid, r in hm.items():
    m = r["m"]
    if m.get("series") not in ("KXDIESELD", "KXDIESELW") or r.get("res") is None:
        continue
    e = EV[m["series"]].setdefault(m["event"], {"close": m["close"], "print": r.get("v"), "rungs": {}})
    e["rungs"][mid] = (m["strike"]["floor"], float(r["res"]))
print("== inventory (history_markets, settled rungs with a result)")
for s in EV:
    print(f"  {s}: {len(EV[s])} events, {sum(len(e['rungs']) for e in EV[s].values())} rungs, "
          f"closes {fmt_ts(min(e['close'] for e in EV[s].values()))} .. {fmt_ts(max(e['close'] for e in EV[s].values()))}")

# frames: event -> list of (ts, {rung: (yb, ya)})
t0 = min(e["close"] for s in EV for e in EV[s].values()) - 9 * 86400
FR = collections.defaultdict(list)
nframes = 0
for f in panel.history_frames(DATA, start=t0):
    nframes += 1
    by = collections.defaultdict(dict)
    for m in f["markets"]:
        if m.get("series") in EV and m["event"] in EV[m["series"]]:
            by[m["event"]][m["id"]] = (m.get("yb"), m.get("ya"))
    for ev, d in by.items():
        FR[ev].append((f["ts"], d))
print(f"  history frames read: {nframes}; events with >=1 frame: "
      f"{ {s: sum(1 for ev in EV[s] if ev in FR) for s in EV} }")
print("  NOTE: history frames = hourly CLOSING best bid/ask; sizes are 0 (depth UNKNOWN); no perps; fills assumed at the touch.")


def frame_at(ev, close, h):
    tgt = close - h * 3600
    best = None
    for ts, d in FR.get(ev, []):
        if abs(ts - tgt) <= TOL and (best is None or abs(ts - tgt) < abs(best[0] - tgt)):
            best = (ts, d)
    return best


# =========================================================================================== (A)
print("\n" + "=" * 100 + "\n(A) CALIBRATION CELLS  (net = payout - price - taker fee at C=%d, fill at touch, cents per contract)" % C_LOT)
rows = []                                       # one dict per cell
skipped = collections.Counter()
for s in ("KXDIESELD", "KXDIESELW"):
    closes_with_frames = sorted(e["close"] for ev, e in EV[s].items() if ev in FR)
    split = closes_with_frames[len(closes_with_frames) // 2] if closes_with_frames else None
    for h in HORIZONS:
        per = {}                                # (side, cell idx) -> {event: [nets]}
        pri = {}                                # same keys -> {event: [(price, payout)]}
        nev = 0
        for ev, e in EV[s].items():
            fr = frame_at(ev, e["close"], h)
            if fr is None:
                continue
            nev += 1
            for rid, (K, res) in e["rungs"].items():
                q = fr[1].get(rid)
                if q is None:
                    skipped["no record"] += 1
                    continue
                yb, ya = q
                if yb is not None and ya is not None and ya < yb - 1e-9:
                    skipped["crossed"] += 1
                    continue
                for side, price, pay in (("YES", ya, res), ("NO", None if yb is None else 1.0 - yb, 1.0 - res)):
                    if price is None:
                        skipped["one-sided"] += 1
                        continue
                    price = round(price, 4)
                    for ci, (lo, hi) in enumerate(CELLS):
                        if lo - 1e-9 <= price < hi - 1e-9 or (ci == len(CELLS) - 1 and abs(price - hi) < 1e-9):
                            net = pay - price - fee_ct(price)
                            per.setdefault((side, ci), {}).setdefault(ev, []).append(net)
                            pri.setdefault((side, ci), {}).setdefault(ev, []).append((price, pay))
                            break
        print(f"  {s} h={h}h: events with a frame at the horizon = {nev}")
        for (side, ci), dd in sorted(per.items()):
            evs = sorted(dd, key=lambda k: EV[s][k]["close"])
            dayvals = np.array([np.mean(dd[k]) for k in evs]) * 100
            daysum = np.array([np.sum(dd[k]) for k in evs])
            allr = np.concatenate([np.array(dd[k]) for k in evs]) * 100
            half1 = [v for k, v in zip(evs, dayvals) if EV[s][k]["close"] < split]
            half2 = [v for k, v in zip(evs, dayvals) if EV[s][k]["close"] >= split]
            rows.append(dict(s=s, h=h, side=side, ci=ci, n=len(evs), nr=len(allr), rung_mean=allr.mean(),
                             day_mean=dayvals.mean(), lost_days=int((daysum < 0).sum()),
                             exp_lost=sum(1 - pp for k in evs for pp, _ in pri[(side, ci)][k]),
                             obs_lost=sum(1 for k in evs for _, py in pri[(side, ci)][k] if py < 0.5),
                             p0=float(np.prod([min(pp for pp, _ in pri[(side, ci)][k]) for k in evs])),
                             h1=(np.mean(half1) if half1 else float("nan")), n1=len(half1),
                             h2=(np.mean(half2) if half2 else float("nan")), n2=len(half2), vals=dayvals))
tested = [r for r in rows if r["n"] >= 5]
N = len(tested)
for r in tested:
    r["p"] = signflip_p(r["vals"], True)
    r["pb"] = min(1.0, r["p"] * N)
    r["lead"] = bool(r["n"] >= 20 and r["pb"] < 0.05 and r["h1"] > 0 and r["h2"] > 0)
    r["p0b"] = min(1.0, r["p0"] * N)
    r["lead_final"] = bool(r["lead"] and (r["obs_lost"] >= 1 or r["p0b"] < 0.05))
print(f"\nskipped rung-quotes: {dict(skipped)}")
print(f"cells with data: {len(rows)}; TESTED (>=5 close days): N = {N} -> Bonferroni factor {N}; untested (<5 days): {len(rows) - N}")
hdr = f"{'series':9s} {'h':>2s} {'side':3s} {'cell(c)':>7s} {'days':>4s} {'rungs':>5s} {'rung_mean':>9s} {'day_mean':>8s} {'lostD':>5s} {'p_raw':>8s} {'p_bonf':>7s} {'H1(n)':>13s} {'H2(n)':>13s} {'lostR/exp':>10s} lead(declared)"
print(hdr)
for r in sorted(tested, key=lambda r: (r["s"], -r["h"], r["side"], r["ci"])):
    lo, hi = CELLS[r["ci"]]
    print(f"{r['s']:9s} {r['h']:2d} {r['side']:3s} {int(lo*100):>3d}-{int(hi*100):<3d} {r['n']:4d} {r['nr']:5d} {r['rung_mean']:+9.2f} {r['day_mean']:+8.2f} "
          f"{r['lost_days']:5d} {r['p']:8.4f} {r['pb']:7.3f} {r['h1']:+8.2f}({r['n1']:3d}) {r['h2']:+8.2f}({r['n2']:3d}) {r['obs_lost']:4d}/{r['exp_lost']:5.1f} {'LEAD' if r['lead'] else ''}")
print("\nUntested (<5 close days) cells:", [(r['s'], r['h'], r['side'], CELLS[r['ci']], r['n']) for r in rows if r['n'] < 5] or "none")
pos_both = [r for r in tested if r["h1"] > 0 and r["h2"] > 0]
print(f"\nSUMMARY A: tested cells {N}; net-positive in BOTH halves {len(pos_both)} ({100*len(pos_both)/max(N,1):.0f}%); "
      f"raw p<0.05: {sum(1 for r in tested if r['p']<0.05)}; Bonferroni p<0.05: {sum(1 for r in tested if r['pb']<0.05)}; "
      f"LEAD(declared) cells: {sum(1 for r in tested if r['lead'])}; LEAD(final, after skew check): {sum(1 for r in tested if r['lead_final'])}")
for r in tested:
    if r["pb"] < 0.05 or r["lead"]:
        lo, hi = CELLS[r["ci"]]
        print(f"   {r['s']} h={r['h']} {r['side']} {int(lo*100)}-{int(hi*100)}c: days {r['n']} mean {r['day_mean']:+.2f}c lost days {r['lost_days']} "
              f"p_bonf {r['pb']:.3f} halves {r['h1']:+.2f}/{r['h2']:+.2f}; lost rungs {r['obs_lost']} of {r['nr']} (expected if calibrated {r['exp_lost']:.1f}); "
              f"nested null P(no loss in {r['n']} days) = {r['p0']:.3f}, x N = {r['p0b']:.3f}; LEAD(final) = {r['lead_final']}")
# the best five by raw p among those positive in both halves (for transparency, not selection)
print("   top 5 by raw p among cells with >=20 days (any sign):")
for r in sorted([r for r in tested if r["n"] >= 20], key=lambda r: r["p"])[:5]:
    lo, hi = CELLS[r["ci"]]
    print(f"     {r['s']} h={r['h']} {r['side']} {int(lo*100)}-{int(hi*100)}c days {r['n']} mean {r['day_mean']:+.2f}c lostD {r['lost_days']} p {r['p']:.4f} pb {r['pb']:.3f} halves {r['h1']:+.2f}/{r['h2']:+.2f}")

# =========================================================================================== (B)
print("\n" + "=" * 100 + "\n(B) CENTRE ERROR vs NAIVE FORECASTS (cents; error = print - forecast)")
dprints = {}                                    # date -> (value, ts) from the D series' prints (daily, all calendar days)
for ev, p in prints.items():
    if p.get("series") == "KXDIESELD" and p.get("v") is not None:
        dprints[ev_date(ev)] = (float(p["v"]), float(p["ts"]))
print(f"  daily prints available: {len(dprints)} dates {min(dprints)} .. {max(dprints)}")


def known_prints(t):
    return {d: v for d, (v, ts) in dprints.items() if ts <= t}


def naive(tdate, t):
    kp = known_prints(t)
    cands = [d for d in kp if d < tdate]
    if not cands:
        return None
    L = max(cands)
    lag = (tdate - L).days
    n1 = kp[L]
    seq = [L - datetime.timedelta(days=i) for i in range(6)]
    n2 = None
    if all(d in kp for d in seq):
        n2 = n1 + lag * (kp[L] - kp[seq[-1]]) / 5.0
    return n1, n2, lag


def centre(d):
    pts = []
    for rid, (K, _) in ((r, EVK[r]) for r in d if r in EVK):
        yb, ya = d[rid]
        if yb is None or ya is None or ya < yb or ya - yb > 0.10 + 1e-9:
            continue
        pts.append((K, (yb + ya) / 2.0))
    pts.sort()
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if m1 >= 0.5 > m2 and k2 - k1 <= 0.03 + 1e-9:
            return k1 + (m1 - 0.5) / (m1 - m2) * (k2 - k1), len(pts)
    return None, len(pts)


results = {}                                    # (series,h) -> list of dict
pairtests = []
for s in ("KXDIESELD", "KXDIESELW"):
    for h in HORIZONS:
        out = []
        miss = collections.Counter()
        for ev, e in sorted(EV[s].items(), key=lambda kv: kv[1]["close"]):
            if e["print"] is None:
                continue
            fr = frame_at(ev, e["close"], h)
            if fr is None:
                miss["no frame"] += 1
                continue
            EVK = {rid: rr for rid, rr in e["rungs"].items()}
            c, npts = centre(fr[1])
            if c is None:
                miss["no 0.5 crossing / ladder too thin"] += 1
                continue
            nv = naive(ev_date(ev), fr[0])
            if nv is None or nv[1] is None:
                miss["no naive"] += 1
                continue
            out.append(dict(ev=ev, close=e["close"], pr=float(e["print"]), c=c, n1=nv[0], n2=nv[1], lag=nv[2], npts=npts))
        results[(s, h)] = out
        print(f"  {s} h={h}h: common sample n = {len(out)}; excluded {dict(miss)}")
print("\nlag of the last known print in days (target date - last known print date), by series/horizon:")
for (s, h), out in results.items():
    if out:
        print(f"   {s} h={h}: {dict(sorted(collections.Counter(o['lag'] for o in out).items()))}")
print(f"\n{'series':9s} {'h':>2s} {'n':>3s} | {'forecast':14s} {'RMSE':>7s} {'bias':>7s} {'sd':>7s} | paired vs ladder: {'mean d(c2)':>10s} {'p2s':>7s} {'ladder-better days':>18s} {'mean d|e| (c)':>13s} {'p2s':>7s}")
tests = []
for (s, h), out in results.items():
    if len(out) < 5:
        if out:
            print(f"{s:9s} {h:2d} {len(out):3d} | untested (<5)")
        continue
    pr = np.array([o["pr"] for o in out]) * 100
    fc = {"ladder": np.array([o["c"] for o in out]) * 100, "naive(i)": np.array([o["n1"] for o in out]) * 100,
          "naive(ii)": np.array([o["n2"] for o in out]) * 100}
    el = pr - fc["ladder"]
    for name, f in fc.items():
        e = pr - f
        line = f"{s:9s} {h:2d} {len(out):3d} | {name:14s} {math.sqrt((e**2).mean()):7.2f} {e.mean():+7.2f} {e.std(ddof=1):7.2f} |"
        if name != "ladder":
            d = e**2 - el**2
            da = np.abs(e) - np.abs(el)
            p2 = signflip_p(d, False)
            p2a = signflip_p(da, False)
            tests.append(dict(s=s, h=h, name=name, n=len(out), d=d.mean(), p=p2, da=da.mean(), pa=p2a, better=int((d > 0).sum())))
            line += f" {d.mean():+10.2f} {p2:7.4f} {int((d > 0).sum()):>6d}/{len(d):<3d}        {da.mean():+13.2f} {p2a:7.4f}"
        print(line)
NT = len(tests)
print(f"\npaired tests run: N = {NT} (Bonferroni factor {NT}); d>0 = LADDER better, d<0 = NAIVE better")
for t in tests:
    t["pb"] = min(1.0, t["p"] * NT)
    flag = ""
    if t["d"] < 0 and t["pb"] < 0.05:
        flag = "NAIVE BEATS LADDER (Bonferroni)"
    elif t["d"] > 0 and t["pb"] < 0.05:
        flag = "ladder beats naive (Bonferroni)"
    print(f"  {t['s']:9s} h={t['h']:2d} {t['name']:10s} n={t['n']:3d} mean d {t['d']:+9.2f} c^2  p_raw {t['p']:.4f} p_bonf {t['pb']:.3f}  {flag}")

# =========================================================================================== (C)
print("\n" + "=" * 100 + "\n(C) EXTRA: KXDIESELFUTURE lagged changes vs residual of naive(ii) (KXDIESELD, forecast time = 12h frame)")
pc = json.load(open(DATA / "cache" / "perp_candles.json"))["candles"]["KXDIESELFUTURE"]
pc = sorted((c[0] + 3600.0, c[4]) for c in pc if c[4] is not None)      # (end-of-hour ts, close)
print(f"  perp candles: {len(pc)} hourly, {fmt_ts(pc[0][0])} .. {fmt_ts(pc[-1][0])} (NOT the 69 market candle days: the perp file holds ~14 days)")


def perp_at(t):
    v = None
    for ts, c in pc:
        if ts <= t:
            v = c
        else:
            break
    return v


Z = []
for o in results[("KXDIESELD", 12)]:
    fr = frame_at(o["ev"], o["close"], 12)
    t = fr[0]
    if pc[0][0] > t - 7 * 86400:
        continue
    now = perp_at(t)
    xs = {k: now - perp_at(t - k * 86400) for k in (3, 5, 7)}
    Z.append(dict(close=o["close"], r=(o["pr"] - o["n2"]) * 100, e1=(o["pr"] - o["n1"]) * 100, **{f"x{k}": v for k, v in xs.items()}))
print(f"  events at the 12h horizon with a 7-day perp history before the forecast time: n = {len(Z)}")
if len(Z) >= 2:
    half = len(Z) // 2
    tr, te = Z[:half], Z[half:]
    print(f"  first half (fit) n = {len(tr)}, second half (OOS) n = {len(te)}")
    base = math.sqrt(np.mean([z["r"] ** 2 for z in te]))
    print(f"  OOS RMSE naive(ii) alone = {base:.2f}c")
    for k in (3, 5, 7):
        X = np.array([[1.0, z[f"x{k}"]] for z in tr])
        y = np.array([z["r"] for z in tr])
        if len(tr) >= 3 and np.linalg.matrix_rank(X) == 2:
            b = np.linalg.lstsq(X, y, rcond=None)[0]
            pred = np.array([b[0] + b[1] * z[f"x{k}"] for z in te])
            rm = math.sqrt(np.mean((np.array([z["r"] for z in te]) - pred) ** 2))
            print(f"  lag {k}d: fit a={b[0]:+.2f}c b={b[1]:+.2f} c per $/gal; OOS RMSE naive(ii)+fit = {rm:.2f}c  (n_fit {len(tr)}, n_oos {len(te)})")
        else:
            print(f"  lag {k}d: cannot fit (n_fit {len(tr)})")
    verdict = "UNTESTABLE" if len(te) < 10 else "see above"
    print(f"  C verdict: second half has {len(te)} events (< 10 required) -> {verdict}; no inference drawn.")
else:
    print("  C verdict: UNTESTABLE (n < 2)")
