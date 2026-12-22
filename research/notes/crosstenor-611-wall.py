#!/usr/bin/env python3
"""CROSSTENOR-611 section E: the friction wall of the bracket-vs-threshold identity, from LIVE quotes (connector, 2026-12-22 13:35-13:40Z).

NOT an identity test: the only live threshold ladder is the Dec 23 daily (KXWTI-26DEC2318); the bracket event is the Dec 24
weekly (KXWTIW-26DEC2414); the dates differ, so the two are NOT the same print. The Dec 24 daily is not listed
(get_event_odds KXWTI-26DEC2418 -> HTTP 404 at 13:36Z). This script uses the Dec 23 ladder only as a SPREAD / DEPTH PROXY to size
the wall a same-print lock would have to clear. The weekly bucket B[f,c] against the daily-implied bracket T(f-.01)-T(c):
   daily-implied bracket bid = yb(T_lo) - ya(T_hi), ask = ya(T_lo) - yb(T_hi)
   L1 (buy B, buy T_hi YES, buy T_lo NO)  wall = fees (3 taker legs) + the spread paid on each leg vs mid
Run: python3 -I research/notes/crosstenor-611-wall.py
"""
import json, math, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
N = ROOT + '/research/notes/'
wk = json.load(open(N + 'crosstenor-611-live-KXWTIW-26DEC2414-2026-12-22T1335Z.json'))
dl = json.load(open(N + 'crosstenor-611-live-KXWTI-26DEC2318.json'))
f = lambda x: float(x) if x not in (None, '') else None
def fee(C, p): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0
print('weekly fetched', wk['fetched_at'], '| daily (Dec 23, proxy) fetched', dl['fetched_at'])
W = {}
for m in wk['markets']:
    t = m['ticker'].split('-')[-1]
    if t.startswith('B'):
        W[float(t[1:]) - 0.5] = (f(m['yes_bid_dollars']), f(m['yes_bid_size_fp']), f(m['yes_ask_dollars']), f(m['yes_ask_size_fp']))
D = {}
for m in dl['markets']:
    t = m['ticker'].split('-')[-1]
    D[round(float(t[1:]), 2)] = (f(m['yes_bid_dollars']), f(m['yes_bid_size_fp']), f(m['yes_ask_dollars']), f(m['yes_ask_size_fp']))
print(f'{"bucket":>13s} {"wk bid/ask":>11s} {"daily-impl bid/ask":>19s} {"width_wk":>8s} {"width_impl":>10s} {"L1 cost":>8s} {"L1 gross":>9s} {"L1 fees c":>10s}  (per set, C=25, proxy dates differ)')
for fl in sorted(W):
    wb, wbs, wa, was = W[fl]
    lo = round(fl - 0.01, 2); hi = round(fl + 0.99, 2)
    if lo not in D or hi not in D or None in (wb, wa): continue
    tl, th = D[lo], D[hi]
    if None in (tl[0], tl[2], th[0], th[2]): continue
    ib, ia = tl[0] - th[2], tl[2] - th[0]
    cost = wa + th[2] + (1 - tl[0])
    C = 25
    fees = (fee(C, wa) + fee(C, th[2]) + fee(C, 1 - tl[0])) / C
    print(f'{fl:6.2f}-{fl+.99:5.2f} {wb:5.2f}/{wa:4.2f} {ib:9.2f}/{ia:4.2f} {100*(wa-wb):7.0f}c {100*(ia-ib):9.0f}c {cost:8.2f} {100*(1-cost):+8.1f}c {100*fees:9.2f}')
# minimum possible wall: all three legs at mid, fees at p=0.5 etc.
print('\nfee wall for a 3-leg lock at three mid-range prices (0.30 / 0.60 / 0.40 paid), C=100: %.2fc per set (unrounded 7c*sum p(1-p) = %.2fc)' % (
    100 * (fee(100, .30) + fee(100, .60) + fee(100, .40)) / 100, 7 * (.30 * .70 + .60 * .40 + .40 * .60)))
