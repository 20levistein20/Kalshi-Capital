#!/usr/bin/env python3
"""P4 trader 2026-12-25 23:3xZ: W-28 weekly gas ladder, 3-rung fit path and leave-one-out residual, per ledger frame.
Read-only, stdout only. Inputs: data/snaps/2026-12-25/*.json.gz (argument 1 = first hhmm, default 1400).
Rungs used: KXAAAGASW-26DEC28 strikes 3.33, 3.34, 3.35 (the three that carry two-sided quotes), mid = (yb+ya)/2.
Fit: z = N^-1(P(>K)) linear in K -> centre mu, sd sigma (3 rungs: 1 degree of freedom).
LOO: drop the 3.34 rung, interpolate z between 3.33 and 3.35, compare with the quoted 3.34 mid.
Not an edge claim; descriptive input to the quant request (width with degrees of freedom).
A frame row is flagged THIN when the 3.34 or 3.35 bid size is under 100 lots.
"""
import glob, gzip, json, sys
from statistics import NormalDist
N = NormalDist()
start = int(sys.argv[1]) if len(sys.argv) > 1 else 1400
P = 'K:KXAAAGASW-26DEC28-'
ks = (3.33, 3.34, 3.35)
print('hhmm  mid3.33 mid3.34 mid3.35 | centre(c) sd(c) | LOO resid 3.34 (c, quote - interp) | bids(3.34,3.35) THIN')
rows = []
for f in sorted(glob.glob('data/snaps/2026-12-25/*.json.gz')):
    t = int(f.split('/')[-1][:4])
    if t < start:
        continue
    d = json.load(gzip.open(f)); m = {x['id']: x for x in d['markets']}
    q = {}
    for k in ks:
        x = m.get(P + '%.4f' % k)
        if not x or x.get('yb') is None or x.get('ya') is None:
            break
        q[k] = ((x['yb'] + x['ya']) / 2, x['ybs'])
    else:
        mids = [q[k][0] for k in ks]
        if not all(0.01 < v < 0.99 for v in mids):
            print('%04d  a rung is at a bound %s' % (t, [round(v, 3) for v in mids])); continue
        zs = [N.inv_cdf(v) for v in mids]
        n = 3; mk = sum(ks) / n; mz = sum(zs) / n
        b = sum((k - mk) * (z - mz) for k, z in zip(ks, zs)) / sum((k - mk) ** 2 for k in ks)
        sigma = -1 / b if b < 0 else float('nan'); mu = mk + mz * sigma
        zi = (zs[0] + zs[2]) / 2; loo = mids[1] - N.cdf(zi)
        thin = q[3.34][1] < 100 or q[3.35][1] < 100
        rows.append((t, mu, sigma, loo, thin))
        print('%04d  %.3f   %.3f   %.3f  |  %.2f  %.2f | %+.1f | (%g, %g) %s' % (
            t, mids[0], mids[1], mids[2], mu * 100 - 334.0 + 334.0, sigma * 100, loo * 100, q[3.34][1], q[3.35][1], 'THIN' if thin else ''))
if rows:
    mus = [r[1] for r in rows]; sg = [r[2] for r in rows if r[2] == r[2]]
    print('\ncentre path: min %.4f max %.4f range %.2fc over %d frames (%d thin); sd path: min %.2fc max %.2fc; LOO residual mean %+.1fc, abs max %.1fc' % (
        min(mus), max(mus), (max(mus) - min(mus)) * 100, len(rows), sum(r[4] for r in rows),
        min(sg) * 100, max(sg) * 100, sum(r[3] for r in rows) / len(rows) * 100, max(abs(r[3]) for r in rows) * 100))
