"""Side datum for OVERREACT-828 (not part of the P4 request, cheap): do the W/M centres move from 07:30Z to 12:00Z in the sign of x = c_D - A ?
c_D = last D-ladder centre before the 04:59Z close; A = previous day's print (bin midpoint; 828 used the AAA page figure 3.3403 for 12-21).  Frames nearest 07:30Z and 12:00Z.
12-22 is re-computed to check against 828's published numbers (gas W-28 +0.50, M-31 +0.31, diesel W-28 +0.60, M-31 +1.22; x = +1.22).
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/overreact828_side.py
"""
import json, gzip, glob, csv, os, datetime as dt
from statistics import NormalDist
N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4)); UTC = dt.timezone.utc
H = os.path.dirname(os.path.abspath(__file__)) + '/'
def val(m):
    b, a = m.get('yb'), m.get('ya'); return (b + a) / 2 if b is not None and a is not None else None
def cross(rows):
    rows = sorted(rows)
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5: continue
        if i == 0 or rows[i-1][1] is None or rows[i-1][1] < 0.5: return None
        ka, va = rows[i-1]; za, zb = probit(va), probit(v); return ka + (k - ka) * za / (za - zb)
def cx(path, ev):
    d = json.load(gzip.open(path, 'rt'))
    return cross([(m['strike']['floor'], val(m)) for m in d['markets'] if m['event'] == ev and m['status'] == 'active' and m['strike']['floor'] is not None])
def near(day, hh, mm):
    t = dt.datetime(2026, 12, int(day), hh, mm, tzinfo=UTC).timestamp(); best = None
    for f in glob.glob('data/snaps/2026-12-%s/*.json.gz' % day):
        ts = json.load(gzip.open(f, 'rt'))['ts']
        if best is None or abs(ts - t) < abs(best[0] - t): best = (ts, f)
    return best[1]
G = {r['date']: float(r['mid']) for r in csv.DictReader(open(H + 'gas_prints_ext.csv'))}; Dz = {r['date']: float(r['mid']) for r in csv.DictReader(open(H + 'diesel_prints_ext.csv'))}
for day, prev, dlast, A_g, A_d in (('22', '21', '0457', 3.3403, Dz['2026-12-21']), ('23', '22', '0431', G['2026-12-22'], Dz['2026-12-22'])):
    f_pre, f_post, f_d = near(day, 7, 30), near(day, 12, 0), 'data/snaps/2026-12-%s/%s.json.gz' % (day, dlast)
    cdg, cdd = cx(f_d, 'K:KXAAAGASD-26DEC' + day), cx(f_d, 'K:KXDIESELD-26DEC' + day)
    print('== 12-%s: frames %s -> %s ; D frame %s' % (day, f_pre[-12:-8], f_post[-12:-8], dlast))
    print('   gas   x = c_D %.4f - A %.4f = %+.2fc ; print %.4f (print - c_D %+.2fc)' % (cdg, A_g, (cdg - A_g) * 100, G['2026-12-' + day], (G['2026-12-' + day] - cdg) * 100))
    print('   diesel x = c_D %.4f - A %.4f = %+.2fc ; print %.4f (print - c_D %+.2fc)' % (cdd, A_d, (cdd - A_d) * 100, Dz['2026-12-' + day], (Dz['2026-12-' + day] - cdd) * 100))
    for lab, ev in (('gas W-28', 'K:KXAAAGASW-26DEC28'), ('gas M-31', 'K:KXAAAGASM-26DEC31'), ('diesel W-28', 'K:KXDIESELW-26DEC28'), ('diesel M-31', 'K:KXDIESELMON-26DEC31')):
        a, b = cx(f_pre, ev), cx(f_post, ev)
        print('   %-12s %.4f -> %.4f  change %+.2fc' % (lab, a, b, (b - a) * 100))
    pr = lambda f: json.load(gzip.open(f, 'rt'))['perps']
    print('   perp refs 07:30 -> 12:00: RBOB %.4f -> %.4f ; ULSD %.4f -> %.4f' % (pr(f_pre)['P:KXRBOBFUTURE']['ref'], pr(f_post)['P:KXRBOBFUTURE']['ref'], pr(f_pre)['P:KXDIESELFUTURE']['ref'], pr(f_post)['P:KXDIESELFUTURE']['ref']))
