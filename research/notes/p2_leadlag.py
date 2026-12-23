"""P2 quant 2026-12-23: lead-lag between Brent and WTI perps on hourly closes (30-day cache).
Is next-hour WTI (or Brent) return predictable from the other leg's last hour? Day-cluster bootstrap.
Drops the 11-24/25 bad Brent print (hours 11-24 21:00Z..11-25 02:00Z). Closed-book hours excluded (needs consecutive hourly stamps)."""
import json, datetime as dt, random, math, statistics as st
random.seed(7)
d=json.load(open('data/cache/perp_candles.json'))['candles']
S=lambda t:{int(r[0]):r[4] for r in d[t]}
W,B=S('KXWTIFUTURE'),S('KXBRENTFUTURE')
bad0=int(dt.datetime(2026,11,24,20,0,tzinfo=dt.timezone.utc).timestamp()); bad1=int(dt.datetime(2026,11,25,3,0,tzinfo=dt.timezone.utc).timestamp())
ts=[t for t in sorted(set(W)&set(B)) if not bad0<=t<=bad1]
rows=[]
for a,b,c in zip(ts,ts[1:],ts[2:]):
    if b-a==3600 and c-b==3600:
        rw0=math.log(W[b]/W[a]); rb0=math.log(B[b]/B[a]); rw1=math.log(W[c]/W[b]); rb1=math.log(B[c]/B[b])
        rows.append((dt.datetime.fromtimestamp(b,dt.timezone.utc).date(),rw0,rb0,rw1,rb1))
print('n pairs',len(rows))
def ols(x,y):
    mx,my=st.fmean(x),st.fmean(y); sxx=sum((a-mx)**2 for a in x); b=sum((a-mx)*(c-my) for a,c in zip(x,y))/sxx
    return b
def corr(x,y):
    mx,my=st.fmean(x),st.fmean(y); sxy=sum((a-mx)*(c-my) for a,c in zip(x,y)); return sxy/math.sqrt(sum((a-mx)**2 for a in x)*sum((c-my)**2 for c in y))
days=sorted({r[0] for r in rows}); by={dd:[r for r in rows if r[0]==dd] for dd in days}
def stat(rs):
    out={}
    out['WTI1 on Brent0 - WTI0']=ols([r[2]-r[1] for r in rs],[r[3] for r in rs])
    out['Brent1 on WTI0 - Brent0']=ols([r[1]-r[2] for r in rs],[r[4] for r in rs])
    out['spread1 on spread0 (MR if <0)']=ols([r[2]-r[1] for r in rs],[r[4]-r[3] for r in rs])
    out['corr WTI1~Brent0']=corr([r[2] for r in rs],[r[3] for r in rs])
    out['corr Brent1~WTI0']=corr([r[1] for r in rs],[r[4] for r in rs])
    return out
pt=stat(rows); boot={k:[] for k in pt}
for _ in range(2000):
    smp=[r for dd in random.choices(days,k=len(days)) for r in by[dd]]
    s=stat(smp)
    for k in s: boot[k].append(s[k])
sdw=st.pstdev([r[3] for r in rows]); print('hourly sd WTI ret %.4f (%.0f bps)'%(sdw,sdw*1e4))
for k in pt:
    b=sorted(boot[k]); print(f'{k:34s} {pt[k]:+.3f}  95% day-cluster CI [{b[50]:+.3f}, {b[1949]:+.3f}]')
