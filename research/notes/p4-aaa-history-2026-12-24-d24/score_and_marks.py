"""Closing D-ladder scoring for 12-22..12-24, and W-28 ladder probabilities of the pre-registered 12-28 marks.
Run from repo root: python3 -I <this file>   (after build_series.py). Read only. Probit-linear 0.5 crossing of two-sided rung mids
(convention of p4-prints-1222-1223-scoring-2026-12-23/score_prints.py); zone P(>x) linear in strike, one-sided rungs use the single quote (ladder_zones.py)."""
import csv, gzip, json, glob, os, statistics as st, datetime as dt
from statistics import NormalDist
UTC = dt.timezone.utc; N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1-1e-4))
H = os.path.dirname(__file__) + '/'
S = {f: {r['date'][5:]: (float(r['lo']), float(r['hi']), float(r['mid'])) for r in csv.DictReader(open(H + f + '_prints.csv'))} for f in ('gas', 'diesel')}
def load(p): return json.load(gzip.open(p, 'rt'))
def rungs(d, ev):
    out = []
    for m in d['markets']:
        if m.get('event') == ev and m.get('status') == 'active' and m['strike']['floor'] is not None:
            b, a = m.get('yb'), m.get('ya')
            out.append((m['strike']['floor'], b, a))
    return sorted(out, key=lambda r: r[0])
def mid(b, a): return (b+a)/2 if b is not None and a is not None else None
def cross(rs):
    r = [(k, mid(b, a)) for k, b, a in rs]
    for i, (k, v) in enumerate(r):
        if v is None or v >= .5: continue
        if i == 0 or r[i-1][1] is None or r[i-1][1] < .5: return None
        ka, va = r[i-1]; za, zb = probit(va), probit(v); return ka + (k-ka)*za/(za-zb)
def p_gt(rs, x):
    r = [(k, mid(b, a) if mid(b, a) is not None else (b if b is not None else a)) for k, b, a in rs]
    r = [t for t in r if t[1] is not None]
    if x < r[0][0]: return r[0][1], 'below lowest rung %.3f: lower bound' % r[0][0]
    if x > r[-1][0]: return r[-1][1], 'above top rung: upper bound'
    for (ka, va), (kb, vb) in zip(r, r[1:]):
        if ka - 1e-9 <= x <= kb + 1e-9: return va + (vb-va)*(x-ka)/(kb-ka), ''
frames = sorted(glob.glob('data/snaps/2026-12-*/*.json.gz'))
print('## 1. Closing D-ladder, one-step forecasts, 12-22..12-24 (error = forecast - print bin mid, cents; bin mid +-0.25c)')
res = {}
for fuel, ser in (('gas', 'KXAAAGASD'), ('diesel', 'KXDIESELD')):
    s = S[fuel]; k = sorted(s)
    for day in (22, 23, 24):
        cl = dt.datetime(2026, 12, day, 4, 59, tzinfo=UTC).timestamp()
        d = None
        for f in [f for f in frames if '/2026-12-%d/' % day in f]:
            x = load(f)
            if x['ts'] <= cl and rungs(x, 'K:%s-26DEC%d' % (ser, day)): d = x
        rs = rungs(d, 'K:%s-26DEC%d' % (ser, day)); lo, hi, m = s['12-%d' % day]
        v = [s[x][2] for x in k]; i = k.index('12-%d' % day)
        trend = st.mean(v[j+1]-v[j] for j in range(i-6, i-1))  # five changes ending at the previous print
        fc = {'ladder': cross(rs), 'persistence (prev print)': v[i-1], 'prev + 5d mean change': v[i-1] + trend}
        q = {round(a, 4): mid(b, c) for a, b, c in rs}
        mass = q[round(lo, 4)] - q[round(hi, 4)] if q.get(round(lo, 4)) is not None and q.get(round(hi, 4)) is not None else None
        print('%-6s 12-%d bin (%.3f,%.3f] frame %s (%.1f min before 04:59Z) mass on bin %s' % (fuel, day, lo, hi,
              dt.datetime.fromtimestamp(d['ts'], UTC).strftime('%H:%M:%SZ'), (cl-d['ts'])/60, 'n/a' if mass is None else '%.3f' % mass))
        if day == 24:
            print('       rungs near bin (strike, yb, ya):', [t for t in rs if abs(t[0]-m) < .011])
        for name, x in fc.items():
            e = (x-m)*100; out = 0 if lo < x <= hi else min(abs(x-lo), abs(x-hi))*100
            res.setdefault((fuel, name), []).append((day, e, out))
            print('       %-26s %.4f  err %+.2f  outside bin %.2f' % (name, x, e, out))
print('\n## Pooled MAE (c)')
for name in ('ladder', 'persistence (prev print)', 'prev + 5d mean change'):
    for lab, fs in (('gas', ['gas']), ('diesel', ['diesel']), ('both', ['gas', 'diesel'])):
        for days, dl in (((22, 23), '12-22/23'), ((24,), '12-24'), ((22, 23, 24), 'all')):
            r = [t for f in fs for t in res[(f, name)] if t[0] in days]
            print('%-26s %-6s %-8s n=%d MAE %.2f  mean outside bin %.2f  in bin %d/%d' % (name, lab, dl, len(r), st.mean(abs(t[1]) for t in r), st.mean(t[2] for t in r), sum(t[2] == 0 for t in r), len(r)))
last = load(frames[-1]); t = dt.datetime.fromtimestamp(last['ts'], UTC)
print('\n## 2. W-28 pre-registered marks, latest frame %s (%s)' % (frames[-1], t.strftime('%m-%d %H:%M:%SZ')))
M = {'gas': ('K:KXAAAGASW-26DEC28', [('S supported: print >= 3.405', 'gt', 3.405), ('S beats ladder: print > 3.393', 'gt', 3.393), ('S falsified: print <= 3.380', 'le', 3.380),
                                    ('persistence P 3.295: print > 3.295', 'gt', 3.295), ('persistence P 3.295: print <= 3.295', 'le', 3.295)]),
     'diesel': ('K:KXDIESELW-26DEC28', [('supports persistence: print <= 4.90', 'le', 4.90), ('falsifies persistence: print > 4.95', 'gt', 4.95), ('P4-05 midpoint: print > 4.9488', 'gt', 4.9488)])}
for fuel, (ev, zones) in M.items():
    rs = rungs(last, ev); c = cross(rs)
    print(fuel, ev, 'crossing %.4f' % c)
    print('   rungs (strike,yb,ya):', [r for r in rs if abs(r[0]-c) < .045])
    for lab, kind, x in zones:
        p, note = p_gt(rs, x)
        if kind == 'le': p = 1-p; note = note.replace('lower bound', 'so this is an upper bound')
        print('   %-40s P = %.3f %s' % (lab, p, note))
    s = S[fuel]; k = sorted(s); v = [s[x][2] for x in k]
    c7 = [(v[i+7]-v[i])*100 for i in range(len(v)-7)]
    imp = (c - s['12-21'][2])*100
    print('   realised 7d change to 12-24 (12-17 %.4f -> 12-24 %.4f): %+.2fc ; to 12-23: %+.2fc' % (s['12-17'][2], s['12-24'][2], c7[-1], c7[-2]))
    print('   W-28 implied 7d change 12-21 (%.4f) -> 12-28: %+.2fc ; realised so far 12-21..12-24: %+.2fc ; implied remaining 12-24..12-28: %+.2fc' % (
        s['12-21'][2], imp, (s['12-24'][2]-s['12-21'][2])*100, (c-s['12-24'][2])*100))
    c4 = [(v[i+4]-v[i])*100 for i in range(len(v)-4)]
    rem = (c-s['12-24'][2])*100
    print('   sample 4d changes n=%d (overlapping): mean %.2f sd(pop) %.2f max %.2f ; windows >= implied remaining: %d' % (len(c4), st.mean(c4), st.pstdev(c4), max(c4), sum(x >= rem for x in c4)))
    print('   sample 7d changes n=%d (overlapping): windows >= implied 12-21..28 change: %d' % (len(c7), sum(x >= imp for x in c7)))
