"""OVERREACT-834 (measurement only): does a rung's idiosyncratic 30-min mid move REVERT more when it came with a volume surge
(Campbell-Grossman-Wang 1993 liquidity-provision story) than when it came on thin volume?  Read-only on data/snaps.
Run: python3 -I research/notes/overreact-834-volume-reversal.py
PRE-DECLARED (before any output was seen):
 universe: `greater` ladders of KXGOLD*, KXSILVER*, KXCOPPER*, KXBRENT*, KXWTI*, KXNATGAS* (D, W, MON, DIRY) with a perp in the snap.
 rung-frame pair (t-1,t,t+1) consecutive frames 20..45 min apart; rung two-sided at all three with spread <= 3c; mid_t in [0.05,0.95].
 residual move  R_t = (mid_t - mid_{t-1}) - E_t,  E_t = -slope_{t-1}(K) * (S_t - S_{t-1}),  slope = (mid_{k+1}-mid_{k-1})/(K_{k+1}-K_{k-1}) at t-1
 (neighbours two-sided), S = perp ref.  Trigger |R_t| >= 3c.  dV_t = vol_t - vol_{t-1} (exchange cumulative `vol`, contracts).
 outcome: reversal Q = -(sign R_t) * (mid_{t+1} - mid_t)   (positive = the residual reverts).
 Strata: dV_t == 0 | 0 < dV_t < 50 | dV_t >= 50 (declared cut points); cluster = (event, UTC date).
 Taker round trip for comparison: ~ 2 x (1.75c fee at p=.5 scaled by p(1-p)*4) + spread; printed from the data.
"""
import gzip, json, glob, math, random, collections, datetime
PERPMAP = {'KXGOLD': 'P:KXGOLDPERP', 'KXSILVER': 'P:KXSILVERPERP', 'KXCOPPER': 'P:KXCOPPERPERP', 'KXBRENT': 'P:KXBRENTFUTURE',
           'KXWTI': 'P:KXWTIFUTURE', 'KXNATGAS': 'P:KXHHGASFUTURE'}
def pm(series):
    for k, v in PERPMAP.items():
        if series.startswith(k): return v
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok', True): continue
    ev = collections.defaultdict(dict)
    for m in d['markets']:
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None: continue
        if pm(m['series']) is None: continue
        if not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']][st['floor']] = dict(id=m['id'], b=m['yb'], a=m['ya'], mid=(m['yb'] + m['ya']) / 2, vol=m.get('vol') or 0, pk=pm(m['series']), series=m['series'])
    S = {k: v.get('ref') for k, v in d['perps'].items() if v.get('open', 1)}
    frames.append((d['ts'], ev, S))
print('frames', len(frames), datetime.datetime.utcfromtimestamp(frames[0][0]), datetime.datetime.utcfromtimestamp(frames[-1][0]))
rows = []; npair = 0
for (t0, e0, S0), (t1, e1, S1), (t2, e2, S2) in zip(frames, frames[1:], frames[2:]):
    if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
    for e, rs0 in e0.items():
        if e not in e1 or e not in e2: continue
        ks = sorted(rs0)
        for i in range(1, len(ks) - 1):
            k = ks[i]
            r0 = rs0[k]; r1 = e1[e].get(k); r2 = e2[e].get(k)
            if not r1 or not r2: continue
            if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) > 0.03 + 1e-9: continue
            if not (0.05 <= r1['mid'] <= 0.95): continue
            lo, hi = rs0[ks[i - 1]], rs0[ks[i + 1]]
            if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
            pk = r0['pk']
            if S0.get(pk) is None or S1.get(pk) is None: continue
            slope = (hi['mid'] - lo['mid']) / (ks[i + 1] - ks[i - 1])
            E = -slope * (S1[pk] - S0[pk])
            R = (r1['mid'] - r0['mid']) - E
            npair += 1
            if abs(R) < 0.03: continue
            dV = r1['vol'] - r0['vol']
            Q = -math.copysign(1, R) * (r2['mid'] - r1['mid'])
            # taker round trip to fade: enter at the touch in the reversal direction at t, exit at the opposite touch at t+1
            if R > 0: gross = r1['b'] - r2['a']       # sell at bid (buy NO), buy back at ask
            else:     gross = r2['b'] - r1['a']       # buy at ask, sell at bid
            def fee(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100
            pin = r1['b'] if R > 0 else r1['a']; pout = r2['a'] if R > 0 else r2['b']
            net = gross - fee(pin) - fee(pout)
            rows.append(dict(t=t1, e=e, k=k, R=R, dV=dV, Q=Q, net=net, series=r0['series'], day=datetime.datetime.utcfromtimestamp(t1).strftime('%m-%d'),
                             tth=None))
print('rung-triples scored', npair, 'triggers |R|>=3c', len(rows))
def boot(rs, fld, seed=1):
    cl = collections.defaultdict(list)
    for r in rs: cl[(r['e'], r['day'])].append(r[fld])
    keys = list(cl); rnd = random.Random(seed); bs = []
    for _ in range(4000):
        v = [x for kk in (rnd.choice(keys) for _ in keys) for x in cl[kk]]
        bs.append(sum(v) / len(v))
    bs.sort(); return bs[200], bs[3800], len(keys)
def rep(name, rs):
    if not rs: print('%-34s n=0' % name); return
    q = 100 * sum(r['Q'] for r in rs) / len(rs); n_ = 100 * sum(r['net'] for r in rs) / len(rs)
    lo, hi, nc = boot(rs, 'Q')
    print('%-34s n %4d clusters %3d | reversal (mid) %+.2fc 90%% [%+.2f,%+.2f] | taker net %+.2fc | share Q>0 %.0f%%' % (
        name, len(rs), nc, q, 100 * lo, 100 * hi, n_, 100 * sum(1 for r in rs if r['Q'] > 0) / len(rs)))
rep('ALL triggers', rows)
rep('dV == 0', [r for r in rows if r['dV'] <= 0])
rep('0 < dV < 50', [r for r in rows if 0 < r['dV'] < 50])
rep('dV >= 50', [r for r in rows if r['dV'] >= 50])
rep('dV >= 200 (added after first look)', [r for r in rows if r['dV'] >= 200])
for sg, nm in ((1, 'R>0 (rung jumped up)'), (-1, 'R<0 (rung jumped down)')):
    rep(nm + ' dV>=50', [r for r in rows if r['dV'] >= 50 and math.copysign(1, r['R']) == sg])
    rep(nm + ' dV<50', [r for r in rows if r['dV'] < 50 and math.copysign(1, r['R']) == sg])
print('--- by day, dV>=50 ---')
for dy in sorted(set(r['day'] for r in rows)): rep(dy, [r for r in rows if r['dV'] >= 50 and r['day'] == dy])
print('--- by series, dV>=50 ---')
for s in sorted(set(r['series'] for r in rows)): rep(s, [r for r in rows if r['dV'] >= 50 and r['series'] == s])
print('mean |R| (c) triggers dV>=50: %.2f ; dV<50: %.2f' % (100*sum(abs(r['R']) for r in rows if r['dV']>=50)/max(1,sum(1 for r in rows if r['dV']>=50)), 100*sum(abs(r['R']) for r in rows if r['dV']<50)/max(1,sum(1 for r in rows if r['dV']<50))))
