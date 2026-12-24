"""OVERREACT-834 part 4 (measurement only): a NEW shape dislocation (|res_t - res_{t-1}| >= 3c, LOO probit interpolation, as in overreact-834-volume-shape.py)
that arrives with NO traded volume in that frame (dV_t == 0): which side of the rung's own quote moved, and what would a fee-free post-only quote at the touch
have earned at the next frame?  Read-only on data/snaps.  Run: python3 -I -W ignore research/notes/overreact-834-zero-volume-dislocation.py
PRE-DECLARED: universe, triple and trigger as in overreact-834-volume-shape.py; strata dV_t == 0 vs dV_t > 0.  For a rung that turned CHEAP (jump<0) the maker rests a BUY at its bid_t,
for a rung that turned RICH (jump>0) a SELL at its ask_t (= buy NO at 1-ask_t).  Markout M1 = mid_{t+1} - bid_t (buy) or ask_t - mid_{t+1} (sell), in cents, if filled.
'Fill proxy' F = the rung's cumulative vol rose between t and t+1 (dV_{t+1} > 0): the exchange's own volume, NOT proof that OUR order would be hit and it selects adverse prints.
Also report the side decomposition: change of the rung's bid and ask between t-1 and t, and the neighbours' mean mid change over the same step.
Maker fee 0 on these series (fee field ['k',1.0,0]).  Cluster = (event, UTC day).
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
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None or not m['series'].startswith(PERP) or not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']].append(dict(id=m['id'], k=st['floor'], b=m['yb'], a=m['ya'], bs=m.get('ybs', 0), as_=m.get('yas', 0), mid=(m['yb'] + m['ya']) / 2, vol=m.get('vol') or 0, series=m['series'], close=m.get('close')))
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
        z1, z2 = N.inv_cdf(cl(lo['mid'])), N.inv_cdf(cl(hi['mid'])); w = (r['k'] - lo['k']) / (hi['k'] - lo['k'])
        out[r['id']] = (r, N.cdf(z1 + w * (z2 - z1)), (lo, hi))
    return out
rows = []
for (t0, e0), (t1, e1), (t2, e2) in zip(frames, frames[1:], frames[2:]):
    if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
    for e, rs in e0.items():
        if e not in e1 or e not in e2: continue
        L0, L1, L2 = loo(rs), loo(e1[e]), loo(e2[e])
        for rid, (r0, f0, _) in L0.items():
            if rid not in L1 or rid not in L2: continue
            r1, f1, _ = L1[rid]; r2, f2, _ = L2[rid]
            if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) > 0.03 + 1e-9 or not (0.05 <= r1['mid'] <= 0.95): continue
            x0, x1, x2 = r0['mid'] - f0, r1['mid'] - f1, r2['mid'] - f2; jump = x1 - x0
            if abs(jump) < 0.03: continue
            buy = jump < 0
            m1 = (r2['mid'] - r1['b']) if buy else (r1['a'] - r2['mid'])
            # maker also needs the touch to be where it rests: its resting price is the touch at t (post-only inside would be better but not modelled)
            rows.append(dict(e=e, day=datetime.datetime.utcfromtimestamp(t1).strftime('%m-%d'), dV=r1['vol'] - r0['vol'], dV2=r2['vol'] - r1['vol'], buy=buy,
                             dbid=r1['b'] - r0['b'], dask=r1['a'] - r0['a'], jump=jump, M1=m1, shrink=-math.copysign(1, jump) * (x2 - x1), spread=r1['a'] - r1['b'],
                             fresh=abs(x0) < 0.03))
print('triggers', len(rows))
def rep(nm, rs, fld):
    if not rs: print('%-52s n=0' % nm); return
    c = collections.defaultdict(list)
    for r in rs: c[(r['e'], r['day'])].append(r[fld])
    keys = list(c); rnd = random.Random(3); bs = []
    for _ in range(4000):
        v = [x for kk in (rnd.choice(keys) for _ in keys) for x in c[kk]]; bs.append(sum(v) / len(v))
    bs.sort()
    print('%-52s n %3d cl %3d | %s %+.2fc 90%% [%+.2f,%+.2f]' % (nm, len(rs), len(keys), fld, 100 * sum(r[fld] for r in rs) / len(rs), 100 * bs[200], 100 * bs[3800]))
Z = [r for r in rows if r['dV'] <= 0]; V = [r for r in rows if r['dV'] > 0]
for nm, S in (('dV==0', Z), ('dV>0', V)):
    rep(nm + ' mid shrink', S, 'shrink')
    rep(nm + ' M1 if always filled', S, 'M1')
    rep(nm + ' M1 | next-frame volume (fill proxy)', [r for r in S if r['dV2'] > 0], 'M1')
    rep(nm + ' M1 | no next-frame volume', [r for r in S if r['dV2'] <= 0], 'M1')
    print('   share with next-frame volume %.0f%%' % (100 * sum(1 for r in S if r['dV2'] > 0) / max(1, len(S))))
print('--- side decomposition, dV==0 (cents, signed so that + = toward the dislocation): rung bid change, rung ask change, jump')
for sd, nm in ((True, 'rung turned CHEAP'), (False, 'rung turned RICH')):
    S = [r for r in Z if r['buy'] == sd]
    if S: print('%-20s n %3d mean dbid %+.2fc dask %+.2fc jump %+.2fc spread %.2fc' % (nm, len(S), 100 * sum(r['dbid'] for r in S) / len(S), 100 * sum(r['dask'] for r in S) / len(S), 100 * sum(r['jump'] for r in S) / len(S), 100 * sum(r['spread'] for r in S) / len(S)))
rep('dV==0 & fresh M1 if always filled', [r for r in Z if r['fresh']], 'M1')
rep('dV==0 & fresh & next-frame volume M1', [r for r in Z if r['fresh'] and r['dV2'] > 0], 'M1')
# ---- added after the first run (labelled as such; same triggers): bid-mark exit, day split, series split, concentration ----
print('=== added after first run ===')
# M1b: exit at the next frame's bid for a buy (own bid_{t+1} - bid_t), at the ask for a sell: needs the t+1 quote -> recompute
rows2 = []
for (t0, e0), (t1, e1), (t2, e2) in zip(frames, frames[1:], frames[2:]):
    if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
    for e, rs in e0.items():
        if e not in e1 or e not in e2: continue
        L0, L1, L2 = loo(rs), loo(e1[e]), loo(e2[e])
        for rid, (r0, f0, _) in L0.items():
            if rid not in L1 or rid not in L2: continue
            r1, f1, _ = L1[rid]; r2, f2, _ = L2[rid]
            if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) > 0.03 + 1e-9 or not (0.05 <= r1['mid'] <= 0.95): continue
            x0, x1 = r0['mid'] - f0, r1['mid'] - f1; jump = x1 - x0
            if abs(jump) < 0.03 or (r1['vol'] - r0['vol']) > 0: continue
            buy = jump < 0
            M1b = (r2['b'] - r1['b']) if buy else (r1['a'] - r2['a'])
            hrs = ((r1['close'] or 0) - t1) / 3600
            rows2.append(dict(e=e, day=datetime.datetime.utcfromtimestamp(t1).strftime('%m-%d'), M1b=M1b, series=r1['series'], hrs=hrs, id=rid, buy=buy, dV2=r2['vol'] - r1['vol']))
rep('dV==0 M1b (exit at next-frame touch)', rows2, 'M1b')
rep('dV==0 M1b | next-frame volume', [r for r in rows2 if r['dV2'] > 0], 'M1b')
for dy in sorted(set(r['day'] for r in rows2)): rep('  day ' + dy, [r for r in rows2 if r['day'] == dy], 'M1b')
for s in sorted(set(r['series'] for r in rows2)): rep('  series ' + s, [r for r in rows2 if r['series'] == s], 'M1b')
for nm, f in (('>12h to close', lambda r: r['hrs'] > 12), ('4-12h', lambda r: 4 < r['hrs'] <= 12), ('<=4h', lambda r: r['hrs'] <= 4)):
    rep('  ' + nm, [r for r in rows2 if f(r)], 'M1b')
print('distinct rungs %d, distinct events %d, rungs with >=3 triggers %d' % (len(set(r['id'] for r in rows2)), len(set(r['e'] for r in rows2)), sum(1 for v in collections.Counter(r['id'] for r in rows2).values() if v >= 3)))
print('share of M1b>0: %.0f%%, share M1b==0: %.0f%%' % (100 * sum(1 for r in rows2 if r['M1b'] > 1e-9) / len(rows2), 100 * sum(1 for r in rows2 if abs(r['M1b']) < 1e-9) / len(rows2)))
