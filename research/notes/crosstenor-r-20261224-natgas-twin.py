"""crosstenor-r-20261224 natgas twin-close measurement.  Read-only, data/snaps only, no network.  Run: python3 -I research/notes/crosstenor-r-20261224-natgas-twin.py
PRE-DECLARED (written before any number was printed):
 On the Dec-24 holiday week KXNATGASD-26DEC2417 (daily, 5 cent / 1 cent lattice) and KXNATGASW-26DEC2417 (weekly, 10 cent grid) settle on ONE print
 (rules text: Henry Hub natural gas price at 5:00 PM EST on December 24, 2026).  CROSSTENOR-613 measured the twin for gold/silver/copper/Brent only (its frames ended
 12-23 14:42Z, before the natgas daily was listed at 12-23 15:12Z).  This script measures natgas.
 T1  hard lock: YES(lo strike)+NO(hi strike) one leg from each ladder, lo<=hi; net per contract = 1 - ask_yes(lo) - (1 - bid_yes(hi)) - fees (ceil(0.07*C*p*(1-p)) per leg, C = min(top sizes,10)).  Bar: >=1 frame net>0.
 T2  soft: normal-CDF fit of each ladder (>=3 two-sided 'greater' rungs, 0.03<mid<0.97, spread<=10c, rms<=3c).  dC = m_D - m_W in W-sds; ATM probability gap dp=0.3989|dC|/s_W.
     Bar: dp >= entry wall (half spreads of the two ATM rungs + both exact fees at C=10) in >= 3 consecutive frames.
 T3  rung-density: W-implied probability at each D strike (monotone linear interpolation of W mids in strike, only D strikes inside the W span with both neighbouring W rungs two-sided),
     minus D mid.  Noise floor = leave-one-out error of the same interpolation on interior W rungs.  Bar: median |gap| >= 2 x LOO error AND executable net > 0 at C>=10.
 T4  perp reference: ladder centre minus HH perp (ref*10 and mid*10; cs 0.1) per frame for D and W (not a trade; reports the basis each ladder carries).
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
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
TAG='26DEC2417'
t5=[];rows=[];lockbest=None;nboth=0;nlock=0;t3=[];loo=[];t4=[]
for fp in frames:
    d=json.load(gzip.open(fp));ts=d['ts']
    D=[m for m in d['markets'] if m['series']=='KXNATGASD' and TAG in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
    W=[m for m in d['markets'] if m['series']=='KXNATGASW' and TAG in m['id'] and m.get('yb') is not None and m.get('ya') is not None]
    if not D or not W: continue
    nboth+=1; hh=d['perps'].get('P:KXHHGASFUTURE'); T=U(ts).strftime('%m-%d %H:%MZ')
    best=None
    for a in D:
        for b in W:
            for lo,hi in ((a,b),(b,a)):
                if lo['strike']['floor']<=hi['strike']['floor']:
                    C=int(min(10,max(0,lo['yas']),max(0,hi['ybs'])))
                    if C<1: continue
                    net=1-(lo['ya']+1-hi['yb'])-(fee(C,lo['ya'])+fee(C,1-hi['yb']))/C
                    if best is None or net>best[0]: best=(net,lo['id'][2:],lo['ya'],hi['id'][2:],hi['yb'],C)
    if best:
        if lockbest is None or best[0]>lockbest[0]: lockbest=best+(T,)
        if best[0]>0: nlock+=1
    mid=lambda q:(q['yb']+q['ya'])/2
    pts=lambda L:[(m['strike']['floor'],mid(m)) for m in L if m['ya']-m['yb']<=0.10 and 0.03<mid(m)<0.97]
    pd_,pw=pts(D),pts(W)
    fd=fit(pd_) if len(pd_)>=3 else None; fw=fit(pw) if len(pw)>=3 else None
    if fd and fw and fd[2]<=0.03 and fw[2]<=0.03:
        dC=fd[0]-fw[0]; dp=0.3989*abs(dC)/fw[1]
        atm=lambda L:min(L,key=lambda m:abs(mid(m)-0.5))
        qd,qw=atm(D),atm(W)
        wall=(qd['ya']-qd['yb'])/2+(qw['ya']-qw['yb'])/2+fee(10,mid(qd))/10+fee(10,mid(qw))/10
        rows.append((T,fd[0],fd[1],len(pd_),fw[0],fw[1],len(pw),dC,dC/fw[1],dp,wall))
        for m in W:   # T5 (exploratory, declared after T2 printed): D-fit normal evaluated at the W wing rungs ABOVE D's top rung (extrapolation, not anchored)
            k=m['strike']['floor']
            if k>max(x for x,_ in pd_)+0.05 and m['yb']>0:
                pdm=1-norm.cdf((k-fd[0])/fd[1]); C=int(min(10,m['ybs']))
                if C>=1: t5.append((T,m['id'][2:],k,m['yb'],pdm,m['yb']-pdm-fee(C,1-m['yb'])/C))
        if hh: t4.append((T,fd[0]-hh['ref']*10,fw[0]-hh['ref']*10,fd[0]-hh['bid']*10,fw[0]-hh['bid']*10))
    # T3 rung density
    Ws=sorted([(m['strike']['floor'],m) for m in W],key=lambda x:x[0])
    two=lambda m:m['ya']-m['yb']<=0.10
    Wq=[(k,mid(m)) for k,m in Ws if two(m)]
    if len(Wq)>=4:
        K=[k for k,_ in Wq];P=[p for _,p in Wq]
        for i in range(1,len(Wq)-1):
            Ki,Pi=K[:i]+K[i+1:],P[:i]+P[i+1:]
            loo.append((T,K[i],P[i]-float(np.interp(K[i],Ki,Pi))))
        for m in D:
            k=m['strike']['floor']
            if two(m) and K[0]<=k<=K[-1] and 0.03<mid(m)<0.97:
                pw_=float(np.interp(k,K,P))
                t3.append((T,m['id'][2:],k,pw_,mid(m),pw_-mid(m),m['ya']-m['yb'],m['yas'],m['ybs']))
print('frames in ledger',len(frames),'; frames with natgas D and W of 26DEC2417 both quoted:',nboth)
print('\nT1 hard lock: frames net>0 =',nlock,'; best =',('%.2fc %s ask %.2f / %s bid %.2f C=%d at %s'%(100*lockbest[0],*lockbest[1:])) if lockbest else 'n/a')
print('\nT2 soft fit (m in $/MMBtu)')
print('frame          m_D      s_D   nD  m_W      s_W   nW   dC     dC/s_W  dp(c)  wall(c)')
for r in rows: print('%s %7.3f %6.3f %3d %7.3f %6.3f %3d %7.3f %7.3f %6.2f %6.2f'%(r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],100*r[9],100*r[10]))
if rows:
    z=np.array([r[8] for r in rows]);dp=np.array([r[9] for r in rows])
    print('n=%d median|dC|/s_W=%.3f max=%.3f; median dp=%.2fc max dp=%.2fc; median wall=%.2fc; frames dp>=wall: %d; median s_D/s_W=%.3f'%(len(rows),np.median(abs(z)),abs(z).max(),100*np.median(dp),100*dp.max(),100*np.median([r[10] for r in rows]),sum(1 for r in rows if r[9]>=r[10]),np.median([r[2]/r[5] for r in rows])))
    print('median signed dC=%.4f ; share of frames with m_D<m_W: %.2f'%(np.median([r[7] for r in rows]),np.mean([r[7]<0 for r in rows])))

print('\nT3 rung density: W-linear-interpolated probability at D strikes minus D mid')
if t3:
    g=np.array([r[5] for r in t3]);
    print('n D-rung-frames=%d; median gap=%.2fc; median |gap|=%.2fc; p90 |gap|=%.2fc; max |gap|=%.2fc'%(len(g),100*np.median(g),100*np.median(abs(g)),100*np.percentile(abs(g),90),100*abs(g).max()))
else: print('none')
if loo:
    e=np.array([r[2] for r in loo]); print('LOO error of the same interpolation on interior W rungs: n=%d median |e|=%.2fc p90=%.2fc  (the 10c-grid chord error; a gap below about 2x this is noise)'%(len(e),100*np.median(abs(e)),100*np.percentile(abs(e),90)))
# executable T3: buy the cheap side of a D rung versus the W-interpolated value; fee exact at C=min(size,10)
ex=[]
for r in t3:
    T,i,k,pw_,pdmid,gap,spr,yas,ybs=r
    # D mid below W-interp -> buy D YES at ask; above -> buy D NO (sell YES at bid)
    pass
print('\nT4 ladder centre minus HH perp (x10): frame, D-ref, W-ref, D-bid, W-bid  (first, median, last)')
if t4:
    a=np.array([r[1:] for r in t4]); print(t4[0],'\nmedian',np.median(a,axis=0),'\nlast',t4[-1])

print('\nT5 EXPLORATORY (declared after T2 printed; extrapolation beyond the daily lattice, not an anchored fair, NOT a pass criterion): buy NO on a W wing rung when D-fit normal P(>k) < W yes bid')
byk=collections.defaultdict(list)
for r in t5: byk[r[1]].append(r)
for k,v in sorted(byk.items()):
    e=np.array([r[5] for r in v]);print('%-26s frames=%2d  median W yes-bid=%.3f  median D-fit P=%.3f  median net edge of NO=%.2fc  share>0=%.2f'%(k,len(v),np.median([r[3] for r in v]),np.median([r[4] for r in v]),100*np.median(e),np.mean(e>0)))
