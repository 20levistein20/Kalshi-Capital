"""P8 quant 2026-12-26 (bell E): taker bucket-sum lock on the 45 state AAA daily-change books (KXAAAGASCD<state>), five exclusive buckets.
Buy all five YES at the ask (cost sum ya + 5 taker fees, pays 1) or buy all five NO (cost sum(1-yb) + fees, pays 4). 100-lot fee ceil(0.07*q*p*(1-p)).
Run from the repo root: python3 -I -W ignore research/notes/p8-aaa-state-bucket-sum-2026-12-26.py"""
import sys, re, time, calendar, collections, statistics as st
sys.path.insert(0,'.')
from engine import panel
s = calendar.timegm(time.strptime('2026-12-19','%Y-%m-%d')); e = calendar.timegm(time.strptime('2026-12-27','%Y-%m-%d'))
ev = collections.defaultdict(lambda: collections.defaultdict(dict))
ex = None
for f in panel.frames('data', start=s, end=e):
    for m in f['markets']:
        if m['series'].startswith('KXAAAGASCD'):
            ev[m['event']][f['ts']][m['id']] = (m.get('yb'), m.get('ya'), m.get('yas'), m.get('ybs'))
res = []; nev = 0
for k, fr in ev.items():
    nev += 1
    for ts, ms in fr.items():
        n = len(ms)
        if n < 5: continue
        if any(v[0] is None or v[1] is None for v in ms.values()): continue
        sa = sum(v[1] for v in ms.values()); sb = sum(v[0] for v in ms.values())
        res.append((k, ts, n, sa, sb))
print('events', nev, 'complete frames', len(res))
import collections as C
cnt = C.Counter(r[2] for r in res); print('bucket counts', dict(cnt))
if res:
    print('min sum asks', min(r[3] for r in res), ' max sum bids', max(r[4] for r in res))
    print('median sum asks', st.median(r[3] for r in res), 'median sum bids', st.median(r[4] for r in res))
    best = sorted(res, key=lambda r: r[3])[:3]; print(best)
    best = sorted(res, key=lambda r: -r[4])[:3]; print(best)
import math
out = panel.outcomes('data')
def fee(p, q=100): return math.ceil(0.07*q*p*(1-p)*100 - 1e-9)/100/q   # per contract, 100-lot
# exhaustiveness: exactly one YES per settled event
yes = C.Counter(); tot = C.Counter()
for mid, v in out.items():
    if mid.startswith('K:KXAAAGASCD'):
        evk = mid.rsplit('-',1)[0]; tot[evk]+=1; yes[evk]+= (v[0] if isinstance(v,(list,tuple)) else v)
dist = C.Counter((tot[k], round(yes[k])) for k in tot); print('settled events (n markets, n YES):', dict(dist))
pos_buy = pos_sell = 0; nbuy = nsell = 0; best_b = -9; best_s = -9
for k, ts, n, sa, sb in res:
    ms = ev[k][ts]
    cb = sum(v[1] + fee(v[1]) for v in ms.values()); net_b = 1 - cb   # buy all five
    cs = sum((1 - v[0]) + fee(v[0]) for v in ms.values()); net_s = (n - 1) - cs  # sell all five = buy five NOs, one NO loses
    # buying 5 NOs pays 4 -> net per set = 4 - cost
    best_b = max(best_b, net_b); best_s = max(best_s, net_s)
    pos_buy += net_b > 0; pos_sell += net_s > 0
print('frames', len(res), 'best net buy-all %.4f, positive %d' % (best_b, pos_buy), '| best net buy-all-NO %.4f, positive %d' % (best_s, pos_sell))
