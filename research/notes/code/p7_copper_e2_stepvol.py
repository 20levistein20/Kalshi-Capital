"""P7 copper (e) addendum: contracts traded per 2-min fine tick across ALL copper rungs (volume-step rows: vol minus the prior-tick vol 'pv[1]'),
01:30-03:30Z 2026-12-31, next to the perp ref and the copper perp prints in the same 2-min tick."""
import sys, datetime as dt
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
tape = perptape.stitch(D, start=U('2026-12-31 00:00'), end=U('2026-12-31 06:00'), tickers=['KXCOPPERPERP'])['KXCOPPERPERP']
pr = [p for p in panel.perp_prints(D, U('2026-12-31 01:20'), U('2026-12-31 03:40'), ['KXCOPPERPERP'])]
print('tick     ref      rungs_with_trade  ladder_contracts_step   perp_prints_in_tick perp_contracts_in_tick')
prev = None; tot_pre = 0
for f, src in panel.frames(D, start=U('2026-12-31 01:30'), end=U('2026-12-31 03:30'), fine=True, steps=True, with_source=True):
    if src != 'fine': continue
    rows = [m for m in f['markets'] if 'COPPER' in m['id'] and m.get('pv')]
    step = sum(max(0.0, (m.get('vol') or 0) - (m['pv'][1] or 0)) for m in rows)
    ref = [r for r in tape if r[0] <= f['ts'] + 3][-1][4]
    a, b = (prev if prev else f['ts'] - 120), f['ts']
    ps = [p for p in pr if a < p['ts'] <= b]
    print('%s %.4f %4d %12.1f %14d %16.0f' % (Z(f['ts']), ref, len(rows), step, len(ps), sum(p['n'] for p in ps)))
    prev = f['ts']
