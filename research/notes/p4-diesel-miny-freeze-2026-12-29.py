"""P4 FREEZE (written 2026-12-29 ~18:15Z, BEFORE the 12-30 and 12-31 diesel prints exist).
Question: KXDIESELMINY-26DEC31-T4.90 ('AAA diesel below 4.90 at any time through 12-31 inclusive'; rules read via the
connector 12-29 18:11Z) trades 0.76 / 0.83. Its YES needs a daily print < 4.90 on 12-30 OR 12-31 (12-29 printed 4.9125).
Pre-declared model (nothing tuned after seeing a number):
  D30 ~ Normal(mu30, s30) fitted to the live KXDIESELD-26DEC30 ladder (probit least squares on YES mids 0.03-0.97).
  D31 = D30 + e, e ~ Normal(m, 1.31c) (sd of the last 10 daily changes), three PRE-DECLARED drifts m:
     A = ladder-implied (m = mu30 - 4.9125, i.e. the 12-30 move the daily ladder expects repeats once)
     B = 0   C = -1.66c (mean of the last 10 changes).
  P(YES) = P(D30 < 4.90 or D31 < 4.90). Prints are rounded to 4 dp (the MC rounds).
Run with no args: print the table from the last recorded frame. Run with --score after the 12-31 print exists.
"""
import sys, math, random, calendar, time, statistics as st
sys.path.insert(0, '.')
from engine import panel
D='data'
def last_frame():
    now=time.time(); last=None
    for f in panel.frames(D, start=now-5400, end=now): last=f
    return last
def fit(rungs):
    # rungs: [(strike, mid)]; probit LS: z = (K-mu)/s  -> inv(mid_yes_above)= (mu-K)/s
    from statistics import NormalDist
    nd=NormalDist(); xs=[];ys=[]
    for K,m in rungs:
        if 0.03<=m<=0.97: xs.append(K); ys.append(nd.inv_cdf(m))
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs)   # = -1/s
    s=-1/b; mu=mx - my*s*(-1)*(-1)  # y = (mu-K)/s -> mu = K + y*s
    mu=sum(x+y*s for x,y in zip(xs,ys))/n
    return mu,s,n
def mc(mu30,s30,m,sd=0.0131,N=200000,seed=7):
    r=random.Random(seed); k=0
    for _ in range(N):
        d30=round(r.gauss(mu30,s30),4); d31=round(d30+r.gauss(m,sd),4)
        if d30<4.90 or d31<4.90: k+=1
    return k/N
if '--score' in sys.argv:
    p=panel.prints(D); a=p.get('K:KXDIESELD-26DEC30'); b=p.get('K:KXDIESELD-26DEC31')
    print('D30',a and a['v'],'D31',b and b['v'])
    if a and b: print('RESOLVES', 'YES' if min(a['v'],b['v'])<4.90 else 'NO')
    else: print('PENDING')
    sys.exit()
f=last_frame(); print('frame',time.strftime('%Y-%m-%d %H:%MZ',time.gmtime(f['ts'])))
rungs=[];miny=None
for m in f['markets']:
    if m['event']=='K:KXDIESELD-26DEC30' and m.get('yb') is not None and m.get('ya') is not None:
        rungs.append((m['strike']['floor'],(m['yb']+m['ya'])/2))
    if m['id']=='K:KXDIESELMINY-26DEC31-T4.90': miny=m
mu,s,n=fit(rungs); print('D30 ladder fit: centre %.4f sd %.2fc from %d rungs'%(mu,s*100,n))
print('MINY T4.90 quote: bid %s ask %s (YES)'%(miny.get('yb'),miny.get('ya')))
for name,m in (('A ladder-implied',mu-4.9125),('B zero',0.0),('C last-10 mean',-0.0166)):
    pr=mc(mu,s,m); print('%-17s drift %+.2fc  P(YES)=%.3f  NO fair %.3f  NO ask %.2f  edge NO %+.3f'%(name,m*100,pr,1-pr,1-miny['yb'],(1-pr)-(1-miny['yb'])))
