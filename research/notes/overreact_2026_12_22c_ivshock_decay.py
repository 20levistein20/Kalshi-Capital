"""OVERREACT-825 final measurement: (1) does the ladder-fit sd respond to a shock? (2) how long does the realised-variance excess last?
(3) what long-vol bracket arithmetic follows. Uses the probe's frame builder (exec of its first half) so there is one definition of fit/shock.
z_t = ln(P_t/P_{t-1}) / implied frame sd known at t-1  (implied frame sd = (w/c)*sqrt(dt/T) from the ladder fit at t-1). Read-only."""
import sys, os, math, statistics as st, collections, random
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, 'overreact_2026_12_22c_ivshock_probe.py')).read().split("# per-frame perp return std")[0])
pairs = []
for name, rs in rows.items():
    for k in range(1, len(rs)):
        a, b = rs[k - 1], rs[k]
        if b['ev'] != a['ev'] or b['i'] != a['i'] + 1 or b['ts'] - a['ts'] > 35 * 60: continue
        dt_h = (b['ts'] - a['ts']) / 3600
        sig = (a['w'] / a['c']) * math.sqrt(dt_h / a['T'])
        r = math.log(b['px'] / a['px'])
        x0 = math.log(a['w'] / a['c'] / math.sqrt(a['T'])); x1 = math.log(b['w'] / b['c'] / math.sqrt(b['T']))
        pairs.append(dict(name=name, k=k, i=b['i'], ts=b['ts'], z=r / sig, dx=x1 - x0, T=a['T']))
by = {(p['name'], p['i']): p for p in pairs}
print(f'frame pairs {len(pairs)} over {len(set(p["name"] for p in pairs))} series; days {sorted(set(L.hm(p["ts"])[:5] for p in pairs))}')
z2 = [p['z'] ** 2 for p in pairs]
print(f'(0) unconditional realised/implied frame variance mean z^2 = {st.mean(z2):.3f}  (series: ' + ', '.join(f'{n} {st.mean(p["z"]**2 for p in pairs if p["name"]==n):.2f}' for n in rows) + ')')
# (1) IV response: regress dlnIV_t on |z_t| (contemporaneous) and compare quantiles
X = [abs(p['z']) for p in pairs]; Y = [p['dx'] for p in pairs]
mx, my = st.mean(X), st.mean(Y)
b1 = sum((x - mx) * (y - my) for x, y in zip(X, Y)) / sum((x - mx) ** 2 for x in X); r = b1 * st.pstdev(X) / st.pstdev(Y)
print(f'(1) corr(dlnIV, |z|) = {r:+.3f}; slope {b1:+.4f} per implied-sd of shock; n={len(pairs)}')
for lo, hi in ((0, 1), (1, 2), (2, 99)):
    v = [p['dx'] for p in pairs if lo <= abs(p['z']) < hi]
    print(f'    |z| in [{lo},{hi}): n={len(v):3d} mean dlnIV {100*st.mean(v):+5.2f}%  (sd {100*st.pstdev(v):.2f}%)')
sh = [p for p in pairs if abs(p['z']) >= 2]
print(f'    shocks >=2 implied sd: {len(sh)} series-frames in {len(set(p["ts"] for p in sh))} distinct frames; their dlnIV mean {100*st.mean(p["dx"] for p in sh):+.2f}%')
# (2) decay of the realised variance excess, by lag, shock = |z_t|>=1
print('(2) E[z^2_(t+k)] by lag k after a frame with |z_t|>=1 vs after |z_t|<1 (same series, consecutive frames only)')
base_all = []
for k in range(1, 9):
    a = [by[(p['name'], p['i'] + k)]['z'] ** 2 for p in pairs if abs(p['z']) >= 1 and (p['name'], p['i'] + k) in by and all((p['name'], p['i'] + j) in by for j in range(1, k + 1))]
    c = [by[(p['name'], p['i'] + k)]['z'] ** 2 for p in pairs if abs(p['z']) < 1 and (p['name'], p['i'] + k) in by and all((p['name'], p['i'] + j) in by for j in range(1, k + 1))]
    print(f'    k={k}: after shock n={len(a):3d} mean {st.mean(a):5.2f} | after calm n={len(c):3d} mean {st.mean(c):5.2f} | excess {st.mean(a)-st.mean(c):+5.2f}')
    base_all.append((len(a), st.mean(a), st.mean(c)))
# block bootstrap of excess at k=1 by (series,day) blocks
random.seed(11)
blocks = collections.defaultdict(list)
for p in pairs: blocks[(p['name'], L.hm(p['ts'])[:5])].append(p)
bl = list(blocks)
def ex1(ps):
    d = {(p['name'], p['i']): p for p in ps}
    a = [d[(p['name'], p['i'] + 1)]['z'] ** 2 for p in ps if abs(p['z']) >= 1 and (p['name'], p['i'] + 1) in d]
    c = [d[(p['name'], p['i'] + 1)]['z'] ** 2 for p in ps if abs(p['z']) < 1 and (p['name'], p['i'] + 1) in d]
    return (st.mean(a) - st.mean(c)) if a and c else None
B = []
for _ in range(2000):
    ps = [q for b in [random.choice(bl) for _ in bl] for q in blocks[b]]
    e = ex1(ps)
    if e is not None: B.append(e)
B.sort(); print(f'    k=1 excess {ex1(pairs):+.2f}; (series,day)-block bootstrap 90% CI [{B[int(.05*len(B))]:+.2f}, {B[int(.95*len(B))]:+.2f}] over {len(bl)} blocks')
# (3) arithmetic: horizon-weighted variance ratio after a >=1 shock, using k=1..4 excess and the calm baseline
calm = st.mean(c for _, _, c in base_all)
ex = [max(0.0, a - c) for _, a, c in base_all]
print(f'(3) calm baseline variance ratio b = {calm:.2f}; measured excess by lag (floored at 0): ' + ', '.join(f'{e:.2f}' for e in ex[:6]))
print('    horizon-weighted ratio R(T) = b + sum_k excess_k / (2T)   (30-min frames, N = 2T frames)   and the long-vol wide-bracket gross per contract')
from scipy.stats import norm
def strangle_gross(R, h=1.0):
    r = math.sqrt(R); p_imp = 2 * (1 - norm.cdf(h)); p_real = 2 * (1 - norm.cdf(h / r)); return p_real - p_imp
for T in (1, 2, 3, 4, 6, 8, 12):
    N = 2 * T; R = calm + sum(ex[:min(N, len(ex))]) / N
    g = strangle_gross(R)
    print(f'    T={T:2d} h: R={R:4.2f}  long wide bracket (+/-1 implied sd) gross {100*g:+5.1f}c per contract; wall 2.6c (spread 1.2 + fees 1.3, from LADDERFAIR-108) -> net {100*g-2.6:+5.1f}c')
print('    break-even ratio R* for a long wide bracket (gross = 2.6c): ', end='')
lo, hi = 1.0, 2.0
for _ in range(60):
    mid = (lo + hi) / 2
    if 100 * strangle_gross(mid) < 2.6: lo = mid
    else: hi = mid
print(f'{hi:.3f}')

# (4) robustness and (5) block-bootstrap bound on the post-shock ratio and the minimum detectable effect
print('\n(4) robustness: post-shock mean z^2 over the next 1..4 frames (R_post4) and calm baseline, by variant')
def r_post(ps, thr=1.0, K=4):
    d = {(p['name'], p['i']): p for p in ps}
    a, c = [], []
    for p in ps:
        nx = [d.get((p['name'], p['i'] + j)) for j in range(1, K + 1)]
        if not all(nx): continue
        v = st.mean(q['z'] ** 2 for q in nx)
        (a if abs(p['z']) >= thr else c).append(v)
    return a, c
def hour(p): return int(L.hm(p['ts'])[6:8])
variants = {'all': pairs,
            'ex silver': [p for p in pairs if p['name'] != 'silver'],
            'ex metals (energy only)': [p for p in pairs if p['name'] in ('wti', 'brent', 'natgas')],
            'ex 22-24Z/00-01Z reopen zone': [p for p in pairs if hour(p) not in (22, 23, 0)],
            'T>=3h only': [p for p in pairs if p['T'] >= 3]}
for lab, ps in variants.items():
    a, c = r_post(ps)
    if a: print(f'    {lab:30s} after shock n={len(a):3d} R_post4 {st.mean(a):4.2f} | calm n={len(c):3d} {st.mean(c):4.2f} | corr(dlnIV,|z|) {(lambda X,Y: sum((x-st.mean(X))*(y-st.mean(Y)) for x,y in zip(X,Y))/ (len(X)*st.pstdev(X)*st.pstdev(Y)))([abs(p["z"]) for p in ps],[p["dx"] for p in ps]):+.3f}')
print('(5) block bootstrap over (series, day) blocks, 4000 draws, R_post4 after |z|>=1 and the calm-vs-shock gap')
random.seed(5)
Rs, Gs = [], []
for _ in range(4000):
    ps = [q for b in [random.choice(bl) for _ in bl] for q in blocks[b]]
    a, c = r_post(ps)
    if len(a) >= 5 and c: Rs.append(st.mean(a)); Gs.append(st.mean(a) - st.mean(c))
Rs.sort(); Gs.sort()
a0, c0 = r_post(pairs)
print(f'    R_post4 point {st.mean(a0):.2f}; 90% CI [{Rs[int(.05*len(Rs))]:.2f}, {Rs[int(.95*len(Rs))]:.2f}]; share of draws >= break-even 1.114: {sum(1 for x in Rs if x>=1.114)/len(Rs):.3f}')
print(f'    gap (shock - calm) point {st.mean(a0)-st.mean(c0):+.2f}; 90% CI [{Gs[int(.05*len(Gs))]:+.2f}, {Gs[int(.95*len(Gs))]:+.2f}]; share of draws <= 0: {sum(1 for x in Gs if x<=0)/len(Gs):.3f}')
se = (Gs[int(.95*len(Gs))] - Gs[int(.05*len(Gs))]) / (2 * 1.645)
print(f'    SE of the gap with {len(bl)} series-day blocks ~ {se:.2f}; MDE (alpha .05 two-sided, power .8) = {2.8*se:.2f}; blocks needed for MDE 0.30: {math.ceil(len(bl)*(2.8*se/0.30)**2)}')
# distinct independent clusters: shock frames across series on the same day are one macro event
ev = set((L.hm(p['ts'])[:5], hour(p)) for p in pairs if abs(p['z']) >= 1)
print(f'    shock series-frames {sum(1 for p in pairs if abs(p["z"])>=1)}; distinct (day, UTC hour) cells containing one: {len(ev)}; days 3; series 6')
# sell-side arithmetic for the state-dependent premium (what the gap would mean for a SOLD wide bracket at +/-1 implied sd)
print('(6) sold wide bracket (+/-1 implied sd), gross = P_imp(out) - P_real(out), wall 2.6c:')
for lab, R in (('calm baseline', st.mean(c0)), ('after >=1 shock', st.mean(a0)), ('unconditional', st.mean(z2))):
    g = -strangle_gross(R)
    print(f'    {lab:16s} R={R:4.2f} gross {100*g:+5.1f}c net {100*g-2.6:+5.1f}c')
