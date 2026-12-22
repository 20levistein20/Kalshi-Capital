"""OVERREACT-816 step 1: COUNTS ONLY (no outcome is computed here). Run before the cell thresholds were frozen.
python3 -I research/notes/overreact-816-counts.py"""
import os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overreact-816-build.py'))
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
P = b.build()
print('frames %d (%s to %s); steps %d; unique prints in the six series %d' % (len(b.SN), b.iso(b.TS[0]), b.iso(b.TS[-1]), len(b.STEPS), len(P)))
print('tape %s to %s (%d rows per perp)' % (b.iso(b.TT['KXGOLDPERP'][0]), b.iso(b.TT['KXGOLDPERP'][-1]), len(b.TT['KXGOLDPERP'])))
c = collections.Counter(r['drop'] or 'ok' for r in P); print('funnel', dict(c))
ok = [r for r in P if not r['drop']]
c2 = collections.Counter()
for r in ok:
    h = r['tts'] / 3600
    if h < 40 / 60: c2['<40min'] += 1
    elif h > 24: c2['>24h'] += 1
    elif not (0.08 <= r['yp'] <= 0.92): c2['wing yp'] += 1
    else: c2['universe'] += 1
print('universe filter', dict(c2))
U_ = [r for r in ok if 40 / 60 <= r['tts'] / 3600 <= 24 and 0.08 <= r['yp'] <= 0.92]
print('universe prints %d, contracts %.0f, by series %s' % (len(U_), sum(r['n'] for r in U_), dict(collections.Counter(r['ser'] for r in U_))))
import datetime
print('by UTC date', dict(collections.Counter(b.iso(r['ts'])[:5] for r in U_)))
print('by event', dict(collections.Counter(r['ev'] for r in U_)))
for E0 in (0.5, 1.0, 1.5, 2.0, 3.0):
    for lab, f in (('concordant', lambda r: (1 if r['side'] == 'yes' else -1) * r['e'] >= E0),
                   ('discordant', lambda r: (1 if r['side'] == 'yes' else -1) * r['e'] <= -E0)):
        S = [r for r in U_ if f(r)]
        ticks = set((r['ser'], r['Tj']) for r in S); dates = set(b.iso(r['ts'])[:5] for r in S)
        print('E0 %.1fc %-10s prints %4d contracts %7.1f ticks(series,tape row) %3d dates %s by series %s' % (E0, lab, len(S), sum(r['n'] for r in S), len(ticks), sorted(dates), dict(collections.Counter(r['ser'] for r in S))))
q = [r for r in U_ if abs(r['e']) < 0.25]
print('quiet |e|<0.25c prints %d' % len(q))
