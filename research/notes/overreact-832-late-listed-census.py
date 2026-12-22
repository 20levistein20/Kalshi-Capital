#!/usr/bin/env python3 -I
"""OVERREACT-832 check B: do strikes batch-listed after the event's first listing open off the shape of the older rungs?
Anchors = rungs of the same event with open <= batch_open - 1800 s (older than, and independent of, the new rung), two-sided, spread<=5c, mid 3-97c.
Fit probit P(S>K)=N((ln c - ln K)/w) by grid least squares; residual = new-rung mid - fit at the rung's FIRST two-sided frame and the next 3 frames.
No perp input, no outcome. Leak-free: the fit uses only the same frame's older rungs."""
import json,gzip,glob,math,collections,datetime as dt,re
R='/home/claude/kalshi-capital/'
ser={'KXGOLDD','KXBRENTD','KXWTI','KXSILVERD','KXCOPPERD','KXNATGASD'}
frames=[json.load(gzip.open(f)) for f in sorted(glob.glob(R+'data/snaps/*/*.json.gz'))]
def N(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def strike(m):
    s=m['id'].rsplit('-T',1)[-1]; return float(s)
ev_open={}
for d in frames:
    for m in d['markets']:
        if m['series'] in ser: ev_open.setdefault(m['event'],{})[m['id']]=m['open']
batches=[]
for e,r in ev_open.items():
    e0=min(r.values()); late=collections.defaultdict(list)
    for k,v in r.items():
        if v>e0+3600: late[v].append(k)
    for v,ks in late.items(): batches.append((e,v,ks))
def two(m): return m.get('yb') is not None and m.get('ya') is not None and m['ya']-m['yb']<=0.05+1e-9 and 0.03<=(m['yb']+m['ya'])/2<=0.97
def fit(anch):
    K=[strike(m) for m in anch]; P=[(m['yb']+m['ya'])/2 for m in anch]
    best=None; kc=sorted(K); lo,hi=kc[0]*0.97,kc[-1]*1.03
    for i in range(400):
        c=lo+(hi-lo)*i/399
        for w in [0.0005*1.06**j for j in range(140)]:
            sse=sum((p-(1-N((math.log(k/c))/w)))**2 for k,p in zip(K,P))
            if best is None or sse<best[0]: best=(sse,c,w)
    return best
rows=[]
print("batches:",len(batches))
for e,v,ks in sorted(batches,key=lambda x:x[1]):
    seen=0
    for d in frames:
        if d['ts']<v: continue
        ms={m['id']:m for m in d['markets'] if m['event']==e}
        anch=[m for i,m in ms.items() if ev_open[e][i]<=v-1800 and two(m)]
        if len(anch)<5: continue
        sse,c,w=fit(anch)
        rms=math.sqrt(sse/len(anch))
        for k in ks:
            m=ms.get(k)
            if m and two(m):
                pf=1-N(math.log(strike(m)/c)/w); mid=(m['yb']+m['ya'])/2
                rows.append((e,k,dt.datetime.fromtimestamp(d['ts'],dt.UTC).strftime('%m-%d %H:%M'),seen,round(mid,3),round(pf,3),round((mid-pf)*100,1),round((m['ya']-m['yb'])*100,1),round(rms*100,2),len(anch)))
        seen+=1
        if seen>=4: break
for r in rows: print(r)
first=[r for r in rows if True]
import statistics as st
by={}
for r in rows: by.setdefault(r[3],[]).append(r[6])
for k,v in sorted(by.items()): print('frame',k,'n',len(v),'mean resid c',round(st.mean(v),2),'mean |resid|',round(st.mean(abs(x) for x in v),2))
