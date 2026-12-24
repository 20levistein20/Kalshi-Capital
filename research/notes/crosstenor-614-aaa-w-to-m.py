#!/usr/bin/env python3 -I
"""CROSSTENOR-614 measurement: AAA gasoline, weekly (KXAAAGASW-26DEC28) vs month-end (KXAAAGASM-26DEC31).

PRE-DECLARED (written before any number was printed):
 P1  Bridge test. Law of S(Dec31) = law of S(Dec28) (normal fit to the W rungs of the same frame) + a 3-day
     increment N(mu, sig3^2), mu = 0, sig3 = demeaned sd of 3-day changes of the 51 daily AAA prints
     research/notes/p4-aaa-history-2026-12-22/gas_prints.csv (ends 12-21, so no look-ahead into frames after
     12-21 15:37Z). Bridge P(S31 > K) for K = 3.30, 3.40 compared with the M quote. Executable edge of a buy
     = bridge - ask - fee ; of a sell (buy NO) = bid - bridge - fee, fee = ceil(7*C*p*(1-p))/C cents, C = 30.
     Sensitivity: sig3 in {1.5c, hist, 4.0c}, mu in {0, -0.5c/day*3}.
 P2  Pass bar for an "edge": >= 3 of the 4 UTC days (12-21 .. 12-23, 12-24 empty) show a median executable edge
     >= +1.0c at the hist sig3 with BOTH mu values on the same side. Otherwise null.
 P3  Martingale check of W: Sum of squared 6-hour changes of the W fitted median vs the fall in fitted variance.
Independent episodes = 1 expiry (12-31). Frames are NOT independent.
"""
import json,gzip,glob,csv,math,datetime,statistics as st,collections
from statistics import NormalDist
N=NormalDist()
UTC=datetime.UTC
def fee(p,C=30): return math.ceil(7*C*p*(1-p)-1e-9)/C   # cents per contract (7 = 0.07*100)
# --- history sd of 3-day changes
rows=sorted((r['date'],float(r['mid'])) for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-22/gas_prints.csv')) if r['source']!='' and 'fixture (AAA' not in r['source'])
p=[v for _,v in rows]
byd=dict(rows)
def plus(ds,n): return (datetime.date.fromisoformat(ds)+datetime.timedelta(days=n)).isoformat()
ch3=[byd[plus(d_,3)]-byd[d_] for d_ in byd if plus(d_,3) in byd]   # calendar-date pairs only (the two non-ladder fixture days are excluded, not bridged)
SIG3=st.stdev(ch3)
print('history prints',len(p),rows[0][0],rows[-1][0],'3-day change mean %.2fc sd(demeaned) %.2fc n=%d (overlapping, effective n~%d)'%(st.mean(ch3)*100,SIG3*100,len(ch3),len(ch3)//3))
def fitnorm(ms):
    pts=[]
    for m in ms:
        yb,ya=m.get('yb'),m.get('ya')
        if yb is None or ya is None or ya-yb>0.04: continue
        mid=(yb+ya)/2
        if 0.04<=mid<=0.96: pts.append((m['strike']['floor'],N.inv_cdf(mid),mid))
    if len(pts)<4: return None
    w=[1/max(q[2]*(1-q[2]),0.02) for q in pts]; sw=sum(w)
    xb=sum(a*q[0] for a,q in zip(w,pts))/sw; yb_=sum(a*q[1] for a,q in zip(w,pts))/sw
    sxx=sum(a*(q[0]-xb)**2 for a,q in zip(w,pts)); sxy=sum(a*(q[0]-xb)*(q[1]-yb_) for a,q in zip(w,pts))
    sl=sxy/sxx
    if sl>=0: return None
    mu=xb-yb_/sl; s=-1/sl
    rms=(sum((1-N.cdf((q[0]-mu)/s)-q[2])**2 for q in pts)/len(pts))**.5
    return mu,s,len(pts),rms
frames=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); ts=d['ts']
    if ts<datetime.datetime(2026,12,21,15,37,tzinfo=UTC).timestamp(): continue
    W=[m for m in d['markets'] if m['series']=='KXAAAGASW' and m['event'].endswith('26DEC28') and m.get('strike')]
    M=[m for m in d['markets'] if m['series']=='KXAAAGASM' and m.get('strike')]
    if not W or not M: continue
    frames.append((ts,W,M))
print('frames with W(12-28) and M(12-31):',len(frames))
def ev(K,mu,s): return 1-N.cdf((K-mu)/s)
out=collections.defaultdict(list); wser=[]
variants=[('hist',SIG3,0.0),('hist,drift',SIG3,-0.015),('narrow1.5c',0.015,0.0),('wide4c',0.04,0.0)]
for ts,W,M in frames:
    fw=fitnorm(W)
    if not fw: continue
    mw,sw_,n,rms=fw
    wser.append((ts,mw,sw_,rms))
    day=datetime.datetime.fromtimestamp(ts,UTC).strftime('%m-%d')
    mq={m['strike']['floor']:m for m in M}
    for K in (3.3,3.4):
        m=mq.get(K)
        if not m or m.get('yb') is None or m.get('ya') is None: continue
        for name,s3,dr in variants:
            sd=math.hypot(sw_,s3); b=ev(K,mw+dr,sd)
            buy=b-m['ya']-fee(m['ya'])/100*1; sell=m['yb']-b-fee(1-m['yb'])/100
            out[(name,K)].append((day,ts,b,(m['yb']+m['ya'])/2,buy*100,sell*100,m['ya']-m['yb']))
print('\nW fit quality: rms prob residual median %.3f; fitted W sd median %.2fc (min %.2f max %.2f); median %.4f'%(st.median(r[3] for r in wser),st.median(r[2] for r in wser)*100,min(r[2] for r in wser)*100,max(r[2] for r in wser)*100,st.median(r[1] for r in wser)))
for (name,K),v in sorted(out.items()):
    print('\n== variant %-11s rung %.2f  frames %d'%(name,K,len(v)))
    byd=collections.defaultdict(list)
    for r in v: byd[r[0]].append(r)
    for d_,rs in sorted(byd.items()):
        best=[max(r[4],r[5]) for r in rs]
        print('  %s n=%3d bridge-mid median %+6.2fc  best-side exec edge median %+6.2fc  frac>=1c %.2f  buy med %+6.2f sell med %+6.2f spread med %.1fc'%(d_,len(rs),st.median((r[2]-r[3])*100 for r in rs),st.median(best),sum(b>=1 for b in best)/len(rs),st.median(r[4] for r in rs),st.median(r[5] for r in rs),st.median(r[6] for r in rs)*100))
# P3 martingale check of W
print('\n== P3 martingale check of the W fitted median (6h blocks)')
blk=collections.OrderedDict()
for ts,mw,sw_,rms in wser: blk[int(ts//21600)]=(mw,sw_)
ks=list(blk); dm=[(blk[ks[i+1]][0]-blk[ks[i]][0]) for i in range(len(ks)-1)]
qv=sum(x*x for x in dm); fall=blk[ks[0]][1]**2-blk[ks[-1]][1]**2
print('blocks %d  first m %.4f s %.2fc  last m %.4f s %.2fc'%(len(ks),blk[ks[0]][0],blk[ks[0]][1]*100,blk[ks[-1]][0],blk[ks[-1]][1]*100))
print('quadratic variation of the median %.2f c^2 vs fall in fitted variance %.2f c^2 (ratio %.2f)  [1.0 = martingale-consistent]'%(qv*1e4,fall*1e4,qv/fall if fall>0 else float('nan')))
print('Delta m by block (c):',[round(x*100,2) for x in dm])
print('s by block (c):',[round(blk[k][1]*100,2) for k in ks])

# P4 (declared after P1-P3 were printed, so it is exploratory): which side closes the gap?  Non-overlapping 6h blocks,
# hist variant. gap_t = bridge_t - Mmid_t ; compare next-block change in Mmid (M closes) with next-block change in bridge (W moves).
print('\n== P4 convergence (exploratory, hist variant, 6h block means; ONE expiry)')
for K in (3.3,3.4):
    v=out[('hist',K)]
    bl=collections.OrderedDict()
    for day,ts,b,mid,*_ in v: bl.setdefault(int(ts//21600),[]).append((b,mid))
    ks=list(bl); B=[st.mean(x[0] for x in bl[k]) for k in ks]; Mm=[st.mean(x[1] for x in bl[k]) for k in ks]
    gap=[b-m for b,m in zip(B,Mm)]
    dM=[Mm[i+1]-Mm[i] for i in range(len(ks)-1)]; dB=[B[i+1]-B[i] for i in range(len(ks)-1)]; g=gap[:-1]
    def cor(a,b):
        ma,mb=st.mean(a),st.mean(b); sa=sum((x-ma)**2 for x in a)**.5; sb=sum((x-mb)**2 for x in b)**.5
        return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(sa*sb) if sa*sb else float('nan')
    print('rung %.2f blocks %d  gap(c):'%(K,len(ks)),[round(x*100,1) for x in gap])
    print('   dM(c):',[round(x*100,1) for x in dM],' dBridge(c):',[round(x*100,1) for x in dB])
    print('   corr(gap_t, dM_next) = %+.2f   corr(gap_t, dBridge_next) = %+.2f   (n=%d pairs; |r|<0.63 is not distinguishable from 0 at 5%% with n=10)'%(cor(g,dM),cor(g,dB),len(g)))

# P5 (declared after P1 printed: exploratory, in-sample). The two rungs had opposite-signed gaps, i.e. M is too wide vs the bridge.
# Package = buy M YES>3.30 at ask + buy M NO>3.40 at 1-bid. Payoff 1 + 1[3.30<S<=3.40]. Net = P_in - (ask30 - bid40) - fees.
print('\n== P5 bracket package (3.30,3.40] on M, exploratory; C=30 per leg for fee rounding')
for name,s3,dr in variants:
    byd=collections.defaultdict(list)
    for ts,W,M in frames:
        fw=fitnorm(W)
        if not fw: continue
        mw,sw_,_,_=fw; mq={m['strike']['floor']:m for m in M}
        a,b=mq.get(3.3),mq.get(3.4)
        if not a or not b or a.get('ya') is None or b.get('yb') is None: continue
        sd=math.hypot(sw_,s3); pin=ev(3.3,mw+dr,sd)-ev(3.4,mw+dr,sd)
        net=pin-(a['ya']-b['yb'])-fee(a['ya'])/100-fee(1-b['yb'])/100
        byd[datetime.datetime.fromtimestamp(ts,UTC).strftime('%m-%d')].append((net*100,pin,a['ya']-b['yb']))
    print(' variant %-11s'%name,' | '.join('%s n=%d net med %+5.2fc (P_in %.2f vs price %.2f)'%(d_,len(v),st.median(x[0] for x in v),st.median(x[1] for x in v),st.median(x[2] for x in v)) for d_,v in sorted(byd.items())))
# latest frame
ts,W,M=frames[-1]; mw,sw_,_,_=fitnorm(W); mq={m['strike']['floor']:m for m in M}
print('\nlatest frame',datetime.datetime.fromtimestamp(ts,UTC).strftime('%m-%d %H:%MZ'),'W fit median %.4f sd %.2fc'%(mw,sw_*100),'M 3.30 %s/%s  M 3.40 %s/%s'%(mq[3.3]['yb'],mq[3.3]['ya'],mq[3.4]['yb'],mq[3.4]['ya']),'sizes',mq[3.3]['ybs'],mq[3.3]['yas'],mq[3.4]['ybs'],mq[3.4]['yas'])
for name,s3,dr in variants:
    sd=math.hypot(sw_,s3); print('  %-11s bridge P(>3.30)=%.3f P(>3.40)=%.3f P_in=%.3f'%(name,ev(3.3,mw+dr,sd),ev(3.4,mw+dr,sd),ev(3.3,mw+dr,sd)-ev(3.4,mw+dr,sd)))

# two-rung normal fit of M from its 3.30 and 3.40 mids (latest frame) and implied forward variance W->M
m30=(mq[3.3]['yb']+mq[3.3]['ya'])/2; m40=(mq[3.4]['yb']+mq[3.4]['ya'])/2
z1,z2=N.inv_cdf(m30),N.inv_cdf(m40)   # P(>K)=1-Phi((K-m)/s) -> (m-K)/s = inv_cdf(P)
sM=0.1/(z1-z2); mM=3.3+z1*sM
print('\nM two-rung fit (3.30 mid %.3f, 3.40 mid %.3f): median %.4f sd %.2fc ; W fit median %.4f sd %.2fc'%(m30,m40,mM,sM*100,mw,sw_*100))
print('forward sd W->M implied (sqrt(sM^2-sW^2)) = %.2fc over 3 days; W accrual so far sd/sqrt(days to 12-28 ~4.3) = %.2fc/day ; history demeaned 3-day sd %.2fc'%(math.sqrt(sM**2-sw_**2)*100,sw_*100/math.sqrt(4.3),SIG3*100))
