#!/usr/bin/env python3 -I
"""OVERREACT-832 part 1: realised edge vs outcome of every P8-02 / P8-03 entry fill whose market has settled.
Reads only data/ (fills, snaps, meta/settled.json). One result (gold T3638 = NO) is not in settled.json;
it is the public connector get_market KXGOLDD-26DEC2117-T3638 result "no" fetched 2026-12-22T13:31Z (EXT below).
Fee = ledger fee (ceil rounding of the whole order), also recomputed per fill as ceil(0.07*C*P*(1-P)) in cents."""
import json, glob, gzip, math, statistics as st, random, bisect
R='/home/claude/kalshi-capital/'
EXT={'K:KXGOLDD-26DEC2117-T3638':0.0}
settled={k:v[0] for k,v in json.load(open(R+'data/meta/settled.json')).items()}
settled.update(EXT)
fills=[json.loads(l) for f in sorted(glob.glob(R+'data/fills/*.jsonl')) for l in open(f)]
fills=[f for f in fills if f['bot'] in('P8-02','P8-03')]
snaps={}
for f in sorted(glob.glob(R+'data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); snaps[d['ts']]=d
ts=sorted(snaps)
def snap_at(t):
    i=bisect.bisect_right(ts,t+1e-3)-1
    return snaps[ts[i]],ts[i]
def mkt(s,i):
    for m in s['markets']:
        if m['id']==i: return m
buys=[f for f in fills if f['side']=='buy']
sells=[f for f in fills if f['side']=='sell']
print("== entry fills (buys) ==")
clusters={}
for b in buys:
    inst=b['inst']; mid=inst.rsplit(':',1)[0]; side=inst.rsplit(':',1)[1]
    res=settled.get(mid)
    s,t=snap_at(b['ts']); m=mkt(s,mid)
    yb,ya=(m['yb'],m['ya']) if m else (None,None)
    out=None if res is None else (res if side=='Y' else 1-res)   # held-side payoff
    C=b['qty'];P=b['px']
    fee_calc=math.ceil(0.07*C*P*(1-P)*100-1e-9)/100
    sidefair=None
    if 'fair' in b: sidefair=b['fair'] if side=='Y' else 1-b['fair']
    yesmid=None if yb is None or ya is None else (yb+ya)/2
    heldmid=None if yesmid is None else (yesmid if side=='Y' else 1-yesmid)
    print(f"{b['bot']} {inst} qty {C:g} px {P} snap_dt {b['ts']-t:.1f}s  YES bid/ask {yb}/{ya} heldmid {heldmid} logged_fee {b['fee']} calc_fee {fee_calc:.2f} logged_edge {b.get('edge')} sidefair {sidefair} result_yes {res} held_payoff {out}")
    key=(b['bot'],mid,side,round(b['ts']))
    c=clusters.setdefault(key,dict(qty=0,cost=0,fee=0,out=out,fair=sidefair,heldmid=heldmid,edge=b.get('edge')))
    c['qty']+=C;c['cost']+=C*P;c['fee']+=b['fee']
print()
print("== clusters (one bot, rung, side, tick) ==")
rows=[]
for k,c in clusters.items():
    px=c['cost']/c['qty']; out=c['out']
    gross=out-px; net=gross-c['fee']/c['qty']
    mid_edge=out-c['heldmid'] if c['heldmid'] is not None else None
    # exit actually realised (sells on the same inst)
    ex=[s for s in sells if s['inst']==[b for b in buys if (b['bot'],b['inst'].rsplit(':',1)[0],b['inst'].rsplit(':',1)[1],round(b['ts']))==k][0]['inst'] and s['bot']==k[0]]
    exq=sum(s['qty'] for s in ex); exv=sum(s['qty']*s['px'] for s in ex); exf=sum(s['fee'] for s in ex)
    real=None
    if exq: real=(exv-exf)/exq-(c['cost']+c['fee'])/c['qty']
    rows.append((k,c['qty'],px,out,gross,net,mid_edge,c['fair'],real))
    print(f"{k[0]} {k[1]} {k[2]} qty {c['qty']:g} avg_px {px:.4f} held_payoff {out:g}  gross/ct {gross*100:+.1f}c  net/ct {net*100:+.1f}c  (outcome - heldmid) {None if mid_edge is None else round(mid_edge*100,1)}c  logged side-fair {c['fair']:.4f}  logged edge {c['edge']}  actual realised/ct via exit {None if real is None else round(real*100,1)}")
print()
g=[r[4] for r in rows]; n=[r[5] for r in rows]; w=[r[1] for r in rows]
def tint(x):
    m=st.mean(x); sd=st.stdev(x); se=sd/math.sqrt(len(x)); t=3.182 # df=3, 97.5% -> 95%
    return m,sd,se,m-t*se,m+t*se
for name,x in(('gross',g),('net',n)):
    m,sd,se,lo,hi=tint(x)
    print(f"cluster-mean {name}/ct: mean {m*100:+.1f}c sd {sd*100:.1f}c se {se*100:.1f}c  95% t-interval (df 3) [{lo*100:+.1f}, {hi*100:+.1f}]c  n={len(x)}")
print(f"lot-weighted gross {sum(a*b for a,b in zip(g,w))/sum(w)*100:+.1f}c  net {sum(a*b for a,b in zip(n,w))/sum(w)*100:+.1f}c over {sum(w):g} lots")
# without the Brent coin flip / each leave-one-out
for i in range(len(rows)):
    x=[v for j,v in enumerate(n) if j!=i]
    print(f"  leave out {rows[i][0][1]}: mean net {st.mean(x)*100:+.1f}c")
# exact: wins 1 of 4, binomial under the ladder's own prices
p=[ (r[2]) for r in rows]   # held-side price = ladder-implied win prob
print("held-side fill prices (market-implied win prob):",[round(x,3) for x in p],"wins:",sum(1 for r in rows if r[3]==1))
import itertools
# P(wins<=1) under independence at market prices
pm=[r[2] for r in rows]; tot=0
for bits in itertools.product([0,1],repeat=4):
    if sum(bits)<=1:
        pr=1
        for b,q in zip(bits,pm): pr*= q if b else 1-q
        tot+=pr
print("P(<=1 win of 4) if the ladder price were the true probability, independent:",round(tot,3))
pf=[r[7] for r in rows]; tot=0
for bits in itertools.product([0,1],repeat=4):
    if sum(bits)<=1:
        pr=1
        for b,q in zip(bits,pf): pr*= q if b else 1-q
        tot+=pr
print("P(<=1 win of 4) if the logged side-fair were the true probability:",round(tot,3))
# Brier: logged YES fair vs the ladder's YES mid at fill vs outcome (YES result)
print()
print("== Brier on YES result: logged perp-implied fair vs ladder mid at the fill tick ==")
bf=bm=0
for k,c in clusters.items():
    mid=k[1];side=k[2];res=settled[mid]
    fy=c['fair'] if side=='Y' else 1-c['fair']
    my=c['heldmid'] if side=='Y' else 1-c['heldmid']
    print(mid,'fairYES',round(fy,3),'ladderYESmid',round(my,3),'result',res)
    bf+=(fy-res)**2; bm+=(my-res)**2
print(f"mean Brier fair {bf/4:.4f}  ladder {bm/4:.4f}  (n=4 clusters, 3 settlement dates-times, all 12-21)")
