"""STORAGE-319 step 4: scripts/cell.py's own scoring rules (imported, not re-written) applied to KXNATGASD by WEEKDAY of the close.
One observation per rung at the newest history frame inside the window, net of the taker fee on a 100 lot, nested rungs = one event bet,
events of one close day = one day.  Candle quotes only (closing bid/ask of an hour, size unknown).  Read-only.
python3 -I research/notes/storage-319-tuesday-cell.py   (repo root)"""
import sys, math, statistics as st, datetime as dt
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
import cell as C
from engine import panel
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
DATA = 'data'
res = C.binary(panel.outcomes(DATA))
WIN = {'36h': (35, 37), '30h': (29, 31), '24h': (23, 25), '12h': (11, 13), '6h': (5.5, 6.5), '3h': (2.5, 3.5), '1h': (0.5, 1.5)}
got = C.collect(panel.history_frames(DATA), res, ['KXNATGASD'], WIN)
def wd(close): return dt.datetime.fromtimestamp(close, ET).weekday()
BANDS = [(25, 75), (40, 60), (10, 90)]
print('Candle quotes (hourly closing bid/ask).  YES = buy YES at the ask; NO = buy NO at 1-bid.  n = events, t on event means.  c per contract net of fee.')
for band in BANDS:
    print('\n=== band', band)
    print('window side | Tue n  mean   t   win/lose | Mon n mean t | Wed n mean t | Thu n mean t | Tue-vs-other')
    for w in WIN:
        for side in ('yes', 'no'):
            evs = C.events_of(got[w], band, side, 5.0)
            line = []
            tue = None
            for d, nm in ((1, 'Tue'), (0, 'Mon'), (2, 'Wed'), (3, 'Thu')):
                x = [e['net'] for e in evs if wd(e['close']) == d]
                s = C.stats(x)
                if d == 1: tue = x
                line.append('%s n%2d %+6.2f t%5s%s' % (nm, s['n'], s['mean'] if s['n'] else float('nan'), ('%.2f' % s['t']) if s['t'] is not None else ' n/a', (' L%d' % s['lost']) if d == 1 else ''))
            oth = [e['net'] for e in evs if wd(e['close']) in (0, 2, 3)]
            line.append('other n%d %+.2f' % (len(oth), st.fmean(oth) if oth else float('nan')))
            print('%-4s %-3s | ' % (w, side) + ' | '.join(line))
