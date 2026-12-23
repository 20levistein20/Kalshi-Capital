"""Re-run of research/notes/p4-implied-margin-2026-12-22/implied_margin.py on the newest frames (copy of its logic, original untouched; only the
output path and two extras differ).  For every recorded frame with a listed weekly/monthly gas event: the margin m at which P4-06's carry-forward model
(partial adjustment k_up 0.05 / k_down 0.022 toward RBOB(t - lag) + m, RBOB held at the latest ref beyond 'now') reproduces the W-28 / M-31 0.5 crossing.
  anchor A (as in the original): the nearest still-open daily ladder's 0.5 crossing, placed at 12:00Z of its date.
  anchor B (new): the latest SETTLED print (bin midpoint; known only from 15:00Z of its date), placed at 12:00Z of its date.
Candle convention as the original: candle ts = hour START, close known at ts+3600 (CONV='start'); CONV='end' (the 405/406 convention) is the sensitivity.
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/implied_margin_newest.py
"""
import json, glob, gzip, datetime, bisect, csv, os, sys
from statistics import NormalDist
N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))
UTC = datetime.timezone.utc
H = os.path.dirname(os.path.abspath(__file__)) + '/'
CONV = sys.argv[1] if len(sys.argv) > 1 else 'start'
cand = json.load(open('data/cache/perp_candles.json'))['candles']['KXRBOBFUTURE']
bars = json.load(open('data/meta/perp_bars.json'))['KXRBOBFUTURE']      # [slot_start, mid, ref, spread, open] 30-min, from 12-19 23:30Z
# prints (bin mid) with the time they are public (15:00Z of their date = the settle time; the actual AAA page is out ~08:30Z)
PR = {r['date']: float(r['mid']) for r in csv.DictReader(open(H + 'gas_prints_ext.csv'))}
def pts(day): return datetime.datetime.strptime(day, '%Y-%m-%d').replace(hour=12, tzinfo=UTC).timestamp()
def val(m):
    yb, ya = m.get('yb'), m.get('ya')
    return (yb + ya) / 2 if yb is not None and ya is not None else None
def cross(rows):
    rows = sorted(rows)
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5: continue
        if i == 0 or rows[i - 1][1] is None or rows[i - 1][1] < 0.5: return None
        ka, va = rows[i - 1]; za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
def dts(s): return datetime.datetime.strptime(s, '%y%b%d').replace(hour=12, tzinfo=UTC).timestamp()
def carry(level, t0, t1, curve, lag, margin, kup=0.05, kdn=0.022):
    a = level; t = t0 + 86400
    while t <= t1 + 1:
        j = bisect.bisect_right(curve[0], t - lag * 86400) - 1
        if j < 0: return None
        tgt = curve[1][j] + margin; k = kup if tgt > a else kdn; a += k * (tgt - a); t += 86400
    return a
def solve(level, t0, t1, curve, lag, x, **kw):
    lo, hi = 0.2, 1.8
    for _ in range(40):
        mid = (lo + hi) / 2; c = carry(level, t0, t1, curve, lag, mid, **kw)
        if c is None: return None
        if c < x: lo = mid
        else: hi = mid
    return (lo + hi) / 2
out = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt')); ts = d['ts']
    pr = d['perps'].get('P:KXRBOBFUTURE')
    if not pr or not pr.get('ref'): continue
    off = 3600 if CONV == 'start' else 0
    bb = [(c[0] + off, c[4]) for c in cand if c[0] + off <= ts]
    cur_t = [b[0] for b in bb]; cur_v = [b[1] for b in bb]; cur_t.append(ts); cur_v.append(pr['ref'])
    curve = (cur_t, cur_v)
    ev = {}
    for m in d['markets']:
        if m.get('series') in ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM') and m.get('status') == 'active' and m.get('strike', {}).get('floor') is not None:
            ev.setdefault(m['event'], []).append((m['strike']['floor'], val(m), m['close']))
    cx = {}
    for e, rows in ev.items():
        x = cross([(k, v) for k, v, _ in rows])
        if x: cx[e] = (x, rows[0][2], dts(e.split('-')[-1]))
    Dd = sorted([(v[1], e, v) for e, v in cx.items() if 'AAAGASD' in e and v[1] > ts])
    # latest settled print known at this frame (15:00Z of its date)
    known = [k for k in sorted(PR) if datetime.datetime.strptime(k, '%Y-%m-%d').replace(hour=15, tzinfo=UTC).timestamp() <= ts]
    kB = known[-1] if known else None
    row = {'ts': ts, 'rbob_ref': pr['ref']}
    wm = [(e, v) for e, v in cx.items() if ('AAAGASW' in e or 'AAAGASM' in e)]
    for e, v in wm: row['x_' + e.split('-')[0][-1] + e.split('-')[-1]] = round(v[0], 4)
    if Dd:
        _, eD, vD = Dd[0]; row['anchorA'] = eD.split('-')[-1]; row['xA'] = round(vD[0], 4)
        row['levelA_L4_6_7'] = [round(vD[0] - curve[1][bisect.bisect_right(curve[0], vD[2] - lag * 86400) - 1], 3) for lag in (4, 6, 7)]
        for e, v in wm:
            if v[2] > vD[2]: row['mA_' + e.split('-')[0][-1] + e.split('-')[-1]] = {lag: (None if (m := solve(vD[0], vD[2], v[2], curve, lag, v[0])) is None else round(m, 3)) for lag in (4, 6, 7)}
    if kB and kB >= '2026-12-21':
        a0 = PR[kB]; t0 = pts(kB); row['anchorB'] = kB; row['xB'] = a0
        row['levelB_L4_6_7'] = [round(a0 - curve[1][bisect.bisect_right(curve[0], t0 - lag * 86400) - 1], 3) for lag in (4, 6, 7)]
        for e, v in wm:
            if v[2] > t0: row['mB_' + e.split('-')[0][-1] + e.split('-')[-1]] = {lag: (None if (m := solve(a0, t0, v[2], curve, lag, v[0])) is None else round(m, 3)) for lag in (4, 6, 7)}
    out.append(row)
json.dump(out, open(H + 'implied_frames_newest_%s.json' % CONV, 'w'))
fmt = lambda t: datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%M')
print('CONV', CONV, 'frames with any W/M event', len(out))
print('frame  | RBOB | xW28 xM31 | anchorA xA | mA W28 L6 / M31 L6 (L4,L7 W28) | levelA L4/6/7 | anchorB xB | mB W28 L6 / M31 L6 (L4,L7 W28) | levelB L4/6/7')
for r in out:
    if fmt(r['ts'])[6:] in ('00:21', '04:57', '06:29', '14:42', '16:14', '00:26', '04:31', '07:35', '09:37', '12:09', '13:11', '15:12', '15:43') and r['ts'] > 1797800000 or r is out[-1]:
        g = lambda k, lag: None if k not in r or r[k] is None else r[k][lag]
        print(fmt(r['ts']), r['rbob_ref'], '| W %s M %s' % (r.get('x_W26DEC28', r.get('x_W26DEC28')), r.get('x_M26DEC31')), '|', r.get('anchorA'), r.get('xA'), '| A: %s/%s (L4 %s, L7 %s)' % (g('mA_W26DEC28', 6), g('mA_M26DEC31', 6), g('mA_W26DEC28', 4), g('mA_W26DEC28', 7)), r.get('levelA_L4_6_7'),
              '| B', r.get('anchorB'), r.get('xB'), ': %s/%s (L4 %s, L7 %s)' % (g('mB_W26DEC28', 6), g('mB_M26DEC31', 6), g('mB_W26DEC28', 4), g('mB_W26DEC28', 7)), r.get('levelB_L4_6_7'))
# model centre for W-28 / M-31 at the latest frame as a function of margin
d = json.load(gzip.open(sorted(glob.glob('data/snaps/2026-12-23/*.json.gz'))[-1], 'rt')); ts = d['ts']; pr = d['perps']['P:KXRBOBFUTURE']
off = 3600 if CONV == 'start' else 0
bb = [(c[0] + off, c[4]) for c in cand if c[0] + off <= ts]; curve = ([b[0] for b in bb] + [ts], [b[1] for b in bb] + [pr['ref']])
last = out[-1]
print('\nlatest frame', fmt(ts), 'RBOB ref', pr['ref'], '; ladder crossings W28 %s M31 %s ; D-24 crossing %s ; print 12-23 %.4f' % (last.get('x_W26DEC28'), last.get('x_M26DEC31'), last.get('xA'), PR['2026-12-23']))
ev28, ev31 = dts('26DEC28'), dts('26DEC31')
print('model centre (lag 6) by margin:   margin  | from D-24 crossing -> W28, M31 | from the 12-23 print -> W28, M31')
for m in (0.70, 0.75, 0.80, 0.85, 0.90, 0.93, 1.00, 1.05):
    a = [carry(last['xA'], dts('26DEC24'), ev28, curve, 6, m), carry(last['xA'], dts('26DEC24'), ev31, curve, 6, m)]
    b = [carry(PR['2026-12-23'], pts('2026-12-23'), ev28, curve, 6, m), carry(PR['2026-12-23'], pts('2026-12-23'), ev31, curve, 6, m)]
    print('   %.2f   |  %.4f %.4f  |  %.4f %.4f' % (m, a[0], a[1], b[0], b[1]))

# lag table: implied W-28 margin (anchor B = latest settled print) at three frames, lags 0..9 (is the lag-stability of the 12-22 note still there?)
print('\nimplied margin to the W-28 crossing by lag (anchor B = latest settled print known at the frame; anchor A = nearest open D crossing)')
for hh, lab in (('2026-12-22/0457', '12-22 04:57Z (pre-registration frame)'), ('2026-12-22/1614', '12-22 16:14Z (after the 12-22 print)'), ('2026-12-23/0431', '12-23 04:31Z (before D-23 close)'), ('2026-12-23/1614', '12-23 16:14Z (newest)')):
    d = json.load(gzip.open('data/snaps/%s.json.gz' % hh, 'rt')); ts = d['ts']; pr = d['perps']['P:KXRBOBFUTURE']
    bb = [(c[0] + off, c[4]) for c in cand if c[0] + off <= ts]; curve = ([b[0] for b in bb] + [ts], [b[1] for b in bb] + [pr['ref']])
    ev = {}
    for m in d['markets']:
        if m.get('series') in ('KXAAAGASD', 'KXAAAGASW') and m.get('status') == 'active' and m.get('strike', {}).get('floor') is not None: ev.setdefault(m['event'], []).append((m['strike']['floor'], val(m), m['close']))
    xW = cross([(k, v) for k, v, _ in ev['K:KXAAAGASW-26DEC28']])
    Dd = sorted([(rows[0][2], e, cross([(k, v) for k, v, _ in rows])) for e, rows in ev.items() if 'AAAGASD' in e and rows[0][2] > ts])
    known = [k for k in sorted(PR) if datetime.datetime.strptime(k, '%Y-%m-%d').replace(hour=15, tzinfo=UTC).timestamp() <= ts]; kB = known[-1]
    t1 = dts('26DEC28')
    rB = [solve(PR[kB], pts(kB), t1, curve, lag, xW) for lag in range(0, 10)]
    rA = [solve(Dd[0][2], dts(Dd[0][1].split('-')[-1]), t1, curve, lag, xW) if Dd and Dd[0][2] else None for lag in range(0, 10)]
    print(' %-40s W28 %.4f | B(%s %.4f): %s | A: %s' % (lab, xW, kB, PR[kB], ' '.join('%.2f' % x for x in rB), ' '.join('-' if x is None else '%.2f' % x for x in rA)))
