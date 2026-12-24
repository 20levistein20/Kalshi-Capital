"""P8 quant 2026-12-24 20:1xZ: how wide is the 12-28 AAA gas weekly ladder vs AAA's own 4-day changes?
Inputs only: p4-aaa-history gas_prints.csv (settled brackets, midpoints), the 12-22..12-24 settled brackets in
data/meta/settled.json (mids 3.3525/3.3575/3.3525), and frame 1949 (2026-12-24 19:49Z) rung mids. Scored not traded.
Rung label K = P(print > K) (strict, per PASSTHROUGH-405 rules text)."""
import csv, json, gzip, datetime as dt
import numpy as np
from statistics import NormalDist
N = NormalDist()
rows = {r['date']: float(r['mid']) for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-22/gas_prints.csv'))}
rows.update({'2026-12-22': 3.3525, '2026-12-23': 3.3575, '2026-12-24': 3.3525})
ds = sorted(rows); dd = [dt.date.fromisoformat(k) for k in ds]
assert all((b - a).days == 1 for a, b in zip(dd, dd[1:]))
p = np.array([rows[k] for k in ds])
act = np.array([(p[i+4]-p[i])*100 for i in range(5, len(p)-4)])
pred = np.array([4*(p[i]-p[i-5])/5*100 for i in range(5, len(p)-4)])
dec = np.array([(p[i+4]-p[i])*100 for i in range(len(p)-4) if dd[i] >= dt.date(2026, 12, 1)])
print('days', len(p), 'last', p[-6:])
print('4d change n %d mean %.2fc sd %.2fc (all windows with 5d history)' % (len(act), act.mean(), act.std(ddof=1)))
b = np.polyfit(pred, act, 1); r = act - np.polyval(b, pred)
print('trailing-5d-slope regression: slope %.2f int %.2f resid sd %.2fc' % (b[0], b[1], r.std(ddof=2)))
print('Dec-only 4d change n %d mean %.2fc sd %.2fc' % (len(dec), dec.mean(), dec.std(ddof=1)))
f = json.load(gzip.open('data/snaps/2026-12-24/1949.json.gz'))
byid = {m['id']: m for m in f['markets']}
rungs = {}
for k in (3.32, 3.33, 3.34, 3.35):
    m = byid['K:KXAAAGASW-26DEC28-%.4f' % k]
    rungs[k] = (m['yb'] + m['ya'])/2 if m.get('ya') else None
print('rung mids (P(print>K))', rungs)
xs = [k for k, q in rungs.items() if q]; zs = [N.inv_cdf(1-rungs[k]) for k in xs]
A = np.polyfit(zs, xs, 1)
print('ladder centre %.4f (%.2fc vs last print %.4f), sd %.2fc' % (A[1], (A[1]-p[-1])*100, p[-1], A[0]*100))
sd_h = r.std(ddof=2)
print('width ratio ladder sd / empirical resid sd: %.2f ; / Dec-only sd %.2f' % (A[0]*100/sd_h, A[0]*100/dec.std(ddof=1)))
for K in (3.33, 3.34, 3.35):
    print('P(print>%.2f): ladder %.3f | N(centre,empirical sd %.2fc) %.3f' % (K, rungs[K], sd_h, 1-N.cdf((K-A[1])/(sd_h/100))))
