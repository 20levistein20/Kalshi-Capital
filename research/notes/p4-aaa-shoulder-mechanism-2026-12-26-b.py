"""Part B: how the ladder-centre error against the print shrinks with horizon, and a naive print-history forecast.
Read-only. python3 -I research/notes/p4-aaa-shoulder-mechanism-2026-12-26-b.py from repo root."""
import sys, os, statistics as st, math, datetime as dt
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), 'scripts'))
from engine import panel
import cell
DATA = 'data'; SER = ('KXAAAGASD', 'KXDIESELD')
res = cell.binary(panel.outcomes(DATA)); pr = panel.prints(DATA)
def D(ev): return dt.datetime.strptime(ev.split('-')[1], '%y%b%d').date()
P = {}
for ev, v in pr.items():
    if v.get('series') in SER: P[(v['series'], D(ev))] = v['v']
hs = (0.75, 1, 2, 3, 6, 9, 12, 15)
wins = {f'h{h}': (h - 0.5, h + 0.5) for h in hs}
wins['h1'] = (0.5, 1.5)
got = cell.collect(panel.history_frames(DATA), res, SER, wins)
def centre(rows):
    rg = sorted(((float(x['id'].rsplit('-', 1)[1].lstrip('T')), (x['yb'] + x['ya']) / 2) for x in rows))
    for a, b in zip(rg, rg[1:]):
        if a[1] >= 0.5 >= b[1] and a[1] != b[1]:
            return a[0] + (a[1] - 0.5) / (a[1] - b[1]) * (b[0] - a[0])
print('centre error (print - YES-mid-50% centre), cents, by hours before close; only events with a bracketing pair')
print('series | h | n | mean | sd | mean|err|')
for s in SER:
    for h in (1, 2, 3, 6, 9, 12, 15):
        e = []
        for (ss, ev), r in got[f'h{h}'].items():
            if ss != s: continue
            c = centre(r['rows']); p = P.get((s, D(ev)))
            if c is None or p is None: continue
            e.append((p - c) * 100)
        if len(e) > 3: print(s, h, len(e), f'{st.fmean(e):+.2f}', round(st.stdev(e), 2), round(st.fmean(abs(x) for x in e), 2))
# naive forecasts from prints only
for s in SER:
    days = sorted(d for (ss, d) in P if ss == s)
    e0, e1, e2 = [], [], []
    for d in days:
        p0, p1, p2, p3 = (P.get((s, d - dt.timedelta(days=k))) for k in (0, 1, 2, 3))
        if None in (p0, p1, p2): continue
        e0.append((p0 - p1) * 100)                     # random walk
        e1.append((p0 - (p1 + (p1 - p2))) * 100)        # momentum 1
        if p3 is not None: e2.append((p0 - (p1 + 0.5 * ((p1 - p2) + (p2 - p3)))) * 100)
    print(s, 'naive from prints only: RW sd', round(st.stdev(e0), 2), '| momentum-1 sd', round(st.stdev(e1), 2), '| half-mean-2-day-drift sd', round(st.stdev(e2), 2), 'n', len(e0))
# YES hit vs mid, ALL rungs at h1, by distance from centre in cents (calibration): both sides
print('\nALL rungs at the last-hour frame, by strike-minus-centre (cents), pooled both series: n, mean YES mid, hit rate')
rows = []
for (s, ev), r in got['h1'].items():
    c = centre(r['rows'])
    if c is None: continue
    for x in r['rows']:
        k = float(x['id'].rsplit('-', 1)[1].lstrip('T')); m = (x['yb'] + x['ya']) / 2
        rows.append(((k - c) * 100, m, x['pay'], s))
for lo, hi in ((-99, -1.0), (-1.0, -0.6), (-0.6, -0.3), (-0.3, -0.05), (-0.05, 0.05), (0.05, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 99)):
    b = [x for x in rows if lo <= x[0] < hi]
    if b: print(f'{lo:+.2f}..{hi:+.2f}', len(b), round(100 * st.fmean(x[1] for x in b), 1), round(100 * st.fmean(x[2] for x in b), 1))
