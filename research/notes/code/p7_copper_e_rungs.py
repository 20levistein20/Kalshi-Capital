"""P7 copper artefact check, part (e): when did the copper ladders (KXCOPPERD/W/MON; touch markets HIGHM/LOWM) first reprice?
Sources: the 30-min full frames and the engine's fine frames (every ~2 min; a market outside its last 3 h appears only as a
volume-step row 'pv' when it traded since the tick before, with that tick's book; engine/fine.py), 2026-12-31 02:00-05:00Z.
Run with steps=True. A rung that nobody trades produces no row, so first-trade time is a LOWER BOUND on 'first repriced'."""
import sys, json, math, datetime as dt, collections
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
tape = perptape.stitch(D, start=U('2026-12-31 00:00'), end=U('2026-12-31 06:00'), tickers=['KXCOPPERPERP'])['KXCOPPERPERP']
def ref_at(t): return [r for r in tape if r[0] <= t + 3][-1][4]
base = {}   # rung id -> (yb, ya, last) from the last full frame at or before 02:30
fr = list(panel.frames(D, start=U('2026-12-31 01:50'), end=U('2026-12-31 05:00'), fine=True, steps=True, with_source=True))
print('frames', collections.Counter(s for _, s in fr))
for f, src in fr:
    if src != 'fine' and f['ts'] <= U('2026-12-31 02:30'):
        for m in f['markets']:
            if 'COPPER' in m['id'] and m.get('yb') is not None and m.get('ya') is not None: base[m['id']] = (m.get('yb'), m.get('ya'), m.get('last'), f['ts'])
print('rungs in baseline frame (last full frame <= 02:30, %s): %d' % (Z(max(v[3] for v in base.values())), len(base)))
print('\nfull frames: ladder summary (rung strike where YES mid crosses 0.5, by series) vs perp ref')
def cross(ms):
    pts = sorted((m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in ms if m.get('yb') is not None and m.get('ya') is not None and m.get('strike'))
    for (s0, p0), (s1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return s0 + (s1 - s0) * (p0 - 0.5) / (p0 - p1)
    return None
for f, src in fr:
    if src == 'fine': continue
    out = []
    for ser in ('KXCOPPERD', 'KXCOPPERW', 'KXCOPPERMON'):
        ms = [m for m in f['markets'] if m['series'] == ser and 'T' in m['id']]
        c = cross(ms); out.append('%s median-strike %s (rungs %d, strikes %s..%s)' % (ser, ('%.3f' % c) if c else 'n/a', len(ms), min((m['strike']['floor'] for m in ms), default='-'), max((m['strike']['floor'] for m in ms), default='-')))
    hi = sorted((str((m.get('strike') or {}).get('floor') or m['id'][-6:]), m.get('yb'), m.get('ya')) for m in f['markets'] if m['series'] == 'KXCOPPERHIGHM')
    print(Z(f['ts']), 'ref %.4f' % ref_at(f['ts']), '|', ' | '.join(out)); print('     HIGHM (strike, yb, ya):', hi)
print('\nfine-frame volume-step / near-close copper rows (frame ts, rung, yes bid/ask, last, step vol, prior book bid/ask, ref):')
first = {}
for f, src in fr:
    if src != 'fine': continue
    for m in f['markets']:
        if 'COPPER' not in m['id']: continue
        b = base.get(m['id'])
        d = None if not b or m.get('yb') is None or m.get('ya') is None else ((m['yb'] + m['ya']) / 2 - (b[0] + b[1]) / 2)
        pv = m.get('pv')
        print(Z(f['ts']), m['id'][2:], 'yb', m.get('yb'), 'ya', m.get('ya'), 'last', m.get('last'), 'vol', m.get('vol'), 'pv', pv and [Z(pv[0])] + pv[1:], 'ref %.4f' % ref_at(f['ts']), 'dmid_vs_base %s' % (None if d is None else round(d, 3)))
        if d is not None and abs(d) >= 0.10 and m['id'] not in first: first[m['id']] = (f['ts'], d)
print('\nfirst fine-frame row where a rung mid is >= 10c away from its 02:2x baseline mid (time, change):')
for k, (t, d) in sorted(first.items(), key=lambda x: x[1][0]): print(Z(t), k, round(d, 3))
