"""CROSSTENOR-610: natgas ladder centres by tenor per frame (D today, D next, W Dec24, M Dec31) from two-sided rungs (spread<=8c, 0.03<mid<0.97, >=3 rungs), normal fit.
Read-only. python3 -I research/notes/crosstenor-610-natgas-curve.py"""
import gzip,json,glob,datetime,collections
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
def fit(pts):
    K=np.array([k for k,_ in pts]);P=np.array([p for _,p in pts]);o=np.argsort(K)
    mu0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));sd0=max((K.max()-K.min())/3,1e-6);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[mu0,s0])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1]))
S=['KXNATGASD','KXNATGASW','KXNATGASMON']
print('frame    | D(close) centre n | D-next centre n | W centre n | M centre n | perp ref')
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f));ts=d['ts']
    if ts<datetime.datetime(2026,12,21,12,0,tzinfo=datetime.UTC).timestamp():continue
    ev=collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in S and m['close']>ts and m.get('yb') is not None and m.get('ya') is not None and m['ya']-m['yb']<=0.08 and (m.get('strike') or {}).get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None:
            p=(m['yb']+m['ya'])/2
            if 0.03<p<0.97: ev[(m['series'],m['close'])].append((m['strike']['floor'],p))
    out={}
    ds=sorted(c for (s,c) in ev if s=='KXNATGASD' and len(ev[(s,c)])>=3)
    cols=[]
    for c in ds[:2]:
        mu,sd=fit(ev[('KXNATGASD',c)]);cols.append(f"{mu:.4f}({len(ev[('KXNATGASD',c)])})")
    while len(cols)<2:cols.append('   -   ')
    for s in ('KXNATGASW','KXNATGASMON'):
        cs=[c for (s2,c) in ev if s2==s and len(ev[(s2,c)])>=3]
        if cs:
            mu,sd=fit(ev[(s,cs[0])]);cols.append(f"{mu:.4f}({len(ev[(s,cs[0])])})")
        else: cols.append('   -   ')
    perp=[p for p in (d.get('perps') or {}).values()] if isinstance(d.get('perps'),dict) else []
    print(U(ts).strftime('%m-%d %H:%M'),'|',' | '.join(cols))
