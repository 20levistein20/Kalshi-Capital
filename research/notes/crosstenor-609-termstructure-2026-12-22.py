"""CROSSTENOR-609: ladder-only implied-vol term structure across tenors of one underlying (daily / weekly / month-end), and
whether the month-end premium is a clock artefact.  Read-only: data/snaps/*/*.json.gz, data/cache/perp_candles.json.
Frozen at the 2026-12-22 08:32Z frame (no later data).  Run: python3 -I research/notes/crosstenor-609-termstructure-2026-12-22.py
Fit: per (frame, event) least-squares  P(S>K) = 1 - Phi((K-mu)/sd)  on `greater` rungs with spread <= 8c and 0.03 < mid < 0.97, >= 4 rungs.
Clock: T_trade = hours between frame and close counting Mon-Fri 23 h/day (22-23Z break closed), Sat closed, Sun open from 23Z,
Dec 25 and Jan 1 closed (Dec 24 counted as a full day: an upper bound on trading time).  Implied vol = sd/mu * sqrt(252*23/T_trade)."""
import gzip,json,glob,math,datetime,collections,statistics
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
FREEZE=U(0).replace(year=2026,month=12,day=22,hour=8,minute=33).timestamp()
UND={'BRENT':['KXBRENTD','KXBRENTW','KXBRENTMON'],'GOLD':['KXGOLDD','KXGOLDW','KXGOLDMON','KXGOLDDIRY'],
 'SILVER':['KXSILVERD','KXSILVERW','KXSILVERMON'],'NATGAS':['KXNATGASD','KXNATGASW','KXNATGASMON'],
 'COPPER':['KXCOPPERD','KXCOPPERW','KXCOPPERMON'],'WTI':['KXWTI','KXWTIDIRY']}
S2U={s:u for u,l in UND.items() for s in l}
HOL={(2026,12,25),(2027,1,1)}
def trade_h(t0,t1):
    h=0.0;t=t0
    while t<t1:
        dt=U(t);wd=dt.weekday();hr=dt.hour+dt.minute/60
        o=True
        if wd==5:o=False
        elif wd==4 and hr>=22:o=False
        elif wd==6 and hr<23:o=False
        elif 22<=hr<23:o=False
        if (dt.year,dt.month,dt.day) in HOL:o=False
        if o:h+=0.25
        t+=900
    return h
def fit(pts):
    K=np.array([k for k,_ in pts]);P=np.array([p for _,p in pts]);w=K.max()-K.min()
    o=np.argsort(K);mu0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));sd0=max(w/3,1e-9);best=None
    for s0 in (sd0*.3,sd0,sd0*3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[mu0,s0])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1]))
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
rows=[];last=None
for f in frames:
    d=json.load(gzip.open(f));ts=d['ts']
    if ts>FREEZE:continue
    last=(f,d)
    ev=collections.defaultdict(list)
    for m in d['markets']:
        s=m['series']
        if s in S2U and m.get('strike') and m['strike'].get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None and m['close']>ts and m['ya']-m['yb']<=0.08:
            p=(m['yb']+m['ya'])/2
            if 0.03<p<0.97: ev[(s,m['close'])].append((m['strike']['floor'],p))
    for (s,c),pts in ev.items():
        if len(pts)>=4:
            mu,sd=fit(pts);rows.append((ts,S2U[s],s,c,len(pts),mu,sd,trade_h(ts,c)))
print('frames used',len(frames),'last frame',last[0],'fit rows',len(rows))

# ---- S1: clock test on the five Monday-22:00Z daily events across the weekend (no trading hour elapses Sat 23:30Z -> Sun 22:30Z)
c21=datetime.datetime(2026,12,21,22,0,tzinfo=datetime.UTC).timestamp()
w0=datetime.datetime(2026,12,19,23,30,tzinfo=datetime.UTC).timestamp();w1=datetime.datetime(2026,12,20,22,30,tzinfo=datetime.UTC).timestamp()
print('\nS1 clock test: Mon 12-21 22:00Z daily ladders. rel_sd = fitted sd/mu. First 4 vs last 4 frames of Sat23:30Z-Sun22:30Z.')
print('calendar-clock prediction of rel_sd ratio = sqrt(Tcal_end/Tcal_start); trading-clock prediction ~ 1.00 (T_trade constant)')
for u,s in [('BRENT','KXBRENTD'),('GOLD','KXGOLDD'),('SILVER','KXSILVERD'),('NATGAS','KXNATGASD'),('COPPER','KXCOPPERD')]:
    v=sorted([r for r in rows if r[2]==s and r[3]==c21 and w0<=r[0]<=w1])
    a=v[:4];b=v[-4:]
    ra=statistics.mean(x[6]/x[5] for x in a);rb=statistics.mean(x[6]/x[5] for x in b)
    tca=statistics.mean((c21-x[0])/3600 for x in a);tcb=statistics.mean((c21-x[0])/3600 for x in b)
    print(f'  {u:7s} n={len(v):2d} rel_sd start {ra:.5f} end {rb:.5f} ratio {rb/ra:.3f} | calendar pred {math.sqrt(tcb/tca):.3f} trading pred 1.000 | Tcal {tca:.1f}->{tcb:.1f} h | Ttrade {statistics.mean(x[7] for x in a):.1f}->{statistics.mean(x[7] for x in b):.1f}')
# same for month-end ladders (low power: calendar predicts only a few %)
cm=datetime.datetime(2026,12,31,22,0,tzinfo=datetime.UTC).timestamp()
print('  month-end ladders over the same window (calendar pred small):')
for u,s in [('BRENT','KXBRENTMON'),('GOLD','KXGOLDMON'),('SILVER','KXSILVERMON'),('NATGAS','KXNATGASMON')]:
    v=sorted([r for r in rows if r[2]==s and w0<=r[0]<=w1]);a=v[:4];b=v[-4:]
    ra=statistics.mean(x[6]/x[5] for x in a);rb=statistics.mean(x[6]/x[5] for x in b)
    tca=statistics.mean((cm-x[0])/3600 for x in a);tcb=statistics.mean((cm-x[0])/3600 for x in b)
    print(f'  {u:7s} n={len(v):2d} ratio {rb/ra:.3f} calendar pred {math.sqrt(tcb/tca):.3f} trading pred 1.000')

# ---- S2: true weekend variance share of the 24/7 metal perps (hourly candles, last 30 days)
cd=json.load(open('data/cache/perp_candles.json'))['candles']
print('\nS2 realised hourly sd by period, hourly candles 2026-11-22..12-22 (contiguous 1 h returns only)')
for k in ('KXGOLDPERP','KXSILVERPERP'):
    c=cd[k];wk=[];wd=[]
    for a,b in zip(c,c[1:]):
        if b[0]-a[0]!=3600:continue
        r=math.log(b[4]/a[4]);dt=U(b[0]);w=dt.weekday()
        (wk if (w in (5,6) or (w==4 and dt.hour>=22)) else wd).append(r)
    sw=math.sqrt(sum(x*x for x in wk)/len(wk))*1e4;sd_=math.sqrt(sum(x*x for x in wd)/len(wd))*1e4
    print(f'  {k}: weekend n={len(wk)} sd/hr {sw:.2f} bp; weekday n={len(wd)} sd/hr {sd_:.2f} bp; weekend/weekday variance per hour = {(sw/sd_)**2:.3f}')

# ---- S3: term structure over the 18 most recent open-perp frames (>= 12-21 23:30Z)
t0=datetime.datetime(2026,12,21,23,30,tzinfo=datetime.UTC).timestamp()
print('\nS3 term structure, frames 12-21 23:30Z .. 12-22 08:32Z. iv_trade = sd/mu*sqrt(252*23/T_trade); iv_cal = same with T_cal (hours to close)')
def med(x):return statistics.median(x)
RV={}
H=252*23
for k,u in {'KXBRENTFUTURE':'BRENT','KXWTIFUTURE':'WTI','KXGOLDPERP':'GOLD','KXSILVERPERP':'SILVER','KXHHGASFUTURE':'NATGAS','KXCOPPERPERP':'COPPER'}.items():
    c=cd[k];lastc=c[-1][0];res=[]
    for w in (7,14,30):
        tot=0;n=0
        for a,b in zip(c,c[1:]):
            if b[0]<lastc-w*86400 or a[4]<=0 or b[4]<=0:continue
            r=math.log(b[4]/a[4]);tot+=r*r
            if b[0]-a[0]<=3601:n+=1
        res.append(math.sqrt(tot/n*H))
    RV[u]=res
tab={}
for u,lst in UND.items():
    for s in lst:
        v=[r for r in rows if r[2]==s and r[0]>=t0]
        if not v:continue
        # nearest-close event only for dailies: keep the earliest close
        cmin=min(r[3] for r in v);v=[r for r in v if r[3]==cmin]
        ivt=[r[6]/r[5]*math.sqrt(H/r[7]) for r in v if r[7]>0.5]
        ivc=[r[6]/r[5]*math.sqrt(365*24/((r[3]-r[0])/3600)) for r in v]
        tab[(u,s)]=(med(ivt),med(ivc),len(v),U(cmin).strftime('%m-%d %H:%MZ'),med([r[7] for r in v]),med([(r[3]-r[0])/3600 for r in v]))
for u,lst in UND.items():
    print(f' {u}: rv7/14/30 (all returns / trading hr, annualised 252*23) = {RV[u][0]:.3f}/{RV[u][1]:.3f}/{RV[u][2]:.3f}')
    base=None
    for s in lst:
        if (u,s) not in tab:continue
        a=tab[(u,s)]
        if base is None:base=a[0]
        print(f'    {s:11s} close {a[3]} n={a[2]:2d} Ttrade {a[4]:6.1f} h Tcal {a[5]:6.1f} h | iv_trade {a[0]:.3f} iv_cal {a[1]:.3f} | ratio to first tenor (trade clock) {a[0]/base:.3f}')

# ---- S4: month-end rung table at the freeze frame, three fair-vol choices
print('\nS4 month-end ladders at the freeze frame: fair = digital N-model centred on the ladder\'s own fitted mu (no basis), sd = mu*sigma*sqrt(T_trade/(252*23)).')
print('   sigma choices: iv_D (daily-ladder implied, S3), rv14, rv30.  Net = taker edge per contract after ceil(0.07*C*P*(1-P)) at C=100 on the cheaper side.')
f,d=last;ts=d['ts']
def fee(C,P):return math.ceil(0.07*C*P*(1-P)*100-1e-9)/100
for u,s in [('BRENT','KXBRENTMON'),('GOLD','KXGOLDMON'),('SILVER','KXSILVERMON'),('NATGAS','KXNATGASMON')]:
    ms=[m for m in d['markets'] if m['series']==s and m.get('strike') and m['strike'].get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None]
    pts=[(m['strike']['floor'],(m['yb']+m['ya'])/2) for m in ms if 0.03<(m['yb']+m['ya'])/2<0.97 and m['ya']-m['yb']<=0.08]
    mu,sd=fit(pts);T=trade_h(ts,ms[0]['close'])
    ivD=tab[(u,UND[u][0])][0];ivMON=sd/mu*math.sqrt(H/T)
    print(f' {u}: MON fitted mu {mu:.4g} sd {sd:.4g} T_trade {T:.1f} h; iv_MON {ivMON:.3f}  iv_D {ivD:.3f}  rv14 {RV[u][1]:.3f} rv30 {RV[u][2]:.3f}')
    for lab,sig in (('iv_D',ivD),('rv14',RV[u][1]),('rv30',RV[u][2])):
        sdf=mu*sig*math.sqrt(T/H);npos=0;best=[];tot=0
        for m in sorted(ms,key=lambda m:m['strike']['floor']):
            K=m['strike']['floor'];pf=1-norm.cdf((K-mu)/sdf);yb,ya=m['yb'],m['ya']
            # buy YES at ya: pf-ya ; buy NO at 1-yb: yb-pf
            e1=pf-ya-fee(100,ya)/100;e2=(yb-pf)-fee(100,1-yb)/100
            e,side=(e1,'YES@%.2f'%ya) if e1>=e2 else (e2,'NO@%.2f'%(1-yb))
            if e>0:
                npos+=1;px=ya if side[0]=='Y' else 1-yb;sz=float(m['yas'] if side[0]=='Y' else m['ybs'])
                lots=min(0.5*sz,500.0/px)   # 50% of displayed size, and the 0.5%-of-$100k worst-case-loss cap per market
                tot+=e*lots;best.append((round(float(e)*100,2),float(K),side,round(float(pf),3),round(sz,0),round(lots,0)))
        best.sort(reverse=True)
        print(f'    fair sigma={lab} {sig:.3f}: rungs {len(ms)} net>0 after fee: {npos}; ladder dust = sum(net*lots) = ${tot:.2f}; top (net c, strike, side, fair, size, lots): {best[:3]}')

# ---- S5: pre-registered clock path for the month-end ladder (what a calendar-clock quoter would imply)
print('\nS5 T_cal / T_trade to the Dec-31 22:00Z close at checkpoints (a calendar-clock quoter\'s trading-clock iv premium = sqrt of this ratio)')
for lab,dt in [('Dec22 08:30Z',(12,22,8,30)),('Dec23 12:00Z',(12,23,12,0)),('Dec24 21:00Z',(12,24,21,0)),('Dec27 22:00Z',(12,27,22,0)),('Dec28 06:00Z',(12,28,6,0)),('Dec29 12:00Z',(12,29,12,0)),('Dec30 12:00Z',(12,30,12,0))]:
    t=datetime.datetime(2026,dt[0],dt[1],dt[2],dt[3],tzinfo=datetime.UTC).timestamp()
    tc=(cm-t)/3600;tt=trade_h(t,cm)
    print(f'  {lab}: T_cal {tc:6.1f} h  T_trade {tt:6.1f} h  ratio {tc/tt:.3f}  sqrt {math.sqrt(tc/tt):.3f}  rel. variance remaining under calendar clock vs trading clock')

# ---- S6: best case for the calendar-clock hypothesis across the Christmas closure (Dec 24 21:00Z -> Dec 27 22:00Z)
print('\nS6 if a month-end quoter ran a calendar clock, sd would fall by sqrt(96/169) across the closure while T_trade stays 94 -> 92 h')
f,d=last;ratio=math.sqrt(96/169);print('  sd ratio',round(ratio,3))
sp=[]
for s_ in ('KXBRENTMON','KXGOLDMON','KXSILVERMON','KXNATGASMON'):
    for m in d['markets']:
        if m['series']==s_ and m.get('yb') is not None and m.get('ya') is not None and 0.03<(m['yb']+m['ya'])/2<0.35: sp.append(m['ya']-m['yb'])
print('  month-end rungs with mid 3-35c at the freeze frame: n',len(sp),'median spread %.3f'%statistics.median(sp),'p25 %.3f p75 %.3f'%tuple(np.percentile(sp,[25,75])))
for z in (1.0,1.5,2.0):
    p0=1-norm.cdf(z);p1=1-norm.cdf(z/ratio)
    f0=fee(100,p0)/100;f1=fee(100,p1)/100
    print(f'  rung at +{z} sd: fair {p0:.4f} -> {p1:.4f}; decay {100*(p0-p1):.2f}c; fees {100*f0:.2f}c + {100*f1:.2f}c; median round-trip spread {100*statistics.median(sp):.1f}c; net {100*(p0-p1-f0-f1-statistics.median(sp)):.2f}c per contract')
