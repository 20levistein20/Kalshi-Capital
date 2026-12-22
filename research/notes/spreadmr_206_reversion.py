"""SPREADMR-206 step 2: Brent-WTI perp spread, hourly candles: (a) OU/ADF with a Hampel jump filter, first vs second half,
(b) walk-forward reversion from an entry hour (04-16Z Mon-Thu) to the daily-ladder settle times (WTI 19:30Z, Brent 22:00Z), day-clustered.
Read-only on data/cache/perp_candles.json.   python3 -I research/notes/spreadmr_206_reversion.py
Candle row = [start_ts, o, h, l, c, vol]; price at wall-clock T = close of the candle starting T-1h.  $/bbl = price/0.01.
"""
import json, os, math, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
C = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
rng = np.random.default_rng(206)
H = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
B = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXBRENTFUTURE"] if r[5] > 0}   # key = wall-clock time of the close
W = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXWTIFUTURE"] if r[5] > 0}
ts = sorted(set(B) & set(W))
print("joint hourly closes: %d, first %s last %s" % (len(ts), H(ts[0]).strftime("%m-%d %H:%M"), H(ts[-1]).strftime("%m-%d %H:%M")))
S = {t: B[t] - W[t] for t in ts}
# Hampel filter: |S - rolling median(+-3 obs)| > 6 * 1.4826 * MAD  (floor 0.15 $) -> bad print, dropped
vals = np.array([S[t] for t in ts]); bad = np.zeros(len(ts), bool)
for i in range(len(ts)):
    w = vals[max(0, i - 3): i + 4]; m = np.median(w); mad = np.median(np.abs(w - m)) * 1.4826
    if abs(vals[i] - m) > max(6 * mad, 0.9): bad[i] = True
print("Hampel-dropped bars:", [(H(ts[i]).strftime("%m-%d %H:%M"), round(vals[i], 2)) for i in np.where(bad)[0]])
ts2 = [t for t, b in zip(ts, bad) if not b]; S2 = {t: S[t] for t in ts2}
print("clean bars %d ; mean %.2f sd %.2f" % (len(ts2), np.mean(list(S2.values())), np.std(list(S2.values()))))

def ar1(series_ts):
    x, y = [], []
    for a, b in zip(series_ts[:-1], series_ts[1:]):
        if b - a == 3600: x.append(S2[a]); y.append(S2[b] - S2[a])
    x, y = np.array(x), np.array(y); n = len(x)
    X = np.c_[np.ones(n), x]; beta = np.linalg.lstsq(X, y, rcond=None)[0]; res = y - X @ beta
    s2 = res @ res / (n - 2); se = math.sqrt(s2 * np.linalg.inv(X.T @ X)[1, 1]); b = beta[1]
    hl = math.log(2) / -math.log(1 + b) if -1 < b < 0 else float("inf")
    sd = math.sqrt(s2 / (1 - (1 + b) ** 2)) if -1 < b < 0 else float("nan")
    return n, b, b / se, hl, sd, x, y, res
def wild_p(x, y, t_obs, B_=3000):
    # H0 unit root on the spread: random-sign the steps, rebuild the level, recompute t
    n = len(y); cnt = 0
    for _ in range(B_):
        dy = y * rng.choice([-1, 1], n); lv = np.concatenate([[0], np.cumsum(dy)])[:-1]
        X = np.c_[np.ones(n), lv]; be = np.linalg.lstsq(X, dy, rcond=None)[0]; r = dy - X @ be
        se = math.sqrt(r @ r / (n - 2) * np.linalg.inv(X.T @ X)[1, 1]); cnt += (be[1] / se) <= t_obs
    return cnt / B_
print("\n== (a) AR(1) on consecutive clean hourly steps (dS = a + b S)")
mid = ts2[len(ts2) // 2]
for name, sub in (("full", ts2), ("first half", [t for t in ts2 if t < mid]), ("second half", [t for t in ts2 if t >= mid])):
    n, b, t, hl, sd, x, y, _ = ar1(sub)
    print("%-11s n=%3d b=%+.3f t=%+.2f half-life %5.1f h  stat.sd $%.2f (%.0f bps of $86)  wild-bootstrap p(unit root) %.3f" % (name, n, b, t, hl, sd, sd / 86 * 1e4, wild_p(x, y, t)))

print("\n== (b) walk-forward: entry hour T in 04..16 UTC Mon-Thu, z vs trailing %d clean obs, exit at settle times" % 120)
def price_at(D, t):  # last close at or before t within 90 min
    for k in (0, 1):
        if t - 3600 * k in D: return D[t - 3600 * k]
    return None
def settle_spread(day):
    base = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.UTC).timestamp())
    b22 = B.get(base + 22 * 3600); w1930 = None
    w19, w20 = W.get(base + 19 * 3600), W.get(base + 20 * 3600)
    if w19 is not None and w20 is not None: w1930 = 0.5 * (w19 + w20)
    return (b22 - w1930) if (b22 is not None and w1930 is not None) else None
def run(zin, win=120, h0=4, h1=16, bad_hours=()):
    out = []
    for i, T in enumerate(ts2):
        d = H(T)
        if d.weekday() > 3 or not (h0 <= d.hour <= h1) or d.minute: continue
        if i < win: continue
        tr = [S2[u] for u in ts2[i - win:i]]; m, s = np.mean(tr), np.std(tr, ddof=1)
        z = (S2[T] - m) / s
        if abs(z) < zin: continue
        X = settle_spread(d.date())
        if X is None: continue
        g = -np.sign(z) * (X - S2[T])       # $/bbl P&L per bbl of spread if we bet on reversion
        out.append((T, d.date().isoformat(), z, g, S2[T] - m, s))
    return out
def summarize(tr, label):
    if not tr: print(label, "no trades"); return
    # one entry per day (first signal of the day) to avoid overlapping entries
    seen, first = set(), []
    for r in tr:
        if r[1] not in seen: seen.add(r[1]); first.append(r)
    g = np.array([r[3] for r in first]); dev = np.array([abs(r[4]) for r in first])
    allg = np.array([r[3] for r in tr]); days = sorted({r[1] for r in tr})
    # day-cluster bootstrap on all signals
    byd = {d: [r[3] for r in tr if r[1] == d] for d in days}
    bm = [np.mean(np.concatenate([byd[d] for d in rng.choice(days, len(days))])) for _ in range(4000)]
    print("%-24s signals %3d, days %2d | first-signal-per-day: n %2d mean gross $%.3f/bbl (dev at entry $%.2f, sd $%.2f, wins %d) | all signals day-cluster mean $%.3f [95%% %.3f, %.3f]" % (
        label, len(tr), len(days), len(g), g.mean(), dev.mean(), g.std(ddof=1) if len(g) > 1 else float('nan'), int((g > 0).sum()), allg.mean(), np.percentile(bm, 2.5), np.percentile(bm, 97.5)))
    return g, allg
res = {}
for zin in (1.0, 1.5, 2.0):
    tr = run(zin); res[zin] = tr
    summarize(tr, "z_in %.1f all" % zin)
    days = sorted({r[1] for r in tr}); half = days[len(days) // 2] if days else None
    summarize([r for r in tr if half and r[1] < half], "  first half days")
    summarize([r for r in tr if half and r[1] >= half], "  second half days")
# cost walls in $/bbl of the spread: perp = 4 fills x 12 bps on ~$84 leg + spreads (tape medians 2.79 + 1.23 bps half-spread x2 round trip)
leg = 84.0; wall_perp = 4 * 12e-4 * leg + 2 * (2.79e-4 + 1.23e-4) * leg
print("\nperp wall: 4 fills x 12 bps x $%.0f + 2 x (2.79+1.23) bps half spreads = $%.3f/bbl (%.1f bps of one leg's notional)" % (leg, wall_perp, wall_perp / leg * 1e4))
# placebo: same rule, random day shifts of the outcome (outcome from the day k trading days away)
def placebo(zin, shift):
    tr = run(zin); out = []
    for r in tr:
        d = dt.date.fromisoformat(r[1]) + dt.timedelta(days=shift)
        X = settle_spread(d)
        if X is not None: out.append(-np.sign(r[2]) * (X - S2[r[0]]))
    return np.array(out)
for zin in (1.5,):
    obs = np.mean([r[3] for r in run(zin)])
    pl = [np.mean(placebo(zin, k)) for k in (1, 2, 3, 4, 5, 6, 8, 9, 10) if len(placebo(zin, k))]
    print("placebo outcome-day shifts (z_in 1.5): mean of per-shift means %.3f, sd %.3f; observed %.3f" % (np.mean(pl), np.std(pl), obs))
