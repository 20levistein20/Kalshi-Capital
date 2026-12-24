"""SPREADMR-214 helper: the Dec-31 pair (KXWTIDIRY-26DEC31H1430 vs KXBRENTMON-26DEC3117) in every recorded frame:
lognormal fit per frame, IV ratio WTI/Brent (log-sd to settle), implied Dec-31 ratio centre and spread, and the perp marks.
Read-only. Run: python3 -I -W ignore research/notes/spreadmr-r-20261224-dec31-pair-history.py
"""
import json, gzip, glob, math, re, datetime as dt
import numpy as np
from scipy import stats, optimize
Phi = stats.norm.cdf
def fit(rs):
    K = np.array([r[0] for r in rs]); P = np.array([r[1] for r in rs]); sp = np.array([r[2] for r in rs])
    def loss(x):
        lm, ls = x; return np.sum(((1 - Phi((np.log(K) - lm) / abs(ls))) - P) ** 2 / (sp + 0.01))
    best = None
    for s0 in (0.02, 0.05, 0.08):
        r = optimize.minimize(loss, [np.log(np.median(K)), s0], method='Nelder-Mead', options=dict(xatol=1e-8, fatol=1e-12, maxiter=3000))
        if best is None or r.fun < best.fun: best = r
    lm, ls = best.x; resid = (1 - Phi((np.log(K) - lm) / abs(ls))) - P
    return math.exp(lm), abs(ls), float(np.abs(resid).max())
out = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s = json.load(gzip.open(f)); ts = s['ts']; W = []; B = []
    for m in s['markets']:
        if m.get('yb') is None or m.get('ya') is None or m['ya'] - m['yb'] > 0.06: continue
        if m['id'].startswith('K:KXWTIDIRY-26DEC31H1430-T'): W.append((float(m['id'].rsplit('-T', 1)[1]), (m['yb'] + m['ya']) / 2, m['ya'] - m['yb']))
        if m['id'].startswith('K:KXBRENTMON-26DEC3117-T'): B.append((float(m['id'].rsplit('-T', 1)[1]), (m['yb'] + m['ya']) / 2, m['ya'] - m['yb']))
    if len(W) < 4 or len(B) < 5: continue
    mw, sw, rw = fit(sorted(W)); mb, sb, rb = fit(sorted(B))
    pb = s['perps']['P:KXBRENTFUTURE']; pw = s['perps']['P:KXWTIFUTURE']
    out.append((ts, len(W), len(B), mw, sw, rw, mb, sb, rb, pw['mark'] / pw['cs'], pb['mark'] / pb['cs']))
print('frames with both Dec-31 ladders usable:', len(out))
print(f'{"frame":12s} nW nB  WTIctr  sdW    resW  BRctr  sdB    resB  sdW/sdB  ladder spr  perp spr  ladder ratio')
rat = []
for ts, nw, nb, mw, sw, rw, mb, sb, rb, pw, pb in out[::6] + out[-1:]:
    print(f'{dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ"):12s} {nw:2d} {nb:2d}  {mw:6.2f} {sw:.4f} {rw*100:4.1f}c {mb:6.2f} {sb:.4f} {rb*100:4.1f}c  {sw/sb:5.2f}   {mb-mw:6.2f}     {pb-pw:6.2f}    {mw/mb:.4f}')
a = np.array([[sw / sb, (mb - mw), (pb - pw), mw / mb] for ts, nw, nb, mw, sw, rw, mb, sb, rb, pw, pb in out])
print(f'all {len(out)} frames: sdW/sdB mean {a[:,0].mean():.2f} (min {a[:,0].min():.2f}, max {a[:,0].max():.2f}); ladder Dec-31 spread mean {a[:,1].mean():.2f} vs perp spread mean {a[:,2].mean():.2f}; ladder ratio centre mean {a[:,3].mean():.4f} (needed 0.9435)')
days = sorted(set(dt.datetime.fromtimestamp(o[0], dt.timezone.utc).strftime('%m-%d') for o in out)); print('calendar days covered:', days)
