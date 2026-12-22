"""RATIOMR-603 step 3: robustness of the one candidate (ALUMINUM/COPPER) and the 5-day expectation.
Read-only. Run from the repo root:  python3 -I research/notes/ratiomr_603_alcu_robust.py"""
import math, os, sys, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ratiomr_603_common import *

rng = np.random.default_rng(60301)
cand, bars, tape, cfg = load()
closes = {t: hourly_close(cand, t) for t in TICKERS}
F = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%a %m-%d %H:%M")
AL, CU = "KXALUMINUMPERP", "KXCOPPERPERP"
g = common_grid(closes, [AL, CU])
la = np.log([closes[AL][k] for k in g]); lc = np.log([closes[CU][k] for k in g])
x = la - lc
m = np.diff(g) == 3600
print("=== 1. series: Aluminum/Copper log price ratio, %d hourly rows %s -> %s, %d consecutive steps, %d gaps" % (len(g), F(g[0]), F(g[-1]), m.sum(), (~m).sum()))
print("ratio (price per contract) first %.4f last %.4f min %.4f max %.4f; log-ratio sd %.0f bps" % (math.exp(x[0]), math.exp(x[-1]), math.exp(x.min()), math.exp(x.max()), x.std() * 1e4))
for t in (AL, CU):
    c = np.array([closes[t][k] for k in g]); print("%s share of hourly steps with an unchanged close: %.3f" % (SHORT[t], float((np.diff(c) == 0).mean())))

u, y = x[:-1][m], np.diff(x)[m]
a, b, t, se, sres = ar1_pairs(u, y)
print("\nbase AR(1): b %.4f t %.2f hl %.1f h, sd_eq %.0f bps, 1h step sd %.0f bps" % (b, t, halflife(b), sres / math.sqrt(1 - (1 + b) ** 2) * 1e4, y.std() * 1e4))

print("\n=== 2. robustness")
# winsorised steps
for k in (3.0, 4.0):
    mad = np.median(np.abs(y - np.median(y))) * 1.4826
    yw = np.clip(y, -k * mad, k * mad)
    print("steps winsorised at %.0f robust sd (%d clipped): t on levels rebuilt from clipped steps = " % (k, int((np.abs(y) > k * mad).sum())), end="")
    xs = np.concatenate([[x[0]], x[0] + np.cumsum(yw)])
    print("%.2f  b %.4f" % (ar1_pairs(xs[:-1], np.diff(xs))[2], ar1_pairs(xs[:-1], np.diff(xs))[1]))
# by calendar week and leave-one-day-out
days = ((g[:-1] // 86400)[m]).astype(int)
wk = (days + 3) // 7
print("by ISO-ish week: " + "; ".join("wk%d n=%d b=%.3f t=%.2f" % (w, (wk == w).sum(), ar1_pairs(u[wk == w], y[wk == w])[1], ar1_pairs(u[wk == w], y[wk == w])[2]) for w in sorted(set(wk)) if (wk == w).sum() > 50))
ts_ = []
for d in sorted(set(days)):
    k = days != d
    ts_.append(ar1_pairs(u[k], y[k])[2])
print("leave-one-day-out t: min %.2f max %.2f over %d days (base %.2f)" % (min(ts_), max(ts_), len(ts_), t))
# lead-lag of hourly returns
ra = np.diff(la)[m]; rc = np.diff(lc)[m]
print("hourly return correlation (consecutive steps only): lag0 corr(Al,Cu) %.3f" % np.corrcoef(ra, rc)[0, 1])
n_ = len(ra)
for L in (1, 2, 3):
    print("  corr(Al_t, Cu_t-%d) %.3f   corr(Cu_t, Al_t-%d) %.3f   (band +-%.3f)" % (L, np.corrcoef(ra[L:], rc[:-L])[0, 1], L, np.corrcoef(rc[L:], ra[:-L])[0, 1], 1.96 / math.sqrt(n_)))
# who corrects? regress next-hour leg returns on the deviation from the in-sample mean (descriptive: in-sample mean)
dev = (u - u.mean())
for nm, r in (("Al", ra), ("Cu", rc)):
    bb = np.polyfit(dev, r, 1)[0]
    print("  next-hour %s return on current ratio deviation: slope %.4f (Al leg gets the + sign if Al reverts toward Cu)" % (nm, bb))
print("  ratio-step slope = slopeAl - slopeCu = %.4f (equals AR(1) b %.4f)" % (np.polyfit(dev, ra, 1)[0] - np.polyfit(dev, rc, 1)[0], b))

print("\n=== 3. independent short samples (NOT a confirmation: 2.2 days, one session)")
ba = {int(r[0]): r for r in bars[AL]}; bc = {int(r[0]): r for r in bars[CU]}
kk = sorted(set(ba) & set(bc))
kk = [k for k in kk if ba[k][4] == 1 and bc[k][4] == 1 and ba[k][1] and bc[k][1]]
xb = np.array([math.log(ba[k][1] / bc[k][1]) for k in kk]); tb = np.array(kk)
mm = np.diff(tb) == 1800
ub, yb = xb[:-1][mm], np.diff(xb)[mm]
r = ar1_pairs(ub, yb)
print("30-min engine bars, both open: %d bars, %d consecutive 30-min steps: b %.3f t %.2f hl %.1f bars (= %.1f h)" % (len(kk), mm.sum(), r[1], r[2], halflife(r[1]), halflife(r[1]) / 2))
tp_a = {int(r_[0]): r_ for r_ in tape[AL]}; tp_c = {int(r_[0]): r_ for r_ in tape[CU]}
kt = sorted(set(tp_a) & set(tp_c))
xt = np.array([math.log(((tp_a[k][1] + tp_a[k][2]) / 2) / ((tp_c[k][1] + tp_c[k][2]) / 2)) for k in kt if tp_a[k][1] and tp_a[k][2] and tp_c[k][1] and tp_c[k][2]])
print("2-min tape (24 h, %d joint points): ratio range %.0f bps, sd %.0f bps (b not estimated: irregular 2-min grid; bid/ask-bounce dominates)" % (len(xt), (xt.max() - xt.min()) * 1e4, xt.std() * 1e4))

print("\n=== 4. where is the ratio NOW (what a bot seated at the next slow tick would see)")
# hourly candles stitched with the engine's own on-the-hour bar mids (exactly what perp_hist(res='hourly') returns)
def hist(t):
    out = {int(r[0]): float(r[4]) for r in cand["candles"][t] if r[4] is not None}
    last = max(out)
    for r in bars[t]:
        if r[0] > last + 3500 and int(r[0]) % 3600 == 0 and r[1] is not None:
            out[int(r[0])] = float(r[1])
    return out
ha, hc = hist(AL), hist(CU)
gg = np.array(sorted(set(ha) & set(hc)))
xx = np.log([ha[k] for k in gg]) - np.log([hc[k] for k in gg])
mm2 = np.diff(gg) == 3600
a2, b2, t2, se2, s2 = ar1_pairs(xx[:-1][mm2], np.diff(xx)[mm2])
mu2 = -a2 / b2; sd2 = s2 / math.sqrt(1 - (1 + b2) ** 2)
print("history seen by a bot: %d hourly rows, last %s; fit b %.4f t %.2f hl %.1f h mu %.4f sd_eq %.0f bps" % (len(gg), F(gg[-1]), b2, t2, halflife(b2), mu2, sd2 * 1e4))
print("last 6 rows z: " + ", ".join("%s %.2f" % (F(gg[i])[4:], (xx[i] - mu2) / sd2) for i in range(len(gg) - 6, len(gg))))
tl = tape[AL][-1], tape[CU][-1]
xl = math.log(((tl[0][1] + tl[0][2]) / 2) / ((tl[1][1] + tl[1][2]) / 2))
print("latest 2-min tape point %s: z %.2f (tape mid ratio vs same fit); |z|=2 needs ratio move of %.0f bps" % (F(tl[0][0]), (xl - mu2) / sd2, (2 - abs((xl - mu2) / sd2)) * sd2 * 1e4))

print("\n=== 5. the confirmation test: how many NEW hourly steps are needed")
phi_true = {"hl 10.6 h (the fitted value)": math.exp(-math.log(2) / 10.6), "hl 20 h": math.exp(-math.log(2) / 20), "hl 48 h": math.exp(-math.log(2) / 48)}
nsim = 4000
for n in (60, 120, 240, 360):
    # critical value: iid-RW null, same OLS
    e = rng.normal(0, 1, (nsim, n)); X = np.concatenate([np.zeros((nsim, 1)), np.cumsum(e, 1)], 1)
    c = np.quantile(ar1_batch(X)[2], 0.05)
    line = []
    for lab, phi in phi_true.items():
        sd_st = 1 / math.sqrt(1 - phi * phi)
        X = np.empty((nsim, n + 1)); X[:, 0] = rng.normal(0, sd_st, nsim); ee = rng.normal(0, 1, (nsim, n))
        for k in range(n):
            X[:, k + 1] = phi * X[:, k] + ee[:, k]
        line.append("%s: %.2f" % (lab, (ar1_batch(X)[2] < c).mean()))
    print("n=%3d new consecutive hourly steps: 5%% critical t (RW, iid) %.2f; power  %s" % (n, c, " | ".join(line)))

print("\n=== 6. entries expected in the first 5 days after a seat at 2026-12-22 ~04:00Z")
# tradable hours: Tue 12-22 04:00 -> Fri 12-25 16:00 (no entries Fri 16:00-Sun) = 84 h; the idle clock (born+5d) ends Sun 12-27 04:00
hrs = (dt.datetime(2026, 12, 25, 16, tzinfo=dt.UTC) - dt.datetime(2026, 12, 22, 4, tzinfo=dt.UTC)).total_seconds() / 3600
print("tradable entry hours before Fri 12-25 16:00Z: %.0f" % hrs)
# (a) historical rate from the walk-forward replay: 3 closed + 1 open Al/Cu entries over 586 OOS hours (ratiomr_603_replay.out.txt)
rate = 4 / 586.0
print("(a) replay entry rate 4 entries / 586 OOS hours = %.4f per h -> expected %.2f entries in %.0f h; Poisson P(>=1) = %.2f, P(>=2) = %.2f" % (rate, rate * hrs, hrs, 1 - math.exp(-rate * hrs), 1 - math.exp(-rate * hrs) * (1 + rate * hrs)))
# (b) best case: true OU with the fitted parameters, perfect knowledge of mu/sd, start at z_now, count |z|>=2 up-crossings in 84 h with a flat book (state machine incl. exit at 0.4 and 3 hl time stop)
phi = 1 + b2; z0 = (xx[-1] - mu2) / sd2
res = []
for _ in range(20000):
    z = z0; pos = 0; ent = 0; held = 0.0
    for h in range(int(hrs)):
        z = phi * z + math.sqrt(1 - phi * phi) * rng.normal()
        if pos == 0 and abs(z) >= 2.0:
            pos = 1 if z < 0 else -1; ent += 1; held = 0.0
        elif pos != 0:
            held += 1
            if pos * z >= -0.4 or held >= 3 * halflife(b2):
                pos = 0
    res.append(ent)
res = np.array(res)
print("(b) OU simulation with the fitted parameters known exactly, start z %.2f: mean entries %.2f, P(>=1) %.2f, P(>=2) %.2f (an upper bound: the real bot also estimates mu/sd and the t>=-1 screen)" % (z0, res.mean(), (res >= 1).mean(), (res >= 2).mean()))
print("expected round trips completed by the idle date: roughly the same as entries minus those still open at Fri 20:00 (weekend flat); mean hold in the replay was 16.7 h")
