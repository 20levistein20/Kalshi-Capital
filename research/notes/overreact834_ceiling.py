"""OVERREACT-834: ceiling arithmetic and sibling-cluster census for ladder-centre gap shocks.
Reads only data/snaps/*/*.json.gz (frames up to the newest present). No look-ahead: every quantity at frame t uses frames <= t,
except the descriptive sds (full-sample) which are labelled as such. Run: python3 -I research/notes/overreact834_ceiling.py
Outputs: per-ladder sd of the 30-min change of g = ln-gap (bps) between the ladder centre and the perp ref, the ATM slope read straight
off the two quoted rungs that bracket 50c (cents of mid per bp), the implied one-sigma shock in cents, and the share of >=2sd shocks
that have a same-sign sibling shock (same frame) in the same asset group.
"""
import json, gzip, glob, math, collections, statistics as st, sys
PM={'KXGOLDD':'P:KXGOLDPERP','KXSILVERD':'P:KXSILVERPERP','KXCOPPERD':'P:KXCOPPERPERP','KXBRENTD':'P:KXBRENTFUTURE','KXWTI':'P:KXWTIFUTURE','KXNATGASD':'P:KXHHGASFUTURE'}
GROUP={'KXBRENTD':'crude','KXWTI':'crude','KXGOLDD':'metals','KXSILVERD':'metals','KXCOPPERD':'metals','KXNATGASD':'gas'}
rows=[]  # (ts, series, event, close, centre, ref_scaled, slope_c_per_bp)
nframes=0
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s=json.load(gzip.open(f))
    if not s.get('ok'): continue
    nframes+=1
    ev=collections.defaultdict(list)
    for m in s['markets']:
        se=m['series']
        if se in PM and m.get('strike',{}).get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None and m['ya']>0 \
           and m['ya']-m['yb']<=0.05 and 0.02<=(m['yb']+m['ya'])/2<=0.98:
            ev[(se,m['event'],m['close'])].append((m['strike']['floor'],(m['yb']+m['ya'])/2))
    for (se,e,cl),v in ev.items():
        v.sort()
        for (k1,p1),(k2,p2) in zip(v,v[1:]):
            if p1>=0.5>=p2 and p1>p2:
                c=k1+(p1-0.5)/(p1-p2)*(k2-k1)
                p=s['perps'].get(PM[se])
                if not p or not p.get('open') or not p.get('ref'): break
                sc=10**round(math.log10(c/p['ref']))
                ref=p['ref']*sc
                slope=(p1-p2)/(k2-k1)*c*1e-4*100   # cents of mid per bp of price, from the two quoted rungs
                rows.append((s['ts'],se,e,cl,c,ref,slope))
                break
print('frames read',nframes,'ladder-frame centres',len(rows))
seq=collections.defaultdict(list)
for r in rows:
    if r[3]-r[0]<1.5*3600: continue          # >=1.5 h to close
    seq[(r[1],r[2])].append(r)
D=collections.defaultdict(dict)   # series -> ts -> (dgap bps, slope, h_to_close, event)
for (se,e),v in seq.items():
    v.sort()
    for a,b in zip(v,v[1:]):
        if b[0]-a[0]>2400: continue
        ga=(a[4]/a[5]-1)*1e4; gb=(b[4]/b[5]-1)*1e4
        D[se][b[0]]=(gb-ga,b[6],(b[3]-b[0])/3600,e)
print('\nladder | n dgap | sd dgap bps | median ATM slope c/bp (>14h / 6-14h / 1.5-6h) | 1-sd shock in cents (same buckets) | x0.4 reversal (cents)')
ceil={}
for se in PM:
    d=D[se]; sd=st.pstdev([x[0] for x in d.values()])
    out=[];cs=[]
    for lo,hi in ((14,99),(6,14),(1.5,6)):
        sl=[x[1] for x in d.values() if lo<=x[2]<hi]
        m=st.median(sl) if sl else float('nan'); out.append(m); cs.append(m*sd)
    ceil[se]=(sd,out,cs)
    print(f"{se:10s} | {len(d):3d} | {sd:5.1f} | "+' / '.join(f"{x:.3f}" for x in out)+" | "+' / '.join(f"{x:.2f}" for x in cs)+" | "+' / '.join(f"{0.4*x:.2f}" for x in cs))
print('\nsibling census: a trigger = |dgap| >= 2 sd(series). Share of triggers with a same-sign sibling shock >= 1 sd in the same frame (same asset group).')
tot=collections.Counter(); hit=collections.Counter(); days=collections.defaultdict(set)
sds={s:st.pstdev([x[0] for x in D[s].values()]) for s in PM}
import datetime as dt
for se in PM:
    for ts,(g,sl,h,e) in D[se].items():
        if abs(g)>=2*sds[se]:
            tot[se]+=1; days[se].add(dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d'))
            sib=[s2 for s2 in PM if s2!=se and GROUP[s2]==GROUP[se]]
            if sib and any(ts in D[s2] and D[s2][ts][0]*g>0 and abs(D[s2][ts][0])>=sds[s2] for s2 in sib): hit[se]+=1
for se in PM:
    print(f"  {se:10s} triggers {tot[se]:2d} on {len(days[se])} UTC days; with same-sign sibling >=1sd: {hit[se]}")
gr=collections.defaultdict(lambda:[0,0])
for se in PM:
    if GROUP[se]!='gas': gr[GROUP[se]][0]+=tot[se]; gr[GROUP[se]][1]+=hit[se]
for g,(t,h) in gr.items(): print(f"  group {g}: triggers {t}, co-triggered by a sibling {h} ({100*h/max(t,1):.0f}%)")

# distinct (group, frame) clusters among the same triggers, and distinct (group, UTC day) clusters
cl=collections.defaultdict(set); cd=collections.defaultdict(set)
for se in PM:
    for ts,(g,sl,h,e) in D[se].items():
        if abs(g)>=2*sds[se]:
            cl[GROUP[se]].add(ts); cd[GROUP[se]].add(dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d'))
for g in cl:
    n=sum(tot[se] for se in PM if GROUP[se]==g)
    print(f"  group {g}: {n} ladder-triggers = {len(cl[g])} distinct group-frames on {len(cd[g])} UTC days (the independent unit is closer to the day than the ladder)")

# realised next-frame reversion of the CENTRE at triggers (cents of ATM mid = reversal in bps x ATM slope at t). In-sample descriptive: sd is the full-sample sd.
print()
print("realised next-frame reversion of the ladder centre after a >=2 sd gap shock (cents of ATM mid; positive = the shock gave back); n = shocks, clusters = distinct UTC days")
for se in PM:
    out=[];days=set()
    ks=sorted(D[se])
    for k0,k1 in zip(ks,ks[1:]):
        if k1-k0>2400: continue
        g,sl,h,e=D[se][k0]
        if abs(g)>=2*sds[se]:
            g1=D[se][k1][0]
            out.append((-math.copysign(1,g)*g1*sl, h)); days.add(dt.datetime.fromtimestamp(k0,dt.UTC).strftime('%m-%d'))
    if out:
        v=[x[0] for x in out]
        print(f"  {se:10s} n={len(v):2d} days={len(days)} mean reversion {st.mean(v):+.2f}c  median {st.median(v):+.2f}c  (hours to close of the triggers: {min(x[1] for x in out):.1f}-{max(x[1] for x in out):.1f})")
print("  one-way taker wall, hold to settle, body: fee 1.75c at 50c on 100 lots + half-spread 1.0-1.4c = about 2.8-3.1c (OVERREACT-833); a taker exit at the next frame doubles it (about 4.5-5.2c).")
print("  frames per time bucket with a two-sided ATM bracket (14h+ / 6-14h / 1.5-6h):")
for se in PM:
    d=D[se]; print(f"   {se:10s} "+' / '.join(str(sum(1 for x in d.values() if lo<=x[2]<hi)) for lo,hi in ((14,99),(6,14),(1.5,6))))
