"""OVERREACT-834 part 3 (measurement only): after a rung's perp-RESIDUAL move R_t (>=3c, as in overreact-834-volume-reversal.py), does the PERP
move the way the ladder 'said' over the next 30 min?  If the ladder re-prices on information the perp has not yet absorbed, sign(R) predicts S_{t+1}-S_t.
Read-only on data/snaps.  Run: python3 -I -W ignore research/notes/overreact-834-ladder-leads-perp.py
PRE-DECLARED: triggers exactly as in part 1 (|R_t| >= 3c, spread <= 3c at t-1,t,t+1, mid in [.05,.95], perp open); implied direction of S = sign(R_t) * (-sign(slope)) 
= +1 when the rung's P(S_T>K) rose more than the perp move explained.  Outcome Y = implied_dir * ln(S_{t+1}/S_t) in bps (positive = perp follows the ladder).
Strata dV: <50 | >=50 (cut declared before output).  One observation per (event, frame) = the mean of its triggered rungs' implied directions weighted equally (rungs of one event-frame are one bet).
Cluster = (event, UTC day).  Cost reference: perp taker 12 bps/fill = 24 bps round trip; maker 2 bps/fill = 4 bps.
"""
import gzip, json, glob, math, random, collections, datetime
PERPMAP = {'KXGOLD': 'P:KXGOLDPERP', 'KXSILVER': 'P:KXSILVERPERP', 'KXCOPPER': 'P:KXCOPPERPERP', 'KXBRENT': 'P:KXBRENTFUTURE', 'KXWTI': 'P:KXWTIFUTURE', 'KXNATGAS': 'P:KXHHGASFUTURE'}
def pm(s):
    for k, v in PERPMAP.items():
        if s.startswith(k): return v
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok', True): continue
    ev = collections.defaultdict(dict)
    for m in d['markets']:
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None or pm(m['series']) is None or not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']][st['floor']] = dict(b=m['yb'], a=m['ya'], mid=(m['yb'] + m['ya']) / 2, vol=m.get('vol') or 0, pk=pm(m['series']), series=m['series'])
    S = {k: v.get('ref') for k, v in d['perps'].items() if v.get('open', 1) and v.get('ref')}
    frames.append((d['ts'], ev, S))
obs = collections.defaultdict(list)   # (event, frame ts) -> list of (implied dir, dV)
meta = {}
for (t0, e0, S0), (t1, e1, S1), (t2, e2, S2) in zip(frames, frames[1:], frames[2:]):
    if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
    for e, rs0 in e0.items():
        if e not in e1: continue
        ks = sorted(rs0)
        for i in range(1, len(ks) - 1):
            k = ks[i]; r0 = rs0[k]; r1 = e1[e].get(k)
            if not r1 or max(r0['a'] - r0['b'], r1['a'] - r1['b']) > 0.03 + 1e-9 or not (0.05 <= r1['mid'] <= 0.95): continue
            lo, hi = rs0[ks[i - 1]], rs0[ks[i + 1]]
            if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
            pk = r0['pk']
            if not all(pk in S for S in (S0, S1, S2)): continue
            slope = (hi['mid'] - lo['mid']) / (ks[i + 1] - ks[i - 1])
            if slope >= 0: continue
            R = (r1['mid'] - r0['mid']) - (-slope * (S1[pk] - S0[pk]))
            if abs(R) < 0.03: continue
            dV = r1['vol'] - r0['vol']
            y = math.copysign(1, R) * 1e4 * math.log(S2[pk] / S1[pk])
            obs[(e, t1)].append((y, dV)); meta[(e, t1)] = datetime.datetime.utcfromtimestamp(t1).strftime('%m-%d')
rows = [dict(e=e, day=meta[(e, t)], y=sum(v[0] for v in vs) / len(vs), dV=max(v[1] for v in vs)) for (e, t), vs in obs.items()]
print('event-frames with a trigger', len(rows))
def rep(nm, rs):
    if not rs: print(nm, 'n=0'); return
    c = collections.defaultdict(list)
    for r in rs: c[(r['e'], r['day'])].append(r['y'])
    keys = list(c); rnd = random.Random(2); bs = []
    for _ in range(4000):
        v = [x for kk in (rnd.choice(keys) for _ in keys) for x in c[kk]]; bs.append(sum(v) / len(v))
    bs.sort()
    print('%-28s n %3d clusters %3d | perp follows ladder %+.2f bps 90%% [%+.2f,%+.2f] | share>0 %.0f%% | mean |y| %.1f bps' % (
        nm, len(rs), len(keys), sum(r['y'] for r in rs) / len(rs), bs[200], bs[3800], 100 * sum(1 for r in rs if r['y'] > 0) / len(rs), sum(abs(r['y']) for r in rs) / len(rs)))
rep('ALL', rows); rep('dV < 50', [r for r in rows if r['dV'] < 50]); rep('dV >= 50', [r for r in rows if r['dV'] >= 50]); rep('dV >= 200 (post-hoc)', [r for r in rows if r['dV'] >= 200])
