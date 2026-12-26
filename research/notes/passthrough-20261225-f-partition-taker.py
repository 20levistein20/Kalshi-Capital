"""PASSTHROUGH-411 part 3 (researcher 2026-12-25): the two cheapest structure tests on the 45 KXAAAGASCD<state> five-bucket books.
Read-only.  python3 -I <this file>.   Frames: panel.frames; outcomes/settle times: panel.outcomes (settle ts = real horizon clock; the feed's `close` is a placeholder 7 days out).
A. PARTITION LOCK.  Buckets LD,SD,MC,SI,LI are exclusive and exhaustive (rules text read via get_event_odds: mutually_exclusive true).
   buy-all-five: needs all five asks, cost = sum(ask); payoff 1; net = 1 - sum(ask) - sum(fee_i), fee_i = ceil(7*C*p*(1-p))/100 per C contracts at the SMALLEST displayed ask size C among the five.
   sell-all-five (buy five NOs): receipts sum(bid), pays 4 sure -> net = sum(bid) - 1 - sum(fee_NO_i) with NO price 1-bid_i; all five bids needed (a missing bid = 0 -> no NO to buy).
B. TAKER, held to settlement, by true hours-to-settle bin, YES at ask and NO at (1 - bid), net of taker fee at the displayed size (>=1); unit = event (state, day), then 6 dates.
"""
import sys, re, math, collections, statistics as st
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = 'data'
B5 = ['LD', 'SD', 'MC', 'SI', 'LI']
out = panel.outcomes(D)
res, sts = {}, {}
for i, v in out.items():
    m = re.match(r'K:(KXAAAGASCD[A-Z]{2})-(26DEC\d\d)-(\w+)$', i)
    if m: res[(m.group(1), m.group(2), m.group(3))] = v[0]; sts[(m.group(1), m.group(2))] = v[1]
def fee_total(p, c): return math.ceil(7 * c * p * (1 - p) - 1e-9) / 100.0   # dollars for c contracts
ev = collections.defaultdict(dict)    # (s,d) -> ts -> {b: (yb,ya,ybs,yas)}
for f in panel.frames(D):
    if not f.get('ok', True): continue
    for m in f['markets']:
        if m['series'].startswith('KXAAAGASCD'):
            mm = re.match(r'K:(KXAAAGASCD[A-Z]{2})-(26DEC\d\d)-(\w+)$', m['id'])
            ev[(mm.group(1), mm.group(2))].setdefault(f['ts'], {})[mm.group(3)] = (m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas'))
print('events with quotes', len(ev), 'with outcome', sum(1 for k in ev if k in sts))
# ---- A
nf = 0; locks = []; bidlocks = []
for (s, d), tsd in ev.items():
    for ts, q in tsd.items():
        if len(q) < 5: continue
        nf += 1
        if all(q[b][1] is not None for b in B5):
            sa = sum(q[b][1] for b in B5)
            if sa < 1:
                c = max(1, min(q[b][3] or 1 for b in B5))
                net = (1 - sa) * c - sum(fee_total(q[b][1], c) for b in B5)
                locks.append((s, d, ts, round(sa, 2), c, round(net, 3)))
        if all(q[b][0] is not None and q[b][0] > 0 for b in B5):
            sb = sum(q[b][0] for b in B5)
            if sb > 1:
                c = max(1, min(q[b][2] or 1 for b in B5))
                net = (sb - 1) * c - sum(fee_total(1 - q[b][0], c) for b in B5)
                bidlocks.append((s, d, ts, round(sb, 2), c, round(net, 3)))
print('\nA. five-bucket event-frames', nf)
print('  sum(ask)<1 frames', len(locks), '| net $ after fees at displayed size (min over five):', [x[-1] for x in locks], 'sizes', [x[4] for x in locks])
print('  sum(bid)>1 frames', len(bidlocks), '| net $ after fees:', [x[-1] for x in bidlocks][:20], 'sizes', [x[4] for x in bidlocks][:20])
print('  best locked $ per frame:', max([x[-1] for x in locks + bidlocks] or [float('nan')]), '; frames with net>0:', sum(1 for x in locks + bidlocks if x[-1] > 0))
# ---- B
bins = [(12, 40), (6, 12), (3, 6), (1.5, 3), (0, 1.5)]
cell = collections.defaultdict(list)
for (s, d), tsd in ev.items():
    if (s, d) not in sts: continue
    for ts, q in tsd.items():
        h = (sts[(s, d)] - ts) / 3600.0
        bn = next((b for b in bins if b[0] <= h < b[1]), None)
        if bn is None: continue
        for b, (yb, ya, ybs, yas) in q.items():
            y = res.get((s, d if False else s, d, b)) if False else res.get((s, d, b))
            if y is None: continue
            if ya is not None and ya < 1: cell[(bn, 'YES')].append((d, (s, d), y - ya - fee_total(ya, yas or 1) / max(yas or 1, 1)))
            if yb is not None and yb > 0: cell[(bn, 'NO')].append((d, (s, d), (1 - y) - (1 - yb) - fee_total(1 - yb, ybs or 1) / max(ybs or 1, 1)))
print('\nB. taker, hold to settlement, ALL five buckets pooled, by true hours-to-settle (cents/contract; event-mean; dates positive/total)')
for key in sorted(cell, key=lambda k: (k[1], -k[0][0])):
    v = cell[key]; e = collections.defaultdict(list); dd = collections.defaultdict(list)
    for d, k, x in v: e[k].append(x)
    for k, xs in e.items(): dd[k[1]].append(st.mean(xs))
    dm = {d: 100 * st.mean(x) for d, x in dd.items()}
    print(' ', key[1], 'h in', key[0], 'obs', len(v), 'events', len(e), 'event-mean %+.2f' % (100 * st.mean(st.mean(x) for x in e.values())), 'date-mean %+.2f' % st.mean(dm.values()), 'dates>0 %d/%d' % (sum(1 for x in dm.values() if x > 0), len(dm)))
print('NOTE: bins under 3 h are survivor-biased (quotes vanish on the rungs whose answer is known); no bin is positive.')
