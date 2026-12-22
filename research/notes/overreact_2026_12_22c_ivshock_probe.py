"""OVERREACT-825 probe (exploratory, NOT the pre-registered test): does the ladder-fit sd jump after a large perp move
and does it then over- or under-shoot the perp's subsequent realised move? Read-only; data/snaps + candles.
Fit: normal CDF through two-sided rung mids (spread<=0.10, 0.02<=mid<=0.98, >=4 rungs), one event per series per frame."""
import sys, os, glob, gzip, json, math, collections, statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overreact_2026_12_22c_lib as L
SERIES = [('KXGOLDD','KXGOLDPERP','gold'),('KXWTI','KXWTIFUTURE','wti'),('KXBRENTD','KXBRENTFUTURE','brent'),
          ('KXSILVERD','KXSILVERPERP','silver'),('KXCOPPERD','KXCOPPERPERP','copper'),('KXNATGASD','KXHHGASFUTURE','natgas')]
SETTLE_H = {'KXWTI': (19, 30)}   # UTC clock of the settle source (others 22:00Z), as in p8-ladder-vs-settle
def fit(rungs):
    K=np.array([r[0] for r in rungs]); y=np.array([r[1] for r in rungs]); span=max(K.max()-K.min(),1e-9)
    k0=.5*(K.max()+K.min()); ci=None
    for a in range(len(K)-1):
        if (y[a]-.5)*(y[a+1]-.5)<=0 and y[a]!=y[a+1]:
            ci=K[a]+(.5-y[a])*(K[a+1]-K[a])/(y[a+1]-y[a]); break
    best=None
    for cc in ([ci] if ci is not None else [])+[k0]:
        for ww in (.15,.5,1.5):
            try:
                r=least_squares(lambda p: norm.cdf((p[0]-K)/math.exp(p[1]))-y,[cc,math.log(ww*span)],
                    bounds=([K.min()-5*span,math.log(span*1e-3)],[K.max()+5*span,math.log(span*20)]),x_scale=[span,1.])
            except Exception: continue
            if best is None or r.cost<best.cost-1e-15: best=r
    return float(best.x[0]), math.exp(best.x[1]), math.sqrt(2*best.cost/len(K))
S = L.snaps()
import datetime as dt
def settle_ts(event, ser):
    # event like K:KXGOLDD-26DEC2217 -> date 2026-12-22 ; settle clock 22:00Z (WTI 19:30:42Z)
    tag = event.split('-')[1]; d = dt.datetime.strptime('20'+tag[:7].title(), '%Y%b%d').replace(tzinfo=dt.timezone.utc)
    h, m = SETTLE_H.get(ser, (22, 0)); return d.replace(hour=h, minute=m).timestamp()
rows = collections.defaultdict(list)   # series -> list of dict(frame idx, ts, event, c, w, T, perp)
for i,(ts,ms,perps) in enumerate(S):
    for ser, perp, name in SERIES:
        ev = collections.defaultdict(list)
        for m in ms.values():
            if m['series']!=ser or m.get('yb') is None or m.get('ya') is None: continue
            sp=m['ya']-m['yb']; mid=(m['ya']+m['yb'])/2
            if m['yb']<=0 or sp>0.10+1e-9 or not (0.02<=mid<=0.98): continue
            ev[m['event']].append((float(m['strike']['floor']),mid))
        best=None
        for e,rg in ev.items():
            if len(rg)<4: continue
            T=(settle_ts(e,ser)-ts)/3600
            if T<=0.5: continue
            if best is None or T<best[0]: best=(T,e,sorted(rg))
        if best is None: continue
        T,e,rg=best
        p=perps.get('P:'+perp)
        if not p or not p.get('open'): continue
        c,w,rms=fit(rg)
        px=p['ref']/p['cs']
        rows[name].append(dict(i=i,ts=ts,ev=e,c=c,w=w,rms=rms,T=T,px=px,n=len(rg)))
# per-frame perp return std from the sample itself (3 days; leave-in): use per-series median |dlogP| per frame * 1.4826 -> robust sigma
out=[]
print('series | frames fit | median T (h) | median w/c/sqrt(T)')
for name,rs in rows.items():
    print(name,len(rs),round(st.median(r['T'] for r in rs),1), round(st.median(r['w']/r['c']/math.sqrt(r['T']) for r in rs),5))
# build consecutive same-event pairs (frame spacing <=35 min, same event, perp open both)
pairs=[]
for name,rs in rows.items():
    d=[abs(math.log(rs[k]['px']/rs[k-1]['px'])) for k in range(1,len(rs)) if rs[k]['ev']==rs[k-1]['ev'] and rs[k]['i']==rs[k-1]['i']+1]
    sig=1.4826*st.median(d) if d else None
    for k in range(1,len(rs)):
        a,b=rs[k-1],rs[k]
        if b['ev']!=a['ev'] or b['i']!=a['i']+1 or b['ts']-a['ts']>35*60: continue
        r=math.log(b['px']/a['px'])
        x0=math.log(a['w']/a['c']/math.sqrt(a['T'])); x1=math.log(b['w']/b['c']/math.sqrt(b['T']))
        pairs.append(dict(name=name,k=k,ts=b['ts'],z=abs(r)/sig,r=r,dx=x1-x0,x1=x1,ev=b['ev'],T=b['T'],rms=b['rms'],sig=sig))
print('consecutive same-event pairs',len(pairs))
def summarize(lab,ps):
    if not ps: print(lab,'none'); return
    dx=[p['dx'] for p in ps]
    print(f'{lab:28s} n={len(ps):4d} mean dlnIV {100*st.mean(dx):6.2f}%  median {100*st.median(dx):6.2f}%  sd {100*st.pstdev(dx):5.2f}%')
summarize('all pairs',pairs)
for lo,hi in ((0,0.5),(0.5,1),(1,2),(2,3),(3,99)):
    summarize(f'|z| in [{lo},{hi})',[p for p in pairs if lo<=p['z']<hi])
# next-frame IV change after the shock frame (reversion?)
nxt={ (p['name'],p['k']):p for p in pairs}
print('-- IV change in the NEXT frame, by size of this frame shock')
for lo,hi in ((0,1),(1,2),(2,99)):
    xs=[nxt[(p['name'],p['k']+1)]['dx'] for p in pairs if lo<=p['z']<hi and (p['name'],p['k']+1) in nxt]
    if xs: print(f'|z| in [{lo},{hi}) n={len(xs)} mean next dlnIV {100*st.mean(xs):6.2f}% sd {100*st.pstdev(xs):.2f}%')
# fit noise floor: dx sd when no shock
print('-- rms of fit (c): median', round(100*st.median(p['rms'] for p in pairs),2))
# contemporaneous regression dx on z (pooled), series-demeaned
X=np.array([p['z'] for p in pairs]); Y=np.array([p['dx'] for p in pairs])
b=np.polyfit(X,Y,1); print('pooled OLS dlnIV = a + b*|z|: b=%.4f a=%.4f  corr=%.3f'%(b[0],b[1],np.corrcoef(X,Y)[0,1]))

print('\n-- shock list |z|>=2.5 (series, frame time, r bp, z, T h, dlnIV, next-frame |r|/sig)')
byk={(p['name'],p['k']):p for p in pairs}
for p in sorted(pairs,key=lambda p:p['ts']):
    if p['z']>=2.5:
        n=byk.get((p['name'],p['k']+1))
        print(p['name'],L.hm(p['ts']),f"{1e4*p['r']:7.1f}bp z={p['z']:.1f} T={p['T']:.1f}h dlnIV={100*p['dx']:6.2f}%", 'next |r|/sig=%.2f'%(abs(n['r'])/n['sig']) if n else '')
# forward vol clustering of perp itself over next frame
for lo,hi in ((0,1),(1,2),(2,99)):
    xs=[abs(byk[(p['name'],p['k']+1)]['r'])/byk[(p['name'],p['k']+1)]['sig'] for p in pairs if lo<=p['z']<hi and (p['name'],p['k']+1) in byk]
    print(f'|z_t| in [{lo},{hi}): n={len(xs)} mean |r_(t+1)|/sig = {st.mean(xs):.2f}  (1.0 = no clustering, unconditional |N| mean 0.80 if sig is the sd)')
