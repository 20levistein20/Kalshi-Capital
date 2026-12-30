"""P7 Hormuz history: ONE week recomputed from raw panel rows, without p7_hormuz_hist_common (own loops, own wing rule written out).
Week: KXHORMUZWEEKLY-26NOV15 (candle week), frame 24 h before the close. Prints every raw row, every intermediate sum, the implied mean and sd,
the error against the print, and the FAV-YES 85-97c cell net for that week. Run: python3 -I research/notes/code/p7_hormuz_hist_handcheck.py"""
import sys
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = '/home/claude/kalshi-capital/data'
EV = 'K:KXHORMUZWEEKLY-26NOV15'
pr = panel.prints(D)[EV]
close = pr['close']
print('event', EV, 'print', pr['v'], 'close', close)
best = None
for fr in panel.history_frames(D, start=close - 25.0 * 3600, end=close - 23.0 * 3600):
    h = (close - fr['ts']) / 3600.0
    if 23.5 <= h <= 24.5:
        best = fr
rows = {}
for m in best['markets']:
    if m['event'] == EV:
        rows[m['strike']['floor']] = (m.get('yb'), m.get('ya'), m['id'])
print('frame ts', best['ts'], 'hours to close', (close - best['ts']) / 3600.0)
res = panel.outcomes(D)
mid = {}
for K in sorted(rows):
    yb, ya, i = rows[K]
    b = 0.0 if yb is None else yb          # yb missing and ya <= 0.05: read as 0
    mid[K] = (b + ya) / 2
    print(f'  K={K:4.0f}  yb={yb}  ya={ya}  mid={mid[K]:.3f}  result(YES payout)={res[i][0]}')
ks = sorted(mid)
S = [mid[k] for k in ks]
assert all(S[i] >= S[i + 1] for i in range(len(S) - 1)), 'already non-increasing: PAV changes nothing'
lo, hi = int(ks[0]), int(ks[-1])


def Sat(K):
    for a, b in zip(ks, ks[1:]):
        if a <= K <= b:
            return mid[a] + (mid[b] - mid[a]) * (K - a) / (b - a)


tot_body = 0.0
sq = 0.0
pm = {}
left = 1 - mid[lo]
for k in range(0, lo + 1):
    pm[k] = left / (lo + 1)
for k in range(lo + 1, hi + 1):
    pm[k] = Sat(k - 1) - Sat(k)
R = -(-(hi - lo) // 2)
for k in range(hi + 1, hi + R + 1):
    pm[k] = mid[hi] / R
print(f'left wing mass {left:.3f} on 0..{lo}; right wing mass {mid[hi]:.3f} on {hi + 1}..{hi + R}; total pmf {sum(pm.values()):.6f}')
mean = sum(k * p for k, p in pm.items())
sd = (sum(p * (k - mean) ** 2 for k, p in pm.items())) ** 0.5
print(f'implied mean {mean:.4f}  sd {sd:.4f}  error vs print {mean - pr["v"]:+.4f}  z {(pr["v"] - mean) / sd:+.3f}')
print('closed form check of the body: 16*S(15) + sum_{j=16..49} S(j) - 50*S(50) =',
      round((lo + 1) * mid[lo] + sum(Sat(j) for j in range(lo + 1, hi)) - hi * mid[hi], 4),
      '; + left wing', round(left * lo / 2, 4), '; + right wing', round(mid[hi] * (hi + 1 + hi + R) / 2, 4))
# the cell: buy YES on rungs with YES mid in [85, 97), spread <= 5c, 0 < yb < ya < 1
for K in ks:
    yb, ya, i = rows[K]
    if yb is None or not 0 < yb < ya < 1 or (ya - yb) * 100 > 5 + 1e-9:
        continue
    m = (yb + ya) * 50
    if 85 <= m < 97:
        pay = res[i][0]
        fee = 0.07 * ya * (1 - ya)
        print(f'FAV-YES cell rung K={K:.0f}: mid {m:.1f}c  buy YES at {ya}  fee {fee * 100:.4f}c  payout {pay}  net {(pay - ya - fee) * 100:+.4f}c')
