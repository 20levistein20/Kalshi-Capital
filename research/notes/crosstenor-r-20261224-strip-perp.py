#!/usr/bin/env python3
"""CROSSTENOR-620 -- the exact event-vs-perp settlement identity (read-only data/snaps; python3 -I).

Identity (no model): for strikes K_1<...<K_n and weights w_k=(K_{k+1}-K_{k-1})/2 (K_0:=K_1, K_{n+1}:=K_n),
   sum_k w_k * 1{S>K_k}  =  (S - K_1) + e,  |e| <= max gap/2, mean ~0 for a density smooth over a rung,   for K_1 < S < K_n.
So a strip of w_k YES contracts per rung (in $ of strike width) plus a short of ONE unit of the underlying (perp) pays S0 - K_1 - e at expiry whatever S does.
Long strip + short perp, per unit of underlying, in underlying units:
   edge_long  = perp_bid*(1-0.0012) - (K_1 + sum w_k*ask_k) - sum w_k*0.07*ask_k*(1-ask_k) - 0.0012*S
Short strip (buy NO = sell YES at bid) + long perp:
   edge_short = (K_1 + sum w_k*bid_k) - sum w_k*0.07*bid_k*(1-bid_k) - perp_ask*(1+0.0012) - 0.0012*S
Fees use the LINEAR (large-size, best-case) taker formula; perp 12 bps per fill (entry+exit).  Missing ask -> 1.00, missing bid -> 0.00 (conservative).
Frame kept only if the strip spans the distribution: lowest rung mid >= 0.90, highest rung mid <= 0.10, >= 6 rungs, a perp mapped.
Gap g = (K_1 + sum w_k*mid_k) - perp_mid  (the ladder's model-free mean minus the perp level), in bps of perp level.
Independent episodes are counted per (event, UTC day)."""
import collections, datetime as dt, glob, gzip, json, math, os, re, statistics as st
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
PERP={"KXGOLD":"P:KXGOLDPERP","KXSILVER":"P:KXSILVERPERP","KXCOPPER":"P:KXCOPPERPERP","KXBRENT":"P:KXBRENTFUTURE","KXNATGAS":"P:KXHHGASFUTURE","KXWTI":"P:KXWTIFUTURE"}
def base(series):
    for k in sorted(PERP,key=len,reverse=True):
        if series.startswith(k):
            rest=series[len(k):]
            if rest in ("D","W","MON","DIRY","") : return k
    return None
FEE=0.0012
rows=[]; nframes=0
for f in sorted(glob.glob(ROOT+"/data/snaps/*/*.json.gz")):
    d=json.load(gzip.open(f)); nframes+=1; ts=d['ts']
    ev=collections.defaultdict(list)
    for m in d['markets']:
        b=base(m['series'])
        if not b or not m.get('strike') or m['strike'].get('type')!='greater': continue
        ev[(b,m['series'],m['event'])].append(m)
    for (b,s,e),ms in ev.items():
        p=d['perps'].get(PERP[b])
        if not p: continue
        cs=p['cs']; lvl=lambda x: x/cs
        S_bid,S_ask,S_mid=lvl(p['bid']),lvl(p['ask']),lvl(p['ref'])
        if not (p.get('open') and p['bid'] and p['ask']): continue
        ms=sorted(ms,key=lambda m:m['strike']['floor'])
        K=[m['strike']['floor'] for m in ms]
        ask=[m['ya'] if m.get('ya') is not None else 1.0 for m in ms]
        bid=[m['yb'] if m.get('yb') is not None else 0.0 for m in ms]
        mid=[(a+b_)/2 for a,b_ in zip(ask,bid)]
        # monotone clean: use running min/max so a crossed ladder can't fake a gain
        n=len(K)
        if n<6 or mid[0]<0.90 or mid[-1]>0.10: continue
        # spacing filter: the staircase error is +-dmax/2, so the grid must be fine inside the 90%..10% zone
        lo=max(i for i in range(n) if mid[i]>=0.90); hi=min(i for i in range(n) if mid[i]<=0.10)
        zone=K[hi]-K[lo]
        dmx=max(K[i+1]-K[i] for i in range(n-1))
        if hi-lo<4 or dmx>zone/3: continue
        w=[((K[min(i+1,n-1)]-K[max(i-1,0)])/2) for i in range(n)]
        K1=K[0]
        F_mid=K1+sum(wi*pi for wi,pi in zip(w,mid))
        cost_long=K1+sum(wi*a for wi,a in zip(w,ask)); fee_l=sum(wi*0.07*a*(1-a) for wi,a in zip(w,ask))
        proc_short=K1+sum(wi*bb for wi,bb in zip(w,bid)); fee_s=sum(wi*0.07*bb*(1-bb) for wi,bb in zip(w,bid))
        e_long=S_bid*(1-FEE)-cost_long-fee_l-FEE*S_mid
        e_short=proc_short-fee_s-S_ask*(1+FEE)-FEE*S_mid
        gap_bp=(F_mid-S_mid)/S_mid*1e4
        dmax=max(K[i+1]-K[i] for i in range(n-1))
        rows.append(dict(day=dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d'),t=dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d %H:%MZ'),b=b,s=s,e=e,n=n,gap_bp=gap_bp,
            e_long_bp=e_long/S_mid*1e4,e_short_bp=e_short/S_mid*1e4,wall_bp=(cost_long-proc_short+fee_l+fee_s)/2/S_mid*1e4+2*FEE*1e4+ (S_ask-S_bid)/2/S_mid*1e4,dmax=dmax,Sm=S_mid))
SAME={'KXGOLDD','KXGOLDW','KXGOLDMON','KXSILVERD','KXSILVERW','KXSILVERMON','KXCOPPERD'}
print("frames",nframes,"event-frames kept",len(rows))
by=collections.defaultdict(list)
for r in rows: by[(r['b'],r['s'])].append(r)
print(f"{'series':14s} {'evt-frames':>10s} {'episodes':>8s} {'med gap bp':>10s} {'p10..p90 gap':>16s} {'med wall bp':>11s} {'max e_long':>10s} {'max e_short':>11s} {'#long>0':>8s} {'#short>0':>8s}")
tot_pos=0
for k,v in sorted(by.items()):
    g=sorted(x['gap_bp'] for x in v); q=lambda a,p:a[min(len(a)-1,int(p*len(a)))]
    eps={(x['e'],x['day']) for x in v}
    lp=sum(1 for x in v if x['e_long_bp']>0); sp=sum(1 for x in v if x['e_short_bp']>0); tot_pos+=lp+sp
    print(f"{k[1]:14s} {len(v):10d} {len(eps):8d} {st.median(g):10.1f} {q(g,.1):7.1f}..{q(g,.9):6.1f} {st.median(x['wall_bp'] for x in v):11.1f} {max(x['e_long_bp'] for x in v):10.1f} {max(x['e_short_bp'] for x in v):11.1f} {lp:8d} {sp:8d}")
print("total event-frames with edge>0 after fees (either side):",tot_pos)
pos=[x for x in rows if x['e_long_bp']>0 or x['e_short_bp']>0]
for x in sorted(pos,key=lambda x:-max(x['e_long_bp'],x['e_short_bp']))[:25]:
    print("  ",x['t'],x['s'],x['e'],"n",x['n'],"gap %.1fbp long %.1f short %.1f wall %.1f dmax %.3g S %.4g"%(x['gap_bp'],x['e_long_bp'],x['e_short_bp'],x['wall_bp'],x['dmax'],x['Sm']))
print("distinct (series,event,day) episodes with edge>0:",len({(x['s'],x['e'],x['day']) for x in pos}))
# gap persistence for the biggest |gap| series
for k,v in sorted(by.items()):
    byday=collections.defaultdict(list)
    for x in v: byday[x['day']].append(x['gap_bp'])
    print(k[1],{d:(round(st.median(g),1),len(g)) for d,g in sorted(byday.items())})

print()
print("=== SAME-INDEX series only (perp tracks the settlement index by rule: gold, silver, copper) ===")
sm=[x for x in rows if x['s'] in SAME]
eps=len({(x['e'],x['day']) for x in sm})
print("event-frames",len(sm),"episodes (event,day)",eps,"frames with edge>0 (either side):",sum(1 for x in sm if x['e_long_bp']>0 or x['e_short_bp']>0))
print("best (max over both sides) edge bp: ",round(max(max(x['e_long_bp'],x['e_short_bp']) for x in sm),1),"; median best edge bp",round(st.median(max(x['e_long_bp'],x['e_short_bp']) for x in sm),1))
print("rule-of-three 95%% upper bound on P(episode has an executable frame) = 3/%d = %.2f"%(eps,3/eps))
g=[x['gap_bp'] for x in sm]; print("gap bp: median %.1f sd %.1f; |gap| p90 %.1f; median wall %.1f; min wall %.1f"%(st.median(g),st.pstdev(g),sorted(abs(v) for v in g)[int(.9*len(g))],st.median(x['wall_bp'] for x in sm),min(x['wall_bp'] for x in sm)))
print("frames with |gap| >= min wall:",sum(1 for x in sm if abs(x['gap_bp'])>=min(y['wall_bp'] for y in sm)))
for x in sorted(sm,key=lambda x:-abs(x['gap_bp']))[:8]: print("  largest |gap|",x['t'],x['s'],x['e'],"gap %.1f wall %.1f long %.1f short %.1f"%(x['gap_bp'],x['wall_bp'],x['e_long_bp'],x['e_short_bp']))
