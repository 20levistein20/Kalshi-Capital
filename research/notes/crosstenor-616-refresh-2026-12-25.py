#!/usr/bin/env python3 -I
"""CROSSTENOR-616 REFRESH 2026-12-25 (copy of research/notes/crosstenor-616-refresh-2026-12-24.py, itself a copy of
research/notes/crosstenor-614-aaa-w-to-m.py). SAME method, bridge, sig3 (history ending 12-21, no look-ahead), fee rule, variants and P1-P5.
CHANGES vs the 12-24 refresh (nothing else):
 (a) UPPER FRAME BOUND moved from 12-24 08:06Z to 12-25 04:31Z (the newest synced frame is 12-25 04:30:59Z; the bound is pinned
     so reruns are identical). Lower bound unchanged (ts >= 2026-12-23 23:55Z, i.e. every frame after the idea's last frame 12-23 23:54Z),
     so this is the CUMULATIVE record; the frames after 12-24 08:06Z (new since the last refresh) are also split out in (b4).
 (b) per-frame table (b2) and RBOB description (b3) now run to the new upper bound; an RBOB `open` flag column is added to (b2).
 (c) APPENDED (b4, descriptive, no decision rule): perp-closed status of KXRBOBFUTURE (open flag, frozen ref), the first closed frame,
     and the key statistics recomputed separately for live-RBOB frames and frozen-RBOB frames, plus the frames new since 12-24 08:06Z.
 NOTE: P2 (>=3 UTC days) still cannot be evaluated: two UTC days only (12-24 full, 12-25 partial). P3/P4 are printed unchanged and not read.
------- original docstring follows (kept verbatim as a second string) -------
"""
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
    if ts<datetime.datetime(2026,12,23,23,55,tzinfo=UTC).timestamp(): continue   # REFRESH: lower bound moved from 12-21 15:37Z to just after the idea's last frame (12-23 23:54:16Z)
    if ts>datetime.datetime(2026,12,25,4,31,tzinfo=UTC).timestamp(): continue   # REFRESH 12-25: upper bound pinned at the last frame synced (12-25 04:30:59Z) so reruns stay byte-identical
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
# REFRESH 12-25: from about 12-24 14:00Z the weekly ladder has fewer than 4 two-sided rungs with mid in [0.04,0.96] and spread <= 4c, so the
# UNCHANGED fit (fitnorm: >=4 usable rungs) returns None for most later frames. The method is NOT altered (no looser filter, no new variant);
# the "latest frame" below is therefore the latest frame in which the unchanged fit exists, and the coverage is printed here.
fitok=[(x[0],fitnorm(x[1])) for x in frames]
okfr=[x for x,(t_,fw_) in zip(frames,fitok) if fw_]
print('\n== REFRESH (b0) coverage of the unchanged method: frames in range with W and M %d ; W fit exists in %d ; no W fit in %d'%(len(frames),len(okfr),len(frames)-len(okfr)))
_f=lambda t_: datetime.datetime.fromtimestamp(t_,UTC).strftime('%m-%d %H:%M')
print('   first frame in range %s ; last frame with a W fit %s ; frames after it %d (first %s, last %s) ; W fit frames by UTC day: %s'%(_f(frames[0][0]),_f(okfr[-1][0]),sum(1 for x in frames if x[0]>okfr[-1][0]),_f(next(x[0] for x in frames if x[0]>okfr[-1][0])) if frames[-1][0]>okfr[-1][0] else '-',_f(frames[-1][0]),dict(collections.Counter(_f(x[0])[:5] for x in okfr))))
print('   no-fit frames by UTC day:',dict(collections.Counter(_f(x[0])[:5] for x in frames if x not in okfr)))
def nuse(Wl): return sum(1 for m in Wl if m.get('yb') is not None and m.get('ya') is not None and m['ya']-m['yb']<=0.04 and 0.04<=(m['yb']+m['ya'])/2<=0.96)
print('   usable-rung count (two-sided, spread<=4c, mid in [0.04,0.96]) per frame, from the first frame after the last fit frame:',[(_f(x[0])[6:],nuse(x[1])) for x in frames if x[0]>okfr[-1][0]])
ts,W,M=okfr[-1]; mw,sw_,_,_=fitnorm(W); mq={m['strike']['floor']:m for m in M}
print('\nlatest frame (latest WITH a W fit)',datetime.datetime.fromtimestamp(ts,UTC).strftime('%m-%d %H:%MZ'),'W fit median %.4f sd %.2fc'%(mw,sw_*100),'M 3.30 %s/%s  M 3.40 %s/%s'%(mq[3.3]['yb'],mq[3.3]['ya'],mq[3.4]['yb'],mq[3.4]['ya']),'sizes',mq[3.3]['ybs'],mq[3.3]['yas'],mq[3.4]['ybs'],mq[3.4]['yas'])
for name,s3,dr in variants:
    sd=math.hypot(sw_,s3); print('  %-11s bridge P(>3.30)=%.3f P(>3.40)=%.3f P_in=%.3f'%(name,ev(3.3,mw+dr,sd),ev(3.4,mw+dr,sd),ev(3.3,mw+dr,sd)-ev(3.4,mw+dr,sd)))

# two-rung normal fit of M from its 3.30 and 3.40 mids (latest frame) and implied forward variance W->M
m30=(mq[3.3]['yb']+mq[3.3]['ya'])/2; m40=(mq[3.4]['yb']+mq[3.4]['ya'])/2
z1,z2=N.inv_cdf(m30),N.inv_cdf(m40)   # P(>K)=1-Phi((K-m)/s) -> (m-K)/s = inv_cdf(P)
sM=0.1/(z1-z2); mM=3.3+z1*sM
print('\nM two-rung fit (3.30 mid %.3f, 3.40 mid %.3f): median %.4f sd %.2fc ; W fit median %.4f sd %.2fc'%(m30,m40,mM,sM*100,mw,sw_*100))
print('forward sd W->M implied (sqrt(sM^2-sW^2)) = %.2fc over 3 days; W accrual so far sd/sqrt(days to 12-28 ~4.3) = %.2fc/day ; history demeaned 3-day sd %.2fc'%(math.sqrt(sM**2-sw_**2)*100,sw_*100/math.sqrt(4.3),SIG3*100))

# ---- APPENDED (refresh only; descriptive) -------------------------------------------------------------------------------
print('\n== REFRESH (b1) reference frame = the idea\'s last frame, same fit and same two-rung M fit')
ref=None
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); ts_=d['ts']
    if datetime.datetime(2026,12,23,23,50,tzinfo=UTC).timestamp()<=ts_<datetime.datetime(2026,12,23,23,55,tzinfo=UTC).timestamp(): ref=d
ts0=ref['ts']
W0=[m for m in ref['markets'] if m['series']=='KXAAAGASW' and m['event'].endswith('26DEC28') and m.get('strike')]
M0=[m for m in ref['markets'] if m['series']=='KXAAAGASM' and m.get('strike')]
mw0,sw0,n0,rms0=fitnorm(W0); mq0={m['strike']['floor']:m for m in M0}
print('reference frame',datetime.datetime.fromtimestamp(ts0,UTC).strftime('%m-%d %H:%M:%SZ'),'W fit median %.4f sd %.2fc (n rungs %d, rms %.3f)'%(mw0,sw0*100,n0,rms0),'M 3.30 %s/%s  M 3.40 %s/%s'%(mq0[3.3]['yb'],mq0[3.3]['ya'],mq0[3.4]['yb'],mq0[3.4]['ya']),'sizes',mq0[3.3]['ybs'],mq0[3.3]['yas'],mq0[3.4]['ybs'],mq0[3.4]['yas'])
m30r=(mq0[3.3]['yb']+mq0[3.3]['ya'])/2; m40r=(mq0[3.4]['yb']+mq0[3.4]['ya'])/2
z1r,z2r=N.inv_cdf(m30r),N.inv_cdf(m40r); sMr=0.1/(z1r-z2r); mMr=3.3+z1r*sMr
print('  M two-rung fit (3.30 mid %.3f, 3.40 mid %.3f): median %.4f sd %.2fc'%(m30r,m40r,mMr,sMr*100))
print('  last-frame comparison (refresh last frame minus reference): W median %+.2fc, W sd %+.2fc, M 3.30 mid %+.1fc, M 3.40 mid %+.1fc'%((mw-mw0)*100,(sw_-sw0)*100,(m30-m30r)*100,(m40-m40r)*100))
for name,s3,dr in variants:
    sd0=math.hypot(sw0,s3); print('  reference   %-11s bridge P(>3.30)=%.3f P(>3.40)=%.3f P_in=%.3f'%(name,ev(3.3,mw0+dr,sd0),ev(3.4,mw0+dr,sd0),ev(3.3,mw0+dr,sd0)-ev(3.4,mw0+dr,sd0)))
print('  package net edge (C=30 fees, both legs at the touch), reference vs refresh last frame, per variant:')
def pkg(mwx,swx,mqx,s3,dr):
    a,b=mqx[3.3],mqx[3.4]; sd=math.hypot(swx,s3); pin=ev(3.3,mwx+dr,sd)-ev(3.4,mwx+dr,sd)
    return (pin-(a['ya']-b['yb'])-fee(a['ya'])/100-fee(1-b['yb'])/100)*100,pin,a['ya']-b['yb']
for name,s3,dr in variants:
    r0=pkg(mw0,sw0,mq0,s3,dr); r1=pkg(mw,sw_,mq,s3,dr)
    print('   %-11s reference net %+6.2fc (P_in %.3f vs price %.2f) | refresh last frame net %+6.2fc (P_in %.3f vs price %.2f)'%(name,r0[0],r0[1],r0[2],r1[0],r1[1],r1[2]))
print('  last-frame gaps, bridge mid minus M mid (hist), reference vs refresh:',' | '.join('%.2f: %+.1fc -> %+.1fc'%(K,(ev(K,mw0,math.hypot(sw0,SIG3))-(mq0[K]['yb']+mq0[K]['ya'])/2)*100,(ev(K,mw,math.hypot(sw_,SIG3))-(mq[K]['yb']+mq[K]['ya'])/2)*100) for K in (3.3,3.4)))
print('\n== REFRESH (b2) per-frame table: W fit median, W sd, M 3.30/3.40 mids, hist bridge gaps, hist package net, and RBOB perp ref (descriptive)')
print('frame            Wmed   Wsd_c  M30mid M40mid  gap30_c gap40_c pkg_hist_c pkg_drift_c  RBOBref  rbob_open')
tab=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); t=d['ts']
    if not (datetime.datetime(2026,12,23,23,50,tzinfo=UTC).timestamp()<=t<=datetime.datetime(2026,12,25,4,31,tzinfo=UTC).timestamp()): continue
    Wf=[m for m in d['markets'] if m['series']=='KXAAAGASW' and m['event'].endswith('26DEC28') and m.get('strike')]
    Mf=[m for m in d['markets'] if m['series']=='KXAAAGASM' and m.get('strike')]
    fw=fitnorm(Wf)
    rb=(d.get('perps') or {}).get('P:KXRBOBFUTURE',{}).get('ref'); rbo=(d.get('perps') or {}).get('P:KXRBOBFUTURE',{}).get('open')
    if not fw: print(datetime.datetime.fromtimestamp(t,UTC).strftime('%m-%d %H:%M:%SZ'),'no W fit'); continue
    mm,ss,_,_=fw; mqf={m['strike']['floor']:m for m in Mf}
    if 3.3 not in mqf or 3.4 not in mqf or any(mqf[k].get('yb') is None or mqf[k].get('ya') is None for k in (3.3,3.4)): print(datetime.datetime.fromtimestamp(t,UTC).strftime('%m-%d %H:%M:%SZ'),'Wmed %.4f M rung missing'%mm,'RBOB',rb); continue
    a30=(mqf[3.3]['yb']+mqf[3.3]['ya'])/2; a40=(mqf[3.4]['yb']+mqf[3.4]['ya'])/2
    g30=(ev(3.3,mm,math.hypot(ss,SIG3))-a30)*100; g40=(ev(3.4,mm,math.hypot(ss,SIG3))-a40)*100
    ph=pkg(mm,ss,mqf,SIG3,0.0)[0]; pd=pkg(mm,ss,mqf,SIG3,-0.015)[0]
    tab.append((t,mm,rb,rbo,ph,pd,g30,g40,a30,a40,ss))
    print('%s  %.4f  %5.2f  %.3f  %.3f  %+6.1f  %+6.1f   %+7.2f    %+7.2f     %s    %s'%(datetime.datetime.fromtimestamp(t,UTC).strftime('%m-%d %H:%M'),mm,ss*100,a30,a40,g30,g40,ph,pd,rb,rbo))
print('\n== REFRESH (b3) RBOB vs the weekly ladder centre (descriptive; frames overlap; NOT a test)')
a,b=tab[0],tab[-1]
print('from %s to %s: W fitted median %+.2fc ; RBOB ref %+.4f $/gal (%+.2fc/gal) ; Wmin %.4f Wmax %.4f ; RBOB min %.4f max %.4f'%(datetime.datetime.fromtimestamp(a[0],UTC).strftime('%m-%d %H:%M'),datetime.datetime.fromtimestamp(b[0],UTC).strftime('%m-%d %H:%M'),(b[1]-a[1])*100,b[2]-a[2],(b[2]-a[2])*100,min(x[1] for x in tab),max(x[1] for x in tab),min(x[2] for x in tab),max(x[2] for x in tab)))
dW=[tab[i+1][1]-tab[i][1] for i in range(len(tab)-1)]; dR=[tab[i+1][2]-tab[i][2] for i in range(len(tab)-1)]
def cor2(x,y):
    mx,my=st.mean(x),st.mean(y); sx=sum((u-mx)**2 for u in x)**.5; sy=sum((u-my)**2 for u in y)**.5
    return sum((u-mx)*(v-my) for u,v in zip(x,y))/(sx*sy) if sx*sy else float('nan')
print('corr of frame-to-frame changes (W median, RBOB ref) = %+.2f over %d changes; corr of levels = %+.2f over %d frames (both overlapping/serial, shown as description only)'%(cor2(dW,dR),len(dW),cor2([x[1] for x in tab],[x[2] for x in tab]),len(tab)))
print('sign agreement of the %d frame-to-frame changes: %d same sign, %d opposite, %d zero in at least one'%(len(dW),sum(1 for x,y in zip(dW,dR) if x*y>0),sum(1 for x,y in zip(dW,dR) if x*y<0),sum(1 for x,y in zip(dW,dR) if x*y==0)))

# ---- APPENDED 12-25 (b4; descriptive only, no decision rule) -----------------------------------------------------------
print('\n== REFRESH (b4) RBOB perp open/closed status and the frames split by it (descriptive)')
fr=list(tab)   # frames WITH a W fit: (t,Wmed,rbob_ref,rbob_open,pkg_hist,pkg_drift,gap30,gap40,M30mid,M40mid,Wsd)
fmt=lambda t: datetime.datetime.fromtimestamp(t,UTC).strftime('%m-%d %H:%M:%SZ')
cl=[x for x in fr if x[3]==0]; lv=[x for x in fr if x[3]==1]
allp=[]   # every frame in range (fit or not): (t, open, ref, nusable, W mids 3.33/3.34/3.35, M mids 3.30/3.40)
for t_,W_,M_ in [(x[0],x[1],x[2]) for x in frames]:
    pass
for f_ in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d_=json.load(gzip.open(f_)); t_=d_['ts']
    if not (datetime.datetime(2026,12,23,23,55,tzinfo=UTC).timestamp()<=t_<=datetime.datetime(2026,12,25,4,31,tzinfo=UTC).timestamp()): continue
    rb_=(d_.get('perps') or {}).get('P:KXRBOBFUTURE',{})
    Wq={m['strike']['floor']:m for m in d_['markets'] if m['series']=='KXAAAGASW' and m['event'].endswith('26DEC28') and m.get('strike')}
    Mq={m['strike']['floor']:m for m in d_['markets'] if m['series']=='KXAAAGASM' and m.get('strike')}
    mid_=lambda q,k: ('%.3f'%((q[k]['yb']+q[k]['ya'])/2)) if k in q and q[k].get('yb') is not None and q[k].get('ya') is not None else ('%s/%s'%(q[k].get('yb'),q[k].get('ya')) if k in q else '--')
    allp.append((t_,rb_.get('open'),rb_.get('ref'),nuse(list(Wq.values())),[mid_(Wq,k) for k in (3.33,3.34,3.35)],[mid_(Mq,k) for k in (3.3,3.4)]))
last_d=json.load(gzip.open(sorted(glob.glob('data/snaps/*/*.json.gz'))[-1]))
rr=(last_d.get('perps') or {}).get('P:KXRBOBFUTURE',{})
firstc=next(x for x in allp if x[1]==0); lastl=[x for x in allp if x[1]==1][-1]
print('newest synced frame RBOB open flag',rr.get('open'),'ref',rr.get('ref'),'ref_ts',rr.get('ref_ts'),'=',fmt(rr['ref_ts']) if rr.get('ref_ts') else None,'next_open',rr.get('next_open'),'=',fmt(rr['next_open']) if rr.get('next_open') else None)
print('last frame in range with RBOB open=1: %s ref %.4f ; first frame with RBOB open=0: %s ref %.4f'%(fmt(lastl[0]),lastl[2],fmt(firstc[0]),firstc[2]))
print('RBOB ref distinct values over the %d closed frames in range: %s'%(sum(1 for x in allp if x[1]==0),sorted(set(x[2] for x in allp if x[1]==0))))
print('frames in range: %d (RBOB live %d, closed %d) ; of these WITH a W fit: %d (RBOB live %d, closed %d)'%(len(allp),sum(1 for x in allp if x[1]==1),sum(1 for x in allp if x[1]==0),len(fr)-1,len(lv)-1,len(cl)))
print('  (the fit-frame counts above exclude the 23:54Z reference frame, which is in the table but outside the range)')
def seg(name,xs):
    if not xs: print('  %-36s n= 0 (no frame)'%name); return
    print('  %-36s n=%2d | W med %.4f-%.4f (last %.4f) | W sd %.2f-%.2fc | M30 mid %.3f-%.3f | M40 mid %.3f-%.3f | gap30 med %+.1fc gap40 med %+.1fc | pkg hist med %+.2fc (min %+.2f max %+.2f) | pkg drift med %+.2fc'%(name,len(xs),min(x[1] for x in xs),max(x[1] for x in xs),xs[-1][1],min(x[10] for x in xs)*100,max(x[10] for x in xs)*100,min(x[8] for x in xs),max(x[8] for x in xs),min(x[9] for x in xs),max(x[9] for x in xs),st.median(x[6] for x in xs),st.median(x[7] for x in xs),st.median(x[4] for x in xs),min(x[4] for x in xs),max(x[4] for x in xs),st.median(x[5] for x in xs)))
rng=[x for x in fr if x[0]>=datetime.datetime(2026,12,23,23,55,tzinfo=UTC).timestamp()]
seg('fit frames in range (all)',rng)
seg('  of which RBOB live (open=1)',[x for x in rng if x[3]==1])
seg('  of which RBOB closed (open=0)',[x for x in rng if x[3]==0])
seg('fit frames new since 12-24 08:06Z',[x for x in rng if x[0]>datetime.datetime(2026,12,24,8,6,tzinfo=UTC).timestamp()])
print('\n  all frames after the last fit frame, RAW quotes only (no method output): time | RBOB open ref | usable W rungs | W mid 3.33 3.34 3.35 | M mid 3.30 3.40')
for x in allp:
    if x[0]>okfr[-1][0]: print('   %s  open=%s ref=%s  usable=%d  W %s  M %s'%(fmt(x[0])[:11],x[1],x[2],x[3],' '.join(x[4]),' '.join(x[5])))

# ---- APPENDED 12-25 (b5; descriptive only): the NEWEST frame in range, whether or not the unchanged W fit exists there -------------
print('\n== REFRESH (b5) newest frame in range, raw quotes (NOT a method output when no W fit; the two-rung M fit below IS the unchanged method and needs no W)')
tsN=frames[-1][0]; WN=frames[-1][1]; MN=frames[-1][2]
print('newest frame',_f(tsN)+'Z','| W fit:',('exists' if fitnorm(WN) else 'NONE (usable rungs %d < 4)'%nuse(WN)))
print('  W (12-28) rungs with a bid or ask, yb/ya:',' '.join('%.2f:%s/%s'%(m['strike']['floor'],m.get('yb'),m.get('ya')) for m in sorted(WN,key=lambda m:m['strike']['floor']) if 3.26<=m['strike']['floor']<=3.40))
print('  M (12-31) rungs, yb/ya:',' '.join('%.2f:%s/%s'%(m['strike']['floor'],m.get('yb'),m.get('ya')) for m in sorted(MN,key=lambda m:m['strike']['floor'])))
mqN={m['strike']['floor']:m for m in MN}
if all(mqN.get(k) and mqN[k].get('yb') is not None and mqN[k].get('ya') is not None for k in (3.3,3.4)):
    z1n=N.inv_cdf((mqN[3.3]['yb']+mqN[3.3]['ya'])/2); z2n=N.inv_cdf((mqN[3.4]['yb']+mqN[3.4]['ya'])/2); sMn=0.1/(z1n-z2n); mMn=3.3+z1n*sMn
    print('  M two-rung fit (unchanged method): 3.30 mid %.3f 3.40 mid %.3f -> median %.4f sd %.2fc ; compare latest-with-W-fit frame %s: median %.4f sd %.2fc'%((mqN[3.3]['yb']+mqN[3.3]['ya'])/2,(mqN[3.4]['yb']+mqN[3.4]['ya'])/2,mMn,sMn*100,_f(ts)+'Z',mM,sM*100))
    print('  package at the touch on the newest frame: price %.2f (buy 3.30 YES at ask %.2f, buy 3.40 NO at 1-bid = %.2f); no bridge probability is computed here because the W fit does not exist'%(mqN[3.3]['ya']-mqN[3.4]['yb'],mqN[3.3]['ya'],1-mqN[3.4]['yb']))
