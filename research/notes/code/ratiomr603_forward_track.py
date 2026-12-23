"""RATIOMR-603 interim forward track (DESCRIPTIVE ONLY, not the pre-registered confirmation test, which needs n >= 360
consecutive hourly steps after 2026-12-22 00:00 UTC, about 2027-01-12).
Parameters are frozen from the 480 hourly steps ending before 2026-12-22 00:00 (the idea's rule). No tuning.
Run from the repo root: python3 -I research/notes/code/ratiomr603_forward_track.py"""
import json, datetime as dt, numpy as np
F = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%a %m-%d %H:%M")
d = json.load(open('data/cache/perp_candles.json'))
print('candle cache written', F(d['ts']))
A = {int(r[0]): float(r[4]) for r in d['candles']['KXALUMINUMPERP'] if r[4]}
C = {int(r[0]): float(r[4]) for r in d['candles']['KXCOPPERPERP'] if r[4]}
g = np.array(sorted(set(A) & set(C)))
x = np.array([np.log(A[t] / C[t]) for t in g])
cut = int(dt.datetime(2026, 12, 22, tzinfo=dt.UTC).timestamp())
xt = x[g < cut][-480:]
mu, sd = xt.mean(), xt.std()
z = (x - mu) / sd
post = g >= cut
print('frozen fit: n %d mu %.4f sd %.0f bps' % (len(xt), mu, sd * 1e4))
print('post-cut hourly rows %d (%s to %s); z min %.2f max %.2f mean %.2f last %.2f' % (post.sum(), F(g[post][0]), F(g[-1]), z[post].min(), z[post].max(), z[post].mean(), z[-1]))
# what an 11-12 h half-life implies for a z that was -2.10 at Mon 12-21 12:00
i0 = list(g).index(int(dt.datetime(2026, 12, 21, 12, tzinfo=dt.UTC).timestamp()))
print('z at entry Mon 12-21 12:00 = %.2f; OU expectation 12 h later %.2f, 24 h later %.2f, 36 h later %.2f; actual %.2f / %.2f / %.2f' % (
    z[i0], z[i0] * .5 ** (12 / 11), z[i0] * .5 ** (24 / 11), z[i0] * .5 ** (36 / 11), z[i0 + 12], z[i0 + 24], z[i0 + 36]))
cons = np.diff(g) == 3600
m = cons & post[:-1]
xs, dx = x[:-1][m], np.diff(x)[m]
n = len(xs)
X = np.c_[np.ones(n), xs]
b = np.linalg.lstsq(X, dx, rcond=None)[0]
res = dx - X @ b
se = np.sqrt(res.var(ddof=2) / ((xs - xs.mean()) ** 2).sum())
print('post-cut AR(1) on n = %d steps: b %.3f t %.2f (NOT the test: n < 360)' % (n, b[1], b[1] / se))
dz = np.diff(z)[m]
print('hour-to-hour z change post-cut: sd %.2f; sd of z level about its post-cut mean %.2f; lag-1 autocorr of dz %.2f (negative = noise that reverts in one hour)' % (dz.std(), z[post].std(), np.corrcoef(dz[:-1], dz[1:])[0, 1]))
