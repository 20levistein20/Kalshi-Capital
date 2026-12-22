"""CROSSTENOR-610 exploration: concurrent daily ladders of one underlying (today's D and the next-day D listed ~10:30Z the day before).
Read-only data/snaps. python3 -I research/notes/crosstenor-610-explore-overlap.py"""
import gzip,json,glob,math,datetime,collections,statistics
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
DS=['KXBRENTD','KXGOLDD','KXSILVERD','KXCOPPERD','KXNATGASD','KXWTI']
def fit(pts):
    K=np.array([k for k,_ in pts]);P=np.array([p for _,p in pts]);w=K.max()-K.min()
    o=np.argsort(K);mu0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));sd0=max(w/3,1e-9);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[mu0,s0])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1])),float(np.sqrt(2*best.cost/len(K)))
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
rows=[]
for f in frames:
    d=json.load(gzip.open(f));ts=d['ts']
    ev=collections.defaultdict(list)
    for m in d['markets']:
        s=m['series']
        if s in DS and m.get('strike') and m['strike'].get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None and m['close']>ts and m['ya']-m['yb']<=0.08:
            p=(m['yb']+m['ya'])/2
            if 0.03<p<0.97: ev[(s,m['close'])].append((m['strike']['floor'],p))
    for (s,c),pts in ev.items():
        if len(pts)>=4:
            mu,sd,rms=fit(pts);rows.append(dict(ts=ts,s=s,close=c,n=len(pts),mu=mu,sd=sd,rms=rms))
print('fit rows',len(rows))
by=collections.defaultdict(list)
for r in rows: by[(r['s'],r['ts'])].append(r)
out=[]
for (s,ts),L in sorted(by.items()):
    L.sort(key=lambda r:r['close'])
    for a,b in zip(L,L[1:]):
        if 20*3600<=b['close']-a['close']<=100*3600:
            out.append((s,ts,a,b))
print('overlap pairs',len(out))
for s in DS:
    v=[x for x in out if x[0]==s]
    if not v: continue
    print('\n',s,len(v))
    for (s_,ts,a,b) in v[::max(1,len(v)//12)]:
        print(f"  {U(ts):%m-%d %H:%M} T1={(a['close']-ts)/3600:5.1f}h T2={(b['close']-ts)/3600:5.1f}h mu1={a['mu']:.4f} mu2={b['mu']:.4f} d={100*(b['mu']/a['mu']-1):+.3f}% sd1/mu={100*a['sd']/a['mu']:.3f}% sd2/mu={100*b['sd']/b['mu']:.3f}% n1={a['n']} n2={b['n']}")

# ---- summary: centre gap between concurrent dailies, in bp, and the probability gap it makes at the next-day ladder's ATM rung
import statistics as st
print('\nSUMMARY (day-cluster = underlying x calendar date of the later close)')
cl=collections.defaultdict(list)
for (s,ts,a,b) in out:
    gap_bp=1e4*(b['mu']/a['mu']-1)
    dp=0.3989*abs(b['mu']-a['mu'])/b['sd']      # prob gap at ATM implied by the centre gap, c per 100
    fv=b['sd']**2-a['sd']**2
    cl[(s,U(b['close']).strftime('%m-%d'))].append((gap_bp,dp,fv,b['sd']/b['mu'],a['sd']/a['mu']))
rows2=[]
for s in DS:
    v=[(k,x) for k,x in cl.items() if k[0]==s]
    allx=[y for k,x in v for y in x]
    if not allx: continue
    gaps=[abs(y[0]) for y in allx];dps=[y[1] for y in allx]
    neg=sum(1 for y in allx if y[2]<=0)
    print(f"{s:10s} pair-frames {len(allx):3d} clusters {len(v)} median|gap| {st.median(gaps):5.1f} bp  p90 {sorted(gaps)[int(.9*len(gaps))]:5.1f} bp  median ATM prob gap {100*st.median(dps):.2f}c  max {100*max(dps):.2f}c  frames with prob gap >= 5c: {sum(1 for x in dps if x>=0.05)}  fwd var<=0: {neg}")
