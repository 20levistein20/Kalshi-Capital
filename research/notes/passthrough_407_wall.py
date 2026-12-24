"""PASSTHROUGH-407 step 2: the fee + half-spread wall on every national AAA/diesel rung-frame (hold to expiry).
Run: python3 -I research/notes/passthrough_407_wall.py   (read only on data/snaps; fee from engine/fees.py formula)
wall(buy YES) = (ya - mid) + taker fee at ya per contract on a 100-lot ; (buy NO) = (mid_no_ask - ...) symmetric.
A model must differ from the QUOTE MID by more than the wall to have positive expected value, if the mid is fair."""
import json, gzip, glob, math, statistics as st, collections
R = '/home/claude/kalshi-capital/'
def fee(px, q=100):
    raw = 0.07 * q * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 / q if raw > 0 else 0.0
NAT = ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON', 'KXDIESELYE')
B = [(0, .03), (.03, .10), (.10, .25), (.25, .75), (.75, .90), (.90, .97), (.97, 1.01)]
cell = collections.defaultdict(list); one = collections.Counter(); tot = 0
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    for m in json.load(gzip.open(f))['markets']:
        if m['series'] not in NAT: continue
        tot += 1
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None:
            one['one-sided or empty'] += 1; continue
        mid = (yb + ya) / 2
        # buy side with the cheaper wall (YES at ya, or NO at 1-yb)
        w_yes = (ya - mid) + fee(ya); w_no = ((1 - yb) - (1 - mid)) + fee(1 - yb)
        w = min(w_yes, w_no); sz = m.get('yas') if w_yes <= w_no else m.get('ybs')
        for lo, hi in B:
            if lo <= mid < hi: cell[(lo, hi)].append((w * 100, sz or 0, (ya - yb) * 100))
print('national AAA/diesel rung-frames:', tot, ' two-sided:', tot - one['one-sided or empty'], ' one-sided/empty:', one['one-sided or empty'])
print('\nmid bucket | n | median wall c | p10 | share wall<=1.0c | share wall<=1.0c AND ask size>=100 | median spread c')
for k in B:
    v = cell.get(k, [])
    if not v: continue
    w = sorted(x[0] for x in v)
    print('%-12s %6d %7.2f %6.2f %7.3f %7.3f %6.1f' % (k, len(v), st.median(w), w[len(w) // 10],
          sum(1 for x in v if x[0] <= 1.0) / len(v), sum(1 for x in v if x[0] <= 1.0 and x[1] >= 100) / len(v), st.median(x[2] for x in v)))
print('\nfee per contract, 100-lot, taker (c): ' + ', '.join('P=%.2f: %.2f' % (p, 100 * fee(p)) for p in (.01, .03, .05, .10, .25, .50, .75, .90, .97, .99)))
