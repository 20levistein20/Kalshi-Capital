#!/usr/bin/env python3 -I
"""MAKER-810: break-even extra fill rate for the S_flat cell of maker-810-population.py (same eligibility, same states).
Gain from an extra fill that does not move the bid = (a0 - b0) + taker fee at b0 per contract (fee avoided; maker fee 0).
Break-even extra fill share q* = |delta_cert| / gain. Pre-declared: report q* with the observed S_flat delta -0.28 (read from the .out.txt)."""
import gzip, json, glob, math
R = '/home/claude/kalshi-capital/data/'
def tfee(c, p): return math.ceil(round(0.07 * c * p * (1 - p), 6) * 100 - 1e-9) / 100.0
fr = []
for f in sorted(glob.glob(R + 'snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); fr.append((d['ts'], {m['id']: m for m in d['markets']}))
sp = []; fe = []
for i in range(1, len(fr) - 1):
    if fr[i][0] - fr[i-1][0] > 2700 or fr[i+1][0] - fr[i][0] > 2700: continue
    for mid_, m0 in fr[i][1].items():
        if m0.get('cat') != 'commodities': continue
        mp, m1 = fr[i-1][1].get(mid_), fr[i+1][1].get(mid_)
        if not mp or not m1: continue
        for kb, ka in (('yb', 'ya'), ('nb', 'na')):
            b0, a0, bp = m0.get(kb), m0.get(ka), mp.get(kb)
            if None in (b0, a0, bp) or m1.get(kb) is None: continue
            if not (0.10 <= b0 <= 0.90) or a0 - b0 > 0.0301: continue
            if abs(b0 - bp) >= 0.0199: continue
            sp.append(a0 - b0); fe.append(tfee(100, b0) / 100)
n = len(sp); ms = 100 * sum(sp) / n; mf = 100 * sum(fe) / n
print('S_flat units', n, 'mean spread %.3fc  mean taker fee at C=100 %.3fc  gain per extra non-moving fill %.3fc' % (ms, mf, ms + mf))
for d in (0.28, 0.22, 0.36):
    print('delta %.2fc -> break-even extra fill share %.1f pp' % (-d, 100 * d / (ms + mf)))
