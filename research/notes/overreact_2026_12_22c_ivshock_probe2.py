"""OVERREACT-825 probe 2 (exploratory): realised 30-min perp move divided by the ladder-IMPLIED frame sd, conditional on the previous
frame's size. Implied frame sd at frame t-1 = (w/c)*sqrt(dt/T) where w,c = normal-CDF fit of the ladder at t-1, T hours to settle.
Under a correct, non-clustering IV: mean z^2 = 1 regardless of the previous frame. Read-only."""
import sys, os, math, statistics as st, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'overreact_2026_12_22c_ivshock_probe.py')).read().split("# per-frame perp return std")[0])
pairs=[]
for name,rs in rows.items():
    for k in range(1,len(rs)):
        a,b=rs[k-1],rs[k]
        if b['ev']!=a['ev'] or b['i']!=a['i']+1 or b['ts']-a['ts']>35*60: continue
        dt_h=(b['ts']-a['ts'])/3600
        sig=(a['w']/a['c'])*math.sqrt(dt_h/a['T'])       # implied frame sd (relative), known at t-1
        r=math.log(b['px']/a['px'])
        pairs.append(dict(name=name,k=k,i=b['i'],ts=b['ts'],z=r/sig,sig=sig,T=a['T']))
by={(p['name'],p['k']):p for p in pairs}
print('pairs',len(pairs),' all: mean z^2 %.2f  mean |z| %.2f  (correct IV: 1.00 / 0.80)'%(st.mean(p['z']**2 for p in pairs),st.mean(abs(p['z']) for p in pairs)))
for name in rows:
    ps=[p for p in pairs if p['name']==name]
    print(f'  {name:7s} n={len(ps):3d} mean z^2 {st.mean(p["z"]**2 for p in ps):5.2f}  mean|z| {st.mean(abs(p["z"]) for p in ps):4.2f}')
print('-- next-frame realised/implied conditional on this frame |z_t| (same series)')
for lo,hi in ((0,1),(1,2),(2,3),(3,99)):
    nx=[by[(p['name'],p['k']+1)] for p in pairs if lo<=abs(p['z'])<hi and (p['name'],p['k']+1) in by]
    cur=[p for p in pairs if lo<=abs(p['z'])<hi]
    if nx: print(f'|z_t| in [{lo},{hi}): n_t={len(cur):3d}  next-frame n={len(nx):3d}  mean z^2_(t+1) {st.mean(q["z"]**2 for q in nx):5.2f}  mean|z|_(t+1) {st.mean(abs(q["z"]) for q in nx):4.2f}  sign(z_t)*z_(t+1) mean {st.mean((1 if p["z"]>0 else -1)*by[(p["name"],p["k"]+1)]["z"] for p in cur if (p["name"],p["k"]+1) in by):5.2f}')
# 4-frame forward realised variance / implied (sum of next 4 frame returns^2 over sum of implied variances)
print('-- forward 4-frame realised var / implied var (sum z^2 over t+1..t+4 / 4), by |z_t|')
for lo,hi in ((0,1),(1,2),(2,99)):
    v=[]
    for p in pairs:
        if not lo<=abs(p['z'])<hi: continue
        zs=[by.get((p['name'],p['k']+j)) for j in (1,2,3,4)]
        if all(zs): v.append(st.mean(q['z']**2 for q in zs))
    if v: print(f'|z_t| in [{lo},{hi}): n={len(v):3d} mean fwd z^2 {st.mean(v):5.2f} median {st.median(v):5.2f}')
# by series, shock>=2
print('-- shocks |z_t|>=2 by series: n, next-frame mean z^2')
for name in rows:
    nx=[by[(p['name'],p['k']+1)] for p in pairs if p['name']==name and abs(p['z'])>=2 and (p['name'],p['k']+1) in by]
    if nx: print(f'  {name:7s} n={len(nx):3d} mean z^2 {st.mean(q["z"]**2 for q in nx):5.2f}')
# distinct calendar hours with shocks (cluster count)
sh=sorted(set(L.hm(p['ts'])[:8] for p in pairs if abs(p['z'])>=2))
print('distinct 30-min frames containing a shock >=2 implied-sd in any series:',len(set(p['ts'] for p in pairs if abs(p['z'])>=2)),'; distinct hours',len(sh))

print('\n-- realised/implied frame variance (mean z^2) by UTC hour of the frame END, pooled (excl. frames within 90 min of 22:00-23:00Z break)')
H=collections.defaultdict(list)
for p in pairs:
    h=int(L.hm(p['ts'])[6:8]); m=int(L.hm(p['ts'])[9:11])
    H[h].append(p['z']**2)
for h in sorted(H): print(f'  {h:02d}Z n={len(H[h]):3d} mean z^2 {st.mean(H[h]):5.2f} median {st.median(H[h]):5.2f}')
print('-- by session blocks, by series group')
blocks={'Asia 00-07Z':range(0,7),'EU 07-12Z':range(7,12),'US 12-17Z':range(12,17),'late 17-22Z':range(17,22),'reopen 22-24Z':range(22,24)}
for nm,rg in blocks.items():
    xs=[p['z']**2 for p in pairs if int(L.hm(p['ts'])[6:8]) in rg]
    mt=[p['z']**2 for p in pairs if int(L.hm(p['ts'])[6:8]) in rg and p['name'] in ('gold','silver','copper')]
    en=[p['z']**2 for p in pairs if int(L.hm(p['ts'])[6:8]) in rg and p['name'] in ('wti','brent','natgas')]
    print(f'  {nm:14s} all n={len(xs):3d} {st.mean(xs):5.2f} | metals n={len(mt):3d} {st.mean(mt) if mt else float("nan"):5.2f} | energy n={len(en):3d} {st.mean(en) if en else float("nan"):5.2f}')

print('\n-- REMAINING-HORIZON test: standardised move to the settle, (ln P_settle - ln P_t)/(w_t/c_t), conditional on a shock in the last 2 frames')
print('   P_settle = perp ref at the last open frame within 35 min before the settle clock of the same event (perp proxy, NOT the ladder settle price)')
ev_rows=collections.defaultdict(list)
for name,rs in rows.items():
    for r in rs: ev_rows[(name,r['ev'])].append(r)
zmap={(p['name'],p['i']):p for p in pairs}
obs=[]
for (name,ev),rs in ev_rows.items():
    rs=sorted(rs,key=lambda r:r['i'])
    stt=settle_ts(ev,[x for x in SERIES if x[2]==name][0][0]); perp=[x for x in SERIES if x[2]==name][0][1]
    cand=[(ts,pp) for ts,_,pp in S if stt-35*60<=ts<=stt and pp.get('P:'+perp,{}).get('open')]
    if not cand: continue
    Ps=cand[-1][1]['P:'+perp]['ref']/cand[-1][1]['P:'+perp]['cs']
    for r in rs:
        if r['T']<3 or r['T']>14: continue
        s=[abs(zmap[(name,r['i']-j)]['z']) for j in (0,1) if (name,r['i']-j) in zmap]
        if not s: continue
        zz=math.log(Ps/r['px'])/(r['w']/r['c'])
        obs.append(dict(name=name,ev=ev,i=r['i'],T=r['T'],shock=max(s),z=zz))
print('observations',len(obs),'clusters (series-events with a final frame)',len(set((o['name'],o['ev']) for o in obs)))
for lab,f in (('calm  max|z|<1',lambda o:o['shock']<1),('mid   1<=max|z|<2',lambda o:1<=o['shock']<2),('shock max|z|>=2',lambda o:o['shock']>=2),('shock max|z|>=1',lambda o:o['shock']>=1)):
    xs=[o for o in obs if f(o)]
    if xs:
        cl=len(set((o['name'],o['ev']) for o in xs))
        print(f'{lab:20s} n={len(xs):4d} clusters={cl:2d}  mean z^2 (realised/implied var to settle) {st.mean(o["z"]**2 for o in xs):5.2f}  median {st.median(o["z"]**2 for o in xs):5.2f}')
