#!/usr/bin/env python3
"""P7 measurement, not a bot. Pooled weekly-ladder favourites vs daily-ladder favourites, same fixed rule as
p7_copperw_history_events.py (last frame 2<=h<6 before close, two-sided, spread<=5c, buy YES at ask, band by mid, fee 0.07p(1-p)
rounded up to the cent at lot 100, one bet = one (series,event), rungs averaged). Prints losses observed vs expected at the mid.
Repro: python3 -I research/notes/code/p7_weekly_favourite_pooled.py"""
import math, sys, collections
sys.path.insert(0, '.')
from engine import panel
D = 'data'; out = panel.outcomes(D)
W = ['KXCOPPERW','KXWTIW','KXBRENTW','KXNATGASW','KXGOLDW','KXSILVERW','KXAAAGASW','KXDIESELW']
Dd = ['KXCOPPERD','KXWTI','KXBRENTD','KXNATGASD','KXGOLDD','KXSILVERD','KXAAAGASD','KXDIESELD']
last = {}
def feed(frames):
    for f in frames:
        for m in f['markets']:
            s = m.get('series')
            if s not in W and s not in Dd: continue
            h = (m['close'] - f['ts']) / 3600
            if not (2 <= h < 6): continue
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or not (0 < yb <= ya < 1) or ya - yb > .05: continue
            last[m['id']] = (s, m['event'], m['close'], yb, ya)
feed(panel.history_frames(D)); feed(panel.frames(D))
def fee(p): return math.ceil(0.07 * 100 * p * (1 - p) - 1e-9)
def res(i):
    r = out.get(i)
    if r is None: return None
    r = r[0] if isinstance(r, (list, tuple)) else r
    return r if r in (0, 1) else None
for name, S in (('WEEKLY', W), ('DAILY', Dd)):
    for lo, hi in ((75, 90), (90, 100)):
        ev = collections.defaultdict(list)
        for i, (s, e, cl, yb, ya) in last.items():
            if s not in S: continue
            mid = 100 * (yb + ya) / 2
            if not lo <= mid < hi: continue
            r = res(i)
            if r is None: continue
            ev[(s, e)].append((100 * r - 100 * ya - fee(ya), r, mid / 100))
        n = len(ev)
        if not n: continue
        net = [sum(x[0] for x in v) / len(v) for v in ev.values()]
        loss = sum(1 for v in ev.values() if sum(x[1] for x in v) / len(v) < 1)  # events with any rung lost
        exp = sum(1 - sum(x[2] for x in v) / len(v) for v in ev.values())
        p0 = math.prod(sum(x[2] for x in v) / len(v) for v in ev.values())
        weeks = len({cl for (s, e) in ev for (ss, ee, cl, _, _) in [last[next(i for i, t in last.items() if t[1] == e)]]})
        mu = sum(net) / n; sd = (sum((x - mu) ** 2 for x in net) / (n - 1)) ** .5
        print(f"{name:6s} YES mid {lo}-{hi}c 2-6h: bets {n:3d} (distinct closes {weeks})  events with a lost rung {loss}  "
              f"expected losses at the mid {exp:.1f}  P(0 losses | mids, independent) {p0:.2g}  mean net {mu:+.2f}c  sd {sd:.2f}")
