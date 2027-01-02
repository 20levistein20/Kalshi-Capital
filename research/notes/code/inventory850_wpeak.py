"""INVENTORY-850 (i): the KXHORMUZWEEKLY (W, total transit calls of the week) / KXHORMUZPEAK (P, highest single day) hard relation on EXECUTABLE quotes.
Run: python3 -I research/notes/code/inventory850_wpeak.py   (read-only; deterministic; in-sample history frames + recorded frames, apart)
Logic (each a lock that pays >= $1 whatever the print; both ladders are 'more than K' on the SAME week):
  L1  W > j  =>  P > j/7 ... so for j >= 7K: {W > j} implies {P > K}:  buy YES_P(K) at its ask + buy NO_W(j) at 1 - yb_W(j):   net = yb_W(j) - ya_P(K) - fees
  L2  P <= W (one day cannot exceed the week): {P > K} implies {W > K}, so for j <= K: buy YES_W(j) at its ask + NO_P(K):           net = yb_P(K) - ya_W(j) - fees
Frames pair W and P of the SAME week at the SAME timestamp. fees = fee_c(price paid) on each leg. Nothing is scored on outcomes: a lock pays whatever the print is.
Candle frames are hourly CLOSING quotes (size 0): a net > 0 there is a lead to check on recorded books, never a fill.
"""
import collections, sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
from inventory850_lib import *
ev = load(('KXHORMUZWEEKLY', 'KXHORMUZPEAK'))
wk = collections.defaultdict(dict)
for e in ev.values():
    wk[e['event'].split('-')[-1]][e['series']] = e
tot = collections.Counter(); pos = collections.Counter(); best = {}
near = collections.Counter()
for w, d in sorted(wk.items()):
    if len(d) < 2:
        continue
    W, P = d['KXHORMUZWEEKLY'], d['KXHORMUZPEAK']
    fw = {ts: (src, x) for ts, src, x in W['frames']}
    for ts, src, xp in P['frames']:
        if ts not in fw or fw[ts][0] != src:
            continue
        xw = fw[ts][1]
        for K, (pb, pa, *_r) in xp.items():
            if pb is None or pa is None:
                continue
            for j, (wb, wa, *_q) in xw.items():
                if wb is None or wa is None:
                    continue
                if j >= 7 * K:
                    net = wb - pa - fee_c(pa) - fee_c(1 - wb)
                    tot[(src, 'L1')] += 1
                    if net > 0: pos[(src, 'L1')] += 1
                    if net > -0.02: near[(src, 'L1')] += 1
                    if net > best.get((src, 'L1'), (-9,))[0]: best[(src, 'L1')] = (net, w, K, j, ts)
                if j <= K:
                    net = pb - wa - fee_c(wa) - fee_c(1 - pb)
                    tot[(src, 'L2')] += 1
                    if net > 0: pos[(src, 'L2')] += 1
                    if net > -0.02: near[(src, 'L2')] += 1
                    if net > best.get((src, 'L2'), (-9,))[0]: best[(src, 'L2')] = (net, w, K, j, ts)
for k in sorted(tot):
    b = best[k]
    print(f'{k[0]:6s} {k[1]}  rung-pair frames {tot[k]:6d}  net>0 on {pos[k]:3d}  within 2c of a lock {near[k]:4d}  best net {100*b[0]:+6.2f}c (week {b[1]}, PEAK K={b[2]:g}, W j={b[3]:g}, ts {b[4]:.0f})')
