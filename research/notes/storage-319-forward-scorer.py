"""STORAGE-319 forward scorer (free, no recorder change).  Scores ONLY Tuesdays whose 17:00 ET close is after 2026-12-28 (the in-sample ends with the 12-22 print).
Pre-declared in research/ideas/STORAGE-319.md: 2026-12-29 is the NGF27 expiry day and is printed apart, NOT counted; counted Tuesdays start 2027-01-05.
  A. the Tuesday print change: log(print_Tue / previous print) where previous = the print of the previous trading close (Monday daily), n, mean, sd, positives, t.
  B. the ladder cell on RECORDED frames (real displayed size): buy YES on KXNATGASD rungs with YES mid 25-75c, spread<=5c, at the newest frame 5.5-6.5 h before the close,
     net of the taker fee on a 100 lot, one bet per event (scripts/cell.py's own collect/events_of/stats).
Run: python3 -I research/notes/storage-319-forward-scorer.py   (repo root).  Verdict lines at n=10 and n=20 follow the kill rule in the idea file."""
import sys, math, statistics as st, datetime as dt
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
import cell as C
from engine import panel
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York'); DATA = 'data'
START = dt.date(2027, 1, 5); EXPIRY = dt.date(2026, 12, 29)
pr = panel.prints(DATA); rows = {}
for e, v in pr.items():
    if v['series'] in ('KXNATGASD', 'KXNATGASW') and v.get('v'):
        rows[dt.datetime.fromtimestamp(v['close'], ET).date()] = v['v']
ds = sorted(rows)
tue = [(b, math.log(rows[b] / rows[a])) for a, b in zip(ds, ds[1:]) if b.weekday() == 1]
if EXPIRY in rows: print('expiry Tuesday 2026-12-29 (not counted):', [round(100 * r, 2) for d, r in tue if d == EXPIRY])
fw = [(d, r) for d, r in tue if d >= START]
n = len(fw)
print('A. forward Tuesdays counted: %d' % n)
if n:
    x = [r for _, r in fw]; m = st.mean(x); sd = st.stdev(x) if n > 2 else float('nan')
    print('   mean %+.2f%%  sd %.2f%%  positives %d/%d  t %s' % (100 * m, 100 * sd, sum(1 for r in x if r > 0), n, ('%.2f' % (m / (sd / math.sqrt(n)))) if n > 2 else 'n/a'))
    for d, r in fw: print('   ', d, '%+.2f%%' % (100 * r))
    if n >= 10:
        pos = sum(1 for r in x if r > 0)
        kill = (m < 0.008) or pos <= 6
        conf = (m >= 0.012) and pos >= 8
        print('   n>=10 rule: KILL' if kill else ('   n>=10 rule: CONFIRMED (a seat needs the Head of Research)' if conf else '   n>=10 rule: MIXED, wait for n=20'))
    if n >= 20:
        t = m / (sd / math.sqrt(n))
        print('   n>=20 rule: %s (t %.2f, bar 2.0)' % ('SURVIVES' if t >= 2.0 and m > 0 else 'KILLED FOR GOOD', t))
res = C.binary(panel.outcomes(DATA))
got = C.collect(panel.frames(DATA), res, ['KXNATGASD'], {'6h': (5.5, 6.5)})
evs = [e for e in C.events_of(got['6h'], (25, 75), 'yes', 5.0) if dt.datetime.fromtimestamp(e['close'], ET).date() >= START and dt.datetime.fromtimestamp(e['close'], ET).weekday() == 1]
print('B. recorded-frame YES 25-75c at 6h, forward Tuesdays: %d events' % len(evs))
if evs:
    s = C.stats([e['net'] for e in evs]); print('   mean %+.2fc t %s lost %d worst %+.1fc; displayed size at the ask (median per event): %s' % (s['mean'], s['t'], s['lost'], s['worst'], [int(st.median(e['sizes'])) for e in evs]))
