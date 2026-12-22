"""RATIOMR-604 step 2: how much of the gold/silver ratio's stretch actually reverts over the horizons a held-to-close
daily-ladder rung would cover (6, 12, 18 h), walk-forward, one hypothesis (gold/silver), and the cost it must beat.

Everything here is fixed BEFORE looking: window 240 open hours (P6-04's live-equivalent), z = (x_t - mean)/sd of the
trailing window that ENDS AT t (the current candle close is public at t), entries only in open hours (not Fri 16:00 UTC
to Sun 23:00), thresholds |z| >= 1.5 and 2.0, horizons 6/12/18 h, outcome = signed ratio move toward the trailing
mean from t to t+h on the hourly grid (needs all h hours to be open, consecutive).  Significance by circularly
shifting the z-series by whole days (keeps its autocorrelation; 28 shifts) and by day-cluster bootstrap.
Read-only on data/, numpy only.   Run from the repo root:  python3 -I research/notes/ratiomr_604_walkforward.py
"""
import json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
rng = np.random.default_rng(6040)

def hc(t):
    return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
G, S, CU = hc("KXGOLDPERP"), hc("KXSILVERPERP"), hc("KXCOPPERPERP")
ks = np.array(sorted(set(G) & set(S)))
g = np.array([G[k] for k in ks]) * 1e3; s = np.array([S[k] for k in ks]) * 10
x = np.log(g / s)
dow = ((ks // 86400) + 3) % 7; hr = (ks % 86400) // 3600
closed = ((dow == 4) & (hr >= 22)) | (dow == 5) | ((dow == 6) & (hr < 23))      # Fri 22:00 -> Sun 23:00 (perp closed book, flat candles)
entry_ok = ~(((dow == 4) & (hr >= 16)) | (dow == 5) | (dow == 6))
N = len(ks)
print("gold/silver hourly candles: %d rows, %s -> %s; closed-book hours %d; ratio now %.2f; 1-h step sd %.1f bps (open steps)" % (
    N, dt.datetime.fromtimestamp(ks[0], dt.UTC).strftime("%m-%d %H:%M"), dt.datetime.fromtimestamp(ks[-1], dt.UTC).strftime("%m-%d %H:%M"),
    closed.sum(), math.exp(x[-1]), np.diff(x)[~closed[1:] & ~closed[:-1]].std() * 1e4))

W = 240
z = np.full(N, np.nan); sdw = np.full(N, np.nan)
for t in range(N):
    if closed[t]:
        continue
    idx = np.where(~closed[: t + 1])[0][-W:]
    if len(idx) < 120:
        continue
    w = x[idx]
    sdw[t] = w.std(); z[t] = (x[t] - w.mean()) / w.std()
print("z computed on %d open hours; |z|>=1.5 on %d hours (%.1f%%), |z|>=2 on %d hours; max |z| %.2f" % (
    np.isfinite(z).sum(), (np.abs(z) >= 1.5).sum(), 100 * (np.abs(z) >= 1.5).sum() / np.isfinite(z).sum(), (np.abs(z) >= 2).sum(), np.nanmax(np.abs(z))))
print("mean trailing-window sd of the log ratio: %.1f bps (OU stationary sd in P6-02 funnel: 154 bps)" % (np.nanmean(sdw) * 1e4))

LAG = 0      # hours between the signal candle and the fill; section E reruns with LAG = 1 (a bot sees the candle at its close and fills on the next 30-min tick)

def fwd(t, h):
    t0 = t + LAG
    if t0 + h >= N or closed[t:t0 + h + 1].any():
        return np.nan
    if ks[t0 + h] - ks[t] != 3600 * (h + LAG):
        return np.nan
    return x[t0 + h] - x[t0]

def stats(zz, thr, h, shift=0):
    zs = np.roll(zz, shift)
    vals, days = [], []
    last_day = None
    for t in range(N):
        if not (np.isfinite(zs[t]) and abs(zs[t]) >= thr and entry_ok[t]):
            continue
        d = fwd(t, h)
        if not np.isfinite(d):
            continue
        vals.append(-np.sign(zs[t]) * d * 1e4)
        days.append(int(ks[t] // 86400))
    return np.array(vals), np.array(days)

print("\n=== A. signed reversion of the log ratio (bps, + = moved back toward the trailing mean) after |z| >= thr; ALL qualifying hours (overlapping) and day-cluster mean")
print("%-5s %-4s %6s %6s | %10s %9s %9s | %10s | circular-shift p (mean >= observed)" % ("thr", "h", "hours", "days", "mean bps", "median", "frac>0", "day-mean"))
res = {}
for thr in (1.5, 2.0):
    for h in (6, 12, 18):
        v, d = stats(z, thr, h)
        if len(v) == 0:
            print("%-5.1f %-4d %6d" % (thr, h, 0)); continue
        dm = np.array([v[d == u].mean() for u in np.unique(d)])
        null = []
        for k in range(1, 29):
            vv, _ = stats(z, thr, h, shift=24 * k)
            if len(vv):
                null.append(vv.mean())
        null = np.array(null)
        p = (np.sum(null >= v.mean()) + 1) / (len(null) + 1)
        res[(thr, h)] = (v, d)
        print("%-5.1f %-4d %6d %6d | %10.1f %9.1f %9.2f | %10.1f | p %.2f (null mean %.1f, n shifts %d)" % (thr, h, len(v), len(np.unique(d)), v.mean(), np.median(v), (v > 0).mean(), dm.mean(), p, null.mean() if len(null) else float("nan"), len(null)))

print("\n=== B. what the in-sample OU said it should have been (b = -0.0145 per hour from the P6-02 funnel; shade = x_dev * (1 - exp(b*h)))")
for thr in (1.5, 2.0):
    for h in (6, 12, 18):
        if (thr, h) not in res:
            continue
        v, d = res[(thr, h)]
        # mean stretch at entry in bps: mean |z| * window sd over the same hours
        zz = []
        for t in range(N):
            if np.isfinite(z[t]) and abs(z[t]) >= thr and entry_ok[t] and np.isfinite(fwd(t, h)):
                zz.append(abs(z[t]) * sdw[t] * 1e4)
        pred = np.mean(zz) * (1 - math.exp(-0.0145 * h))
        print("thr %.1f h %2d: mean stretch %.0f bps -> OU predicts %.1f bps reversion; walk-forward realised %.1f bps (ratio %.2f)" % (thr, h, np.mean(zz), pred, v.mean(), v.mean() / pred))

print("\n=== C. day-cluster bootstrap CI of the mean reversion (2,000 resamples of days)")
for key in sorted(res):
    v, d = res[key]
    ud = np.unique(d)
    dm = [v[d == u] for u in ud]
    bs = []
    for _ in range(2000):
        pick = rng.integers(0, len(ud), len(ud))
        bs.append(np.concatenate([dm[i] for i in pick]).mean())
    print("thr %.1f h %2d: mean %.1f bps, 95%% CI [%.1f, %.1f], independent days %d" % (key[0], key[1], v.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(ud)))

print("\n=== D. episodes (consecutive qualifying hours merged, first hour of each) at |z| >= 2.0, and the 12 h outcome")
ep = []
prev = -10
for t in range(N):
    if np.isfinite(z[t]) and abs(z[t]) >= 2.0 and entry_ok[t]:
        if t - prev > 24:
            ep.append(t)
        prev = t
for t in ep:
    print("  %s  z %+5.2f  ratio %.2f  fwd6 %s  fwd12 %s  fwd18 %s (bps, + = reverted)" % (
        dt.datetime.fromtimestamp(ks[t], dt.UTC).strftime("%a %m-%d %H:%M"), z[t], math.exp(x[t]),
        *[("%+6.1f" % (-np.sign(z[t]) * fwd(t, h) * 1e4)) if np.isfinite(fwd(t, h)) else "   n/a" for h in (6, 12, 18)]))
print("episodes: %d" % len(ep))
print("the latest open hour: %s z %+.2f ratio %.2f" % (dt.datetime.fromtimestamp(ks[-1], dt.UTC).strftime("%a %m-%d %H:%M"), z[-1], math.exp(x[-1])))


print("\n=== E. SAME TABLE WITH A ONE-HOUR FILL LAG (the conservative number; this is the one a bot can get). Columns as in A.")
LAG = 1
print("%-5s %-4s %6s %6s | %10s %9s %9s | %10s | circular-shift p (null mean)" % ("thr", "h", "hours", "days", "mean bps", "median", "frac>0", "day-mean"))
res1 = {}
for thr in (1.5, 2.0):
    for h in (6, 12, 18):
        v, d = stats(z, thr, h)
        if len(v) == 0:
            continue
        dm = np.array([v[d == u].mean() for u in np.unique(d)])
        null = np.array([stats(z, thr, h, shift=24 * k)[0].mean() for k in range(1, 29) if len(stats(z, thr, h, shift=24 * k)[0])])
        p = (np.sum(null >= v.mean()) + 1) / (len(null) + 1)
        ud = np.unique(d)
        parts = [v[d == u] for u in ud]
        bs = [np.concatenate([parts[i] for i in rng.integers(0, len(ud), len(ud))]).mean() for _ in range(2000)]
        res1[(thr, h)] = (v.mean(), null.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(ud))
        print("%-5.1f %-4d %6d %6d | %10.1f %9.1f %9.2f | %10.1f | p %.2f (null mean %.1f); day-cluster 95%% CI [%.1f, %.1f]" % (thr, h, len(v), len(ud), v.mean(), np.median(v), (v > 0).mean(), dm.mean(), p, null.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)))
