"""Score the pre-registered forecasts of the AAA 12-22 and 12-23 prints (gas and diesel) against the realised half-cent bin.
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/score_prints.py
Realised bins (connector get_market `result` on exact tickers, 2026-12-23 16:29Z, and data/meta/settled.json):
  gas 12-22 (3.350, 3.355]  12-23 (3.355, 3.360];  diesel 12-22 (5.015, 5.020]  12-23 (5.000, 5.005].
Error = forecast - bin midpoint, in cents (bin midpoint is uncertain by +-0.25c); 'out' = distance from the forecast to the bin (0 if inside).
STORED forecasts are copied from the idea files (table + source named).  MECHANICAL rules are computed here from prints known at the origin.
The ladder centre is the 0.5 crossing (probit-linear between the adjacent two-sided rung mids, the repo convention) in the LAST recorded frame
before the D close (04:59Z): 12-22 -> 04:57:19Z frame, 12-23 -> 04:31:00Z frame (the 05:01Z frame is already empty).
"""
import json, gzip, glob, math, csv, statistics as st, datetime as dt, os
from statistics import NormalDist
UTC = dt.timezone.utc; N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))
H = os.path.dirname(os.path.abspath(__file__)) + '/'
BIN = {('gas', '12-22'): (3.350, 3.355), ('gas', '12-23'): (3.355, 3.360), ('diesel', '12-22'): (5.015, 5.020), ('diesel', '12-23'): (5.000, 5.005)}
mid = lambda b: (b[0] + b[1]) / 2
# cross-check of the bins against the engine's own settled.json (K:<ticker> -> [result, ts]; 1.0 = yes)
SET = json.load(open('data/meta/settled.json'))
def bin_from_settled(prefix, fmt):
    ys = sorted(float(k.split(fmt)[-1]) for k, v in SET.items() if k.startswith(prefix) and v[0] == 1.0)
    ns = sorted(float(k.split(fmt)[-1]) for k, v in SET.items() if k.startswith(prefix) and v[0] == 0.0)
    return max(ys), min(ns)
for (fuel, day), b in BIN.items():
    pre, fmt = ('K:KXAAAGASD-26DEC%s-' % day[3:], '-') if fuel == 'gas' else ('K:KXDIESELD-26DEC%s-T' % day[3:], '-T')
    got = bin_from_settled(pre, fmt)
    print('settled.json bin', fuel, day, got, 'OK' if tuple(round(x, 3) for x in got) == b else 'MISMATCH vs', b)

def frame_before(day, hhmm_close='0459'):
    cl = dt.datetime(2026, 12, int(day[3:]), 4, 59, tzinfo=UTC).timestamp()
    best = None
    for f in sorted(glob.glob(f'data/snaps/2026-12-{day[3:]}/*.json.gz')):
        d = json.load(gzip.open(f, 'rt'))
        if d['ts'] <= cl: best = (f, d)
    return best
def rungs(d, series, day):
    ev = 'K:%s-26DEC%s' % (series, day[3:]); out = []
    for m in d['markets']:
        if m.get('event') == ev and m.get('status') == 'active' and m['strike']['floor'] is not None:
            yb, ya = m.get('yb'), m.get('ya')
            out.append((m['strike']['floor'], (yb + ya) / 2 if yb is not None and ya is not None else None, yb, ya, m.get('last')))
    return sorted(out)
def cross(rows):
    rows = [(k, v) for k, v, *_ in rows]
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5: continue
        if i == 0 or rows[i - 1][1] is None or rows[i - 1][1] < 0.5: return None
        ka, va = rows[i - 1]; za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
def cross_lin(rows):
    rows = [(k, v) for k, v, *_ in rows]
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5: continue
        ka, va = rows[i - 1]; return ka + (k - ka) * (va - 0.5) / (va - v)
def mass(rows, b):
    d = {round(k, 4): v for k, v, *_ in rows}; lo, hi = d.get(round(b[0], 4)), d.get(round(b[1], 4))
    return None if lo is None or hi is None else lo - hi

# ---- prints known at each origin (mid of the 0.5c bin; 12-21 gas uses the bin mid 3.3425 as in the series CSV)
def series(f): return {r['date']: float(r['mid']) for r in csv.DictReader(open(H + f))}
GAS, DSL = series('gas_prints_ext.csv'), series('diesel_prints_ext.csv')
def persist(s, origin, h=1):
    k = sorted(s); i = k.index('2026-' + origin); v = [s[x] for x in k]
    ch = [v[j + 1] - v[j] for j in range(i - 5, i)]  # five changes ending at the origin print
    return v[i] + h * st.mean(ch), st.mean(ch)

# ---- STORED forecasts (value, source).  Gas: PASSTHROUGH-405 table (origin: 'settled 12-21 print' entered as 3.3424), PASSTHROUGH-406 table (origin 12-21 print 3.3403).
STORED = {
 ('gas', '12-22'): [
  ('405 R random walk (3.3424)', 3.3424, '405 table'), ('405 E exp margin 0.75', 3.3385, '405 table'), ('405 E exp margin 0.93', 3.3426, '405 table'),
  ('405 E exp margin 1.014 (7-day)', 3.3468, '405 table'), ('405 S slew 1.15c/day (lag 6)', 3.3539, '405 table'), ('405 slew 2.3c/day (rockets)', 3.3654, '405 table'),
  ('405 full lag-6 pass-through', 3.4296, '405 table'),
  ('406 EB fixed margin (fit)', 3.3324, '406 table'), ('406 P4 prior (m 0.92)', 3.3358, '406 table'), ('406 EA origin margin', 3.3488, '406 table'),
  ('406 SA slew origin margin', 3.3828, '406 table'), ('406 RW (3.3403)', 3.3403, '406 table')],
 ('gas', '12-23'): [
  ('405 R random walk (3.3424)', 3.3424, '405 table'), ('405 E exp margin 0.75', 3.3356, '405 table'), ('405 E exp margin 0.93', 3.3448, '405 table'),
  ('405 E exp margin 1.014 (7-day)', 3.3530, '405 table'), ('405 S slew 1.15c/day (lag 6)', 3.3654, '405 table'), ('405 slew 2.3c/day (rockets)', 3.3884, '405 table'),
  ('405 full lag-6 pass-through', 3.4721, '405 table')],   # 406 gives no 12-23 forecast; 405 L (W-ladder crossing) is defined for Monday 12-28 only
 ('diesel', '12-22'): [('CRACK-208 persistence (prev + mean 5 chg)', 4.9895, 'CRACK-208'), ('CRACK-208 random walk (12-21 print 5.0225)', 5.0225, 'CRACK-208 (RMSE 3.23c rule)')],
 ('diesel', '12-23'): [],
}
rows = []
for (fuel, day), lst in STORED.items():
    b = BIN[(fuel, day)]
    for name, v, src in lst: rows.append((fuel, day, 'stored', name, v, src))
# ---- MECHANICAL rules (prints strictly before the target day; pure functions of the series, no look-ahead)
for fuel, s in (('gas', GAS), ('diesel', DSL)):
    for day, origin in (('12-22', '12-21'), ('12-23', '12-22')):
        p, m5 = persist(s, origin)
        rows.append((fuel, day, 'mechanical', 'RW from %s bin-mid %.4f' % (origin, s['2026-' + origin]), s['2026-' + origin], 'last bin mid'))
        rows.append((fuel, day, 'mechanical', 'persistence = prev + mean of 5 chg (%+.2fc)' % (m5 * 100), p, 'CRACK-208 definition, h=1'))
    # 2-day-ahead persistence for 12-23 from the 12-21 origin (same horizon as the 405 table)
    p2, m5 = persist(s, '12-21', h=2)
    rows.append((fuel, '12-23', 'mechanical', '2-day persistence from 12-21 (%+.2fc/day)' % (m5 * 100), p2, 'CRACK-208 rule, h=2'))
    rows.append((fuel, '12-23', 'mechanical', 'RW from 12-21 bin-mid %.4f (2-day)' % s['2026-12-21'], s['2026-12-21'], 'last bin mid'))

# ---- ladder's own last-frame centre
ladders = {}
for fuel, series_, in (('gas', 'KXAAAGASD'), ('diesel', 'KXDIESELD')):
    for day in ('12-22', '12-23'):
        f, d = frame_before(day); rs = rungs(d, series_, day); b = BIN[(fuel, day)]
        c = cross(rs); cl = cross_lin(rs); mm = mass(rs, b)
        near = [r for r in rs if abs(r[0] - mid(b)) < 0.0101]
        ladders[(fuel, day)] = dict(frame=f, ts=dt.datetime.fromtimestamp(d['ts'], UTC).strftime('%m-%d %H:%M:%S'), cross=c, cross_lin=cl, mass=mm, near=near)
        rows.append((fuel, day, 'ladder', 'D ladder 0.5 crossing, last frame %s' % dt.datetime.fromtimestamp(d['ts'], UTC).strftime('%H:%M:%S'), c, f))
        rows.append((fuel, day, 'ladder', 'D ladder linear-in-probability crossing', cl, f))

out = ['| target | forecast | kind | value | err vs bin mid (c) | distance outside bin (c) | in bin |', '|---|---|---|---|---|---|---|']
res = []
for fuel, day, kind, name, v, src in rows:
    b = BIN[(fuel, day)]
    if v is None: out.append('| %s %s | %s | %s | n/a | | | |' % (fuel, day, name, kind)); continue
    e = (v - mid(b)) * 100; dist = 0.0 if b[0] < v <= b[1] else min(abs(v - b[0]), abs(v - b[1])) * 100
    out.append('| %s %s | %s | %s | %.4f | %+.2f | %.2f | %s |' % (fuel, day, name, kind, v, e, dist, 'yes' if dist == 0 else 'no'))
    res.append(dict(fuel=fuel, day=day, kind=kind, forecast=name, value=v, err_c=round(e, 3), outside_c=round(dist, 3), source=src))
print('## Realised bins:', {'%s %s' % k: v for k, v in BIN.items()}, ' mids', {'%s %s' % k: mid(v) for k, v in BIN.items()})
print('\n'.join(out))
print('\n## Ladder last-frame detail (mids from the frame; mass = P(>lo) - P(>hi) on the realised bin)')
for k, l in ladders.items():
    print(k, 'frame', l['ts'], 'crossing %.4f' % l['cross'], 'linear %.4f' % l['cross_lin'], 'mass_on_realised_bin %.3f' % l['mass'])
    for r in l['near']: print('     strike %.3f yb %s ya %s mid %s last %s' % (r[0], r[2], r[3], None if r[1] is None else round(r[1], 3), r[4]))
# summary per target: RMSE of stored gas models, mean abs
print('\n## Mean absolute error (c) by group (stored forecasts that exist for both gas days, 405 set, 7 forecasts):')
for g in ('405 ',):
    for day in ('12-22', '12-23'):
        xs = [abs(r['err_c']) for r in res if r['fuel'] == 'gas' and r['day'] == day and r['forecast'].startswith(g)]
        print(' gas', day, 'n', len(xs), 'MAE %.2f' % (sum(xs) / len(xs)))
json.dump(res, open(H + 'score_prints.json', 'w'), indent=1)

print('\n## Ladder mass on the realised bin: last-frame mids (above) vs connector final last_price (no timestamp; CRACK-208 convention), read 2026-12-23 16:29Z')
LAST = {('gas', '12-22'): (0.93, 0.03), ('gas', '12-23'): (0.98, 0.21), ('diesel', '12-22'): (0.73, 0.05), ('diesel', '12-23'): (0.98, 0.09)}
fm = []; lm = []
for k, (a, b) in LAST.items():
    fm.append(ladders[k]['mass']); lm.append(a - b)
    print(' ', k, 'frame-mid mass %.3f (frame %s)   last-trade mass %.2f (%.2f - %.2f)' % (ladders[k]['mass'], ladders[k]['ts'], a - b, a, b))
print('  mean over the four events: frame-mid %.3f, last-trade %.3f  (CRACK-208: 0.875 over 20 diesel event-days, last-trade)' % (sum(fm) / 4, sum(lm) / 4))
