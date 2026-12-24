"""SPREADMR-214 helper: is the WTI daily ladder (KXWTI) priced at a different implied vol than the Brent daily ladder (KXBRENTD)
on the same date, in the frames the engine recorded?  And what does a lognormal sd imply for the Dec-31 pair?
Read-only. Run: python3 -I -W ignore research/notes/spreadmr-r-20261224-ladder-iv-ratio.py
Data: every data/snaps/*/*.json.gz frame up to the sync at 2026-12-24 03:50Z; data/cache/perp_candles.json.
Per frame and event: lognormal fit (median, log-sd) to rung mids (two-sided, spread <= 6c, >= 5 rungs); IV is the log-sd per sqrt(open-market hour to close)
(open hour = candle exists in perp_candles; so weekend/holiday gaps cost no variance). Ratio = IV_WTI / IV_Brent per frame; one cluster = one event date.
"""
import json, gzip, glob, math, re, datetime as dt, collections
import numpy as np
from scipy import stats, optimize
Phi = stats.norm.cdf
d = json.load(open('data/cache/perp_candles.json'))['candles']
open_hours = {k: np.array(sorted(int(r[0]) for r in d[k])) for k in ('KXWTIFUTURE', 'KXBRENTFUTURE')}
def open_h(k, a, b):   # number of recorded open-hour candles in [a,b)
    o = open_hours[k]; return int(((o >= a) & (o < b)).sum())
def fit(rs):
    K = np.array([r[0] for r in rs]); P = np.array([r[1] for r in rs]); sp = np.array([r[2] for r in rs])
    def loss(x):
        lm, ls = x; return np.sum(((1 - Phi((np.log(K) - lm) / abs(ls))) - P) ** 2 / (sp + 0.01))
    best = None
    for s0 in (0.004, 0.01, 0.03):
        r = optimize.minimize(loss, [np.log(np.median(K)), s0], method='Nelder-Mead', options=dict(xatol=1e-8, fatol=1e-12, maxiter=3000))
        if best is None or r.fun < best.fun: best = r
    return math.exp(best.x[0]), abs(best.x[1]), best.fun
rows = collections.defaultdict(dict)    # (date, frame ts) -> {'W': (med, sd, nopen), 'B': ...}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s = json.load(gzip.open(f)); ts = s['ts']; ms = collections.defaultdict(list)
    for m in s['markets']:
        if m['series'] in ('KXWTI', 'KXBRENTD') and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.06:
            mt = re.match(r'K:(KXWTI|KXBRENTD)-(\d\d[A-Z]{3}\d\d)\d\d-T([\d.]+)$', m['id'])
            if not mt: continue
            ms[(mt.group(1), mt.group(2), m['close'])].append((float(mt.group(3)), (m['yb'] + m['ya']) / 2, m['ya'] - m['yb']))
    for (ser, day, close), rs in ms.items():
        rs.sort()
        hrs = (close - ts) / 3600
        if len(rs) < 5 or hrs < 3 or hrs > 30: continue
        med, sd, loss = fit(rs)
        key = 'KXWTIFUTURE' if ser == 'KXWTI' else 'KXBRENTFUTURE'
        nopen = open_h(key, int(ts), int(close))
        if nopen < 2: continue
        rows[(day, ts)][ser] = (med, sd, nopen, hrs, len(rs), loss)
res = []
for (day, ts), v in sorted(rows.items(), key=lambda kv: kv[0][1]):
    if 'KXWTI' in v and 'KXBRENTD' in v:
        w, b = v['KXWTI'], v['KXBRENTD']
        ivw, ivb = w[1] / math.sqrt(w[2]), b[1] / math.sqrt(b[2])
        res.append((day, ts, ivw, ivb, ivw / ivb, w[0], b[0], w[3], b[3]))
print('matched WTI/Brent daily-ladder frames:', len(res))
bydate = collections.defaultdict(list)
for r in res: bydate[r[0]].append(r)
print(f'{"event":8s} n   IV_W (bps/sqrt-open-h)  IV_B   mean ratio   median ratio')
cl = []
for day, rr in bydate.items():
    ra = np.array([x[4] for x in rr]); print(f'{day:8s} {len(rr):3d}  {np.mean([x[2] for x in rr])*1e4:8.1f}  {np.mean([x[3] for x in rr])*1e4:8.1f}   {ra.mean():.3f}  {np.median(ra):.3f}')
    cl.append(ra.mean())
cl = np.array(cl)
print(f'cluster (date) means: {np.round(cl,3)}  mean {cl.mean():.3f}  sd {cl.std(ddof=1) if len(cl)>1 else float("nan"):.3f}  n clusters {len(cl)}')
# realised hourly sd ratio over the same candles
W = {int(r[0]): r for r in d['KXWTIFUTURE']}; B = {int(r[0]): r for r in d['KXBRENTFUTURE']}
t = sorted(set(W) & set(B)); w = np.log([W[x][4] for x in t]); b = np.log([B[x][4] for x in t])
ok = (np.diff(t) <= 3600 * 1.01)
dw, db = np.diff(w)[ok], np.diff(b)[ok]
m = (np.abs(db - np.median(db)) < 8 * 1.4826 * np.median(np.abs(db - np.median(db)))) & (np.abs(dw - np.median(dw)) < 8 * 1.4826 * np.median(np.abs(dw - np.median(dw))))
print(f'realised hourly sd (bps, jump-trimmed, consecutive hours): WTI {dw[m].std()*1e4:.1f}  Brent {db[m].std()*1e4:.1f}  ratio {dw[m].std()/db[m].std():.3f}')
print('Dec-31 ladders (from the 03:29Z frame, see spreadmr-r-20261224-wtivsbrent-ladders.out.txt): log-sd to settle WTI 0.0559 (5 rungs, max resid 9.4c), Brent 0.0439 -> ratio 1.27 vs realised-sd ratio above')
