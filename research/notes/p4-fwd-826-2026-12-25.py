#!/usr/bin/env python3
"""P4 forward scorer for OVERREACT-826 (AAA day-ahead ladder KXAAAGASD; diesel KXDIESELD as a correlated twin, never pooled).  Paper only, read-only.

Model (research/ideas/OVERREACT-826.md):  (y - c) = -gamma (c - A) + e
    c = closing centre: 0.5 crossing of the two-sided YES mids (adjacent rungs, ask-bid <= 5c, strike gap <= 1.1c) in the LAST recorded frame
        with a computable crossing whose ts <= close - 30 min (close 04:59Z).  This is EXACTLY research/notes/overreact_2026_12_22b_aaa_score.py
        (same filters, same linear interpolation, same 'last frame that yields a crossing' rule; the SAME code path is used for diesel).
    A = previous calendar day's print, y = that day's print.
    Prints: data/meta/settle_values.json field 'v' (key 'K:<EVENT>').  A for an event whose previous day is not in settle_values falls back to
    research/notes/overreact_2026_12_22b_prints.json, then to the PASSTHROUGH-406 fixture (median, as the old scorer); the source is printed per row.
Run from the repo root:  python3 -I research/notes/p4-fwd-826-2026-12-25.py [YYYY-MM-DD focus event date, default 2026-12-25]
Nothing here is an edge claim.  n is tiny.
"""
import datetime, glob, gzip, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
FOCUS = sys.argv[1] if len(sys.argv) > 1 else '2026-12-25'
FREEZE = datetime.datetime(2026, 12, 22, 12, 0, tzinfo=UTC).timestamp()   # idea frozen (PM/HoR review time of the idea's first datum)
TRIG_C = 0.8                      # |c - A| >= 0.8 cents (same threshold for diesel; unit choice, see notes)
LAG_S = 1800                      # decision frame = last frame with ts <= close - 30 min
MONTHS = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
SERIES = [('KXAAAGASD', 'GAS  (KXAAAGASD)  -- the idea\'s primary series'), ('KXDIESELD', 'DIESEL  (KXDIESELD)  -- CORRELATED TWIN of gas on the same days; never pooled, not part of the gas n')]


def ts_s(t): return datetime.datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%d %H:%MZ')


# ---------------------------------------------------------------- prints
SV = json.load(open(os.path.join(R, 'data', 'meta', 'settle_values.json')))
PJ = {}
pj = os.path.join(HERE, 'overreact_2026_12_22b_prints.json')
if os.path.exists(pj):
    for d, o in json.load(open(pj)).items(): PJ[d] = float(o['value'])
FX = {}
_tmp = {}
for r in json.load(open(os.path.join(HERE, 'passthrough-406-fixture-2026-12-22.json')))['aaa']: _tmp.setdefault(r['date'], []).append(r['value'])
for d, v in _tmp.items():
    v = sorted(v); n = len(v); FX[d] = float(v[n // 2]) if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2   # numpy.median equivalent


SET = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))


def bracket_check(e, y):
    """Print y vs the finalised rung results in settled.json ('strictly greater than strike' => YES): returns (text, ok)."""
    ks = [(float(k[len(e) + 1:].lstrip('T')), v[0]) for k, v in SET.items() if k.startswith(e + '-') and re.fullmatch(r'T?\d+\.\d+', k[len(e) + 1:])]
    if not ks: return 'no settled rungs', None
    lo = max([k for k, p in ks if p >= 0.5], default=None); hi = min([k for k, p in ks if p < 0.5], default=None)
    ok = (lo is None or y > lo) and (hi is None or y <= hi)
    return '(%s, %s] %s' % ('-inf' if lo is None else '%.4f' % lo, '+inf' if hi is None else '%.4f' % hi, 'consistent' if ok else 'INCONSISTENT'), ok


def print_for(series, d_iso):
    """(value, source) of the print of `series` on calendar date d_iso, or (None, None)."""
    dt = datetime.date.fromisoformat(d_iso)
    key = 'K:%s-%02d%s%02d' % (series, dt.year % 100, list(MONTHS)[dt.month - 1], dt.day)
    if key in SV: return float(SV[key]['v']), 'settle_values'
    if series == 'KXAAAGASD':          # fallbacks exist for gas only (no diesel print before D-20 is recorded anywhere)
        if d_iso in PJ: return PJ[d_iso], 'prints.json'
        if d_iso in FX: return FX[d_iso], 'fixture406'
    return None, None


# ---------------------------------------------------------------- frames and centre (the old scorer's method)
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
ASOF = max(s['ts'] for s in SN)


def centre(rungs):                     # verbatim from the old scorer, plus the local slope for the ladder-width diagnostic
    pts = sorted(rungs)
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if m1 > 0.5 >= m2 and k2 - k1 <= 0.011:
            return k1 + (k2 - k1) * (m1 - 0.5) / (m1 - m2), (m1 - m2) / (k2 - k1), (k1, m1, k2, m2)
    return None, None, None


def collect(series):
    ev = {}
    for s in SN:
        by = {}
        for m in s['markets']:
            if m['series'] == series and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.05:
                by.setdefault(m['event'], []).append((m['strike']['floor'], (m['yb'] + m['ya']) / 2, m['close']))
        nf = {}
        for m in s['markets']:
            if m['series'] == series and m.get('yb') is not None and m.get('ya') is not None:
                nf.setdefault(m['event'], []).append((m['strike']['floor'], (m['yb'] + m['ya']) / 2))
        for e, r in by.items():
            close = r[0][2]
            rec = ev.setdefault(e, {'close': close})
            c, slope, pair = centre([(k, mid) for k, mid, _ in r])
            if s['ts'] <= close - LAG_S:
                rec['last_pre_ts'] = s['ts']                 # last frame with valid rungs inside the decision window (even if no crossing)
                rec['last_pre_cross'] = c is not None
                rec['nf'] = (s['ts'], centre(nf[e])[0])             # same frame, spread filter OFF (sensitivity only)
                if c is not None:
                    rec['ts'], rec['c'], rec['slope'], rec['pair'] = s['ts'], c, slope, pair
            elif s['ts'] < close and c is not None:          # later frame before the close (sensitivity only, NOT the decision frame)
                rec['late'] = (s['ts'], c)
    return ev


def edate(e):
    mm = re.search(r'-(\d\d)([A-Z]{3})(\d\d)$', e)
    return datetime.date(2000 + int(mm.group(1)), MONTHS[mm.group(2)], int(mm.group(3)))


# ---------------------------------------------------------------- regression
def reg(xs, zs):
    """x = c-A (cents), z = y-c (cents); z = -gamma x + e.  Returns through-origin gamma/SE (df n-1) and with-intercept gamma/SE (df n-2)."""
    n = len(xs); o = {'n': n, 'g0': None, 'se0': None, 'g1': None, 'se1': None}
    sxx = sum(x * x for x in xs)
    if n >= 1 and sxx > 0:
        o['g0'] = -sum(x * z for x, z in zip(xs, zs)) / sxx
        if n >= 2:
            ss = sum((z + o['g0'] * x) ** 2 for x, z in zip(xs, zs)); o['se0'] = math.sqrt(ss / (n - 1) / sxx)
    if n >= 3:
        mx, mz = sum(xs) / n, sum(zs) / n; sc = sum((x - mx) ** 2 for x in xs)
        if sc > 0:
            b = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sc; o['g1'] = -b
            ss = sum((z - (mz + b * (x - mx))) ** 2 for x, z in zip(xs, zs)); o['se1'] = math.sqrt(ss / (n - 2) / sc)
    return o


def f(v, spec='%.3f'): return 'n/a' if v is None else spec % v


def verdict(n, g, se):
    """The idea's own rule on the all-events through-origin slope.  KILL hard stop (2027-01-19) is date-driven, see main."""
    if n < 14 or g is None or se is None: return 'INCONCLUSIVE (rule gives no verdict below n=14; n=%d)' % n
    if g - 1.645 * se > 0.05: return 'SUPPORT-OVER'
    if g + 1.645 * se < -0.05: return 'SUPPORT-UNDER'
    if abs(g) < 0.10 and se <= 0.10: return 'KILL (|gamma_hat|<0.10 and SE<=0.10)'
    if n < 28: return 'INCONCLUSIVE at n=%d (SE>0.10 or |gamma_hat|>=0.10: extend once to n=28 / 2027-01-19)' % n
    return 'KILL (n>=28 and still INCONCLUSIVE: hard stop of the idea)'


def table(rows, label):
    print('  %-10s %-4s %-17s %5s  %7s  %-24s %7s  %7s  %8s %8s %8s %9s %s' % ('date', 'cls', 'decision frame', 'lag', 'c', 'A (source)', 'y', 'ladder', 'c-A (c)', 'y-c (c)', 'z(sd)', 'z(0.5c)', 'trig'))
    for r in rows:
        if r['y'] is None:
            print('  %-10s %-4s %-17s %4dm  %7.4f  %-24s %7s  %6.3fc  %+8.2f %8s %8s %9s %s   <- PENDING (print not in settle_values.json)' % (
                r['ds'], r['cls'], ts_s(r['ts']), r['lag'], r['c'], '%.4f (%s)' % (r['A'], r['Asrc']) if r['A'] is not None else 'none', 'n/a', r['sd'], r['x'] if r['x'] is not None else float('nan'), '', '', '', 'Y' if r['trig'] else 'n'))
        else:
            print('  %-10s %-4s %-17s %4dm  %7.4f  %-24s %7.4f  %6.3fc  %+8.2f %+8.2f %+8.2f %+9.2f %s' % (
                r['ds'], r['cls'], ts_s(r['ts']), r['lag'], r['c'], '%.4f (%s)' % (r['A'], r['Asrc']), r['y'], r['sd'], r['x'], r['z'], r['zsd'], r['zr'], 'Y' if r['trig'] else 'n'))


def build(series):
    ev = collect(series); rows = []; skipped = []
    for e, rec in sorted(ev.items(), key=lambda kv: edate(kv[0])):
        if 'c' not in rec: continue
        d = edate(e); ds = d.isoformat(); dp = (d - datetime.timedelta(days=1)).isoformat()
        y, ysrc = print_for(series, ds); A, Asrc = print_for(series, dp)
        c = rec['c']; sd = 100 / (math.sqrt(2 * math.pi) * rec['slope'])      # ladder-implied sd in cents: normal pdf at the centre = local slope
        row = {'e': e, 'ds': ds, 'c': c, 'A': A, 'Asrc': Asrc, 'y': y, 'ysrc': ysrc, 'ts': rec['ts'], 'close': rec['close'], 'lag': round((rec['close'] - rec['ts']) / 60),
               'cls': 'FWD' if rec['ts'] > FREEZE else 'PRE', 'sd': sd, 'pair': rec['pair'], 'late': rec.get('late'),
               'fallback': (rec.get('last_pre_ts') != rec['ts']), 'nf': rec.get('nf'), 'x': None, 'trig': False, 'z': None, 'zsd': None, 'zr': None}
        if A is None:
            skipped.append('%s %s: no print for previous day %s (series %s) -> not scorable' % (series, e, dp, series)); continue
        row['x'] = (c - A) * 100; row['trig'] = abs(row['x']) >= TRIG_C
        if y is not None:
            row['z'] = (y - c) * 100; row['zsd'] = row['z'] / sd; row['zr'] = row['z'] / 0.5
        rows.append(row)
    return rows, skipped


def main():
    print('P4 forward scorer for OVERREACT-826   (paper only; read-only; no edge claimed; n is tiny)')
    print('frames: %d (data/snaps), last frame %s ; focus event date %s' % (len(SN), ts_s(ASOF), FOCUS))
    print('forward rule: FWD = decision frame (last frame <= close-30min) after idea freeze %s ; PRE = decision frame before it' % ts_s(FREEZE))
    print('NO CLAIM OF EDGE.  Units: cents unless a price is shown.  ladder = ladder-implied sd 1/(sqrt(2pi)*slope) at the 0.5 crossing (my definition, normal assumption)')
    results = {}
    for series, title in SERIES:
        print('\n' + '=' * 150 + '\n' + title + '\n' + '=' * 150)
        rows, skipped = build(series); results[series] = rows
        for s_ in skipped: print('  skipped: ' + s_)
        scored = [r for r in rows if r['y'] is not None]
        pend = [r for r in rows if r['y'] is None]
        print('\n-- ledger: every event with a recorded decision frame and a previous-day print (PENDING = print not yet in settle_values.json) --')
        table(rows, series)
        fb = [r['e'] for r in rows if r['fallback']]
        print('  decision-frame notes: lag = minutes before the 04:59Z close of the frame used; %s' % (
            'FALLBACK to an earlier frame because the last pre-cutoff frame had no 0.5 crossing: ' + ', '.join(fb) if fb else 'no event fell back to an earlier frame (the last in-window frame had a crossing)'))
        late = ['%s: %s c=%.4f (%+.2fc vs decision c)' % (r['ds'], ts_s(r['late'][0]), r['late'][1], (r['late'][1] - r['c']) * 100) for r in rows if r['late']]
        print('  sensitivity (NOT scored): later frames inside the final 30 min with a crossing: ' + ('; '.join(late) if late else 'none'))
        nfs = ['%s: last in-window frame %s, spread filter off -> c=%s (vs scored c=%.4f)' % (r['ds'], ts_s(r['nf'][0]), 'no crossing' if r['nf'][1] is None else '%.4f' % r['nf'][1], r['c'])
               for r in rows if r['fallback'] and r['nf']]
        if nfs: print('  sensitivity (NOT scored) for fallback events -- the last in-window frame had no crossing under the <=5c spread filter:\n    ' + '\n    '.join(nfs))
        bc = ['%s y=%.4f in %s' % (r['ds'], r['y'], bracket_check(r['e'], r['y'])[0]) for r in rows if r['y'] is not None]
        print('  print vs finalised rung results (settled.json):\n    ' + '\n    '.join(bc))
        near = [r['ds'] for r in rows if r['x'] is not None and abs(abs(r['x']) - TRIG_C) < 1e-6]
        if near: print('  WARNING: |c-A| within 1e-6 of the trigger threshold on: ' + ', '.join(near))

        pops = [('ALL SCORED events (D-20 onward: the idea\'s own n; includes D-20..D-22 seen by the author before/at the freeze)', scored),
                ('FORWARD events only (decision frame after the %s freeze)' % ts_s(FREEZE), [r for r in scored if r['cls'] == 'FWD'])]
        print('\n-- regression  (y-c) = -gamma (c-A) + e   (x = c-A, cents).  Primary = through origin, SE df = n-1; with-intercept shown (SE df = n-2) --')
        for name, pop in pops:
            xs = [r['x'] for r in pop]; zs = [r['z'] for r in pop]
            print('  [%s]  n=%d' % (name, len(pop)))
            for sub, sp in (('all events      ', pop), ('triggered |c-A|>=%.1fc' % TRIG_C, [r for r in pop if r['trig']])):
                o = reg([r['x'] for r in sp], [r['z'] for r in sp])
                print('     %-22s n=%2d  gamma_hat(origin)=%8s SE=%8s   gamma_hat(intercept)=%8s SE=%8s' % (sub, o['n'], f(o['g0']), f(o['se0']), f(o['g1']), f(o['se1'])))
            o = reg(xs, zs)
            if series == 'KXAAAGASD':
                print('     VERDICT by the idea\'s rule on the all-events through-origin slope: %s' % verdict(o['n'], o['g0'], o['se0']))
                if o['g0'] is not None and o['se0'] is not None:
                    print('        gamma_hat-1.645SE=%s  gamma_hat+1.645SE=%s  (SUPPORT-OVER needs > +0.05, SUPPORT-UNDER needs < -0.05)' % (f(o['g0'] - 1.645 * o['se0']), f(o['g0'] + 1.645 * o['se0'])))
            else:
                print('     (twin: the idea declares no diesel verdict; the rule applied mechanically for display only: %s)' % verdict(o['n'], o['g0'], o['se0']))
        print('\n-- running ledger, cumulative after each scored event (all events, through origin) --')
        for lab, pop in (('all-scored', scored), ('forward', [r for r in scored if r['cls'] == 'FWD'])):
            for i in range(len(pop)):
                o = reg([r['x'] for r in pop[:i + 1]], [r['z'] for r in pop[:i + 1]])
                print('  %-10s through %s  n=%2d  gamma_hat=%8s  SE=%8s' % (lab, pop[i]['ds'], o['n'], f(o['g0']), f(o['se0'])))
        if series == 'KXAAAGASD':
            sc_all = [r['ds'] for r in scored]; sc_fwd = [r['ds'] for r in scored if r['cls'] == 'FWD']
            print('\n-- checkpoint arithmetic (assumes one scored event per day, print known by 15:00Z that day) --')
            for lab, ds0 in (('counting from the first scored event (D-20 onward, the scorer\'s own convention)', sc_all[0]), ('counting from the first FORWARD event', sc_fwd[0] if sc_fwd else None)):
                if ds0:
                    d0 = datetime.date.fromisoformat(ds0)
                    print('  %-80s n=14 on %s ; n=28 on %s' % (lab, d0 + datetime.timedelta(days=13), d0 + datetime.timedelta(days=27)))
            print('  the idea declares n=14 on 2027-01-05 and n=28 on 2027-01-19 (hard stop 2027-01-19)')
            print('  data as of %s -> hard-stop date reached: %s' % (ts_s(ASOF), 'YES' if datetime.datetime.fromtimestamp(ASOF, UTC).date() >= datetime.date(2027, 1, 19) else 'no'))

        # ---------------- focus event
        print('\n-- FOCUS EVENT %s %s --' % (FOCUS, series))
        fr = [r for r in rows if r['ds'] == FOCUS]
        if not fr:
            print('  no decision frame with a crossing and a previous-day print for %s' % FOCUS)
        else:
            r = fr[0]; k1, m1, k2, m2 = r['pair']
            print('  event %s ; decision frame %s (%d min before close) ; class %s' % (r['e'], ts_s(r['ts']), r['lag'], r['cls']))
            print('  bracketing rungs at the decision frame: P(print > %.3f)=%.3f , P(print > %.3f)=%.3f (YES mids)' % (k1, m1, k2, m2))
            print('  pre-print centre c      = %.4f' % r['c'])
            print('  A (previous print)      = %.4f  [%s]' % (r['A'], r['Asrc']))
            print('  x = c - A               = %+.2f c  (%s: |x| %s %.1f c)' % (r['x'], 'TRIGGERED' if r['trig'] else 'not triggered', '>=' if r['trig'] else '<', TRIG_C))
            print('  predicted y, gamma = 0  = %.4f   (ladder is right: y = c)' % r['c'])
            print('  ladder-implied sd       = %.3f c   (rung spacing 0.5 c)' % r['sd'])
            if r['late']: print('  sensitivity: later frame %s centre %.4f (%+.2f c vs decision c; not scored)' % (ts_s(r['late'][0]), r['late'][1], (r['late'][1] - r['c']) * 100))
            if r['y'] is None:
                print('  STATUS: PENDING -- the %s print is not in data/meta/settle_values.json at run time (data as of %s)' % (FOCUS, ts_s(ASOF)))
            else:
                print('  STATUS: SETTLED -- y = %.4f [%s]' % (r['y'], r['ysrc']))
                print('  e = y - c = %+.2f c ; z = %+.2f ladder-sd ; = %+.2f rung spacings (0.5c)' % (r['z'], r['zsd'], r['zr']))

    # ---------------- in-sample reproduction of the old scorer (gas)
    print('\n' + '=' * 150 + '\nIN-SAMPLE REPRODUCTION of research/notes/overreact_2026_12_22b_aaa_score.out.txt (gas only)\n' + '=' * 150)
    old = open(os.path.join(HERE, 'overreact_2026_12_22b_aaa_score.out.txt')).read()
    orows = {m.group(1): tuple(float(m.group(i)) for i in (2, 3, 4)) for m in re.finditer(r'^\s+(\d{4}-\d\d-\d\d)\s+c=([\d.]+)\s+A=([\d.]+)\s+y=([\d.]+)', old, re.M)}
    og = re.search(r'gamma_hat \(through origin\) (-?[\d.]+) ; trigger events \(\|c-A\|>=0\.8c\): (\d+)', old)
    mine = {r['ds']: r for r in results['KXAAAGASD'] if r['y'] is not None}
    ok = True
    for ds, (c, A, y) in sorted(orows.items()):
        r = mine.get(ds)
        if r is None: print('  %s: in old output but not scored here' % ds); ok = False; continue
        d = ['%s %.4f vs %.4f' % (k, v, o) for k, v, o in (('c', r['c'], c), ('A', r['A'], A), ('y', r['y'], y)) if round(v, 4) != o]
        print('  %s  old c=%.4f A=%.4f y=%.4f | new c=%.4f A=%.4f y=%.4f (A %s, y %s) -> %s' % (ds, c, A, y, r['c'], r['A'], r['y'], r['Asrc'], r['ysrc'], 'MATCH at 4 dp' if not d else 'DIFF: ' + '; '.join(d)))
        ok = ok and not d
    # the old scorer's own print sources vs settle_values
    for ds in sorted(orows):
        a = PJ.get(ds, FX.get(ds)); b = print_for('KXAAAGASD', ds)[0]
        if b is not None and a is not None and round(a, 4) != round(b, 4): print('  PRINT SOURCE DIFFERENCE %s: old sources %.4f vs settle_values %.4f' % (ds, a, b)); ok = False
    sub = [mine[d] for d in sorted(orows) if d in mine]
    if og:
        o = reg([r['x'] for r in sub], [r['z'] for r in sub]); g_old = float(og.group(1))
        print('  gamma_hat(origin) on the old scorer\'s %d events: new %.3f vs old %.3f ; triggered events new %d vs old %s' % (len(sub), o['g0'], g_old, sum(r['trig'] for r in sub), og.group(2)))
        ok = ok and round(o['g0'], 3) == g_old and sum(r['trig'] for r in sub) == int(og.group(2))
    extra = [ds for ds in mine if ds not in orows]
    print('  events scored here but not in the old output (new data, or print sources the old scorer lacked): %s' % (', '.join(extra) if extra else 'none'))
    print('  REPRODUCTION: %s' % ('PASS (every old row and the old gamma_hat reproduce)' if ok else 'DIFFERENCES FOUND (see above)'))
    print('  note: the old scorer printed gamma_hat only through the origin, with no SE, and the with-intercept variant only at n>=5; the through-origin SE here is new.')


main()
