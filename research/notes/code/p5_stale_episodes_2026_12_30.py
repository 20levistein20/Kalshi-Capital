"""P5 quant 2026-12-30: the stale-episode list for BARRIER-511 (desk trader request 1, 12-30 09:50Z). Read-only on data/.
Run from the repo root:  python3 -I research/notes/code/p5_stale_episodes_2026_12_30.py > research/notes/p5-stale-episodes-2026-12-30.out.txt

The definitions are pre-registered in research/notes/p5-stale-episodes-2026-12-30.md (section PRE-REGISTERED, written before the first run).
In short: F = ln(U/S)/ln(U/L) with S = the PREVIOUS frame's perp ref / cs (perp-clock rule), M = YES mid, R = M - F, kept frames as in
p5_race_convergence_2026_12_29.py (which this script runs with runpy and compares with, field by field, for gold 3500V3850 and silver 40V45).
A stale RUN is a maximal sequence of frames with the same (yb, ya) [D1] (or a mid within 0.02 of the run's first mid [D2]); an EPISODE is the
first KEPT frame of a run with stale age >= H hours and |R| >= TH.  Six configurations are tried and all are printed; the first is the headline.
"""
import sys, math, time, re, io, contextlib, runpy
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel

CUT = 1798656400.0                      # last frame at write time (12-30 18:46Z): later syncs cannot change the output
OLD = 'research/notes/code/p5_race_convergence_2026_12_29.py'
PERP = {'KXGOLDHIT': 'P:KXGOLDPERP', 'KXSILVERHIT': 'P:KXSILVERPERP', 'KXWTIHIT': 'P:KXWTIFUTURE'}
FACTOR = {'KXGOLDHIT': 'metals', 'KXSILVERHIT': 'metals', 'KXWTIHIT': 'crude'}
CONFIGS = [('a', 'D1', 3.0, 0.08), ('b', 'D1', 2.0, 0.08), ('c', 'D1', 4.0, 0.08),
           ('d', 'D1', 3.0, 0.05), ('e', 'D1', 3.0, 0.10), ('f', 'D2', 3.0, 0.08)]
iso = lambda t: time.strftime('%m-%d %H:%MZ', time.gmtime(t))
NUM = r'(\d+(?:D\d+)?)'
RACE = re.compile(r'^' + NUM + 'V' + NUM + '$')


def num(s):
    return float(s.replace('D', '.'))


def fmt(x, w=6, d=3, sign=True):
    if x is None:
        return 'None'.rjust(w)
    return (('%+' if sign else '%') + '%d.%df' % (w, d)) % x


frames = [f for f in panel.frames(Path('data')) if f['ts'] <= CUT]
print('frames: %d, %s .. %s (cut ts <= %d)' % (len(frames), iso(frames[0]['ts']), iso(frames[-1]['ts']), CUT))

# ---- coverage: every HIT / WHEN market ------------------------------------------------------------------------
cov = {}
for f in frames:
    for m in f['markets']:
        if 'HIT' in m['series'] and (m['series'].startswith('KX') and ('WHEN' in m['series'] or m['series'] in PERP)):
            c = cov.setdefault(m['id'], {'series': m['series'], 'n': 0, 'two': 0, 't0': f['ts'], 't1': f['ts']})
            c['n'] += 1
            c['t1'] = f['ts']
            if m.get('yb') and m.get('ya'):
                c['two'] += 1

# ---- row builder: the old script's loop, keeping every frame that lists the rung --------------------------------
def build(mid, pid, L, U):
    recs, prev, perps = [], None, []
    for f in frames:
        m = next((x for x in f['markets'] if x['id'] == mid), None)
        p = (f.get('perps') or {}).get(pid)
        if p and p.get('ref') is not None:
            perps.append((f['ts'], p['ref']))
        if m:
            r = {'ts': f['ts'], 'yb': m.get('yb'), 'ya': m.get('ya'), 'vol': m.get('vol') or 0.0,
                 'open': (p or {}).get('open'), 'kept': False}
            if prev is not None and m and prev.get('ref'):
                ok = True
                if prev.get('ref_ts') and f['ts'] - prev['ref_ts'] > 3 * 3600:
                    ok = False
                S = prev['ref'] / (prev.get('cs') or 1.0)
                yb, ya = m.get('yb'), m.get('ya')
                if ok and L < S < U and yb and ya and ya - yb <= 0.15:
                    F = math.log(U / S) / math.log(U / L)
                    M = (yb + ya) / 2
                    r.update(kept=True, S=S, F=F, M=M, R=M - F, popen=prev.get('open'))
            recs.append(r)
        if p:
            prev = p
    return recs, perps


rungs = {}
for mid, c in sorted(cov.items()):
    if c['series'] not in PERP:
        continue
    seg = [s for s in mid.split('-') if RACE.match(s)]
    if not seg or not mid.endswith('-YES'):
        continue
    a, b = RACE.match(seg[0]).groups()
    L, U = sorted((num(a), num(b)))
    rungs[mid] = (c['series'], PERP[c['series']], L, U)

built = {mid: build(mid, v[1], v[2], v[3]) for mid, v in rungs.items()}

# ---- replication check against the existing script ------------------------------------------------------------
buf = io.StringIO()
argv0 = sys.argv
sys.argv = ['old']
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(OLD, run_name='p5_race_convergence_old')
sys.argv = argv0
OLDMAP = {'gold': 'K:KXGOLDHIT-30DEC272359-3500V3850-YES', 'silver': 'K:KXSILVERHIT-30DEC272359-40V45-YES'}
bad = 0
for k, mid in sorted(OLDMAP.items()):
    old = [tuple(x) for x in g['rows'][k] if x[0] <= CUT]
    mine = [(r['ts'], r['S'], r['F'], r['M'], r['R'], r['yb'], r['ya']) for r in built[mid][0] if r['kept']]
    same = old == mine
    bad += 0 if same else 1
    print('replication vs %s: %s kept rows %d (old script %d) -> %s' % (OLD.split('/')[-1], k, len(mine), len(old), 'IDENTICAL' if same else 'MISMATCH'))
if bad:
    print('REPLICATION FAILED: the row builder does not reproduce the existing script; stop.')
    sys.exit(1)

print('\nCOVERAGE (every KXWHEN*/ *HIT market in the frames; scored = a race rung with an F)')
print(' %-52s %4s %4s %4s %-12s %-12s %s' % ('market', 'n', 'two', 'kept', 'first', 'last', 'scored'))
for mid, c in sorted(cov.items()):
    if mid in built:
        kept = sum(1 for r in built[mid][0] if r['kept'])
        sc = 'yes (L=%g U=%g)' % (rungs[mid][2], rungs[mid][3])
    else:
        kept = ''
        sc = 'no: single-barrier WHEN rung, no vol-free F (a new definition)' if 'WHEN' in c['series'] else 'no'
    print(' %-52s %4d %4d %4s %-12s %-12s %s' % (mid, c['n'], c['two'], kept, iso(c['t0']), iso(c['t1']), sc))


# ---- runs and episodes --------------------------------------------------------------------------------------
def runs_of(recs, rule):
    """list of (i0, i1): index ranges of maximal runs of the stale definition."""
    out, i0 = [], 0
    mid0 = None
    for i, r in enumerate(recs):
        two = bool(r['yb'] and r['ya'])
        mid_i = (r['yb'] + r['ya']) / 2 if two else None
        if i == 0:
            mid0 = mid_i
            continue
        p = recs[i - 1]
        if rule == 'D1':
            new = (r['yb'], r['ya']) != (p['yb'], p['ya'])
        else:
            if mid_i is not None and mid0 is not None:
                new = abs(mid_i - mid0) >= 0.02 - 1e-9
            else:
                new = (r['yb'], r['ya']) != (p['yb'], p['ya']) or (mid_i is None) != (mid0 is None)
        if new:
            out.append((i0, i - 1))
            i0 = i
            mid0 = mid_i
    out.append((i0, len(recs) - 1))
    return out


def episodes(rule, H, TH):
    eps = []
    for mid, (ser, pid, L, U) in sorted(rungs.items()):
        recs, perps = built[mid]
        if not recs:
            continue
        kept = [(r['ts'], r['R']) for r in recs if r['kept']]
        for ri, (i0, i1) in enumerate(runs_of(recs, rule)):
            t0 = recs[i0]['ts']
            st = next((i for i in range(i0, i1 + 1) if recs[i]['kept'] and recs[i]['ts'] - t0 >= H * 3600 and abs(recs[i]['R']) >= TH), None)
            if st is None:
                continue
            s = recs[st]
            e = i1 + 1 if i1 + 1 < len(recs) else None
            ep = {'mid': mid, 'rung': mid[2:].replace('-YES', ''), 'ser': ser, 'factor': FACTOR[ser],
                  't': s['ts'], 'age': (s['ts'] - t0) / 3600, 'R0': s['R'], 'M0': s['M'], 'F0': s['F'], 'S0': s['S'], 'lc': ri == 0,
                  'run_start': t0}
            ep['len_last'] = (recs[i1]['ts'] - s['ts']) / 3600
            if e is not None:
                ep['len_end'] = (recs[e]['ts'] - s['ts']) / 3600
                ep['run_h'] = (recs[e]['ts'] - t0) / 3600
                dv = recs[e]['vol'] - recs[i1]['vol']
                ep['end'] = 'TRADE' if dv > 1e-9 else 'REQUOTE'
                ep['dv'] = dv
                ep['reopen'] = (recs[i1]['open'] == 0) or (recs[e]['open'] == 0)
                ep['end_t'] = recs[e]['ts']
                ep['end_min'] = time.gmtime(recs[e]['ts']).tm_min
                ep['R_end'] = recs[e]['R'] if recs[e]['kept'] else None
                if recs[e]['yb'] and recs[e]['ya']:
                    ep['M_end'] = (recs[e]['yb'] + recs[e]['ya']) / 2
                else:
                    ep['M_end'] = None
            else:
                ep.update(len_end=None, run_h=(recs[i1]['ts'] - t0) / 3600, end='OPEN', dv=None, reopen=False, end_t=None,
                          end_min=None, R_end=None, M_end=None)
            ep['absorbed'] = recs[i1]['vol'] - s['vol']
            gj = next((j for j in range(st + 1, i1 + 1) if recs[j]['kept'] and abs(recs[j]['R']) < TH), None)
            ep['gap_h'] = None if gj is None else (recs[gj]['ts'] - s['ts']) / 3600
            ep['crossed'] = any(recs[j]['kept'] and recs[j]['R'] * s['R'] < 0 for j in range(st + 1, i1 + 1))
            for h in (2, 6, 24):
                tt = s['ts'] + h * 3600
                v = None
                if kept[-1][0] >= tt:
                    c = [y for y in kept if y[0] <= tt][-1]
                    if tt - c[0] <= 5400:
                        v = c[1]
                ep['R%d' % h] = v
            ep['close6'] = None if ep['R6'] is None else 1 - ep['R6'] / s['R']
            pr = [rf for (t, rf) in perps if s['ts'] - 3 * 3600 <= t <= s['ts']]
            ep['frozen'] = len(set(pr)) <= 1
            ep['popen'] = s['popen']
            eps.append(ep)
    eps.sort(key=lambda x: (x['t'], x['mid']))
    return eps


def groups(eps, merge24):
    n = 0
    for fac in sorted(set(e['factor'] for e in eps)):
        cur_end = cur_last = None
        for e in sorted((x for x in eps if x['factor'] == fac), key=lambda x: x['t']):
            end = e['end_t'] if e['end_t'] is not None else CUT
            if cur_end is not None and (e['t'] < cur_end or (merge24 and e['t'] - cur_last < 24 * 3600)):
                cur_end = max(cur_end, end)
            else:
                n += 1
                cur_end = end
            cur_last = e['t']
    return n


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo = int(math.floor(k))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def dist(xs, d=1):
    if not xs:
        return 'n 0'
    f = '%.' + str(d) + 'f'
    return 'n %d min %s p25 %s median %s p75 %s max %s mean %s' % tuple([len(xs)] + [f % v for v in (min(xs), pct(xs, .25), pct(xs, .5), pct(xs, .75), max(xs), sum(xs) / len(xs))])


def table(eps):
    print(' %-3s %-36s %-11s %5s %5s %6s %6s %5s %5s %-8s %5s %-5s %5s %6s %6s %7s %7s %6s %-3s %-3s %-3s' % (
        '#', 'rung', 'start', 'age_h', 'run_h', 'R0', 'F0', 'len_e', 'len_l', 'end', 'dvol', 'cmin', 'gap_h', 'R_end', 'R+2h', 'R+6h', 'R+24h', 'close6', 'frz', 'rop', 'lc'))
    for i, e in enumerate(eps, 1):
        print(' %-3d %-36s %-11s %5.1f %5.1f %s %s %s %5.1f %-8s %5s %-5s %5s %s %s %s %s %s %-3s %-3s %-3s' % (
            i, e['rung'], iso(e['t']), e['age'], e['run_h'], fmt(e['R0']), fmt(e['F0'], 6, 3, False),
            ('%5.1f' % e['len_end']) if e['len_end'] is not None else '  OPEN', e['len_last'], e['end'],
            ('%5.0f' % e['dv']) if e['dv'] is not None else '    -', ('%02d' % e['end_min']) if e['end_min'] is not None else '-',
            ('%5.1f' % e['gap_h']) if e['gap_h'] is not None else '    -', fmt(e['R_end']), fmt(e['R2']), fmt(e['R6'], 7), fmt(e['R24'], 7),
            fmt(e['close6'], 6, 2), 'Y' if e['frozen'] else 'n', 'Y' if e['reopen'] else 'n', 'Y' if e['lc'] else 'n'))
    print('   columns: age_h stale age at start; run_h whole run (first frame to the first frame of the next run); len_e start -> first frame of the next run, len_l start -> last frame of the same book;')
    print('   end TRADE (volume up between the last stale frame and the first changed one) / REQUOTE (volume unchanged) / OPEN (still running at the cut); dvol contracts in that step; cmin UTC minute of the ending frame;')
    print('   gap_h hours to the first kept stale frame with |R| < TH (the perp closed the gap, book unmoved), - = never; R_end R at the ending frame; close6 = 1 - R6/R0; frz = ref frozen 3 h before start;')
    print('   rop = perp closed on either frame of the end interval; lc = first run of the rung (left-censored).')


results = {}
for name, rule, H, TH in CONFIGS:
    results[name] = episodes(rule, H, TH)

print('\nRUN CENSUS (runs that reached 3.0 h of stale age on a kept frame, whatever |R|: the denominator of the episode count; D2 = mid within 0.02 of the run\'s first mid)')
for rule in ('D1', 'D2'):
    tot_runs = tot3 = tot_ep = 0
    for mid in sorted(rungs):
        recs, _ = built[mid]
        n_runs = n3 = n_ep = 0
        mx = 0.0
        for (i0, i1) in runs_of(recs, rule):
            n_runs += 1
            rs = [abs(recs[i]['R']) for i in range(i0, i1 + 1) if recs[i]['kept'] and recs[i]['ts'] - recs[i0]['ts'] >= 3 * 3600]
            if rs:
                n3 += 1
                mx = max(mx, max(rs))
                n_ep += 1 if max(rs) >= 0.08 else 0
        tot_runs += n_runs
        tot3 += n3
        tot_ep += n_ep
        print(' %s %-34s runs %3d, reached 3 h on a kept frame %2d, of which max|R| >= 0.08: %d, largest |R| in such a run %.3f' % (rule, mid[2:].replace('-YES', ''), n_runs, n3, n_ep, mx))
    print(' %s all rungs: runs %d, reached 3 h on a kept frame %d, with |R| >= 0.08 at some such frame %d' % (rule, tot_runs, tot3, tot_ep))

for name, rule, H, TH in CONFIGS:
    eps = results[name]
    print('\n=== config (%s): %s, stale >= %.0f h, |R| >= %.2f%s: %d episodes ===' % (name, rule, H, TH, '   [HEADLINE]' if name == 'a' else '   [sensitivity]', len(eps)))
    if name in ('a', 'f'):
        table(eps)
    else:
        for i, e in enumerate(eps, 1):
            print(' %-3d %-36s %s age %4.1f R0 %s len_end %s end %-8s R+6h %s' % (i, e['rung'], iso(e['t']), e['age'], fmt(e['R0']),
                  ('%5.1f' % e['len_end']) if e['len_end'] is not None else ' OPEN', e['end'], fmt(e['R6'], 7)))

print('\nSUMMARY BY CONFIGURATION (G0 = groups of overlapping intervals per factor; G24 = also merged when starts are < 24 h apart; "live" = ref not frozen in the 3 h before the start)')
print(' %-4s %-3s %4s %5s | %4s %4s %4s | %4s %4s %4s | %s' % ('cfg', 'def', 'H', 'TH', 'n', 'G0', 'G24', 'nlive', 'G0l', 'G24l', 'length len_end hours (closed episodes)'))
for name, rule, H, TH in CONFIGS:
    eps = results[name]
    live = [e for e in eps if not e['frozen']]
    cl = [e['len_end'] for e in eps if e['len_end'] is not None]
    print(' %-4s %-3s %4.1f %5.2f | %4d %4d %4d | %4d %4d %4d | %s' % (name, rule, H, TH, len(eps), groups(eps, False), groups(eps, True), len(live), groups(live, False), groups(live, True), dist(cl)))

for name in ('a', 'f'):
    eps = results[name]
    print('\nHEADLINE DISTRIBUTION' if name == 'a' else '\nD2 DISTRIBUTION (sensitivity f)', '(config %s)' % name)
    cl = [e for e in eps if e['len_end'] is not None]
    print(' episodes %d (closed %d, open at the cut %d); by factor: %s' % (len(eps), len(cl), len(eps) - len(cl),
          ', '.join('%s %d' % (f_, sum(1 for e in eps if e['factor'] == f_)) for f_ in sorted(set(e['factor'] for e in eps))) or '-'))
    print(' len_end hours: ' + dist([e['len_end'] for e in cl]))
    print(' len_last hours: ' + dist([e['len_last'] for e in cl]))
    print(' run_h (whole stale run) hours: ' + dist([e['run_h'] for e in cl]))
    print(' stale age at start hours: ' + dist([e['age'] for e in eps]))
    print(' |R0|: ' + dist([abs(e['R0']) for e in eps], 3))
    print(' how the book ended (closed): ' + ', '.join('%s %d' % (k, sum(1 for e in cl if e['end'] == k)) for k in ('TRADE', 'REQUOTE')))
    print(' end frame minute in the hour: :00-:29 %d, :30-:59 %d; perp closed on the ending interval: %d' % (
        sum(1 for e in cl if e['end_min'] < 30), sum(1 for e in cl if e['end_min'] >= 30), sum(1 for e in cl if e['reopen'])))
    print(' gap closed by the perp with the book unmoved (gap_h): %d of %d; R changed sign on a stale frame: %d' % (
        sum(1 for e in eps if e['gap_h'] is not None), len(eps), sum(1 for e in eps if e['crossed'])))
    k6 = [e['close6'] for e in eps if e['close6'] is not None]
    print(' R+6h known on %d of %d; close6 (1 - R6/R0): %s; kill-rule clause 1 (median close6 < 0.5 => wrong): %s' % (
        len(k6), len(eps), ' '.join('%+.2f' % x for x in sorted(k6)) or '-',
        'median %.2f -> %s' % (pct(k6, .5), 'would fire' if pct(k6, .5) < 0.5 else 'does not fire') if k6 else 'not computable'))
    print(' independent groups: G0 %d, G24 %d; with a live ref only: G0 %d, G24 %d; the kill rule needs 10' % (
        groups(eps, False), groups(eps, True), groups([e for e in eps if not e['frozen']], False), groups([e for e in eps if not e['frozen']], True)))

# ---- descriptive add-on (no threshold): the two-minute step rows, where they exist (12-29 19Z on), around each end ----
print('\nFINE TIMING of the ending interval (panel.frames(fine=True, steps=True); a `pv` row is the book AFTER a trade with the book of the tick before in pv; none before 12-29 19Z)')
for name in ('a', 'f'):
    for e in results[name]:
        if e['end_t'] is None or e['end_t'] < 1798570800:
            continue
        recs = built[e['mid']][0]
        i1 = max(i for i, r in enumerate(recs) if r['ts'] < e['end_t'])
        t_lo = recs[i1]['ts']
        print(' config %s %s start %s, 30-min frames %s -> %s:' % (name, e['rung'], iso(e['t']), iso(t_lo), iso(e['end_t'])))
        seen = 0
        for fr, src in panel.frames(Path('data'), start=t_lo, end=e['end_t'], fine=True, steps=True, with_source=True):
            for m in fr['markets']:
                if m['id'] == e['mid'] and (m.get('pv') or src == 'fine'):
                    seen += 1
                    pv = m.get('pv')
                    print('   %s %s book %s/%s vol %.2f%s' % (iso(fr['ts']), src, m.get('yb'), m.get('ya'), m.get('vol') or 0.0,
                          '  pv: prev tick %s vol %.2f book %s/%s last %s -> step %.2f contracts' % (iso(pv[0]), pv[1], pv[2], pv[3], pv[6], (m.get('vol') or 0.0) - pv[1]) if pv else ''))
        if not seen:
            print('   no two-minute row for this market in the interval (the book moved between two 30-minute frames with no trade row)')
