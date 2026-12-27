"""P3 recorder coverage of the natgas D and W ladders (2026-12-27, quant P3).

Question (stated before running): of the rungs a KXNATGASD / KXNATGASW event lists, how many does the recorder
keep on recorded frames, and does a recorded frame carry the 10-25c YES-mid rungs that P3-03's cell (D, 0.5-1.5 h)
and the W scorer cell (23.5-24.5 h) fire on?  Outcome-free: no result is read, only which quotes exist.

Reads: engine.panel.history_frames (hourly candle closes: the whole ladder as Kalshi lists it) and
engine.panel.frames(fine=True) (recorded 30-minute frames and near-close frames).  Run: python3 -I <this file>
"""
import sys, collections, statistics
sys.path.insert(0, '.')
from engine import panel

D = 'data'
SER = ('KXNATGASD', 'KXNATGASW')
WIN = {'KXNATGASD': (0.5, 1.5), 'KXNATGASW': (23.5, 24.5)}
BAND = (0.10, 0.25)


def mid(m):
    yb, ya = m.get('yb'), m.get('ya')
    if yb is None or ya is None or ya <= 0:
        return None
    return (yb + ya) / 2, ya - yb


def scan(frames, tag):
    seen = collections.defaultdict(set)      # event -> rung ids seen in any frame
    cell = collections.defaultdict(dict)     # event -> rung id -> (h) newest frame in window, in band, spread<=5c
    for f in frames:
        ts = f['ts']
        for m in f['markets']:
            s = m.get('series')
            if s not in SER or not m.get('close'):
                continue
            seen[(s, m['event'])].add(m['id'])
            h = (m['close'] - ts) / 3600.0
            lo, hi = WIN[s]
            if lo <= h <= hi:
                r = mid(m)
                if r and BAND[0] <= r[0] < BAND[1] and r[1] <= 0.05:
                    prev = cell[(s, m['event'])].get(m['id'])
                    if prev is None or h < prev:
                        cell[(s, m['event'])][m['id']] = h
    return seen, cell


hist_seen, hist_cell = scan(panel.history_frames(D), 'history')
rec_seen, rec_cell = scan(panel.frames(D, fine=True), 'recorded')

print('== rungs per event: candle history (whole listing) vs recorded frames ==')
for s in SER:
    hv = [len(v) for (ss, e), v in hist_seen.items() if ss == s]
    rv = {e: len(v) for (ss, e), v in rec_seen.items() if ss == s}
    print(f'{s}: history events {len(hv)}, rungs/event median {statistics.median(hv) if hv else None}, '
          f'min {min(hv) if hv else None}, max {max(hv) if hv else None}')
    for e, n in sorted(rv.items()):
        print(f'   recorded {e}: {n} rungs')
print()
print('== cell rungs per event (YES mid 10-25c, spread <=5c, newest frame in the cell window) ==')
for s in SER:
    hc = [len(v) for (ss, e), v in hist_cell.items() if ss == s]
    print(f'{s} window {WIN[s]} h: candle events with >=1 cell rung {sum(1 for x in hc if x)}, '
          f'rungs/event mean {statistics.mean(hc) if hc else None:.2f}' if hc else f'{s}: none')
    ev = sorted({e for (ss, e) in list(rec_seen) if ss == s})
    for e in ev:
        print(f'   recorded {e}: {len(rec_cell.get((s, e), {}))} cell rungs; ids {sorted(rec_cell.get((s, e), {}))[:4]}')
