#!/usr/bin/env python3
"""PASSTHROUGH-414 (desk P4): can the next DAILY AAA gasoline print be forecast better than the day-ahead ladder
centre, from RBOB with the measured lag, or from the print series' own dynamics?

PRE-DECLARATION (written before any result was computed or looked at)
---------------------------------------------------------------------
Unit            one close day D (event KXAAAGASD-<D>).  Days are contiguous calendar days (the script asserts it).
Target          y(D) = 100 * (print(D) - print(D-1))   [cents of print]
Information set everything known at T(D) = 13:00Z on D-1: print(D-1) and every earlier print (treated as known; its
                Kalshi settle time is 12:35-15:06Z, AAA itself publishes earlier - flagged, not tested), and RBOB perp
                hourly candles whose close time (candle ts + 1h) is <= T.  Nothing later enters any feature.
Models (3, all listed; no others are scored)
  (a) AR      y(D) on the last 1..5 daily print changes y(D-1)..y(D-5); order k in 1..5 chosen by BIC on the
              training rows only; OLS with intercept.
  (b) RBOB    y(D) on RBOB perp log changes over windows 1,3,5,7,10 days ending at T; OLS with intercept.
  (c) a + b   both blocks.
  RULE FIXED IN ADVANCE: (b) and (c) are scored out of sample only if at least 30 days have all five RBOB windows
  (otherwise the 50% walk-forward is meaningless with 6 coefficients); if not, the script reports n and a descriptive
  correlation table only and says so.  Zero-change (y=0) is the benchmark for R^2.
Ladder baseline L(D) = 100 * (implied median of the KXAAAGASD-D ladder - print(D-1)).  Implied median: mid=(yb+ya)/2 of
                every rung with both sides quoted and spread <= 5c; the first adjacent pair (strike gap <= 2c) with
                mid >= 0.5 > mid_next, linear interpolation in strike.  Frame: the latest frame with ts <= target+10min,
                at most 2h old, target = (i) 13:00Z on D-1  (same information set as the models: the primary
                baseline) and (ii) close-1h (a "ceiling": it knows everything the market knew an hour before close).
                History frames are hourly candle frames (yb/ya = closing quotes of the hour, sizes unknown); frames from
                2026-12-19 on are recorded frames.  A day without a usable baseline drops out of ladder comparisons only
                (all comparisons are on the common set of days).
Walk-forward    expanding window.  The first 50% of the usable days are the initial training sample; for each later day i
                the model is fitted on days < i only (their targets are known at T(D_i)), then predicts day i.
Scoring         OOS RMSE (cents), OOS R^2 = 1 - SSE_model/SSE_zero, and R^2 vs ladder = 1 - SSE_model/SSE_ladder;
                sign accuracy on days with nonzero y; paired close-day test of squared errors (mean difference, t, and a
                Wilcoxon signed-rank check) model vs ladder and model vs zero.
Day-of-week     mean y by weekday of D (raw, and minus the mean of the other days within +-3 days), one-way ANOVA/Kruskal,
                holiday and day-after-holiday means, and an in-sample nested F-test for Sunday+Monday dummies on top of an
                AR(5) (diagnostic only: it is NOT a fourth forecasting model; if it were significant it would need its own
                pre-registered OOS test).
Wall            the taker wall is taken as 2.1c and 2.8c (fee + half spread, near-money rungs).  The gain is translated
                to cents per contract through the ladder's local slope (probability per cent of print) measured here.
AMENDMENTS made AFTER the first run, after seeing only ladder COVERAGE (21 of 120 days at 13Z, 40 at close-1h; and, on the 6
                common OOS days then available, ladder RMSE 0.50c vs AR 0.99c) and before re-running.  They change the ladder baseline,
                never the AR model, its order rule, the split or the tests:
  A1  a rung with only an ask (no bid) counts as bid=0, and with only a bid as ask=1 (the 5c spread rule then admits only the
      tail rungs); needed because near the close the rungs next to the median are one-sided.
  A2  the 13Z baseline frame is the NEAREST frame in either direction within 2h (winter-time ladders open at 14:00Z, so the
      first frame of the event is up to 1h AFTER 13:00Z; that frame carries up to 1h more market information than the
      models' set; the number of such days is printed).  Close-1h keeps the latest-frame-at-or-before rule.
  The pre-A1/A2 coverage is printed too (strict rule).
Data caveats    AAA prints are from Kalshi's own settlement values (history 2026-08-22..12-19, engine thereafter).  The RBOB
                perp candle file starts 2026-12-10 16:00Z: ~14 days, NOT 69 (the 69 is the number of ladder close days with
                history candles).  The AAA fixture research/notes/passthrough-406-fixture-2026-12-22.json has UNVERIFIED
                provenance (an LLM-summarised WebFetch of AAA pages) and is used only as a cross-check of the prints, never
                as an input to a forecast.
"""
from __future__ import annotations

import bisect
import collections
import datetime as dt
import json
import math
import pathlib
import re
import sys

import numpy as np
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
UTC = dt.timezone.utc
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WALL = (2.1, 2.8)


def ev_date(ev):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)$", ev)
    return dt.date(2000 + int(m[1]), MON[m[2]], int(m[3]))


def utc(d, h=0, mi=0):
    return dt.datetime(d.year, d.month, d.day, h, mi, tzinfo=UTC).timestamp()


def hdr(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


# --------------------------------------------------------------------------------------------- prints
P = panel.prints(DATA)
rows = sorted(((ev_date(k), k, v) for k, v in P.items() if v.get("series") == "KXAAAGASD"), key=lambda r: r[0])
dates = [r[0] for r in rows]
assert all((b - a).days == 1 for a, b in zip(dates, dates[1:])), "prints not contiguous"
val = np.array([r[2]["v"] for r in rows])
settle_ts = np.array([r[2].get("ts") or np.nan for r in rows])
close_ts = {r[0]: r[2]["close"] for r in rows}
chg = 100 * np.diff(val)           # chg[j] = y(dates[j+1])
cdates = dates[1:]                 # date of each change
hdr("DATA: AAA gasoline daily prints (panel.prints, series KXAAAGASD)")
print(f"prints {len(val)}  {dates[0]} .. {dates[-1]}   contiguous calendar days: yes")
print(f"sources: {dict(collections.Counter(r[2].get('src') or 'engine' for r in rows))}")
print(f"daily changes n={len(chg)}  mean {chg.mean():+.3f}c  sd {chg.std(ddof=1):.3f}c  min {chg.min():+.2f}  max {chg.max():+.2f}"
      f"  share<0 {np.mean(chg<0):.3f}  share==0 {np.mean(chg==0):.3f}")
late = [(d, s) for d, s in zip(dates, settle_ts) if s == s and s > utc(d, 13, 0)]
print(f"prints whose Kalshi settle time is after 13:00Z of their own day: {len(late)} of {len(dates)} "
      f"(treated as known at 13:00Z on D-1 per the task; AAA's own publication is earlier)")

# fixture cross-check (unverified provenance)
fx = json.load(open(ROOT / "research/notes/passthrough-406-fixture-2026-12-22.json"))
fxv = collections.defaultdict(set)
for r in fx["aaa"]:
    fxv[r["date"]].add(round(r["value"], 4))
cmp_n = cmp_ok = 0
big = []
for d, v in zip(dates, val):
    s = d.isoformat()
    if s in fxv:
        cmp_n += 1
        dd = min(abs(x - v) for x in fxv[s])
        if dd < 0.00051:
            cmp_ok += 1
        else:
            big.append((s, v, sorted(fxv[s])))
print(f"fixture cross-check (UNVERIFIED provenance, not used as input): {cmp_n} dates overlap the Kalshi prints, "
      f"{cmp_ok} agree within 0.05c; disagreements: {big[:5]}")

# -------------------------------------------------------------------------------------------- AR features
KMAX = 5
idx_all = list(range(KMAX, len(chg)))        # change j usable if y(j-1)..y(j-5) exist
D_use = [cdates[j] for j in idx_all]
y = np.array([chg[j] for j in idx_all])
lagX = np.array([[chg[j - k] for k in range(1, KMAX + 1)] for j in idx_all])
prev_print = np.array([val[j] for j in idx_all])      # val[j] = print(D-1) for change j (chg[j] = val[j+1]-val[j])
N = len(y)
n0 = int(math.ceil(0.5 * N))
hdr("SAMPLE")
print(f"usable close days n={N}: {D_use[0]} .. {D_use[-1]} (first 5 changes are lost to the lag-5 features)")
print(f"initial training n0={n0} days ({D_use[0]} .. {D_use[n0-1]}); OOS days {N-n0}: {D_use[n0]} .. {D_use[-1]}")

# ------------------------------------------------------------------------------------------ ladder baseline
def collect_frames():
    """event -> sorted list of (frame ts, {strike: (yb, ya)}) for KXAAAGASD, from history candles and recorded frames."""
    out = collections.defaultdict(dict)
    def add(f, tag):
        for m in f["markets"]:
            if m.get("series") != "KXAAAGASD":
                continue
            st = (m.get("strike") or {}).get("floor")
            if st is None:
                continue
            out[m["event"]].setdefault(f["ts"], {})[round(st, 4)] = (m.get("yb"), m.get("ya"), tag)
    for f in panel.history_frames(DATA):
        add(f, "hist")
    for f in panel.frames(DATA):
        add(f, "rec")
    return {e: sorted(d.items()) for e, d in out.items()}


def implied_median(rungs):
    """rungs {strike: (yb, ya, tag)} -> (median, slope per cent of print at the crossing, n_rungs_used) or None."""
    pts = []
    for s, (yb, ya, _t) in sorted(rungs.items()):
        yb = 0.0 if yb is None else yb          # A1
        ya = 1.0 if ya is None else ya
        if ya - yb > 0.05 + 1e-9:
            continue
        pts.append((s, 0.5 * (yb + ya)))
    for (s0, p0), (s1, p1) in zip(pts, pts[1:]):
        if s1 - s0 > 0.02 + 1e-9:
            continue
        if p0 >= 0.5 > p1:
            med = s0 + (p0 - 0.5) / (p0 - p1) * (s1 - s0)
            near = [(s, p) for s, p in pts if abs(s - med) <= 0.01 + 1e-9]
            slope_pair = (p0 - p1) / ((s1 - s0) * 100)
            if len(near) >= 3:
                sl = -np.polyfit([s * 100 for s, _ in near], [p for _, p in near], 1)[0]
            else:
                sl = slope_pair
            return med, slope_pair, sl, len(pts)
    return None


def pick_nearest(frames, target, maxdt=7200):
    """A2: nearest frame in time, either side, within maxdt seconds."""
    ts = [t for t, _ in frames]
    i = bisect.bisect_left(ts, target)
    c = [j for j in (i - 1, i) if 0 <= j < len(ts)]
    if not c:
        return None
    j = min(c, key=lambda k: abs(ts[k] - target))
    return frames[j] if abs(ts[j] - target) <= maxdt else None


def pick(frames, target):
    ts = [t for t, _ in frames]
    i = bisect.bisect_right(ts, target + 600) - 1
    if i < 0 or target - ts[i] > 7200 + 600:
        return None
    return frames[i]


FR = collect_frames()
FRM13 = {}; FRMc = {}; OFF13 = {}
L13 = {}; Lc = {}; SL13 = {}; SLc = {}; SLc_pair = {}; SL13_pair = {}
reasons = collections.Counter()
AFTER13 = []
for d in D_use:
    ev = f"K:KXAAAGASD-{d.strftime('%y')}{list(MON)[d.month-1]}{d.day:02d}"
    fr = FR.get(ev)
    if not fr:
        reasons["no frames"] += 1
        continue
    for tag, target, store, sl, slp in (("13Z", utc(d - dt.timedelta(1), 13, 0), L13, SL13, SL13_pair),
                                        ("close-1h", close_ts[d] - 3600, Lc, SLc, SLc_pair)):
        f = pick_nearest(fr, target) if tag == "13Z" else pick(fr, target)
        if tag == "13Z" and f is not None:
            AFTER13.append(f[0] - target)
        if f is None:
            reasons[f"{tag}: no frame within 2h"] += 1
            continue
        r = implied_median(f[1])
        if r is None:
            reasons[f"{tag}: no crossing / no two-sided rungs"] += 1
            continue
        store[d] = r[0]; sl[d] = r[2]; slp[d] = r[1]
        (FRM13 if tag == "13Z" else FRMc)[d] = (ev, f)
        if tag == "13Z":
            OFF13[d] = f[0] - target
hdr("LADDER BASELINE availability")
if AFTER13:
    a = np.array(AFTER13) / 60
    print(f"13Z frames used: {len(a)}; offset from 13:00Z in minutes: before-or-at {int((a<=10).sum())}, after {int((a>10).sum())} (median offset of the 'after' ones {np.median(a[a>10]) if (a>10).any() else 0:.0f} min, max {a.max():.0f} min)")
print(f"days with a 13:00Z-on-D-1 baseline: {len(L13)} of {N};  close-1h baseline: {len(Lc)} of {N}")
print("drop reasons:", dict(reasons))
pp = {d: p for d, p in zip(D_use, prev_print)}
yy = {d: v for d, v in zip(D_use, y)}
Lc13 = {d: 100 * (L13[d] - pp[d]) for d in L13}
Lcc = {d: 100 * (Lc[d] - pp[d]) for d in Lc}
for nm, Ld in (("13Z", Lc13), ("close-1h", Lcc)):
    e = np.array([yy[d] - Ld[d] for d in Ld])
    print(f"ladder {nm}: n={len(e)} mean error (actual-forecast) {e.mean():+.3f}c, RMSE {np.sqrt((e**2).mean()):.3f}c; "
          f"zero-change RMSE on the same days {np.sqrt(np.mean([yy[d]**2 for d in Ld])):.3f}c")

# ------------------------------------------------------------------------------------------ RBOB candles
cj = json.load(open(DATA / "cache/perp_candles.json"))["candles"]["KXRBOBFUTURE"]
cts = np.array([c[0] for c in cj]); ccl = np.array([c[4] for c in cj])
hdr("RBOB perp hourly candles (data/cache/perp_candles.json, KXRBOBFUTURE)")
print(f"candles {len(cj)}  {dt.datetime.fromtimestamp(cts[0], UTC):%Y-%m-%d %H:%MZ} .. {dt.datetime.fromtimestamp(cts[-1], UTC):%Y-%m-%d %H:%MZ}"
      f"  = {(cts[-1]-cts[0])/86400:.1f} days (NOT 69).  gaps >3h: {[(dt.datetime.fromtimestamp(a, UTC).strftime('%m-%d %H'), int((b-a)/3600)) for a, b in zip(cts, cts[1:]) if b-a > 10800]}")
print("candle ts treated as the hour's OPEN; its close is known at ts+1h (conservative if ts is the close).")

def rbob_at(t):
    """close of the last candle with ts+3600 <= t, within 72h of t."""
    i = bisect.bisect_right(cts + 3600, t) - 1
    if i < 0 or t - (cts[i] + 3600) > 72 * 3600:
        return None
    return ccl[i]

WIN = (1, 3, 5, 7, 10)
RB = {}
for d in D_use:
    T = utc(d - dt.timedelta(1), 13, 0)
    p_now = rbob_at(T)
    f = []
    for w in WIN:
        p_old = rbob_at(T - w * 86400)
        f.append(math.log(p_now / p_old) if p_now and p_old else None)
    RB[d] = f
feas = {w: [d for d in D_use if RB[d][i] is not None] for i, w in enumerate(WIN)}
full = [d for d in D_use if all(v is not None for v in RB[d])]
print("days with the RBOB window available: " + ", ".join(f"{w}d: {len(feas[w])}" for w in WIN))
print(f"days with ALL five windows: {len(full)}  ({full[0] if full else '-'} .. {full[-1] if full else '-'})")

# ------------------------------------------------------------------------------------------ walk-forward (a)
def ols(X, t):
    Xc = np.column_stack([np.ones(len(X)), X])
    b, *_ = np.linalg.lstsq(Xc, t, rcond=None)
    return b

def ar_fit_predict(i):
    """fit on rows < i, choose k by BIC, predict row i."""
    best = None
    for k in range(1, KMAX + 1):
        X = lagX[:i, :k]; t = y[:i]
        b = ols(X, t)
        rss = float(((t - np.column_stack([np.ones(i), X]) @ b) ** 2).sum())
        bic = i * math.log(rss / i) + (k + 1) * math.log(i)
        if best is None or bic < best[0]:
            best = (bic, k, b)
    _, k, b = best
    return float(b[0] + lagX[i, :k] @ b[1:]), k

oos_idx = list(range(n0, N))
fa = np.zeros(N); ks = []
for i in oos_idx:
    fa[i], k = ar_fit_predict(i)
    ks.append(k)
hdr("MODEL (a): AR on the last 1-5 daily print changes, expanding-window walk-forward")
print(f"chosen order by BIC over OOS steps: {dict(collections.Counter(ks))}")
Xf = lagX[:, :5]
bfull = ols(Xf, y)
res = y - np.column_stack([np.ones(N), Xf]) @ bfull
print("in-sample full-sample AR(5) (descriptive only): intercept %+.3f  lags1-5 %s  R2 %.3f" %
      (bfull[0], np.round(bfull[1:], 3), 1 - res.var() / y.var()))
ac = [np.corrcoef(chg[:-k], chg[k:])[0, 1] for k in range(1, 8)]
print(f"ACF of daily changes lags 1..7: {np.round(ac, 3)}   (+-2/sqrt(n) = +-{2/math.sqrt(len(chg)):.3f})")

def score(name, f, ids, base):
    e = np.array([y[i] - f[i] for i in ids]); z = np.array([y[i] for i in ids])
    rm = math.sqrt((e ** 2).mean()); r0 = math.sqrt((z ** 2).mean())
    nz = z != 0
    sa = np.mean(np.sign(f_)[nz] == np.sign(z)[nz]) if (f_ := np.array([f[i] for i in ids])).any() else float("nan")
    return dict(n=len(ids), rmse=rm, rmse0=r0, r2=1 - (e ** 2).sum() / (z ** 2).sum(), sign=sa)

def paired(e1, e2):
    d = e1 ** 2 - e2 ** 2
    n = len(d); m = d.mean(); se = d.std(ddof=1) / math.sqrt(n)
    t = m / se
    p = 2 * (1 - stats.t.cdf(abs(t), n - 1))
    try:
        pw = stats.wilcoxon(d).pvalue
    except ValueError:
        pw = float("nan")
    return m, t, p, pw, int((d < 0).sum()), n

def block(title, ids, Lmap, tag):
    hdr(title)
    ids = [i for i in ids if D_use[i] in Lmap]
    L = np.zeros(N)
    for i in ids:
        L[i] = Lmap[D_use[i]]
    z = np.array([y[i] for i in ids])
    ea = np.array([y[i] - fa[i] for i in ids]); el = np.array([y[i] - L[i] for i in ids])
    print(f"common OOS days n={len(ids)}  {D_use[ids[0]]} .. {D_use[ids[-1]]}")
    sa = score("a", fa, ids, None); sl = score("ladder", L, ids, None)
    print(f"  zero-change : RMSE {sa['rmse0']:.3f}c")
    for nm, s in (("AR (a)", sa), (f"ladder {tag}", sl)):
        print(f"  {nm:<14}: RMSE {s['rmse']:.3f}c   R2 vs zero {s['r2']:+.3f}   sign acc {s['sign']:.3f} (nonzero days {int((z!=0).sum())}; base rate y<0 = {np.mean(z<0):.3f})")
    print(f"  R2 of AR vs ladder (1-SSE_a/SSE_L): {1-(ea**2).sum()/(el**2).sum():+.3f}")
    m, t, p, pw, nneg, n = paired(ea, el)
    print(f"  paired squared-error test AR minus ladder: mean {m:+.4f} c^2/day  t={t:+.2f}  p={p:.3f}  Wilcoxon p={pw:.3f}  AR better on {nneg}/{n} days")
    m, t, p, pw, nneg, n = paired(ea, np.array(z))
    print(f"  paired squared-error test AR minus zero  : mean {m:+.4f} c^2/day  t={t:+.2f}  p={p:.3f}  Wilcoxon p={pw:.3f}  AR better on {nneg}/{n} days")
    m, t, p, pw, nneg, n = paired(el, np.array(z))
    print(f"  paired squared-error test ladder minus zero: mean {m:+.4f} c^2/day  t={t:+.2f}  p={p:.3f}  Wilcoxon p={pw:.3f}  ladder better on {nneg}/{n} days")
    return ids, L, ea, el

ids13, L13a, ea13, el13 = block("RESULT 1: OOS vs ladder at 13:00Z on D-1 (same information set)", oos_idx, Lc13, "13Z")
idsc, Lca, eac, elc = block("RESULT 2: OOS vs ladder at close-1h (market 'ceiling', more information than the models have)", oos_idx, Lcc, "close-1h")
# robustness: 13Z baseline restricted to frames at or before 13:10Z (no extra market hour)
early = {d: v for d, v in Lc13.items() if OFF13[d] <= 600}
hdr("ROBUSTNESS 1: 13Z baseline only where the frame is at or before 13:10Z (summer-time / recorded frames; no extra market hour)")
ie = [i for i in oos_idx if D_use[i] in early]
if len(ie) >= 5:
    ee = np.array([y[i] - early[D_use[i]] for i in ie]); ea_ = np.array([y[i] - fa[i] for i in ie]); zz = np.array([y[i] for i in ie])
    print(f"n={len(ie)} OOS days: RMSE AR {math.sqrt((ea_**2).mean()):.3f}c, ladder {math.sqrt((ee**2).mean()):.3f}c, zero {math.sqrt((zz**2).mean()):.3f}c")
    m, t, p_, pw, nneg, n = paired(ea_, ee)
    print(f"paired squared-error AR minus ladder: mean {m:+.4f} c^2/day t={t:+.2f} p={p_:.3f} Wilcoxon p={pw:.3f}; AR better on {nneg}/{n}")
else:
    print(f"only {len(ie)} OOS days; not reported")

# AR on all OOS days (no ladder needed)
hdr("RESULT 3: AR (a) on ALL OOS days (no ladder required)")
sa = score("a", fa, oos_idx, None)
print(f"n={sa['n']}  AR RMSE {sa['rmse']:.3f}c  zero-change RMSE {sa['rmse0']:.3f}c  OOS R2 vs zero {sa['r2']:+.3f}  sign acc {sa['sign']:.3f}")
ez = np.array([y[i] for i in oos_idx]); eaa = np.array([y[i] - fa[i] for i in oos_idx])
m, t, p, pw, nneg, n = paired(eaa, ez)
print(f"paired AR minus zero: mean {m:+.4f} c^2/day t={t:+.2f} p={p:.3f} Wilcoxon p={pw:.3f}; AR better on {nneg}/{n}")

# ------------------------------------------------------------------------------------------ (b), (c)
hdr("MODELS (b) RBOB and (c) AR+RBOB: feasibility rule from the pre-declaration")
print(f"days with all five RBOB windows (1,3,5,7,10 d): {len(full)}; rule requires >= 30 for an OOS score -> "
      f"{'RUN' if len(full) >= 30 else 'NOT SCORED OUT OF SAMPLE (n far too small for a 50% walk-forward with 6 coefficients)'}")
if len(full) >= 30:
    print("(would run here)")
else:
    print("Descriptive only: correlation of y(D) with the RBOB log change over each window ending 13:00Z on D-1, on the days where it exists.")
    print("  (a 'pass-through' sign would be positive; r is Pearson; p two-sided; these are NOT forecasts and NOT out of sample)")
    for i, w in enumerate(WIN):
        ds = feas[w]
        if len(ds) < 4:
            print(f"  window {w:>2}d: n={len(ds)}  too few"); continue
        xs = np.array([RB[d][i] for d in ds]) * 100; ys = np.array([yy[d] for d in ds])
        r, p = stats.pearsonr(xs, ys)
        print(f"  window {w:>2}d: n={len(ds):>2} ({ds[0]}..{ds[-1]})  r={r:+.2f} p={p:.2f}   sd of RBOB move {xs.std(ddof=1):.2f}%")
    # lag evidence on the overlap: y(D) vs RBOB 1-day log change at several leads/lags, from the same candles
    print("  Lag scan on the overlap (y(D) vs RBOB 1-day log change ending 13:00Z of D-1-L; L=0 is the declared (b) window 1; others are descriptive, n small):")
    for L in range(0, 8):
        xs = []; ys = []
        for d in D_use:
            T = utc(d - dt.timedelta(1 + L), 13, 0)
            a, b = rbob_at(T), rbob_at(T - 86400)
            if a and b:
                xs.append(100 * math.log(a / b)); ys.append(yy[d])
        if len(xs) >= 5:
            r, p = stats.pearsonr(xs, ys)
            print(f"    L={L}: n={len(xs):>2} r={r:+.2f} p={p:.2f}")

# ------------------------------------------------------------------------------------------ day of week
hdr("DAY-OF-WEEK effect on the print change y(D) (weekday of the print date D; whole sample, descriptive)")
allD = cdates; allY = chg
excess = []
for j, d in enumerate(allD):
    lo, hi = max(0, j - 3), min(len(allD), j + 4)
    nb = [allY[k] for k in range(lo, hi) if k != j]
    excess.append(allY[j] - np.mean(nb))
excess = np.array(excess)
print(f"{'wd':<4}{'n':>4}{'mean y':>9}{'sd':>7}{'t(vs 0)':>9}{'mean excess':>13}{'t':>7}")
groups = []; groups_x = []
for w in range(7):
    ii = [j for j, d in enumerate(allD) if d.weekday() == w]
    g = allY[ii]; gx = excess[ii]
    groups.append(g); groups_x.append(gx)
    t0 = g.mean() / (g.std(ddof=1) / math.sqrt(len(g))); t1 = gx.mean() / (gx.std(ddof=1) / math.sqrt(len(gx)))
    print(f"{WD[w]:<4}{len(g):>4}{g.mean():>+9.3f}{g.std(ddof=1):>7.3f}{t0:>+9.2f}{gx.mean():>+13.3f}{t1:>+7.2f}")
F, pF = stats.f_oneway(*groups); H, pH = stats.kruskal(*groups)
Fx, pFx = stats.f_oneway(*groups_x); Hx, pHx = stats.kruskal(*groups_x)
print(f"raw y   : one-way ANOVA F={F:.2f} p={pF:.3f};  Kruskal-Wallis H={H:.2f} p={pH:.3f}")
print(f"excess y: one-way ANOVA F={Fx:.2f} p={pFx:.3f};  Kruskal-Wallis H={Hx:.2f} p={pHx:.3f}   (excess = y minus mean of the other days within +-3; uses future days: DESCRIPTIVE ONLY)")
hol = {dt.date(2026, 9, 7): "Labor Day", dt.date(2026, 10, 12): "Columbus Day", dt.date(2026, 11, 11): "Veterans Day",
       dt.date(2026, 11, 26): "Thanksgiving", dt.date(2026, 12, 25): "Christmas"}
print("holiday print dates (US federal, in sample): y and excess")
for d, nm in hol.items():
    if d in allD:
        j = allD.index(d); print(f"  {d} {WD[d.weekday()]} {nm:<13} y {allY[j]:+.2f}c  excess {excess[j]:+.2f}c")
    nx = d + dt.timedelta(1)
    if nx in allD and nx not in hol:
        j = allD.index(nx); print(f"  {nx} {WD[nx.weekday()]} day after {nm:<13} y {allY[j]:+.2f}c  excess {excess[j]:+.2f}c")
hj = [allD.index(d) for d in hol if d in allD]
print(f"holiday days pooled n={len(hj)}: mean excess {excess[hj].mean():+.3f}c (sd {excess[hj].std(ddof=1):.3f}); all other days mean excess {np.delete(excess, hj).mean():+.3f}c")

# Sun+Mon dummy nested F test on AR(5), in sample
dow = np.array([d.weekday() for d in D_use])
Z = np.column_stack([(dow == 6).astype(float), (dow == 0).astype(float)])
X0 = np.column_stack([np.ones(N), lagX]); X1 = np.column_stack([X0, Z])
def rss(X):
    b, *_ = np.linalg.lstsq(X, y, rcond=None); r = y - X @ b; return float(r @ r), b
r0, _ = rss(X0); r1, b1 = rss(X1)
df2 = N - X1.shape[1]; Fd = ((r0 - r1) / 2) / (r1 / df2); pd_ = 1 - stats.f.cdf(Fd, 2, df2)
print(f"in-sample nested F-test, Sunday+Monday dummies added to AR(5) (n={N}): F(2,{df2})={Fd:.2f} p={pd_:.3f}; "
      f"Sun coef {b1[-2]:+.3f}c, Mon coef {b1[-1]:+.3f}c;  R2 gain {1-r1/ ((y-y.mean())@(y-y.mean())) - (1-r0/((y-y.mean())@(y-y.mean()))):+.4f}")
print("Diagnostic only; 7 weekdays x several tests = multiple comparisons, read p-values accordingly.")

# ladder error by weekday (descriptive; is the day-ahead ladder biased by weekday?)
hdr("Ladder 13:00Z error (actual - ladder) by weekday of D: descriptive")
for w in range(7):
    ee = [yy[d] - Lc13[d] for d in Lc13 if d.weekday() == w]
    if len(ee) >= 3:
        print(f"  {WD[w]}: n={len(ee):>2} mean {np.mean(ee):+.3f}c  sd {np.std(ee, ddof=1):.3f}c")

# ------------------------------------------------------------------------------------------ wall arithmetic
hdr("WALL ARITHMETIC: would any gain survive the 2.1-2.8c taker wall on near-money rungs?")
OUT = panel.outcomes(DATA)
SLOPE = {}
for nm, SL, SLp, ids, ea_, el_, FRM, LL in (("13Z", SL13, SL13_pair, ids13, ea13, el13, FRM13, L13a),
                                           ("close-1h", SLc, SLc_pair, idsc, eac, elc, FRMc, Lca)):
    s_reg = np.array([SL[D_use[i]] for i in ids]); s_pair = np.array([SLp[D_use[i]] for i in ids])
    print(f"\nladder {nm}: local slope dP/d(cent of print) at the median: crossing-pair median {np.median(s_pair):.3f} "
          f"(IQR {np.percentile(s_pair,25):.3f}-{np.percentile(s_pair,75):.3f}); regression over rungs within +-1c median {np.median(s_reg):.3f}  (n={len(s_pair)})")
    sm = float(np.median(s_pair))          # the steeper estimate: the one most favourable to a model
    SLOPE[nm] = sm
    rmse_a = math.sqrt((ea_ ** 2).mean()); rmse_l = math.sqrt((el_ ** 2).mean())
    gain = rmse_l - rmse_a
    print(f"  measured RMSE: AR {rmse_a:.3f}c, ladder {rmse_l:.3f}c => AR gain over ladder {gain:+.3f}c of print (negative = AR worse)")
    for w in WALL:
        print(f"  wall {w:.1f}c per contract needs a centre shift of {w:.1f}/(100 x {sm:.3f}) = {w/(100*sm):.3f}c of print to break even")
    print(f"  edge bound from the measured gain: 100 x {sm:.3f} x ({gain:+.3f}) = {100*sm*gain:+.1f}c per contract before the wall -> "
          f"{'ABOVE' if 100*sm*gain > WALL[0] else 'BELOW (nothing to net the wall from)'} the 2.1c wall")
    gap = np.array([fa[i] - LL[i] for i in ids]); ee = np.array(el_)
    lam = float((gap @ ee) / (gap @ gap)); resid = ee - lam * gap
    se = math.sqrt(float((gap ** 2 * resid ** 2).sum()) / float((gap @ gap)) ** 2)   # HC0
    lam_ind = float(ee.var() / (ee.var() + np.var(np.array([y[i] - fa[i] for i in ids]))))
    mse_red = 1 - float(((ee - lam * gap) ** 2).mean() / (ee ** 2).mean())
    print(f"  forecast-combination check y-L = lambda (AR-L) + u (lambda fitted on these same OOS days, so in sample):")
    print(f"    lambda={lam:+.3f} (HC0 se {se:.3f}, t={lam/se:+.2f}).  Benchmark: two independent unbiased forecasts with these error variances "
          f"would get lambda = var(e_L)/(var(e_L)+var(e_AR)) = {lam_ind:.3f} - i.e. lambda is what ANY noisy unbiased forecast earns.")
    print(f"    in-sample MSE reduction of the ladder from adding lambda x gap: {100*mse_red:.1f}%  (RMSE {rmse_l:.3f} -> {math.sqrt(((ee-lam*gap)**2).mean()):.3f}c)")
    print(f"    mean |gap| {np.mean(abs(gap)):.3f}c, 90th pct {np.percentile(abs(gap),90):.3f}c; implied shift lambda x mean|gap| = {lam*np.mean(abs(gap)):.4f}c "
          f"-> {100*sm*lam*np.mean(abs(gap)):+.2f}c per contract at mean |gap|, {100*sm*lam*np.percentile(abs(gap),90):+.2f}c at the 90th pct  (wall 2.1-2.8c)")

    # direct measurement: trade the AR direction at the mid of near-money rungs, settle on the real result
    day_edge = []
    for i in ids:
        d = D_use[i]
        if d not in FRM:
            continue
        ev, f = FRM[d]
        g = fa[i] - LL[i]
        if g == 0:
            continue
        ee_ = []
        for st, (yb, ya, _t) in f[1].items():
            if yb is None or ya is None or ya - yb > 0.05 + 1e-9:
                continue
            mid = 0.5 * (yb + ya)
            if not 0.2 <= mid <= 0.8:
                continue
            o = OUT.get(f"{ev}-{st:.4f}")
            if not o:
                continue
            ee_.append(100 * ((o[0] - mid) if g > 0 else (mid - o[0])))
        if ee_:
            day_edge.append(np.mean(ee_))
    if len(day_edge) >= 5:
        de = np.array(day_edge)
        print(f"  DIRECT check (diagnostic; rule = sign of AR-ladder gap, no fitted parameter): buy YES if AR>ladder else sell, at the MID of two-sided rungs with mid 0.2-0.8, "
              f"settled on the real result; day-averaged (nested rungs are one bet): n={len(de)} days, mean {de.mean():+.2f}c per contract GROSS of fee and spread "
              f"(se {de.std(ddof=1)/math.sqrt(len(de)):.2f}, t={de.mean()/(de.std(ddof=1)/math.sqrt(len(de))):+.2f}); wall 2.1-2.8c -> net {de.mean()-WALL[1]:+.2f} to {de.mean()-WALL[0]:+.2f}c")
    else:
        print(f"  DIRECT check: only {len(day_edge)} days with a two-sided near-money rung; not reported")

hdr("DONE. Variants scored: (a) AR(<=5, BIC) only.  (b) RBOB and (c) AR+RBOB were pre-declared and not scored OOS (feasibility rule).")
