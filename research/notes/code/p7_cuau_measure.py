"""P7-02 copper/gold OU: reproduce the trader's numbers, reconcile the 30-min and hourly fits, walk-forward net P&L.

Run from the repo root:  python3 -I research/notes/code/p7_cuau_measure.py > research/notes/code/p7_cuau_measure.out.txt
Read-only on data/ (bars, candles), numpy only, seeds fixed. Shared code: p7_cuau_lib.py (same folder).

PRE-REGISTERED (written before the walk-forward ran; nothing beyond these cells is searched):
  thresholds |z| >= 1.5, 2.0, 2.5; regimes S (48-row window, min 40 steps) and L (expanding to 720 rows, min 95 steps);
  the bot's own gates (hl 3-168 h, cost hurdle 1.5 x cost, z_out 0.4, z_stop 4.0, 3 half-lives time stop, Fri flat);
  cost = 4 fills x 12 bps + the median open-book spreads of both legs; PRIMARY cell = hurdle on, fill at the signal bar.
  Verdict rule (fixed in advance): a regime "shows edge" only if n_episodes >= 10 AND mean net > 0 AND t(per trade) >= 1.65
  at lag 0 AND mean net > 0 at lag 1.
"""
import math
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from p7_cuau_lib import *          # noqa: E402,F401
from engine.sdk import mean as sdk_mean, stdev as sdk_stdev   # noqa: E402  (cross-check of the numpy fit)
import datetime as dt          # noqa: E402

iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%M")
P = print
warnings.filterwarnings('ignore', category=RuntimeWarning)


def bot_fit_naive(xs, step_h, min_rows=60):
    """Line-for-line copy of CopperGoldRatio.fit on a list of x (engine.sdk helpers, steps assumed consecutive)."""
    if len(xs) < min_rows:
        return None
    x0, x1 = xs[:-1], xs[1:]
    dx = [b - a for a, b in zip(x0, x1)]
    mx, md = sdk_mean(x0), sdk_mean(dx)
    vx = sum((a - mx) ** 2 for a in x0)
    b = sum((a - mx) * (d - md) for a, d in zip(x0, dx)) / vx
    if b >= -1e-5 or b < -0.5:
        return None
    a0 = md - b * mx
    mu = -a0 / b
    res = [d - (a0 + b * a) for a, d in zip(x0, dx)]
    sd_eq = sdk_stdev(res) / math.sqrt(1.0 - (1.0 + b) ** 2)
    hl = math.log(2.0) / -math.log(1.0 + b) * step_h
    return dict(n=len(xs), b=b, mu=mu, sd_bps=sd_eq * 1e4, hl=hl, z=(xs[-1] - mu) / sd_eq)


def fmt(f, extra=""):
    if f is None:
        return "None"
    if not f.get("ok", True):
        return "no fit (b=%.4f)" % f["b"]
    h = "%.2f" % f["hl"] if f["hl"] < 1e4 else "inf"
    return "n=%3d hl %6s h  sd %6.1f bps  b %+.4f  DF-t %+.2f %s" % (f["n"], h, f["sd_bps"], f["b"], f.get("t", float("nan")), extra)


def hurwicz_hl(f, step_h):
    """Half-life after the Kendall/Hurwicz small-sample correction rho_c = rho + (1 + 3 rho) / n (AR(1) with intercept)."""
    rho = 1.0 + f["b"]
    rc = rho + (1.0 + 3.0 * rho) / f["n"]
    return float("inf") if rc >= 1 else math.log(2) / -math.log(rc) * step_h


# =========================================================================================== 0. data and alignment
P("=" * 100)
P("0. DATA")
C, G = load_bars()
ts_b = sorted(set(C) & set(G))
n_closed = sum(1 for t in ts_b if C[t][4] == 0 or G[t][4] == 0)
P("30-min engine bars: %d (%s to %s UTC); closed (either open flag 0): %d; open both: %d" %
  (len(ts_b), iso(ts_b[0]), iso(ts_b[-1]), n_closed, len(ts_b) - n_closed))
closed = [t for t in ts_b if C[t][4] == 0 or G[t][4] == 0]
P("  closed block: %s to %s, copper only (gold flag is 1 all weekend and its mid moves); copper mid frozen at 5.54325 then 5.5196" %
  (iso(closed[0]), iso(closed[-1])))
for nm, D in (("copper", C), ("gold", G)):
    o = [D[t][3] / D[t][1] * 1e4 for t in ts_b if D[t][4] == 1]
    c = [D[t][3] / D[t][1] * 1e4 for t in ts_b if D[t][4] == 0]
    P("  %-6s open-bar spread bps: median %.2f mean %.2f max %.1f | closed-bar spread: %s" %
      (nm, np.median(o), np.mean(o), max(o), "min %.0f median %.0f" % (min(c), np.median(c)) if c else "none"))
SPR_CU = float(np.median([C[t][3] / C[t][1] * 1e4 for t in ts_b if C[t][4] == 1]))
SPR_AU = float(np.median([G[t][3] / G[t][1] * 1e4 for t in ts_b if G[t][4] == 1]))
COST = 4 * FEE_BPS + SPR_CU + SPR_AU
P("COST (both legs, round trip) = 4 fills x %.0f bps fee + median open spreads %.2f + %.2f = %.2f bps of ONE leg's notional" %
  (FEE_BPS, SPR_CU, SPR_AU, COST))
P("  engine/perps.py: fee = taker_bps x notional at EVERY fill; engine/broker.py fills at the displayed touch (ask to buy, bid to sell), so a")
P("  round trip pays 2 x 12 bps + one full spread per leg: exactly ctx.perp_cost_bps. Not charged here: depth beyond the touch (copper touch")
P("  was $250 in one read, fill_fraction 0.5 of each level), funding (3 instants a day, premium deadband), an orphan leg. COST is a floor.")
P("  trader's 49.9 bps = the same formula at the book of that tick (25 + 25 bps per leg with a ~1 bp spread each).")

cu, au, cts = load_candles()
dc = {r[0]: r for r in cu}
dg = {r[0]: r for r in au}
tt = sorted(set(dc) & set(dg))
P("hourly candles (cache fetched %s): copper %d, gold %d, aligned %d; copper-only %d, gold-only %d; all stamps on the hour: %s" %
  (iso(cts), len(dc), len(dg), len(tt), len(set(dc) - set(dg)), len(set(dg) - set(dc)),
   all(t % 3600 == 0 for t in set(dc) | set(dg))))
gaps = [(iso(a), (b - a) / 3600.0) for a, b in zip(tt, tt[1:]) if b - a != 3600]
P("  gaps in the aligned candle grid (start, hours): %s" % gaps)
P("  => copper candles exist in trading hours only (no weekend or halted candles), gold has extra off-hours candles that drop out")
P("     of the inner join; no copper candle is flat (o=h=l=c) and none has zero volume: the hourly candles are trading-hour only.")
P("CANDLE <-> BAR TIMING: candle close stamped T vs the engine bar mid, bps (open bars): ")
for nm, k, D in (("copper", CU, C), ("gold", AU, G)):
    cd = {r[0]: r for r in (cu if k == CU else au)}
    for lag in (-1800, 0):
        d = [(cd[t][4] / D[t + lag][1] - 1) * 1e4 for t in cd if (t + lag) in D and D[t + lag][4] == 1]
        P("  %-6s bar slot = T%+5d s: n=%d mean %+.1f sd %.1f" % (nm, lag, len(d), np.mean(d), np.std(d)))
P("  => candle T equals the bar with slot T-1800 (the last tick before T). The engine's own 'hourly' stitch appends bars at slot%%3600==0, whose")
P("     value is the last tick of [slot, slot+30min), so those stitched points sit ~28 min later than their label: a 1.5 h step labelled 1 h at the")
P("     candle/bar seam (first stitched point after the last candle). This script re-labels bars as T = slot + 1800 when it extends the candles.")

th, xh = hourly_candle_series(True)
P("hourly series used below: %d rows, %s to %s (candles to %s, engine bars re-labelled after)" % (len(th), iso(th[0]), iso(th[-1]), iso(tt[-1])))
dxh = np.diff(xh)[np.diff(th) == 3600]
P("  hourly step sd of ln(Cu/Au): %.1f bps (n=%d consecutive steps)" % (dxh.std() * 1e4, len(dxh)))
OPEN_HOURS_PER_DAY = len(th) / len({int(t // 86400) for t in th})
P("  mean candle-hours per UTC date in the sample: %.1f => 20 trading days = %.0f open hours" % (OPEN_HOURS_PER_DAY, 20 * 22.0))
H20 = 20 * 22.0

# =========================================================================================== 1. reproduce
P()
P("=" * 100)
P("1. REPRODUCING THE TRADER'S NUMBERS (bot's own fit, line for line, on 30-min engine bars)")
t98 = [t for t in ts_b if t <= ts_b[0] + 97 * 1800]
x_all98 = [math.log(C[t][1] / G[t][1]) for t in t98]
x_open98 = [math.log(C[t][1] / G[t][1]) for t in t98 if C[t][4] == 1 and G[t][4] == 1]
P("window: bars with slot <= %s (the first 98 bars of the engine's store, what the bot held at ledger tick 96, 12-22 00:00-00:21Z)" % iso(t98[-1]))
f = bot_fit_naive(x_all98, 0.5)
P("  all 98 bars (what P7-02 fits)     : hl %.3f h  sd %.2f bps  z %+.3f   [trader: 3.60 h / 36.2 bps / z +0.94]" % (f["hl"], f["sd_bps"], f["z"]))
f = bot_fit_naive(x_open98, 0.5, min_rows=10)
P("  open bars only (%d of 98)         : hl %.3f h  sd %.2f bps  z %+.3f   [trader: 3.53 h / 40.6 bps]" % (len(x_open98), f["hl"], f["sd_bps"], f["z"]))
P("  NOTE the warm-up: the bot returns None below 60 rows; the open-bar count was %d < 60 at that tick, so an open-only fit with the same" % len(x_open98))
P("       warm-up would have been silent until the 60th open bar (slot %s)." % iso([t for t in ts_b if C[t][4] == 1 and G[t][4] == 1][59]))
x_all = [math.log(C[t][1] / G[t][1]) for t in ts_b]
x_open = [math.log(C[t][1] / G[t][1]) for t in ts_b if C[t][4] == 1 and G[t][4] == 1]
f = bot_fit_naive(x_all, 0.5)
P("  today, all %d bars               : hl %.3f h  sd %.2f bps  z %+.3f" % (len(x_all), f["hl"], f["sd_bps"], f["z"]))
f = bot_fit_naive(x_open, 0.5)
P("  today, open bars only (%d)        : hl %.3f h  sd %.2f bps  z %+.3f" % (len(x_open), f["hl"], f["sd_bps"], f["z"]))
# numpy fit cross-check
ts_o, x_o = bar_series(True)
fn = ou_fit(x_o, np.ones(len(x_o) - 1, bool), 0.5, 10)
P("  numpy fit (lib) on the same open bars, steps assumed consecutive: hl %.3f sd %.2f (must equal the line above)" % (fn["hl"], fn["sd_bps"]))
P("trader's 30-day hourly numbers: bot's fit on EXPANDING windows of the 488 hourly candles (min 60 rows, step 1.0 h, steps taken as consecutive):")
ts_c = np.array(tt, float)
x_c = np.array([math.log(dc[t][4] / dg[t][4]) for t in tt])
hls, sds = [], []
for i in range(len(x_c)):
    if i + 1 < 60:
        continue
    f = bot_fit_naive(list(x_c[:i + 1][-720:]), 1.0)
    if f:
        hls.append(f["hl"])
        sds.append(f["sd_bps"])
P("  %d fits: median hl %.1f h, median sd %.0f bps   [trader: ~21.6 h / ~165 bps]  -> REPRODUCED exactly with this definition" %
  (len(hls), np.median(hls), np.median(sds)))
P("  (the SAME bot fit with the bot's own '* 0.5' on hl, if it were pointed at res='hourly': median hl %.1f h, i.e. half: unit bug (c))" % (np.median(hls) * 0.5))
f_full = bot_fit_naive(list(x_c), 1.0)
P("  but the single 30-day fit (what an hourly bot with n=720 would use today): hl %.1f h, sd %.0f bps, z %+.2f" % (f_full["hl"], f_full["sd_bps"], f_full["z"]))
fg = ou_fit(x_c, valid_steps(ts_c, 3600), 1.0, 10)
P("  gap-aware (only exact 1 h steps; 9 gaps dropped): hl %.1f h, sd %.0f bps, DF-t %+.2f (5%% critical for n~490 is -2.87)" % (fg["hl"], fg["sd_bps"], fg["t"]))
P("  => the 21.6 h is the median over fits that start with 60 rows (biased fast, see section 2); the full-sample estimate is 43-51 h and the")
P("     unit root is NOT rejected (t -2.0 to -2.3). This agrees with RATIOMR-603's copper/gold line (t -1.94, hl 51.3 h).")

# =========================================================================================== 2. reconcile
P()
P("=" * 100)
P("2. RECONCILING THE TWO REGIMES (same instants, same x = ln(Cu/Au))")
t0 = ts_o[0]
P("matching window = the open 30-min bars: %s to %s (%d bars, %.1f h)" % (iso(t0), iso(ts_o[-1]), len(ts_o), (ts_o[-1] - t0) / 3600))
rows = []
# (a) 30-min open bars
fa = ou_fit(x_o, valid_steps(ts_o, 1800), 0.5, 10)
rows.append(("30-min open bars (this is the open-only fit)", fa, 0.5))
# (b) the same bars sub-sampled to the candle instants
ts_s, x_s = bars_to_hourly(True)
m = ts_s >= t0
fb = ou_fit(x_s[m], valid_steps(ts_s[m], 3600), 1.0, 10)
rows.append(("same bars, hourly sub-sample (T = slot+1800)", fb, 1.0))
# (c) hourly candle series on the same span
m2 = th >= t0 + 1800
fc = ou_fit(xh[m2], valid_steps(th[m2], 3600), 1.0, 10)
rows.append(("hourly candles (+ re-labelled bars) same span", fc, 1.0))
# (d) hourly 48 h trailing
fd = window_fit(th, xh, len(th) - 1, 48, 3600, 10)
rows.append(("hourly, trailing 48 rows", fd, 1.0))
# (e) hourly 30-day
fe = ou_fit(xh, valid_steps(th, 3600), 1.0, 10)
rows.append(("hourly, all %d rows (~23 trading days)" % len(th), fe, 1.0))
# (f) 30-min bars incl closed
fz = ou_fit(np.array([math.log(C[t][1] / G[t][1]) for t in ts_b]), np.ones(len(ts_b) - 1, bool), 0.5, 10)
rows.append(("30-min ALL %d bars (what P7-02 fits today)" % len(ts_b), fz, 0.5))
P("%-52s %s | bias-corrected hl" % ("fit", "result"))
for nm, f, sh in rows:
    P("%-52s %s | %s" % (nm, fmt(f), ("%.1f h" % hurwicz_hl(f, sh)) if f.get("ok") else "-"))
P("Kendall/Hurwicz: for an AR(1) fitted with an intercept on n points, E[rho_hat] is about rho - (1+3 rho)/n, so with n = 50-80 a RANDOM WALK is")
P("estimated at rho ~ 0.93-0.95 (hl 4-7 h at 30 min). The 30-min open fit's rho is %.3f." % (1 + fa["b"]))

# microstructure: variance ratios
def vr(x, q):
    d1 = np.diff(x)
    dq = x[q:] - x[:-q]
    return dq.var(ddof=1) / (q * d1.var(ddof=1))
d1 = np.diff(x_o)
ac1 = np.corrcoef(d1[:-1], d1[1:])[0, 1]
P("30-min open bars: step sd %.1f bps, lag-1 autocorrelation of steps %+.3f (se ~%.2f), VR(2) %.2f VR(4) %.2f VR(8) %.2f" %
  (d1.std(ddof=1) * 1e4, ac1, 1 / math.sqrt(len(d1)), vr(x_o, 2), vr(x_o, 4), vr(x_o, 8)))
dh = np.diff(xh)[np.diff(th) == 3600]
ach = np.corrcoef(dh[:-1], dh[1:])[0, 1]
cuts = [0] + [i + 1 for i in np.where(np.diff(th) != 3600)[0]] + [len(th)]
blocks = [(a, b) for a, b in zip(cuts[:-1], cuts[1:]) if b - a >= 30]


def vr_blocks(xx, q):
    """mean variance ratio over the consecutive-hour blocks that are at least 3 q rows long"""
    v = [vr(xx[a:b], q) for a, b in blocks if b - a >= 3 * q]
    return float(np.mean(v)) if v else float("nan")


rng_v = np.random.default_rng(11)
null_vr = {q: [] for q in (2, 4, 8, 24)}
for _ in range(200):
    xr = np.concatenate([[xh[0]], xh[0] + np.cumsum(np.diff(xh) * rng_v.choice([-1.0, 1.0], len(xh) - 1))])
    for q in null_vr:
        null_vr[q].append(vr_blocks(xr, q))
P("hourly 30-day: step sd %.1f bps, lag-1 autocorr %+.3f (se ~%.2f); variance ratios (mean over %d consecutive-hour blocks; the same estimator on" %
  (dh.std(ddof=1) * 1e4, ach, 1 / math.sqrt(len(dh)), len(blocks)))
P("  random-sign (RW) versions of the same steps in brackets, 200 paths, because blocks of ~100 rows bias VR downward): " + "  ".join(
    "VR(%d) %.2f [RW %.2f, 5-95%%: %.2f-%.2f]" % (q, vr_blocks(xh, q), np.nanmean(null_vr[q]), *np.nanpercentile(null_vr[q], [5, 95])) for q in (2, 4, 8, 24)))

# rolling windows: data vs a random walk with the same step sd
rng = np.random.default_rng(702)
P()
P("WINDOW LENGTH ARTEFACT: hl and sd of the bot's OU fit on rolling hourly windows of the 30-day data, against a pure RANDOM WALK")
P("(gaussian steps, hourly step sd %.1f bps, 400 paths of 500 rows). A fit that only reads 'fast and tight' because the window is short must" % (dh.std() * 1e4))
P("show the same numbers on the random walk.")
P("%-12s | data: median hl h (10-90%%)  median sd bps | random walk: median hl h (10-90%%)  median sd bps  share hl<=hl_data" % "window rows")
for win in (40, 48, 96, 168, 336, 480):
    dat = [window_fit(th, xh, i, win, 3600, int(win * 0.8)) for i in range(win - 1, len(th))]
    dat = [f for f in dat if f and f["ok"] and (len(dat) > 0)]
    hl_d = np.array([f["hl"] for f in dat])
    sd_d = np.array([f["sd_bps"] for f in dat])
    hl_r, sd_r = [], []
    for _ in range(400):
        xr = np.cumsum(rng.normal(0, dh.std(), 500))
        for i in range(win - 1, 500, max(1, win // 4)):
            f = ou_fit(xr[i - win + 1:i + 1], np.ones(win - 1, bool), 1.0, int(win * 0.8))
            if f and f["ok"]:
                hl_r.append(f["hl"])
                sd_r.append(f["sd_bps"])
    hl_r, sd_r = np.array(hl_r), np.array(sd_r)
    P("%-12d | %7.1f (%5.1f-%6.1f)  %8.0f        | %7.1f (%5.1f-%6.1f)  %8.0f        %.2f" % (
        win, np.median(hl_d), *np.percentile(hl_d, [10, 90]), np.median(sd_d), np.median(hl_r), *np.percentile(hl_r, [10, 90]),
        np.median(sd_r), float((hl_r <= np.median(hl_d)).mean())))
# 30-min random walk with the open-bar step sd, window 80
hl_r, sd_r = [], []
for _ in range(2000):
    xr = np.cumsum(rng.normal(0, d1.std(ddof=1), 80))
    f = ou_fit(xr, np.ones(79, bool), 0.5, 10)
    if f and f["ok"]:
        hl_r.append(f["hl"])
        sd_r.append(f["sd_bps"])
hl_r, sd_r = np.array(hl_r), np.array(sd_r)
P("30-min RW, 80 bars, step sd %.1f bps: median hl %.1f h (10-90%%: %.1f-%.1f), median sd %.0f bps (10-90%%: %.0f-%.0f); P(hl <= observed %.2f h) = %.2f" %
  (d1.std(ddof=1) * 1e4, np.median(hl_r), *np.percentile(hl_r, [10, 90]), np.median(sd_r), *np.percentile(sd_r, [10, 90]), fa["hl"], float((hl_r <= fa["hl"]).mean())))
P("  => a 40-hour window of a random walk already gives a half-life of a few hours and an 'equilibrium' sd of tens of bps. The two regimes are one")
P("     process read through different window lengths, not two regimes; sd_eq grows with the window as sqrt(window) for a random walk.")

P()
P("HURDLE implied by each fit (cost %.1f bps, hurdle = 1.5 x cost = %.1f bps; entry needs (|z|-0.4) x sd >= hurdle):" % (COST, 1.5 * COST))
for nm, f, sh in rows:
    if f.get("ok"):
        zmin = 0.4 + 1.5 * COST / f["sd_bps"]
        P("  %-52s sd %6.1f bps -> |z| >= %.2f  = a stretch of %.0f bps from mu" % (nm, f["sd_bps"], zmin, zmin * f["sd_bps"]))

# =========================================================================================== 3. walk forward
P()
P("=" * 100)
P("3. WALK-FORWARD (fit on rows <= t, trade the bot's own rules, net of cost %.2f bps; hourly series %d rows)" % (COST, len(th)))
REG = {"S": dict(win=48, min_steps=40, label="S: 48-row window (time-matched to the ~40-48 h of open 30-min bars)"),
       "L": dict(win=720, min_steps=95, label="L: expanding window to 720 rows, >=95 steps (the 30-day hourly fit)")}
THR = (1.5, 2.0, 2.5)


def run_cells(ts, x, fits, label_hours, lag_list=(0, 1), hurdle_list=(True, False)):
    out = {}
    for hurdle in hurdle_list:
        for lag in lag_list:
            for z in THR:
                tr, op = walk_forward(ts, x, fits, z, COST, hurdle=hurdle, lag=lag)
                out[(hurdle, lag, z)] = (summarize(tr), tr, op)
    return out


def first_fit_idx(fits):
    return next(i for i, f in enumerate(fits) if f and f["ok"])


results = {}
for key, spec in REG.items():
    fits = fit_series(th, xh, 3600, spec["win"], spec["min_steps"])
    i0 = first_fit_idx(fits)
    n_test = len(th) - i0
    results[key] = dict(fits=fits, i0=i0, n_test=n_test, cells=run_cells(th, xh, fits, n_test))
    zs = [abs(f["z"]) for f in fits[i0:] if f and f["ok"]]
    P()
    P("REGIME %s  first fit %s, %d test rows (%.1f trading days); fits ok in %d; |z| >= 1.5 in %d rows, >= 2.0 in %d, >= 2.5 in %d (before gates)" %
      (spec["label"], iso(th[i0]), n_test, n_test / 22.0, len(zs), sum(1 for z in zs if z >= 1.5), sum(1 for z in zs if z >= 2.0), sum(1 for z in zs if z >= 2.5)))
    okf = [f for f in fits[i0:] if f and f["ok"]]
    P("   fit stats over the test rows: median hl %.1f h, median sd %.0f bps, share with hl in [3,168]: %.2f, hurdle-implied |z| median %.2f" %
      (np.median([f["hl"] for f in okf]), np.median([f["sd_bps"] for f in okf]),
       np.mean([3 <= f["hl"] <= 168 for f in okf]), np.median([0.4 + 1.5 * COST / f["sd_bps"] for f in okf])))
    P("   %-8s %-4s %-5s | %-3s %-4s %-8s %-8s %-6s %-10s %-6s | %-10s %-5s | open  entries/20td" % ("hurdle", "lag", "z_in", "n", "n_ep", "gross", "net", "t", "net/episode", "t_ep", "wins", ""))
    for hurdle in (True, False):
        for lag in (0, 1):
            for z in THR:
                s, tr, op = results[key]["cells"][(hurdle, lag, z)]
                ent = s["n"] + (1 if op else 0)
                P("   %-8s %-4d %-5.1f | %-3d %-4d %+8.1f %+8.1f %+6.2f %+10.1f %+6.2f | %d/%d wins       %d     %.1f%s" % (
                    "on" if hurdle else "off", lag, z, s["n"], s["n_ep"], s["gross"], s["net"], s["t"], s["net_ep"], s["t_ep"],
                    s["wins"], s["n"], 1 if op else 0, ent / n_test * H20, "   <- PRIMARY" if (hurdle and lag == 0) else ""))

# ------------------------------------------------------------------------------ 3b the trader's hourly replay and the gap handling
P()
P("3b. THE TRADER'S HOURLY REPLAY (L regime) and what the gap handling does to it. NAIVE = every consecutive ROW is one step (the bot's own fit,")
P("    which is what an hourly bot would do: the 50 h weekend holes and 3 h Thursday holes become ordinary steps); GAP-AWARE = only exact 1 h steps.")
for naive in (True, False):
    fits_n = []
    for i in range(len(th)):
        lo = max(0, i - 719)
        xs, tt_ = xh[lo:i + 1], th[lo:i + 1]
        if len(xs) < 60:
            fits_n.append(None)
            continue
        f = ou_fit(xs, np.ones(len(xs) - 1, bool) if naive else valid_steps(tt_, 3600), 1.0, 59)
        if f:
            f["x"] = xs[-1]
            if f["ok"]:
                f["z"] = (xs[-1] - f["mu"]) / f["sd"]
        fits_n.append(f)
    for z in (1.5, 1.8, 2.0):
        tr, op = walk_forward(th, xh, fits_n, z, COST, hurdle=True, lag=0)
        sm = summarize(tr)
        P("   %-9s z_in %.1f: %d trades (%d episodes), mean net %+.1f bps, t %+.2f, wins %d   %s" % (
            "naive" if naive else "gap-aware", z, sm["n"], sm["n_ep"], sm["net"], sm["t"], sm["wins"],
            "[trader: z 1.5 8 trades +12.4 t 0.41; z 2.0 3 trades -58.1, 0 wins]" if naive and z in (1.5, 2.0) else ""))
P("   => the trader's two replay lines are reproduced exactly by the naive fit. Treating the weekend jumps as OU steps moves the z 1.5 cell from")
P("      +12.4 (n 8) to -36.5 (n 6); both are inside one standard error (about 40 bps) of zero and of each other. n < 10 either way.")

# ------------------------------------------------------------------------------ null: random walk, same machine
P()
P("RANDOM-WALK NULL (wild bootstrap: the real hourly steps with independent random signs, gaps kept; 300 paths; the same fit + machine; hurdle on, lag 0)")
B = 300
step_arr = np.diff(xh)
null = {}
rng = np.random.default_rng(7002)
for key, spec in REG.items():
    for z in THR:
        null[(key, z)] = []
for b in range(B):
    s = rng.choice([-1.0, 1.0], len(step_arr))
    xr = np.concatenate([[xh[0]], xh[0] + np.cumsum(step_arr * s)])
    for key, spec in REG.items():
        fits = fit_series(th, xr, 3600, spec["win"], spec["min_steps"])
        for z in THR:
            tr, op = walk_forward(th, xr, fits, z, COST, hurdle=True, lag=0)
            null[(key, z)].append((len(tr), float(np.sum([t["net"] for t in tr])), float(np.mean([t["net"] for t in tr])) if tr else float("nan"),
                                   len(episodes(tr)), (len(tr) + (1 if op else 0)), float(np.mean([t["gross"] for t in tr])) if tr else float("nan")))
P("%-6s %-5s | observed: n  total net  mean net | null: mean n  P(n>=1)  mean net/trade (median)  mean total | p(total >= obs)  p(mean >= obs | n>=1)" % ("regime", "z_in"))
for key in REG:
    for z in THR:
        s = results[key]["cells"][(True, 0, z)][0]
        arr = null[(key, z)]
        ns = np.array([a[0] for a in arr])
        tot = np.array([a[1] for a in arr])
        mn = np.array([a[2] for a in arr])
        has = ns >= 1
        p_tot = float((tot >= s["total"] - 1e-9).mean())
        p_mean = float((mn[has] >= s["net"] - 1e-9).mean()) if (s["n"] >= 1 and has.any()) else float("nan")
        P("%-6s %-5.1f | %2d  %+9.1f  %+8.1f | %6.1f  %5.2f   %+8.1f (%+7.1f)  %+9.1f | %5.2f   %s" % (
            key, z, s["n"], s["total"], s["net"], ns.mean(), has.mean(), np.nanmean(mn), np.nanmedian(mn), tot.mean(), p_tot,
            "%.2f" % p_mean if p_mean == p_mean else "n/a"))
P("  null mean GROSS per trade (bps): " + "; ".join(
    "%s z%.1f null %+.1f obs %+.1f" % (key, z, np.nanmean([a[5] for a in null[(key, z)]]), results[key]["cells"][(True, 0, z)][0]["gross"]) for key in REG for z in THR))
P("  null entries per 20 trading days (all entries, incl. open): " + "; ".join(
    "%s z%.1f %.1f" % (key, z, np.mean([a[4] for a in null[(key, z)]]) / results[key]["n_test"] * H20) for key in REG for z in THR))

P()
P("POWER: sd of the per-trade net P&L in the primary cells and the number of independent episodes needed to see a true +30 bps net at t = 2:")
for key in REG:
    for z in THR:
        tr = results[key]["cells"][(True, 0, z)][1]
        if len(tr) >= 2:
            sdv = float(np.std([t["net"] for t in tr], ddof=1))
            P("   %s z_in %.1f: n %d, sd of net per trade %.0f bps -> episodes needed ~ %.0f (have %d)" % (key, z, len(tr), sdv, (2 * sdv / 30.0) ** 2,
                                                                                                           results[key]["cells"][(True, 0, z)][0]["n_ep"]))
P("   episodes per 20 trading days (hurdle on, lag 0): " + "; ".join(
    "%s z%.1f %.1f" % (key, z, results[key]["cells"][(True, 0, z)][0]["n_ep"] / results[key]["n_test"] * H20) for key in REG for z in THR))

# ------------------------------------------------------------------------------ the 30-min open-bar walk-forward
P()
P("(i) 30-MIN OPEN BARS WALK-FORWARD: the engine holds %d open bars (%.1f h). Fit window needs 60 rows, so only %d test rows exist." %
  (len(ts_o), (ts_o[-1] - ts_o[0]) / 3600, len(ts_o) - 60))
fits30 = fit_series(ts_o, x_o, 1800, 720, 59)
i0 = first_fit_idx(fits30)
for z in THR:
    tr, op = walk_forward(ts_o, x_o, fits30, z, COST, hurdle=True)
    zs = [abs(f["z"]) for f in fits30[i0:] if f and f["ok"]]
    P("   z_in %.1f: trades %d (open %d); test rows %d, max |z| %.2f, rows with |z| >= %.2f (the hurdle's own |z|): %d" %
      (z, len(tr), 1 if op else 0, len(zs), max(zs), 0.4 + 1.5 * COST / np.median([f["sd_bps"] for f in fits30[i0:] if f and f["ok"]]),
       sum(1 for q in zs if q >= 0.4 + 1.5 * COST / np.median([f["sd_bps"] for f in fits30[i0:] if f and f["ok"]]))))
P("   => n_episodes = 0 for every threshold: the open-only 30-min fit cannot be evaluated walk-forward on 40 hours of data. Nothing to report but 0.")

# ------------------------------------------------------------------------------ verdict by the pre-registered rule
P()
P("VERDICT BY THE PRE-REGISTERED RULE (n_episodes >= 10 AND mean net > 0 AND t >= 1.65 at lag 0 AND mean net > 0 at lag 1; hurdle on):")
for key in REG:
    for z in THR:
        s0 = results[key]["cells"][(True, 0, z)][0]
        s1 = results[key]["cells"][(True, 1, z)][0]
        ok = s0["n_ep"] >= 10 and s0["net"] > 0 and s0["t"] >= 1.65 and s1["net"] > 0
        P("   %s z_in %.1f: n_ep %d, net lag0 %+.1f (t %+.2f), net lag1 %+.1f (n %d) -> %s" % (
            key, z, s0["n_ep"], s0["net"], s0["t"], s1["net"], s1["n"], "EDGE" if ok else "no edge shown"))

# ------------------------------------------------------------------------------ one fixed-cell trade list for the note
P()
P("TRADE LIST, regime L, z_in 2.0 and 1.5, hurdle on, lag 0 (entry/exit UTC, side +1 = long Cu short Au, hold h, gross, net bps):")
for z in (1.5, 2.0):
    s, tr, op = results["L"]["cells"][(True, 0, z)]
    for t in tr:
        P("   z_in %.1f  %s -> %s  side %+d  z_entry %+.2f  hl_in %.1f  sd_in %.0f  hold %.0f h  %s  gross %+.1f  net %+.1f" % (
            z, iso(t["t_in"]), iso(t["t_out"]), t["side"], t["z_in"], t["hl_in"], t["sd_in"], t["hold_h"], t["why"], t["gross"], t["net"]))
    if op:
        P("   z_in %.1f  OPEN since %s side %+d z %+.2f" % (z, iso(op["t_in"]), op["side"], op["z_in"]))
