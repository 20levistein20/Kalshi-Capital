"""CROSSTENOR-613 measurement (read-only, data/snaps only, no network).  Run: python3 -I research/notes/crosstenor_613_twin_close.py
Pre-declared (before any number was printed):
 PART A  Twin-close pairs.  On the Dec-24 holiday week Kalshi lists a DAILY beside the WEEKLY on ONE close for gold/silver/copper (18:45Z) and Brent (22:00Z)
         (CROSSTENOR-612 section B found no Dec-24 daily; the D events appear in the ledger from 12-23 10:38Z).  Same underlying, same instant, same rules text, so the
         two ladders are one random variable.  A1 = hard lock: buy YES(lo strike) + NO(hi strike), lo <= hi, one leg from each series, pays >= $1;
         net = 1 - ask_yes(lo) - (1 - bid_yes(hi)) - exact taker fee per leg (ceil(0.07*C*p*(1-p)) to the cent, C = min(top sizes, 10)).  Pass bar: any frame with net > 0.
         A2 = soft: fit each ladder to a normal CDF (median m, sd s; >=3 two-sided 'greater' rungs 0.03<mid<0.97, spread<=10c, rms<=3c); report dC = m_D - m_W in $ and in W-sd, and
         the ATM probability gap dp = 0.3989*|dC|/s.  Pass bar: dp >= the one-way entry wall of the pair (spread of the two ATM rungs + both fees), >= 3 frames in a row.
 PART B  Negative forward variance census.  For ANY two events of one underlying with close_1 < close_2, a martingale has Var(S_2) >= Var(S_1), so sd_2 >= sd_1 (in the same units).
         Fit all events (>=4 rungs, rms<=3c, s/m<0.25) in every frame; count frames where sd_2 < sd_1 and print the worst ratio.  Pass bar: >= 3 distinct (pair, UTC-day) clusters with
         sd_2/sd_1 < 0.9 and both ladders >= 3 h from close.
"""
import gzip,json,glob,math,datetime,collections
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
def fee(C,p): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100.0
def fit(pts):
    K=np.array([k for k,_ in pts]);P=np.array([p for _,p in pts]);o=np.argsort(K)
    mu0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));sd0=max((K.max()-K.min())/3,1e-9);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[mu0,s0])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1])),float(np.sqrt(2*best.cost/len(K)))
TW={'GOLD':('KXGOLDD','KXGOLDW','26DEC2413'),'SILVER':('KXSILVERD','KXSILVERW','26DEC2413'),'COPPER':('KXCOPPERD','KXCOPPERW','26DEC2413'),'BRENT':('KXBRENTD','KXBRENTW','26DEC2417')}
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
print('frames',len(frames),U(json.load(gzip.open(frames[0]))['ts']).strftime('%m-%d %H:%MZ'),'->',U(json.load(gzip.open(frames[-1]))['ts']).strftime('%m-%d %H:%MZ'))
# ---------------- PART A
first={}; lockbest={u:None for u in TW}; nframes=collections.Counter(); nlock=collections.Counter(); rowsA=[]
gap_series=collections.defaultdict(list)
for fp in frames:
    d=json.load(gzip.open(fp)); ts=d['ts']
    for u,(Ds,Ws,tag) in TW.items():
        D=[m for m in d['markets'] if m['series']==Ds and tag in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
        W=[m for m in d['markets'] if m['series']==Ws and tag in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
        if D: first.setdefault(u,U(ts).strftime('%m-%d %H:%MZ'))
        if not D or not W: continue
        nframes[u]+=1
        best=None
        for a in D:
            for b in W:
                for lo,hi in ((a,b),(b,a)):
                    if lo['strike']['floor']<=hi['strike']['floor']:
                        C=int(min(10,max(0,lo['yas']),max(0,hi['ybs']))) 
                        if C<1: continue
                        cost=lo['ya']+1-hi['yb']; net=1-cost-(fee(C,lo['ya'])+fee(C,1-hi['yb']))/C
                        if best is None or net>best[0]: best=(net,lo['id'][2:],lo['ya'],hi['id'][2:],hi['yb'],C)
        if best:
            if lockbest[u] is None or best[0]>lockbest[u][0]: lockbest[u]=best+(U(ts).strftime('%m-%d %H:%MZ'),)
            if best[0]>0: nlock[u]+=1
        # soft fit
        def pts(L): return [(m['strike']['floor'],(m['yb']+m['ya'])/2) for m in L if (m.get('strike') or {}).get('type')=='greater' and m['ya']-m['yb']<=0.10 and 0.03<(m['yb']+m['ya'])/2<0.97]
        pd_,pw=pts(D),pts(W)
        if len(pd_)>=3 and len(pw)>=4:
            a=fit(pd_);b=fit(pw)
            if a[2]<=0.03 and b[2]<=0.03:
                dC=a[0]-b[0]; dp=0.3989*abs(dC)/b[1]
                def atm(L):
                    q=min([m for m in L if (m.get('strike') or {}).get('type')=='greater'],key=lambda m:abs((m['yb']+m['ya'])/2-0.5)); return q
                qd,qw=atm(D),atm(W); mid=lambda q:(q['yb']+q['ya'])/2
                wall=(qd['ya']-qd['yb'])/2+(qw['ya']-qw['yb'])/2+fee(10,mid(qd))/10+fee(10,mid(qw))/10   # buy the cheap rung's YES at ask, sell the dear one by buying NO at its ask: half spread each + exact fee at C=10
                rowsA.append((u,U(ts).strftime('%m-%d %H:%MZ'),a[0],a[1],len(pd_),b[0],b[1],len(pw),dC,dC/b[1],dp,wall))
print('\nPART A1 hard lock scan (YES lo + NO hi, one leg each from D and W of the same close)')
print('underlying  first D frame   frames D&W both quoted   frames with net>0   best net per contract (cents)   best pair')
for u in TW:
    lb=lockbest[u]
    print('%-10s  %-14s  %5d                    %4d                %s'%(u,first.get(u,'-'),nframes[u],nlock[u],('%.2f  %s ask %.2f / %s bid %.2f C=%d at %s'%(100*lb[0],lb[1],lb[2],lb[3],lb[4],lb[5],lb[6])) if lb else 'n/a'))
print('\nPART A2 soft fit, D minus W centre on the same close (every frame with a valid fit on both)')
print('und     frame          m_D        s_D   nD  m_W        s_W   nW   dC($)    dC/s_W   ATM prob gap dp(c)  wall(c)')
byu=collections.defaultdict(list)
for r in rowsA: byu[r[0]].append(r)
for u,rs in byu.items():
    for r in rs: print('%-7s %s %10.3f %8.3f %3d %10.3f %8.3f %3d %8.3f %8.3f %8.2f %8.2f'%(r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],100*r[10],100*r[11]))
    dp=np.array([r[10] for r in rs]); z=np.array([r[9] for r in rs])
    print('  %s: n=%d  median|dC|/s_W=%.3f  max|dC|/s_W=%.3f  median dp=%.2fc  max dp=%.2fc  median wall=%.2fc, frames with dp>=wall: %d'%(u,len(rs),np.median(abs(z)),abs(z).max(),100*np.median(dp),100*dp.max(),100*np.median([r[11] for r in rs]),sum(1 for r in rs if r[10]>=r[11])))
# ---------------- PART B
UND={'BRENT':['KXBRENTD','KXBRENTW','KXBRENTMON'],'GOLD':['KXGOLDD','KXGOLDW','KXGOLDMON','KXGOLDDIRY'],'SILVER':['KXSILVERD','KXSILVERW','KXSILVERMON'],'NATGAS':['KXNATGASD','KXNATGASW','KXNATGASMON'],'COPPER':['KXCOPPERD','KXCOPPERW','KXCOPPERMON'],'WTI':['KXWTI','KXWTIDIRY']}
tot=collections.Counter(); viol=collections.Counter(); worst={}; clusters=collections.defaultdict(set); ratios=collections.defaultdict(list)
for fp in frames:
    d=json.load(gzip.open(fp)); ts=d['ts']
    ev=collections.defaultdict(list)
    sers={s for l in UND.values() for s in l}
    for m in d['markets']:
        if m['series'] in sers and m['close']>ts+3*3600 and m.get('yb') is not None and m.get('ya') is not None and (m.get('strike') or {}).get('type')=='greater' and m['ya']-m['yb']<=0.08:
            p=(m['yb']+m['ya'])/2
            if 0.03<p<0.97: ev[(m['series'],m['close'])].append((m['strike']['floor'],p))
    fits={k:fit(v) for k,v in ev.items() if len(v)>=4}
    fits={k:(a,b) for k,(a,b,c) in fits.items() if c<=0.03 and b/a<0.25}
    for u,ss in UND.items():
        es=sorted([(k[1],k[0],v) for k,v in fits.items() if k[0] in ss])
        for i in range(len(es)):
            for j in range(i+1,len(es)):
                (c1,s1,(m1,sd1)),(c2,s2,(m2,sd2))=es[i],es[j]
                if c2-c1<3600: continue
                r=sd2/sd1*(m1/m2); tot[u]+=1; ratios[u].append(r)
                if r<1.0:
                    viol[u]+=1
                    if r<0.9: clusters[u].add((s1,s2,U(ts).strftime('%m-%d')))
                    if u not in worst or r<worst[u][0]: worst[u]=(r,s1,U(c1).strftime('%m-%d %H:%MZ'),s2,U(c2).strftime('%m-%d %H:%MZ'),U(ts).strftime('%m-%d %H:%MZ'))
print('\nPART B forward-variance census: sd_2/sd_1 (price-normalised) for every ordered pair of same-underlying events in a frame (both >=3 h from close, c2-c1>=1 h)')
print('und      pairs   ratio<1   share   ratio<0.9 clusters   min ratio   (worst pair)  | median ratio  p10 ratio')
for u in UND:
    if tot[u]==0: print(u,'no pairs'); continue
    w=worst.get(u)
    print('%-8s %6d %8d %7.3f %12d %12.3f   %s | %.3f %.3f'%(u,tot[u],viol[u],viol[u]/tot[u],len(clusters[u]),w[0] if w else float('nan'),w[1:] if w else '', np.median(ratios[u]),np.percentile(ratios[u],10)))
print('\nSIGNIFICANCE: PART B pass bar needs >= 3 clusters with ratio<0.9; count above. PART A pass bar: net>0 lock or dp >= wall for >= 3 consecutive frames.')
