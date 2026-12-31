"""P7 copper: day high/low of the perp ref (tape) and print prices on 2026-12-31, and the retrace from the high to the 22:00Z print."""
import sys, datetime as dt
sys.path.insert(0, '.')
from pathlib import Path
from engine import perptape, panel
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
t = perptape.stitch(D, start=U('2026-12-31 00:00'), end=U('2026-12-31 23:59'), tickers=['KXCOPPERPERP'])['KXCOPPERPERP']
hi = max(t, key=lambda r: r[4]); lo = min(t, key=lambda r: r[4])
print('tape ref day high', hi[4], Z(hi[0]), 'low', lo[4], Z(lo[0]), 'last', t[-1][4], Z(t[-1][0]))
pr = panel.perp_prints(D, U('2026-12-31 00:00'), U('2026-12-31 23:59'), ['KXCOPPERPERP'])
ph = max(pr, key=lambda p: p['px']); print('print high', ph['px'], Z(ph['ts']), 'n prints', len(pr), 'contracts', round(sum(p['n'] for p in pr)), 'notional $', round(sum(p['n'] * p['px'] for p in pr)))
x = [p for p in pr if U('2026-12-31 02:30') <= p['ts'] < U('2026-12-31 03:30')]
print('02:30-03:30 share of day contracts: %.1f%%' % (100 * sum(p['n'] for p in x) / sum(p['n'] for p in pr)))
p22 = 6.0242
print('retrace high->22:00 ref: %.2f%%; 02:27 ref 5.5295 -> 22:00 ref %.4f = +%.2f%%; 02:27 -> high +%.2f%%' % (100 * (p22 / hi[4] - 1), p22, 100 * (p22 / 5.5295 - 1), 100 * (hi[4] / 5.5295 - 1)))
