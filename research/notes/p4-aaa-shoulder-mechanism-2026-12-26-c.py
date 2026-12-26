"""Part C: the lead's cell split before/after 2026-10-12 (the old candle sample) and without the 5c spread filter.
Read-only. Run from repo root: python3 -I research/notes/p4-aaa-shoulder-mechanism-2026-12-26-c.py"""
import sys, os, statistics as st, calendar, time
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), 'scripts'))
from engine import panel
import cell
DATA = 'data'; SER = ['KXAAAGASD', 'KXDIESELD']
res = cell.binary(panel.outcomes(DATA))
hist = cell.collect(panel.history_frames(DATA), res, SER, {'main': (0.5, 1.5)})['main']
print('history candle days: first', panel.history_days(DATA)[0], 'last', panel.history_days(DATA)[-1], 'n', len(panel.history_days(DATA)))
cut = calendar.timegm(time.strptime('2026-10-12', '%Y-%m-%d'))
for sp in (5.0, 8.0, 100.0):
    ev = [e for e in cell.events_of(hist, (10, 25), 'no', sp) if e['series'] in SER]
    for name, f in (('all', lambda e: True), ('before 10-12', lambda e: e['close'] < cut), ('from 10-12', lambda e: e['close'] >= cut)):
        x = [e for e in ev if f(e)]
        d = cell.pooled(x)
        print(f'spread<={sp:g}c {name:13s} events {len(x):3d} days {d["n"]:3d} net/day {d["mean"]:+.2f}c t {d["t"] if d["t"] is None else round(d["t"],2)} losing days {d["lost"]} rungs {sum(e["rungs"] for e in x)} hit {sum(e["hit"]*e["rungs"] for e in x)/max(1,sum(e["rungs"] for e in x)):.3f}')
for s in SER:
    ev = [e for e in cell.events_of(hist, (10, 25), 'no', 5.0) if e['series'] == s and e['close'] >= cut]
    d = cell.stats([e['net'] for e in ev])
    print(s, 'from 10-12 only: events', d['n'], 'mean', round(d['mean'], 2), 't', None if d['t'] is None else round(d['t'], 2), 'lost', d['lost'])
