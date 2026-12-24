#!/usr/bin/env python3
"""CROSSTENOR-622 -- does the Brent ladder-minus-perp gap have a tenor term structure that the roll model predicts,
and does a calendar-known roll collapse make the month-end strip + short perp package pay?  (read-only; python3 -I)

Model under test (OVERREACT-812 Claim R, Kalshi help.kalshi.com/en/articles/19008072: the Brent perp tracks a constant
one-month futures index that rolls continuously; the ladders sit on one fixed contract): every tenor settles on the SAME
fixed contract, so at one instant gap_X = centre_X - perp_ref must be equal across D, W, MON (term structure flat), and
gap collapses toward ~0 as the perp window rolls (Feb-27 last trade 2026-12-30).  The MON package (long strip, short perp,
hold to 12-31) then earns  -gap_0 + roll_T  where roll_T = ref-index shortfall at T (parameter; 812 hand value +0.069).

Pre-declared (before running): H1 flat term structure: |median(gap_MON - gap_D)| < 15 bp on >= 3 UTC days.
H2 package: >= 3 (UTC day) clusters with net > 0 bp after fees at depth >= 50 bbl-equivalent, at roll_T in {0, +0.069}.
H3 funding: broker funding replay (engine/perps.py rule) on a short held through the weekend/holiday costs < 10 bp.
Costs: perp 12 bp per fill (entry+exit = 24 bp) on S; rung taker fee 0.07*p*(1-p) per contract (linear, best case), half-spread
at the ask/bid actually shown; missing ask=1, missing bid=0."""
import collections, datetime as dt, glob, gzip, json, math, os, statistics as st, sys
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
sys.path.insert(0,ROOT)
from statistics import NormalDist
ND=NormalDist()
FEE=0.0012
PERP="P:KXBRENTFUTURE"
def fit(ms):
    pts=[]
    for m in ms:
        yb,ya=m.get('yb'),m.get('ya')
        if yb is None or ya is None: continue
        p=(yb+ya)/2
        if 0.03<=p<=0.97: pts.append((m['strike']['floor'],ND.inv_cdf(1-p)))
    if len(pts)<3: return None
    n=len(pts); mx=sum(k for k,_ in pts)/n; my=sum(z for _,z in pts)/n
    sxx=sum((k-mx)**2 for k,_ in pts)
    if sxx==0: return None
    b=sum((k-mx)*(z-my) for k,z in pts)/sxx
    if b<=0: return None
    a=my-b*mx
    return (-a/b, 1/b, n)   # centre, sd, rungs
frames=[]
for f in sorted(glob.glob(ROOT+"/data/snaps/*/*.json.gz")):
    d=json.load(gzip.open(f)); frames.append(d)
print("frames",len(frames), dt.datetime.fromtimestamp(frames[0]['ts'],dt.UTC).strftime('%m-%d %H:%MZ'),"..",dt.datetime.fromtimestamp(frames[-1]['ts'],dt.UTC).strftime('%m-%d %H:%MZ'))
rows=[]; prev=None
for d in frames:
    p=d['perps'].get(PERP); ts=d['ts']
    if not p: continue
    ref=p['ref']/p['cs']; alive = prev is not None and abs(ref-prev)>1e-9
    prev=ref
    ev=collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in ('KXBRENTD','KXBRENTW','KXBRENTMON') and m.get('strike') and m['strike'].get('type')=='greater':
            ev[(m['series'],m['event'])].append(m)
    for (s,e),ms in ev.items():
        ft=fit(ms)
        if not ft: continue
        rows.append(dict(ts=ts,day=dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d'),s=s,e=e,c=ft[0],sd=ft[1],n=ft[2],ref=ref,alive=alive,ms=ms,p=p))
print("fitted event-frames",len(rows),"by series",dict(collections.Counter(r['s'] for r in rows)))
# ---- H1: gap by tenor, same instant
byts=collections.defaultdict(dict)
for r in rows:
    if r['alive']:
        # nearest-close event per series only
        k=r['s']
        if k not in byts[r['ts']] or r['e']<byts[r['ts']][k]['e']: byts[r['ts']][k]=r
print("\n== H1 gap = centre - perp ref, bp of ref, frames where the perp ref moved since the previous frame (alive); same-instant D/W/MON")
days=collections.defaultdict(lambda:collections.defaultdict(list))
for ts,dd in byts.items():
    for s,r in dd.items(): days[r['day']][s].append((r['c']-r['ref'])/r['ref']*1e4)
    if all(k in dd for k in ('KXBRENTD','KXBRENTMON')):
        days[dd['KXBRENTD']['day']]['MON-D'].append((dd['KXBRENTMON']['c']-dd['KXBRENTD']['c'])/dd['KXBRENTD']['ref']*1e4)
    if all(k in dd for k in ('KXBRENTW','KXBRENTMON')):
        days[dd['KXBRENTW']['day']]['MON-W'].append((dd['KXBRENTMON']['c']-dd['KXBRENTW']['c'])/dd['KXBRENTW']['ref']*1e4)
    if all(k in dd for k in ('KXBRENTD','KXBRENTW')):
        days[dd['KXBRENTD']['day']]['W-D'].append((dd['KXBRENTW']['c']-dd['KXBRENTD']['c'])/dd['KXBRENTD']['ref']*1e4)
ok=0
print(f"{'day':6s} "+" ".join(f"{k:>16s}" for k in ('KXBRENTD','KXBRENTW','KXBRENTMON','W-D','MON-D','MON-W')))
for dday in sorted(days):
    print(f"{dday:6s} "+" ".join((f"{st.median(days[dday][k]):8.1f} (n={len(days[dday][k]):3d})" if days[dday].get(k) else f"{'-':>16s}") for k in ('KXBRENTD','KXBRENTW','KXBRENTMON','W-D','MON-D','MON-W')))
    v=days[dday].get('MON-D')
    if v and len(v)>=5 and abs(st.median(v))<15: ok+=1
print("H1 days with n>=5 and |median MON-D| < 15bp:",ok,"(need >=3)")
# 812 hand prediction of offset (ladder - ref) in $: 12-21 -0.666, 12-22 -0.592, 12-23 -0.518, 12-24 -0.444 ; +0.074/day
pred={'12-21':-0.666,'12-22':-0.592,'12-23':-0.518,'12-24':-0.444}
print("\nD-ladder centre minus ref in $ per UTC day (alive frames) vs OVERREACT-812 hand prediction (stored-copy spreads, not verified by me):")
for dday in sorted(pred):
    v=[(r['c']-r['ref']) for ts,dd in byts.items() for s,r in dd.items() if s=='KXBRENTD' and r['day']==dday]
    if v: print(f"  {dday}: measured median {st.median(v):+.3f} (n={len(v)}) predicted {pred[dday]:+.3f}")

# ---- H1b: is the MON-minus-D "premium" a lag of the thin MON book behind the perp?
print("\n== H1b regress (centre_MON - centre_D), $, on the perp ref change over the previous L hours (same-instant frames, alive)")
frm=[(ts,dd['KXBRENTMON']['c']-dd['KXBRENTD']['c'],dd['KXBRENTD']['ref']) for ts,dd in sorted(byts.items()) if 'KXBRENTMON' in dd and 'KXBRENTD' in dd]
tsv=[x[0] for x in frm]; refs={x[0]:x[2] for x in frm}
def ols(x,y):
    n=len(x); mx=sum(x)/n; my=sum(y)/n; sxx=sum((a-mx)**2 for a in x); b=sum((a-mx)*(c-my) for a,c in zip(x,y))/sxx; a0=my-b*mx
    res=[c-a0-b*a for a,c in zip(x,y)]; sst=sum((c-my)**2 for c in y); return b,a0,1-sum(r*r for r in res)/sst,n
for L in (6,12,24):
    X=[];Y=[]
    for ts,g,ref in frm:
        prior=[t for t in tsv if t<=ts-L*3600]
        if not prior: continue
        X.append(ref-refs[prior[-1]]); Y.append(g)
    b,a0,r2,n=ols(X,Y)
    print(f"  L={L:2d}h: slope {b:+.3f} per $ of perp move (MON lags if negative: perp down -> MON above D), intercept {a0:+.3f}$, R2 {r2:.2f}, n={n}")
late=[g/ref*1e4 for ts,g,ref in frm if ts>=dt.datetime(2026,12,23,18,0,tzinfo=dt.UTC).timestamp()]
print(f"  frames from 12-23 18:00Z (perp ref flat 88.3-89.3): n={len(late)}, median MON-D {st.median(late):+.1f} bp, mean {st.mean(late):+.1f}, sd {st.pstdev(late):.1f}")

# ---- H2 package on MON
print("\n== H2 package: long MON strip + short perp, hold to 12-31 (strip pays S_T-K1+e; short perp pays ref_0-ref_T)")
res=[]
for r in rows:
    if r['s']!='KXBRENTMON': continue
    ms=sorted([m for m in r['ms']],key=lambda m:m['strike']['floor'])
    p=r['p']; cs=p['cs']
    if not (p['bid'] and p['ask']): continue
    Sb,Sa,Sm=p['bid']/cs,p['ask']/cs,r['ref']
    K=[m['strike']['floor'] for m in ms]; n=len(K)
    ask=[m['ya'] if m.get('ya') is not None else 1.0 for m in ms]; bid=[m['yb'] if m.get('yb') is not None else 0.0 for m in ms]
    mid=[(a+b)/2 for a,b in zip(ask,bid)]
    if n<6 or mid[0]<0.90 or mid[-1]>0.10: continue
    lo=max(i for i in range(n) if mid[i]>=0.90); hi=min(i for i in range(n) if mid[i]<=0.10)
    dmx=max(K[i+1]-K[i] for i in range(n-1))
    if hi-lo<4 or dmx>(K[hi]-K[lo])/3: continue
    w=[((K[min(i+1,n-1)]-K[max(i-1,0)])/2) for i in range(n)]
    cost=K[0]+sum(wi*a for wi,a in zip(w,ask)); fee=sum(wi*0.07*a*(1-a) for wi,a in zip(w,ask))
    e0=Sb*(1-FEE)-cost-fee-FEE*Sm                       # 621 definition, $ per bbl, roll term 0
    depth=min((m['yas'] or 0)/wi for m,wi in zip(ms,w) if wi>0 and (m.get('ya') is not None))  # bbl-equivalents the thinnest ask leg supports
    res.append(dict(day=r['day'],t=dt.datetime.fromtimestamp(r['ts'],dt.UTC).strftime('%m-%d %H:%MZ'),e0=e0,Sm=Sm,depth=depth,n=n,
                    gap=(K[0]+sum(wi*x for wi,x in zip(w,mid))-Sm)))
print("MON frames passing the strip filter:",len(res),"; clusters (UTC days):",len({x['day'] for x in res}))
for roll in (0.0,0.069,0.15):
    pos=[x for x in res if x['e0']+roll>0]
    pos50=[x for x in pos if x['depth']>=50]
    print(f"  roll_T={roll:+.3f}$: net>0 frames {len(pos)}, with depth>=50bbl {len(pos50)}, day-clusters {len({x['day'] for x in pos50})}; best net {max((x['e0']+roll)/x['Sm']*1e4 for x in res):+.1f} bp; median net {st.median((x['e0']+roll)/x['Sm']*1e4 for x in res):+.1f} bp")
for x in sorted(res,key=lambda x:-x['e0'])[:6]: print("   ",x['t'],"n",x['n'],"net(roll0) %+.1f bp gap %+.1f bp depth %.0f bbl"%(x['e0']/x['Sm']*1e4,x['gap']/x['Sm']*1e4,x['depth']))
# ---- H3 funding replay with the engine rule
import engine.perps as PP
pc={}
try:
    cfg=json.load(open(ROOT+"/config/fund.json")); pc=cfg.get("perps") or {}
except Exception: pass
print("\n== H3 funding replay (engine/perps.py funding_rate/funding_instants; config perps keys:",sorted(pc)[:8],")")
ts_list=[d['ts'] for d in frames]
t0,t1=ts_list[0],ts_list[-1]
inst=PP.funding_instants(t0,t1,pc)
tot=0.0; tot_open=0.0; big=[]
for t in inst:
    j=max(i for i,x in enumerate(ts_list) if x<=t)         # last frame at or before the instant (no look-ahead)
    q=frames[j]['perps'].get(PERP)
    if not q: continue
    rate=PP.funding_rate(q,pc); tot+=rate
    if abs(rate)>0.001: big.append((dt.datetime.fromtimestamp(t,dt.UTC).strftime('%m-%d %H:%MZ'),round(rate*1e4,1),"open=%s"%q.get('open')))
    if q.get('open'): tot_open+=rate
print("sum of rates on instants whose last frame had open=1:",round(tot_open*1e4,2),"bp")
print("funding instants",len(inst),"; a SHORT receives sum(rate) =",round(tot*1e4,2),"bp of mark over",round((t1-t0)/86400,2),"days; instants with |rate|>10bp:",big[:10])

# roll slope from the four daily medians of the D gap ($), OLS on day index, and the straight-line value on 12-30 / 12-31
meds=[]
for dday in ('12-21','12-22','12-23','12-24'):
    v=[(r['c']-r['ref']) for ts,dd in byts.items() for s_,r in dd.items() if s_=='KXBRENTD' and r['day']==dday]
    meds.append(st.median(v))
xs=[0,1,2,3]; b,a0,r2,_=ols(xs,meds)
print(f"  roll slope of the D-ladder gap: {b:+.4f} $/day (OVERREACT-812 hand value +0.074), R2 {r2:.2f} on 4 daily medians; straight line gives {a0+b*9:+.3f}$ on 12-30 and {a0+b*10:+.3f}$ on 12-31 (812 predicts 0.000 and +0.069)")
mean_ref=st.mean(r['ref'] for r in rows if r['alive'])
print(f"  perp-only short carry 12-24 -> 12-31 (7 d): roll {b*7/mean_ref*1e4:+.0f} bp, fees -24 bp, engine funding on open-flag instants {tot_open*1e4/((t1-t0)/86400):+.1f} bp/day -> {b*7/mean_ref*1e4-24+(tot_open*1e4/((t1-t0)/86400))*7:+.0f} bp; 7-day sd at 30% annual vol = {0.30*math.sqrt(7/365)*1e4:.0f} bp")
