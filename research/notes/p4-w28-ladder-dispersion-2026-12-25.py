#!/usr/bin/env python3
"""P4 trader 2026-12-25 17:2xZ: is the W-28 gas ladder's implied spread narrower than the print's own 3-day dispersion?
Read-only, stdout only. Inputs: the newest ledger frame (data/snaps/<day>/<hhmm>.json.gz, argument 1, default newest)
and research/notes/p4-aaa-history-2026-12-24/gas_prints.csv (daily AAA gas prints, 10-27..12-23, bracket mids).
Not an edge claim: a descriptive check that feeds a quant request (frozen test below).
"""
import csv, glob, gzip, json, math, statistics as st, sys
from statistics import NormalDist
N = NormalDist()
frame = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob('data/snaps/*/*.json.gz'))[-1]
d = json.load(gzip.open(frame))
bid = {}
for x in d['markets']:
    i = x['id']
    if i.startswith('K:KXAAAGASW-26DEC28-') and x.get('yb') is not None:
        bid[float(i.split('-')[-1])] = (x['yb'], x.get('ya'), x['ybs'])
print('frame', frame, 'ts', d['ts'])
rungs = sorted(k for k, v in bid.items() if 0.05 <= v[0] <= 0.95 and v[0] and (v[1] or 0) and v[1] - v[0] <= 0.10)
mid = {k: (bid[k][0] + bid[k][1]) / 2 for k in rungs}
print('two-sided rungs (spread<=10c):', {k: (round(mid[k], 3)) for k in rungs})
# fit mu, sigma by least squares on z = (K-mu)/sigma: z(P(>K)) = (mu-K)/sigma, linear in K
if len(rungs) >= 2:
    ks = rungs; zs = [N.inv_cdf(mid[k]) for k in ks]
    n = len(ks); mk = sum(ks)/n; mz = sum(zs)/n
    b = sum((k-mk)*(z-mz) for k, z in zip(ks, zs)) / sum((k-mk)**2 for k in ks)  # dz/dK = -1/sigma
    sigma = -1/b; mu = mk + mz*sigma
    print(f'ladder fit: centre {mu:.4f}  implied sd {sigma*100:.2f}c  (rungs {n})')
else:
    mu = sigma = None; print('fewer than 2 two-sided rungs')
rows = list(csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/gas_prints.csv')))
p = [float(r['mid']) for r in rows]
for lab, q in (('all 58 prints', p), ('last 20', p[-20:]), ('last 10', p[-10:])):
    ch3 = [q[i+3]-q[i] for i in range(len(q)-3)]
    res = [q[i+3]-q[i] - 3*(q[i]-q[i-5])/5 for i in range(5, len(q)-3)] if len(q) > 9 else []
    print(f'{lab}: 3-day change sd {st.pstdev(ch3)*100:.2f}c mean {st.mean(ch3)*100:+.2f}c n={len(ch3)} overlapping'
          + (f' | after a 5-day drift forecast sd {st.pstdev(res)*100:.2f}c n={len(res)}' if res else ''))
if mu:
    print('\nP(print > 3.340) under N(centre, sd):')
    for sd in (sigma, 0.010, 0.0150, 0.0200, 0.0250):
        print(f'  sd {sd*100:.2f}c centre {mu:.4f}: {1-N.cdf((3.3405-mu)/sd):.3f}   centre 3.3492 (last print): {1-N.cdf((3.3405-3.3492)/sd):.3f}')
    print('quote: mid', mid.get(3.34), ' break-even P for selling 118 at the bid after fee: 0.841 when bid is 0.85')
print('\nFROZEN TEST (declared before any outcome): at each W-n event, at 3 days before the print, PIT = ladder CDF at the print; ladder is too narrow if >=60% of PITs fall outside [0.15, 0.85] with n>=10 events.')
