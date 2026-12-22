"""CROSSTENOR-610 main measurement: martingale (forward) consistency across tenors of ONE underlying, ladder-only (no perp, no vol input).
Each event with >=4 two-sided `greater` rungs (spread<=8c, 0.03<mid<0.97) is fit P(S>K)=1-Phi((K-m)/s) (m=median, s=sd in $).  Treating S as lognormal-ish,
v=ln(1+(s/m)^2) and the implied FORWARD (mean) is F = m*exp(v/2).  All tenors of one underlying settle on one index, so F_W, F_M should equal F_D
(carry/roll aside; OVERREACT-812 says natgas/Brent ladders sit on one listed contract).  Statistic: g = ln(F_tenor / F_D_reference), D reference = the nearest-close daily fitted in the SAME frame.
Execution value of a gap: dp = 0.3989*|F_t - F_D|/s_t  (probability gap at the tenor's ATM rung)  vs the taker wall (spread + fee) printed per tenor.
Read-only data/snaps.  python3 -I research/notes/crosstenor-610-forward-consistency.py"""
import gzip,json,glob,math,datetime,collections,statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
UND={'BRENT':('KXBRENTD',['KXBRENTW','KXBRENTMON']),'GOLD':('KXGOLDD',['KXGOLDW','KXGOLDMON','KXGOLDDIRY']),'SILVER':('KXSILVERD',['KXSILVERW','KXSILVERMON']),
 'NATGAS':('KXNATGASD',['KXNATGASW','KXNATGASMON']),'COPPER':('KXCOPPERD',['KXCOPPERW','KXCOPPERMON']),'WTI':('KXWTI',['KXWTIDIRY'])}
ALL={s for d,l in UND.values() for s in [d]+l}
def fit(pts):
    K=np.array([k for k,_ in pts]);P=np.array([p for _,p in pts]);o=np.argsort(K)
    mu0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));sd0=max((K.max()-K.min())/3,1e-9);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[mu0,s0])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1])),float(np.sqrt(2*best.cost/len(K)))
rec=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f));ts=d['ts']
    ev=collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in ALL and m['close']>ts and m.get('yb') is not None and m.get('ya') is not None and (m.get('strike') or {}).get('type')=='greater' and m['ya']-m['yb']<=0.08:
            p=(m['yb']+m['ya'])/2
            if 0.03<p<0.97: ev[(m['series'],m['close'])].append((m['strike']['floor'],p))
    fits={}
    for k,pts in ev.items():
        if len(pts)>=4:
            m_,s_,rms=fit(pts)
            if rms<=0.03 and s_/m_<0.25: fits[k]=(m_,s_,len(pts))
    for u,(dser,tens) in UND.items():
        dd=sorted([(c,v) for (s,c),v in fits.items() if s==dser and (c-ts)>=3*3600])   # daily with >=3h left (>=3 h: fit not degenerate)
        if not dd: continue
        c0,(m0,s0,n0)=dd[0]
        F0=m0*math.exp(math.log(1+(s0/m0)**2)/2)
        for t in tens:
            for (s,c),(m1,s1,n1) in fits.items():
                if s==t:
                    F1=m1*math.exp(math.log(1+(s1/m1)**2)/2)
                    atm=min(ev[(s,c)],key=lambda x:abs(x[1]-0.5))
                    sp=[mm for mm in d['markets'] if mm['series']==s and mm['close']==c and (mm.get('strike') or {}).get('floor')==atm[0]]
                    spr=(sp[0]['ya']-sp[0]['yb']) if sp and sp[0].get('ya') is not None and sp[0].get('yb') is not None else float('nan')
                    rec.append(dict(ts=ts,u=u,t=t,raw=1e4*math.log(m1/m0),spr=spr,day=U(ts).strftime('%m-%d'),g=1e4*math.log(F1/F0),dp=0.3989*abs(F1-F0)/s1,sd_bp=1e4*s1/m1,hrsD=(c0-ts)/3600,hrsT=(c-ts)/3600))
print('records',len(rec))
rng=np.random.default_rng(1)
def boot(vals_by_day,B=4000):
    days=list(vals_by_day);means=[]
    for _ in range(B):
        pick=rng.choice(len(days),len(days));x=[v for i in pick for v in vals_by_day[days[i]]]
        means.append(np.mean(x))
    return np.percentile(means,[5,95])
print('\ntenor        n  days  mean g (bp)  day-bootstrap 90%        median|dp|  p90|dp|  frames dp>=3c  dp>=5c   sd_tenor(bp)  raw centre gap(bp)  ATM spread(c)  wall=spread+2*1.75/2(c)')
for u,(dser,tens) in UND.items():
    for t in tens:
        v=[r for r in rec if r['t']==t]
        if not v: continue
        byd=collections.defaultdict(list)
        for r in v: byd[r['day']].append(r['g'])
        ci=boot(byd) if len(byd)>=2 else (float('nan'),float('nan'))
        dps=sorted(r['dp'] for r in v)
        print(f"{t:12s} {len(v):3d} {len(byd):3d}   {np.mean([r['g'] for r in v]):8.1f}   [{ci[0]:7.1f},{ci[1]:7.1f}]   {100*st.median(dps):6.2f}c  {100*dps[int(.9*len(dps))]:6.2f}c   {sum(1 for x in dps if x>=.03):4d}   {sum(1 for x in dps if x>=.05):4d}   {st.median(r['sd_bp'] for r in v):7.0f}   {np.mean([r['raw'] for r in v]):8.1f}   {100*np.nanmedian([r['spr'] for r in v]):6.1f}   {100*np.nanmedian([r['spr'] for r in v])/2+1.75+100*np.nanmedian([r['spr'] for r in v])/2*0:6.2f}")
