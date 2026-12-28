"""STORAGE-319 step 6: the HH perp (KXHHGASFUTURE hourly candles, 11-16..12-28) on Tuesdays: close of the candle ending 22:00Z Monday (or 21:00Z in EST? the print
close is 17:00 ET = 22:00Z in EST, 21:00Z in EDT; all dates here after Nov 1 are EST) to the close of the candle ending 22:00Z Tuesday, vs the Pyth print change.
Net of 12 bps per fill x2 = 24 bps (paper broker); funding NOT included.  python3 -I research/notes/storage-319-perp-tuesday.py (repo root). Read-only."""
import sys, math, statistics as st, datetime as dt
sys.path.insert(0, '.')
from engine import panel
pc = panel.perp_candles('data')
k = [x for x in pc if 'HH' in x][0]
c = pc[k]; print(k, len(c), dt.datetime.utcfromtimestamp(c[0][0]), dt.datetime.utcfromtimestamp(c[-1][0]))
close = {int(r[0]): r[4] for r in c}
pr = panel.prints('data')
prn = {}
for e, v in pr.items():
    if v['series'] in ('KXNATGASD', 'KXNATGASW'): prn[dt.datetime.utcfromtimestamp(v['close']).date()] = v['v']
rows = []
d0 = dt.date(2026, 11, 17)
d = d0
while d <= dt.date(2026, 12, 28):
    t1 = int(dt.datetime(d.year, d.month, d.day, 22, tzinfo=dt.timezone.utc).timestamp())
    prev = d - dt.timedelta(days=(3 if d.weekday() == 0 else 1))
    t0 = int(dt.datetime(prev.year, prev.month, prev.day, 22, tzinfo=dt.timezone.utc).timestamp())
    if d.weekday() < 5 and t1 in close and t0 in close:
        r = math.log(close[t1] / close[t0])
        pp = math.log(prn[d] / prn[prev]) if d in prn and prev in prn else None
        rows.append((d, r, pp))
    d += dt.timedelta(days=1)
print('weekday  n  perp mean%  perp sd%  | print mean% (same days)')
for w, nm in enumerate('Mon Tue Wed Thu Fri'.split()):
    x = [r for dd, r, p in rows if dd.weekday() == w]; y = [p for dd, r, p in rows if dd.weekday() == w and p is not None]
    print('%s %2d  %+.2f  %.2f | %s' % (nm, len(x), 100 * st.mean(x), 100 * (st.stdev(x) if len(x) > 1 else 0), ('%+.2f n%d' % (100 * st.mean(y), len(y))) if y else 'n/a'))
print('Tuesdays:', ' '.join('%s perp %+.2f%% print %s' % (dd.strftime('%m%d'), 100 * r, ('%+.2f%%' % (100 * p)) if p is not None else 'n/a') for dd, r, p in rows if dd.weekday() == 1))
tue = [r for dd, r, p in rows if dd.weekday() == 1]
print('Tuesday perp long Mon22Z->Tue22Z: mean %+.2f%% less 0.24%% = %+.2f%%, n %d, wins %d' % (100 * st.mean(tue), 100 * st.mean(tue) - 0.24, len(tue), sum(1 for r in tue if r > 0.0024)))
