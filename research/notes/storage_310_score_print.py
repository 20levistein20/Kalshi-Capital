"""STORAGE-310 scorer (free, score-only).  For each EIA release instant given, reads the recorded frames and prints:
  wholesale move (RBOB perp ref, ULSD perp ref, c/gal) and the move of the AAA W-ladder centre (gas: KXAAAGASW, diesel: KXDIESELW, c)
  from the last frame that ended BEFORE the print to the first frames 5+ / 35+ / 95+ minutes after it,
  and the response share b = d(centre) / d(wholesale) where |d(wholesale)| >= 1.0c.
Frame timing rule (LESSONS: quotes are fetched over the 91-121 s after the tick stamp): the 'pre' frame must be stamped at least 180 s before the print.
Target ladder = the earliest W event closing more than 2.5 days after the print (for 2026-12-23 that is KXAAAGASW/KXDIESELW-26DEC28).
Usage (repo root):  python3 -I research/notes/storage_310_score_print.py . 2026-12-23T15:30:00Z [2026-12-30T15:30:00Z ...]
A dry run on a non-print instant (mechanics only; it is NOT evidence about prints):  python3 -I research/notes/storage_310_score_print.py . 2026-12-21T18:00:00Z
Perp tape rows (2-min, last 24 h only!) are printed around the print when available: run within 24 h of the release or use the 30-min bars.
"""
import sys, runpy, io, contextlib, json, glob, gzip, math, datetime as dt, statistics as st
root = sys.argv[1]
buf = io.StringIO()
sys.argv_saved = sys.argv; sys.argv = ['x', root]
with contextlib.redirect_stdout(buf):
    G = runpy.run_path(root + '/research/notes/storage_310_ladder_facts.py')
sys.argv = sys.argv_saved
fit = G['fit']
frames = []
for f in sorted(glob.glob(root + '/data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    P = d['perps']; ev = {}
    for m in d['markets']:
        if m['series'] in ('KXAAAGASW', 'KXDIESELW') and m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None and m['ya'] >= m['yb']:
            ev.setdefault(m['event'].split(':', 1)[1], {'close': m['close'], 'series': m['series'], 'r': []})['r'].append((m['strike']['floor'], (m['yb'] + m['ya']) / 2))
    frames.append({'ts': d['ts'], 'RBOB': P['P:KXRBOBFUTURE']['ref'] * 100, 'ULSD': P['P:KXDIESELFUTURE']['ref'] * 100, 'ev': ev})
def centre(fr, series, print_ts):
    cands = sorted((v['close'], k) for k, v in fr['ev'].items() if v['series'] == series and v['close'] > print_ts + 2.5 * 86400)
    if not cands: return None, None
    k = cands[0][1]; r = fit(fr['ev'][k]['r'])
    return (r[0] * 100 if r else None), k
def first_after(ts0, lo, hi=None):
    for fr in frames:
        if fr['ts'] >= ts0 + lo and (hi is None or fr['ts'] <= ts0 + hi): return fr
    return None
rows = []
for iso in sys.argv[2:]:
    t0 = dt.datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp()
    pre = [fr for fr in frames if t0 - 3600 <= fr['ts'] <= t0 - 180]
    print('\n== print %s ==' % iso)
    if not pre: print('  NO pre-print frame in [-60 min, -3 min]: VOID (counted, not dropped)'); rows.append((iso, None)); continue
    pre = pre[-1]
    print('  pre frame %s' % dt.datetime.fromtimestamp(pre['ts'], dt.UTC).strftime('%m-%d %H:%M:%SZ'))
    res = {}
    for lab, lo, hi in (('+5m', 300, 2400), ('+35m', 2100, 4500), ('+95m', 5700, 9000)):
        po = first_after(t0, lo, hi)
        if po is None: print('  %s: no frame' % lab); continue
        line = '  %-5s frame %s' % (lab, dt.datetime.fromtimestamp(po['ts'], dt.UTC).strftime('%H:%M:%SZ'))
        for key, series, wk in (('gas', 'KXAAAGASW', 'RBOB'), ('diesel', 'KXDIESELW', 'ULSD')):
            c0, e0 = centre(pre, series, t0); c1, e1 = centre(po, series, t0)
            dW = po[wk] - pre[wk]
            if c0 is None or c1 is None or e0 != e1: line += ' | %s: centre not fitted (<4 rungs) in one of the frames' % key; continue
            dC = c1 - c0; b = dC / dW if abs(dW) >= 1.0 else None
            line += ' | %s %s: d%s %+.2fc/gal dCentre %+.2fc b=%s' % (key, e0.split('-')[-1], wk, dW, dC, ('%.2f' % b) if b is not None else 'n/a(|dW|<1c)')
            res[(key, lab)] = (dW, dC)
        print(line)
    rows.append((iso, res))
    tp = root + '/data/meta/perp_tape.json'
    try:
        tape = json.load(open(tp))
        for tk in ('KXRBOBFUTURE', 'KXDIESELFUTURE'):
            seg = [r for r in tape[tk] if t0 - 600 <= r[0] <= t0 + 2400]
            if seg:
                base = [r for r in seg if r[0] <= t0 - 120]; base = base[-1][4] if base else seg[0][4]
                print('  tape %s ref (c/gal vs the last row >=2 min before print): ' % tk + ' '.join('%+d:%+.2f' % ((r[0] - t0) // 60, (r[4] - base) * 100) for r in seg[::3]))
            else: print('  tape %s: no rows in [-10, +40] min (older than 24 h?)' % tk)
    except Exception as e:
        print('  tape unavailable: %s' % e)
print('\n== pooled response share (slope through the origin of dCentre on dWholesale, prints with |dW| >= 1.0c) ==')
for key in ('gas', 'diesel'):
    for lab in ('+5m', '+35m', '+95m'):
        pts = [r[1][(key, lab)] for r in rows if r[1] and (key, lab) in r[1] and abs(r[1][(key, lab)][0]) >= 1.0]
        if len(pts) < 1: print('  %-6s %-5s eligible prints 0' % (key, lab)); continue
        sxx = sum(w * w for w, _ in pts); b = sum(w * c for w, c in pts) / sxx
        se = math.sqrt(sum((c - b * w) ** 2 for w, c in pts) / max(1, len(pts) - 1) / sxx) if len(pts) > 1 else float('nan')
        print('  %-6s %-5s eligible prints %d  b = %.3f (se %.3f)' % (key, lab, len(pts), b, se))
print('Pre-registered reading (STORAGE-310): rejection premise holds if b(+35m) is between 0.03 and 0.40 on >= 6 eligible prints; re-open if b(+35m) < 0.03 and b(+95m) - b(+35m) > 0.10 on >= 6 eligible prints by 2027-02-12.')
