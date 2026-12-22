"""OVERREACT-833: where on the six perp-linked daily ladders is a TAKER cheapest to trade?
Pre-declared (before any output was looked at):
  claim C: some cell (P bucket x hours-to-close bucket) has >=8 independent event clusters, displayed
           ask/bid size >= 25 lots, and a one-way hold-to-settle taker wall (fee/ct + half-spread) <= 1.0c.
  kill  K: C is false  -> no fee-structure cell can carry a +1c-class overreaction signal; stop.
  (the best mid reversion any OVERREACT idea measured at a pre-declared cell is +2.86c, OVERREACT-832.)
Wall = engine fee at lot 25 (ceil to cent, M=1, maker 0 not used) / 25 + half the quoted spread. Only
facts in the frame (ya, yb, yas, ybs, close, fee). Buy side = ya, sell(NO buy) side = 1-yb; symmetric fee.
"""
import gzip, json, glob, math, sys, collections, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from engine.fees import kalshi_fee
SER = {'KXGOLDD','KXSILVERD','KXCOPPERD','KXBRENTD','KXNATGASD','KXWTI'}
LOT = 25
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    ts = d['ts']
    for m in d['markets']:
        if m.get('series') not in SER: continue
        yb, ya = m.get('yb'), m.get('ya')
        if not yb or not ya or ya <= yb: continue
        mid = (yb + ya) / 2
        if not (0.02 <= mid <= 0.98): continue
        ttc = (m['close'] - ts) / 3600.0
        if ttc <= 0: continue
        fee = m.get('fee') or ['k', 1.0, 0]
        fa = kalshi_fee(ya, LOT, fee[1], False, False) / LOT      # buy YES at ask
        fb = kalshi_fee(1 - yb, LOT, fee[1], False, False) / LOT   # buy NO at 1-yb
        hs = (ya - yb) / 2
        for side, fe, size in (('Y', fa, m.get('yas', 0)), ('N', fb, m.get('ybs', 0))):
            if size < LOT: continue
            pb = 'wing<.10/>.90' if (mid < .10 or mid > .90) else ('shoulder' if (mid < .25 or mid > .75) else 'body')
            tb = '<1h' if ttc < 1 else '1-3h' if ttc < 3 else '3-12h' if ttc < 12 else '>12h'
            rows.append((pb, tb, m['event'], int(ts // 86400), (fe + hs) * 100, fe * 100, hs * 100))
print('rung-frame-sides with >= %d lots displayed: %d' % (LOT, len(rows)))
cells = collections.defaultdict(list)
for r in rows: cells[(r[0], r[1])].append(r)
print('%-14s %-6s %6s %9s %8s %8s %8s %8s' % ('P cell', 'ttc', 'n', 'clusters', 'fee c', 'hs c', 'wall c', 'p10 wall'))
ok = False
for k in sorted(cells):
    v = cells[k]; w = sorted(x[4] for x in v)
    cl = len({(x[2], x[3]) for x in v})   # event x day
    ev = len({x[2] for x in v})
    print('%-14s %-6s %6d %9d %8.2f %8.2f %8.2f %8.2f' % (k[0], k[1], len(v), ev, sum(x[5] for x in v)/len(v), sum(x[6] for x in v)/len(v), sum(w)/len(w), w[len(w)//10]))
    if ev >= 8 and sum(1 for x in w if x <= 1.0) / len(w) >= 0.5: ok = True
low = [r for r in rows if r[4] <= 1.0]
print('\nsides with wall <= 1.0c: %d of %d (%.1f%%); distinct events %d' % (len(low), len(rows), 100*len(low)/len(rows), len({r[2] for r in low})))
print('their P cells:', collections.Counter(r[0] for r in low))
print('their ttc cells:', collections.Counter(r[1] for r in low))
print('\nEVENT CLUSTERS in whole sample: %d events' % len({r[2] for r in rows}))
print('CLAIM C (a cell with >=8 events and >=50%% of its sides at wall<=1.0c): %s' % ('TRUE' if ok else 'FALSE -> KILL K fires'))
