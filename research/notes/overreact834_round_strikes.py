"""OVERREACT-834 / cell 2: salience of round-number strikes. Does a rung at a round level sit richer/cheaper than its two neighbours?
Ladder-only (no perp input). Residual = mid - Phi(probit-linear interpolation of the two adjacent quoted rungs), in cents, same frame.
Rungs: 'greater' strikes, two-sided, spread <= 4c, mid 3-97c, >= 1 h to close, both neighbours quoted and p0 > p1 > p2.
Round level: gold multiples of 50, silver 1.0, copper 0.10, Brent 5, WTI 5 (strike x.99 read as x+0.01), natgas 0.5.
Unit of inference = event (one close). Run: python3 -I research/notes/overreact834_round_strikes.py
"""
import json,gzip,glob,collections,statistics as st
from statistics import NormalDist
N=NormalDist()
RND={'KXGOLDD':50,'KXSILVERD':1.0,'KXCOPPERD':0.10,'KXBRENTD':5.0,'KXWTI':5.0,'KXNATGASD':0.5}
def isround(se,k):
    if se=='KXWTI': k=round(k+0.01,2)
    r=k/RND[se]; return abs(r-round(r))<1e-6
res=collections.defaultdict(list)
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s=json.load(gzip.open(f))
    if not s.get('ok'): continue
    ev=collections.defaultdict(list)
    for m in s['markets']:
        se=m['series']
        if se in RND and m.get('strike',{}).get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None and m['ya']>0 \
           and m['ya']-m['yb']<=0.04 and 0.03<=(m['ya']+m['yb'])/2<=0.97 and m['close']-s['ts']>3600:
            ev[(se,m['event'])].append((m['strike']['floor'],(m['ya']+m['yb'])/2))
    for (se,e),v in ev.items():
        v.sort()
        for i in range(1,len(v)-1):
            (k0,p0),(k1,p1),(k2,p2)=v[i-1],v[i],v[i+1]
            if not(p0>p1>p2): continue
            z0,z2=N.inv_cdf(p0),N.inv_cdf(p2); zf=z0+(z2-z0)*(k1-k0)/(k2-k0)
            res[(se,isround(se,k1))].append((e,(p1-N.cdf(zf))*100))
tot=collections.defaultdict(list)
for (se,rd),v in sorted(res.items()):
    evs=collections.defaultdict(list)
    for e,r in v: evs[e].append(r)
    em=[st.mean(x) for x in evs.values()]
    print(f"{se:10s} round={rd!s:5s} rung-frames={len(v):5d} events={len(evs):2d} mean residual={st.mean(r for _,r in v):+.2f}c  mean of event means={st.mean(em):+.2f}c")
    tot[rd].extend(em)
for rd,em in sorted(tot.items()): print(f"pooled event means, round={rd}: n events {len(em)}, mean {st.mean(em):+.2f}c, sd {st.pstdev(em):.2f}c")
print('taker wall one-way, hold to settle: body ~2.8-3.1c, wings ~1.4c (OVERREACT-833).')
