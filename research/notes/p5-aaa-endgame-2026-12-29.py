"""P5 quant 2026-12-29: AAA end-of-month extremes with two readings left. Read-only on data/ (engine.panel).
Needs p5-aaa-recon-2026-12-29.daily_values.csv (written by p5-aaa-recon-2026-12-29.py, the blind subagent's
reconstruction of AAA daily values from settled KXAAAGASD / KXDIESELD ladders). Run: python3 -I <this file> from the repo root."""
import csv, sys, time
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
D = Path('research/notes/p5-aaa-recon-2026-12-29.daily_values.csv')
rows = list(csv.DictReader(open(D)))
def series(prod): return [float(r['mid']) for r in rows if r['product'] == prod]
def window_hits(v, need, days=2, lo=0, hi=None):
    n = h = 0
    for i in range(max(lo, 0), (hi or len(v)) - days):
        n += 1
        h += min(v[i + k] - v[i] for k in range(1, days + 1)) <= -need
    return h, n
g, d = series('gasoline'), series('diesel')
print('gasoline: last reading in ledger', g[-1], '| diesel', d[-1])
# 12-29 readings implied by the live ladders at 04:50Z (see note); bracket edges
G29, D29 = 3.3276, 4.9125
for name, v, lvl, strike in (('gasoline MINM 3.30', g, G29, 3.30), ('diesel MINY 4.90', d, D29, 4.90)):
    need = lvl - strike
    print(f'\n{name}: needs a reading below {strike} on 12-30 or 12-31, a fall of {need*100:.2f}c from the 12-29 level {lvl}')
    for lab, lo in (('Aug22-Dec28', 0), ('last 60d', len(v) - 61), ('Dec only', len(v) - 28), ('last 14d', len(v) - 15)):
        h, n = window_hits(v, need, 2, lo)
        print(f'  2-day windows, {lab:12s}: {h}/{n} reach the strike')
    print('  last 10 daily changes (c):', [round((v[i+1]-v[i])*100, 2) for i in range(len(v)-11, len(v)-1)])
# live quotes of the rungs
last = None
for f in panel.frames(Path('data'), start=time.time() - 4 * 3600): last = f
print('\nframe', time.strftime('%m-%d %H:%MZ', time.gmtime(last['ts'])))
for m in last['markets']:
    if m['id'] in ('K:KXAAAGASMINM-26DEC31-3.30', 'K:KXDIESELMINY-26DEC31-T4.90'):
        print(m['id'], 'yb', m.get('yb'), 'ya', m.get('ya'), 'ybs', m.get('ybs'), 'yas', m.get('yas'), 'last', m.get('last'))
