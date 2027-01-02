#!/usr/bin/env python3
"""Is a ladder too wide for the time that is left? The ladder's own implied width against the settlement value.

Fable improvement run 2027-01-02 06:45Z. Read-only, IN SAMPLE ONLY (engine.panel readers with the default hold-out
mode: no market closing before the boundary is read). Per event and horizon: a probit line through the two-sided
'greater' rungs (mid 4-96c, spread at most 10c, 3 rungs or more) gives a centre c and a width s; z = (v - c) / s with
v the settlement value Kalshi published. rms z under 1 = the ladder was too wide. Part 2 replays, at the quoted
bid and ask after the taker fee, a rule that shrinks the width by the rms z of the series' EARLIER events only
(15 or more, 10 pseudo-events at 1) and buys any rung with 3c of edge: it does not pay (see the note beside this).
Run from the repo root: python3 research/notes/code/fable_ladder_width.py
"""
import sys, math, collections, statistics, time, json
sys.path.insert(0,'.'); sys.path.insert(0,'scripts')
from engine import panel, fine
from statistics import NormalDist
N=NormalDist()
cfg=json.load(open('config/fund.json'))
offs=fine.offsets(cfg)
hm=panel.history_markets('data')
val={mid:ln.get('v') for mid,ln in hm.items()}
res={mid:ln.get('res') for mid,ln in hm.items()}
WIN={1:(0.5,1.5),2:(1.5,2.5),3:(2.5,3.5),6:(5,7),12:(11,13),24:(23,25)}
got={w:{} for w in WIN}
t0=time.time()
for fr in panel.history_frames('data'):
    ts=fr['ts']; per={}
    for m in fr['markets']:
        st=(m.get('strike') or {})
        if st.get('type')!='greater' or st.get('floor') is None: continue
        settle=fine.settle_of(m,offs)
        if settle<=ts: continue
        yb,ya=m.get('yb'),m.get('ya')
        if yb is None or ya is None or not 0<yb<ya<1: continue
        per.setdefault((m['series'],m['event'],settle),[]).append((st['floor'],yb,ya,m['id'],m.get('volh') or 0))
    for (s,ev,settle),rows in per.items():
        h=(settle-ts)/3600
        for w,(lo,hi) in WIN.items():
            if lo<=h<=hi:
                cur=got[w].get((s,ev))
                if cur is None or ts>cur[0]: got[w][(s,ev)]=(ts,settle,rows)

# ---- part 1: rms z by series and horizon
def fit(rows):
    pts=[(k,0.5*(yb+ya)) for k,yb,ya,_,_ in rows if ya-yb<=0.10+1e-9 and 0.04<=0.5*(yb+ya)<=0.96]
    if len(pts)<3: return None
    xs=[k for k,_ in pts]; ys=[N.inv_cdf(p) for _,p in pts]
    mx=statistics.fmean(xs); my=statistics.fmean(ys)
    sxx=sum((x-mx)**2 for x in xs)
    if sxx<=0: return None
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
    if b>=0: return None
    s=-1/b; c=mx+my*s
    return c,s,len(pts)
for w in got:
    by=collections.defaultdict(list)
    for (s,ev),(ts,settle,rows) in got[w].items():
        f=fit(rows)
        v=val.get(rows[0][3])
        if f is None or v is None: continue
        c,sg,n=f
        by[s].append(((v-c)/sg, time.strftime('%Y-%m-%d',time.gmtime(settle))))
    print('== h',w)
    for s in sorted(by):
        z=[a for a,_ in by[s]]
        if len(z)<15: continue
        sd=math.sqrt(sum(x*x for x in z)/len(z))
        mad=statistics.median(abs(x) for x in z)/0.6745
        up=sum(1 for x in z if x>1)/len(z); dn=sum(1 for x in z if x<-1)/len(z)
        print(f"{s:14s} n {len(z):3d} rms z {sd:5.2f} mad {mad:5.2f} mean {statistics.fmean(z):+.2f} P(z>1) {up:.2f} P(z<-1) {dn:.2f} (normal .16) max|z| {max(abs(x) for x in z):.1f}")

# ---- part 2: the shrunk-width rule at quoted prices, walk-forward
from engine.fees import kalshi_fee
def fee(px): return kalshi_fee(px,100,1.0)/100
def tstat(v):
    if len(v)<3: return float('nan')
    sd=statistics.stdev(v); return statistics.fmean(v)/(sd/math.sqrt(len(v))) if sd>0 else float('nan')
EMIN=0.03; K0=10; MINP=15
for w in (1,2,3,6,12,24):
    evs=sorted(((settle,s,ev,rows) for (s,ev),(ts,settle,rows) in got[w].items()))
    hist=collections.defaultdict(list)   # series -> z^2 of earlier events (settled before this quote)
    pend=[]
    out=collections.defaultdict(list)
    for settle,s,ev,rows in evs:
        f=fit(rows); v=val.get(rows[0][3])
        # release z's of events settled before this event's quote time (settle - w h)
        tq=settle-w*3600-1800
        for it in [p for p in pend if p[0]<tq]:
            hist[it[1]].append(it[2]); pend.remove(it)
        if f is None or v is None: continue
        c,sg=f
        zz=((v-c)/sg)**2
        prior=hist[s]
        if len(prior)>=MINP:
            lam=math.sqrt((sum(prior)+K0)/(len(prior)+K0))
            nets=[];sides=[]
            for k,yb,ya,mid,_ in rows:
                if ya-yb>0.05+1e-9: continue
                r=res.get(mid)
                if r not in (0.0,1.0): continue
                P=N.cdf((c-k)/(lam*sg))
                na=1-yb
                eno=(1-P)-na-fee(na); eyes=P-ya-fee(ya)
                if eno>=EMIN and na<=0.97: nets.append(((1-r)-na-fee(na))*100); sides.append('N')
                elif eyes>=EMIN and ya<=0.97: nets.append((r-ya-fee(ya))*100); sides.append('Y')
            if nets:
                out[s].append((time.strftime('%Y-%m-%d',time.gmtime(settle)),statistics.fmean(nets),len(nets),lam,sides))
        pend.append((settle,s,zz))
    print('== h',w)
    days=collections.defaultdict(list)
    for s in sorted(out):
        v=[x[1] for x in out[s]]
        nN=sum(x[4].count('N') for x in out[s]); nY=sum(x[4].count('Y') for x in out[s])
        print(f"  {s:12s} events {len(v):3d} net {statistics.fmean(v):+6.2f}c t {tstat(v):+5.2f} losing {sum(1 for x in v if x<0):3d} rungs NO {nN} YES {nY} lam last {out[s][-1][3]:.2f}")
        for d,n,_,_,_ in out[s]: days[d].append(n)
    dv=[statistics.fmean(v) for v in days.values()]
    if dv: print(f"  POOL by close day: days {len(dv)} net {statistics.fmean(dv):+.2f}c t {tstat(dv):+.2f} losing {sum(1 for x in dv if x<0)}")
