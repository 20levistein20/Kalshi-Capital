import sys,re,math,datetime as dt
sys.path.insert(0,'/home/claude/kalshi-capital')
import numpy as np
from engine import panel
p=panel.prints('/home/claude/kalshi-capital/data')
def parse(k):
    m=re.match(r'K:(KXNATGASD|KXWTI)-(\d\d)([A-Z]{3})(\d\d)(\d\d)$',k)
    if not m: return None
    return m.group(1),dt.datetime.strptime(m.group(2)+m.group(3)+m.group(4),'%y%b%d').date()
S={'KXNATGASD':{},'KXWTI':{}}
for k,v in p.items():
    r=parse(k)
    if r: S[r[0]][r[1]]=v
dates=sorted(set(S['KXNATGASD'])&set(S['KXWTI']))
g=np.array([S['KXNATGASD'][d]['v'] for d in dates]);w=np.array([S['KXWTI'][d]['v'] for d in dates])
BTU=5.8
r=1e4*np.log(g*BTU/w)
N=len(dates)
print('paired days',N,dates[0],dates[-1])
print('ratio level (gas*5.8/WTI): min %.4f mean %.4f max %.4f ; r bp min %.0f mean %.0f max %.0f'%((g*BTU/w).min(),(g*BTU/w).mean(),(g*BTU/w).max(),r.min(),r.mean(),r.max()))
dr=np.diff(r);gap=np.array([(dates[i+1]-dates[i]).days for i in range(N-1)])
print('daily dr bp: sd %.0f, mean abs %.0f, max abs %.0f'%(dr.std(ddof=1),abs(dr).mean(),abs(dr).max()))
print('gaps (calendar days between consecutive paired):',{int(x):int((gap==x).sum()) for x in set(gap)})
for i in np.argsort(-abs(dr))[:6]: print('  big move',dates[i],'->',dates[i+1],'dr=%.0f bp gas %.3f->%.3f wti %.2f->%.2f'%(dr[i],g[i],g[i+1],w[i],w[i+1]))
# signal
W=20;MINP=15
dev=np.full(N,np.nan);z=np.full(N,np.nan)
for t in range(N):
    lo=max(0,t-W);prior=r[lo:t]
    if len(prior)>=MINP:
        dev[t]=r[t]-prior.mean();sd=prior.std(ddof=1);z[t]=dev[t]/sd if sd>0 else np.nan
mid=dates[0]+(dates[-1]-dates[0])/2
print('first signal date',dates[int(np.where(~np.isnan(dev))[0][0])],'half split at',mid)
def f(t,h):
    if t+h>=N: return np.nan
    if (dates[t+h]-dates[t]).days>5*1 and False: pass
    return r[t+h]-r[t]
def cell(k,h):
    rows=[]
    for t in range(N):
        if np.isnan(z[t]) or abs(z[t])<k or t+h>=N: continue
        if (dates[t+h]-dates[t]).days>5: continue
        rows.append((t,-np.sign(dev[t])*(r[t+h]-r[t])))
    return rows
def stats(rows):
    n=len(rows)
    if n==0: return dict(n=0,mean=np.nan,se=np.nan,G=0,se0=np.nan)
    c=np.array([x[1] for x in rows]);m=c.mean()
    wk={}
    for t,cc in rows:
        iso=dates[t].isocalendar();wk.setdefault((iso[0],iso[1]),[]).append(cc-m)
    G=len(wk);ss=sum(sum(v)**2 for v in wk.values())
    se0=math.sqrt(ss)/n
    se=math.sqrt(G/(G-1)*ss)/n if G>1 else np.nan
    return dict(n=n,mean=m,se=se,G=G,se0=se0)
print('\nGRID  k h | n  mean_c  SE(CR1) G  lcb=mean-1.28SE | H1 n mean | H2 n mean | slope f~dev (all days, h) | hit%')
res={}
for k in (1,1.5,2):
    for h in (1,3,5):
        rows=cell(k,h);s=stats(rows)
        h1=[x for x in rows if dates[x[0]]<=mid];h2=[x for x in rows if dates[x[0]]>mid]
        s1=stats(h1);s2=stats(h2)
        # slope of f on dev across all valid days
        ts=[t for t in range(N) if not np.isnan(dev[t]) and t+h<N and (dates[t+h]-dates[t]).days<=5]
        x=np.array([dev[t] for t in ts]);y=np.array([r[t+h]-r[t] for t in ts])
        slope=np.cov(x,y,ddof=1)[0,1]/x.var(ddof=1)
        hit=np.mean([c>0 for _,c in rows])*100 if rows else float('nan')
        lcb=s['mean']-1.28*s['se']
        res[(k,h)]=(s,s1,s2,lcb)
        print(f'k={k:<3} h={h} | n={s["n"]:3d} mean={s["mean"]:8.1f} SE={s["se"]:6.1f} (CR0 {s["se0"]:6.1f}) G={s["G"]:2d} lcb={lcb:8.1f} | H1 n={s1["n"]:2d} m={s1["mean"]:8.1f} | H2 n={s2["n"]:2d} m={s2["mean"]:8.1f} | slope={slope:6.3f} (n={len(ts)}) | hit={hit:4.0f}%')
s,s1,s2,lcb=res[(2,3)]
ok=lcb>=60 and s['G']>=8 and s1['mean']>0 and s2['mean']>0
print('\nDECISION CELL k=2,h=3: mean %.1f SE %.1f lcb %.1f  G=%d  H1 %.1f H2 %.1f'%(s['mean'],s['se'],lcb,s['G'],s1['mean'],s2['mean']))
print('lcb>=60:',lcb>=60,' G>=8:',s['G']>=8,' both halves>0:',s1['mean']>0 and s2['mean']>0,' => ','BUILD' if ok else 'NULL')
# AR1
x=r[:-1];y=r[1:]
phi=np.cov(x,y,ddof=1)[0,1]/x.var(ddof=1)
# SE of phi (OLS)
a=y.mean()-phi*x.mean();res_=y-a-phi*x;se_phi=math.sqrt(res_.var(ddof=2)/((x-x.mean())**2).sum())
print('\nAR1 phi=%.4f se=%.4f half-life=%s days (paired-day steps)'%(phi,se_phi,('%.1f'%(-math.log(2)/math.log(phi)) if 0<phi<1 else 'n/a (phi>=1 or <=0)')))
# AR1 in halves
for nm,sl in (('H1',slice(0,N//2)),('H2',slice(N//2,N))):
    rr=r[sl];xx=rr[:-1];yy=rr[1:];ph=np.cov(xx,yy,ddof=1)[0,1]/xx.var(ddof=1);print(nm,'phi=%.3f'%ph)
# roll test (descriptive)
print('\nROLL (descriptive): last 3 paired trading days of each month + first 2 of next vs others; ds = dr')
months={}
for i,d in enumerate(dates): months.setdefault((d.year,d.month),[]).append(i)
keys=sorted(months);roll=set()
for key in keys:
    idx=months[key]
    for i in idx[-3:]: roll.add(i)
    nxt=(key[0]+(key[1]==12),key[1]%12+1)
    if nxt in months:
        for i in months[nxt][:2]: roll.add(i)
# ds on day i = r[i]-r[i-1]
ds=np.diff(r);isroll=np.array([ (i+1) in roll for i in range(N-1)])
print('roll-day ds n=%d mean|ds|=%.1f mean ds=%.1f ; other n=%d mean|ds|=%.1f mean ds=%.1f ; ratio=%.2f'%(isroll.sum(),abs(ds[isroll]).mean(),ds[isroll].mean(),(~isroll).sum(),abs(ds[~isroll]).mean(),ds[~isroll].mean(),abs(ds[isroll]).mean()/abs(ds[~isroll]).mean()))
# per-month: gas-only roll (25th-28th): sum of ds for dates in 24..29 window vs rest
print('per-month signed ds on roll days (sum), from the month-end/start window:')
for key in keys:
    nxt=(key[0]+(key[1]==12),key[1]%12+1)
    idx=months[key][-3:]+(months[nxt][:2] if nxt in months else [])
    tot=[ds[i-1] for i in idx if i>=1]
    print(' ',key,[str(dates[i]) for i in idx],'ds',[round(x) for x in tot],'sum %.0f'%sum(tot))
# gas-specific window 24th-29th (gas futures expire 3 business days before month start; rolls ~25-28 per task)
print('gas roll window days (24th..29th of any month) vs others')
win=np.array([24<=dates[i+1].day<=29 for i in range(N-1)])
print(' window n=%d mean|ds|=%.1f mean ds=%.1f ; other n=%d mean|ds|=%.1f'%(win.sum(),abs(ds[win]).mean(),ds[win].mean(),(~win).sum(),abs(ds[~win]).mean()))
# gas and wti separately (log returns bp)
lg=1e4*np.diff(np.log(g));lw=1e4*np.diff(np.log(w))
print(' gas |dlog| window %.0f vs other %.0f ; wti window %.0f vs other %.0f'%(abs(lg[win]).mean(),abs(lg[~win]).mean(),abs(lw[win]).mean(),abs(lw[~win]).mean()))
# wall
print('\nwall: taker 48 bp + spreads; HH spread assumed 100 bp -> 148 bp if spread paid once round trip (assumption); bar 60.')
# gas print stamps / wti stamp
print('WTI id-hours by date:',{h:[str(d) for d in dates if S['KXWTI'][d] is not None and True][:0] for h in ()})
