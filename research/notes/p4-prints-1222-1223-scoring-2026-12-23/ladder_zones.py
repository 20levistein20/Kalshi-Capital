"""What the W-28 ladders say NOW about the pre-registered verdict zones, against the frame at registration.
P(print > x) = linear interpolation in strike of the rung value (mid if two-sided, else the single quote); P(print <= x) = 1 - that.
This is the MARKET's probability of each zone, read off its own rungs (mids ignore spreads); it is not a forecast of mine.
Gas zones: PASSTHROUGH-405 (S beats ladder iff x>3.393; S supported x>=3.405; S falsified x<=3.380) and PASSTHROUGH-406 (EB beats ladder iff x<3.328; EB supported x<=3.320;
EB falsified x>=3.350), x = the 12-28 print.  Diesel zones: p4-aaa-history-momentum note (12-28 print <= 4.90 supports persistence once; > 4.95 falsifies).
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/ladder_zones.py
"""
import json, gzip, datetime as dt
from statistics import NormalDist
N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4)); UTC = dt.timezone.utc
def rungs(path, ev):
    d = json.load(gzip.open(path, 'rt')); out = []
    for m in d['markets']:
        if m['event'] == ev and m['status'] == 'active' and m['strike']['floor'] is not None:
            b, a = m.get('yb'), m.get('ya'); v = (b + a) / 2 if b is not None and a is not None else (b if b is not None else a)
            out.append((m['strike']['floor'], v, b is not None and a is not None))
    return sorted(out), d['ts']
def p_gt(rs, x):
    ks = [k for k, *_ in rs]
    if x <= ks[0]: return rs[0][1]
    if x >= ks[-1]: return rs[-1][1]
    for (ka, va, _), (kb, vb, _) in zip(rs, rs[1:]):
        if ka <= x <= kb: return va + (vb - va) * (x - ka) / (kb - ka)
def cross(rs):
    rr = [(k, v if two else None) for k, v, two in rs]
    for i, (k, v) in enumerate(rr):
        if v is None or v >= 0.5: continue
        if i == 0 or rr[i-1][1] is None or rr[i-1][1] < 0.5: return None
        ka, va = rr[i-1]; za, zb = probit(va), probit(v); return ka + (k - ka) * za / (za - zb)
CASES = [('gas W-28', 'K:KXAAAGASW-26DEC28', [('registration 12-22 05:58Z', 'data/snaps/2026-12-22/0558.json.gz'), ('12-22 16:14Z (after 12-22 print)', 'data/snaps/2026-12-22/1614.json.gz'), ('12-23 04:31Z', 'data/snaps/2026-12-23/0431.json.gz'), ('NOW 12-23 16:14Z', 'data/snaps/2026-12-23/1614.json.gz')],
          [('S falsified: x <= 3.380', 'le', 3.380), ('S beats L: x > 3.393', 'gt', 3.393), ('S supported: x >= 3.405', 'ge', 3.405), ('EB supported: x <= 3.320', 'le', 3.320), ('EB beats ladder: x < 3.328', 'le', 3.328), ('EB falsified: x >= 3.350', 'ge', 3.350)]),
         ('diesel W-28', 'K:KXDIESELW-26DEC28', [('registration 12-21 20:44Z', 'data/snaps/2026-12-21/2044.json.gz'), ('12-22 16:14Z', 'data/snaps/2026-12-22/1614.json.gz'), ('NOW 12-23 16:14Z', 'data/snaps/2026-12-23/1614.json.gz')],
          [('persistence supported: x <= 4.90', 'le', 4.90), ('persistence falsified: x > 4.95', 'gt', 4.95)])]
for name, ev, frames, zones in CASES:
    print('##', name, ev)
    for lab, path in frames:
        try: rs, ts = rungs(path, ev)
        except Exception as e: print('  ', lab, 'n/a', e); continue
        c = cross(rs)
        print('  %-34s crossing %s ; P(zone): ' % (lab, None if c is None else '%.4f' % c) + ' | '.join('%s %.3f' % (zl, (1 - p_gt(rs, x)) if k == 'le' else p_gt(rs, x)) for zl, k, x in zones))
