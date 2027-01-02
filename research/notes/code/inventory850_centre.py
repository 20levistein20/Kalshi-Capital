"""INVENTORY-850 (ii): centre of each weekly release ladder against the settlement print (in sample; candle = hourly closing quotes, rec = recorded).
Run: python3 -I research/notes/code/inventory850_centre.py   (read-only; deterministic)
Implied median c = the K where the monotone (pool-adjacent-violators) mid curve S(K)=P(print > K) crosses 0.5, linear between the two bracketing rungs;
counts (Hormuz W, PEAK; integer prints, 'more than K' means >= K+1) get +0.5 because X-0.5 is the continuous variable the curve describes.
Frame: newest with time to close in [h-0.5, h+0.5]; rungs need both sides quoted and spread <= 25c; at least 4 rungs and a crossing inside the quoted range;
weeks need a ledger print (settle_values/prints) that lies inside the settled-rung bracket. err = c - print. Unit = the week; t = mean/se over weeks.
The print 'None' weeks are counted and listed, not imputed.
"""
import collections, math, sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
from inventory850_lib import *

def pav(ys):
    # non-increasing fit (pool adjacent violators), equal weights
    blocks = []
    for y in ys:
        blocks.append([y, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            a, b = blocks.pop(), blocks.pop()
            blocks.append([(a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1]), a[1] + b[1]])
    out = []
    for v, n in blocks:
        out += [v] * n
    return out

def median_of(d, maxspr):
    pts = []
    for K in sorted(d):
        yb, ya = d[K][0], d[K][1]
        if yb is None or ya is None or ya <= yb or ya - yb > maxspr + 1e-9:
            continue
        pts.append((K, (yb + ya) / 2))
    if len(pts) < 4:
        return None
    Ks = [p[0] for p in pts]; S = pav([p[1] for p in pts])
    for i in range(len(Ks) - 1):
        if S[i] >= 0.5 >= S[i + 1]:
            if S[i] == S[i + 1]:
                return (Ks[i] + Ks[i + 1]) / 2
            return Ks[i] + (S[i] - 0.5) / (S[i] - S[i + 1]) * (Ks[i + 1] - Ks[i])
    return None

ev = load()
HS = (168.0, 72.0, 24.0, 6.0)
tried = 0
print('err = implied median - print (units: calls for Hormuz, million barrels for EIA/SPR), weeks with a ledger print inside the rung bracket, candle frames')
for s in SERIES:
    for h in HS:
        errs = []
        for e in sorted(ev.values(), key=lambda x: x['close']):
            if e['series'] != s or e['print'] is None:
                continue
            res = e['res']
            yes = [K for K, r in res.items() if r == 1.0]; no = [K for K, r in res.items() if r == 0.0]
            if yes and no and not (max(yes) < e['print'] <= min(no) + 1e-9):
                continue                               # print outside its own bracket: a unit problem, dropped
            p = pick(e, h)
            if p is None or p[1] != 'candle':
                continue
            c = median_of(p[2], 0.25)
            if c is None:
                continue
            if s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK'):
                c += 0.5
            errs.append((e['day'], c - e['print']))
        tried += 1
        n = len(errs)
        if n < 2:
            print(f'{s:15s} h {h:5.0f}  n {n}'); continue
        x = [v for _, v in errs]; m = sum(x) / n; sd = math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))
        half = n // 2
        print(f'{s:15s} h {h:5.0f}  n {n:2d}  mean err {m:+6.2f}  t {t_stat(x):+5.2f}  RMSE {math.sqrt(sum(v*v for v in x)/n):5.2f}  halves {sum(x[:half])/half:+5.2f}/{sum(x[half:])/(n-half):+5.2f}')
print('cells evaluated:', tried)
