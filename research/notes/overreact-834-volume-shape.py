"""OVERREACT-834 part 2 (measurement only): same question as overreact-834-volume-reversal.py but on the rung's SHAPE residual
(LOO probit-linear interpolation between its two nearest two-sided neighbours at the SAME frame), so time decay and the perp's level move cancel.
Read-only on data/snaps.  Run: python3 -I -W ignore research/notes/overreact-834-volume-shape.py
PRE-DECLARED (before output): universe = all `greater` ladders of the six perp-linked underlyings (any tenor); frames t-1,t,t+1 20..45 min apart;
rung two-sided at all three, spread <= 3c, mid_t in [0.05,0.95]; neighbours as in OVERREACT-823 (spread <= 4c, gap <= 3 grid steps).
res_t = mid_t - fit_t.  Trigger: |res_t - res_{t-1}| >= 3c (a NEW shape dislocation, not a standing one).  dV_t = vol_t - vol_{t-1}.
Outcome Q = -sign(res_t - res_{t-1}) * (res_{t+1} - res_t)  (positive = the new dislocation shrinks).  Strata dV: 0 | (0,50) | >=50.  Cluster (event, UTC day).
"""
import gzip, json, glob, math, random, collections, datetime
from statistics import NormalDist
N = NormalDist()
def cl(p): return min(max(p, 1e-4), 1 - 1e-4)
PERP = ('KXGOLD', 'KXSILVER', 'KXCOPPER', 'KXBRENT', 'KXWTI', 'KXNATGAS')
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok', True): continue
    ev = collections.defaultdict(list)
    for m in d['markets']:
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None: continue
        if not m['series'].startswith(PERP) or not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']].append(dict(id=m['id'], k=st['floor'], b=m['yb'], a=m['ya'], mid=(m['yb'] + m['ya']) / 2, vol=m.get('vol') or 0, series=m['series']))
    for e in ev: ev[e].sort(key=lambda r: r['k'])
    frames.append((d['ts'], ev))
def loo(rs):
    ks = sorted(set(r['k'] for r in rs)); gaps = [b - a for a, b in zip(ks, ks[1:])]
    if not gaps: return {}
    st = min(gaps); out = {}
    for i in range(1, len(rs) - 1):
        lo, hi, r = rs[i - 1], rs[i + 1], rs[i]
        if hi['k'] - r['k'] > 3.01 * st or r['k'] - lo['k'] > 3.01 * st: continue
        if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
        z1, z2 = N.inv_cdf(cl(lo['mid'])), N.inv_cdf(cl(hi['mid']))
        w = (r['k'] - lo['k']) / (hi['k'] - lo['k'])
        out[r['id']] = (r, N.cdf(z1 + w * (z2 - z1)))
    return out
rows = []; n = 0
for (t0, e0), (t1, e1), (t2, e2) in zip(frames, frames[1:], frames[2:]):
    if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
    for e, rs in e0.items():
        if e not in e1 or e not in e2: continue
        L0, L1, L2 = loo(rs), loo(e1[e]), loo(e2[e])
        for rid, (r0, f0) in L0.items():
            if rid not in L1 or rid not in L2: continue
            r1, f1 = L1[rid]; r2, f2 = L2[rid]
            if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) > 0.03 + 1e-9: continue
            if not (0.05 <= r1['mid'] <= 0.95): continue
            n += 1
            x0, x1, x2 = r0['mid'] - f0, r1['mid'] - f1, r2['mid'] - f2
            jump = x1 - x0
            if abs(jump) < 0.03: continue
            rows.append(dict(t=t1, e=e, jump=jump, Q=-math.copysign(1, jump) * (x2 - x1), dV=r1['vol'] - r0['vol'], series=r1['series'],
                             day=datetime.datetime.utcfromtimestamp(t1).strftime('%m-%d'), standing=abs(x0) >= 0.03))
print('frames', len(frames), 'scored triples', n, 'triggers', len(rows))
def boot(rs, seed=1):
    c = collections.defaultdict(list)
    for r in rs: c[(r['e'], r['day'])].append(r['Q'])
    keys = list(c); rnd = random.Random(seed); bs = []
    for _ in range(4000):
        v = [x for kk in (rnd.choice(keys) for _ in keys) for x in c[kk]]; bs.append(sum(v) / len(v))
    bs.sort(); return bs[200], bs[3800], len(keys)
def rep(nm, rs):
    if not rs: print('%-40s n=0' % nm); return
    lo, hi, nc = boot(rs)
    print('%-40s n %4d clusters %3d | shrink of the new dislocation %+.2fc 90%% [%+.2f,%+.2f] | mean |jump| %.1fc | share Q>0 %.0f%%' % (
        nm, len(rs), nc, 100 * sum(r['Q'] for r in rs) / len(rs), 100 * lo, 100 * hi, 100 * sum(abs(r['jump']) for r in rs) / len(rs), 100 * sum(1 for r in rs if r['Q'] > 0) / len(rs)))
rep('ALL', rows)
for nm, f in (('dV == 0', lambda r: r['dV'] <= 0), ('0 < dV < 50', lambda r: 0 < r['dV'] < 50), ('dV >= 50', lambda r: r['dV'] >= 50), ('dV >= 200 (post-hoc)', lambda r: r['dV'] >= 200)):
    rep(nm, [r for r in rows if f(r)])
    rep(nm + ' & fresh (res_{t-1}<3c)', [r for r in rows if f(r) and not r['standing']])
for dy in sorted(set(r['day'] for r in rows)): rep('day ' + dy + ' dV>=50', [r for r in rows if r['dV'] >= 50 and r['day'] == dy])
