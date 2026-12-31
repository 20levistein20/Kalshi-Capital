#!/usr/bin/env python3
"""p4-d31-score-and-episode-2026-12-31.py -- desk P4 quant. PAPER, read-only, DESCRIPTIVE ONLY: no edge claim, no test, no bot.
Run from the repo root:  python3 -I research/notes/p4-d31-score-and-episode-2026-12-31.py
Part 1  scores the two readings the P4 trader froze at 04:40Z on 12-31 (gas bracket (3.335,3.340], diesel bracket (4.875,4.880]) and
        the earlier 20:20Z centres (gas 3.340, diesel median 4.879) against the D-31 prints (panel.prints, default reader: in-sample only).
Part 2  logs the 12-26..12-31 retail print changes beside the RBOB and DIESEL perp hourly closes (12:00Z candle) so the drop episode the trader
        asked for is on file; the lag fit stays dead until 3 of 5 points (2027-01-12).
Part 3  scores KXDIESELMINY-26DEC31-T4.90 against the three drifts frozen on 12-29 (p4-diesel-miny-freeze-2026-12-29.md): n_eff 1.
"""
import sys, json, pathlib, datetime
sys.path.insert(0, '.')
from engine import panel
D = pathlib.Path('data')
p = panel.prints(D)
def pr(s, d): 
    x = p.get('K:%s-26%s' % (s, d)); return x and x['v']
months = {'DEC': 12}
dates = ['DEC%02d' % i for i in range(19, 32)]
candles = json.load(open('data/cache/perp_candles.json'))['candles']
def perp(sym, day):
    t = datetime.datetime(2026, 12, day, 12, tzinfo=datetime.timezone.utc).timestamp()
    for c in candles[sym]:
        if c[0] == t: return c[4]
    return None
print('PART 1  D-31 readings scored (record, not a gate; n of 2 series x 1 day)')
g, d = pr('KXAAAGASD', 'DEC31'), pr('KXDIESELD', 'DEC31')
print('  gas print %s | frozen 04:40Z bracket (3.335, 3.340]: %s | bracket mid 3.3375 error %+.2fc | 20:20Z centre 3.340 error %+.2fc'
      % (g, 'HELD' if 3.335 < g <= 3.340 else 'MISS', (g - 3.3375) * 100, (g - 3.340) * 100))
print('  diesel print %s | frozen 04:40Z bracket (4.875, 4.880]: %s | bracket mid 4.8775 error %+.2fc | 20:20Z median 4.879 error %+.2fc'
      % (d, 'HELD' if 4.875 < d <= 4.880 else 'MISS', (d - 4.8775) * 100, (d - 4.879) * 100))
print('  kill reading (gas <= 3.335 or > 3.345, diesel > 4.890 or <= 4.865): %s'
      % ('not triggered' if 3.335 < g <= 3.345 and 4.865 < d <= 4.890 else 'TRIGGERED'))
print()
print('PART 2  retail prints vs perp hourly close (12:00Z candle), cents; descriptive')
print('  date    gas    dgas   RBOB   dRBOB(1d)  | diesel  ddsl   DSL-perp dDSL(1d)')
prev = {}
rows = []
for dt in dates:
    day = int(dt[3:]); gg, dd = pr('KXAAAGASD', dt), pr('KXDIESELD', dt)
    rb, dp = perp('KXRBOBFUTURE', day), perp('KXDIESELFUTURE', day)
    if gg is None or dd is None: print('  %s missing print' % dt); continue
    row = dict(day=day, g=gg, d=dd, rb=rb, dp=dp)
    if prev:
        row['dg'] = (gg - prev['g']) * 100; row['dd'] = (dd - prev['d']) * 100
        row['drb'] = None if rb is None or prev['rb'] is None else (rb - prev['rb']) * 100
        row['ddp'] = None if dp is None or prev['dp'] is None else (dp - prev['dp']) * 100
    f = lambda v, w=6, k='%+.2f': ('%*s' % (w, 'n/a')) if v is None else (k % v).rjust(w)
    print('  %s  %.4f %s  %s %s | %.4f %s  %s %s' % (dt, gg, f(row.get('dg')), f(rb, 6, '%.4f'), f(row.get('drb')), dd, f(row.get('dd')), f(dp, 6, '%.4f'), f(row.get('ddp'))))
    prev = row; rows.append(row)
def span(a, b, k):
    r = [x for x in rows if a <= x['day'] <= b and x.get(k) is not None]; return sum(x[k] for x in r), len(r)
print('  12-26..12-31 (changes dated 26..31): retail diesel %+.2fc (n %d) vs DIESEL perp %+.2fc (n %d); retail gas %+.2fc (n %d) vs RBOB perp %+.2fc (n %d)'
      % (*span(26, 31, 'dd'), *span(26, 31, 'ddp'), *span(26, 31, 'dg'), *span(26, 31, 'drb')))
print('  NOTE: one drop episode; no lag is fitted, no claim.')
print()
print('PART 3  KXDIESELMINY-26DEC31-T4.90 (YES iff a diesel print < 4.90 on 12-30 or 12-31)')
d30 = pr('KXDIESELD', 'DEC30'); d31 = d
yes = d30 < 4.90 or d31 < 4.90
print('  D30 %s D31 %s -> resolves %s (12-30 alone would have been NO: %s; the touch came on the 12-31 print, -%.2fc on D30)' % (d30, d31, 'YES' if yes else 'NO', d30 >= 4.90, (d30 - d31) * 100))
fr = {'A ladder-implied (-0.77c)': 0.601, 'B zero drift': 0.396, 'C last-10 mean (-1.66c)': 0.814, 'market bid/ask mid 12-29 (0.76/0.84)': 0.80}
for k, v in fr.items(): print('  %-40s P(YES) %.3f  Brier %.3f  (NO bought at 0.24 returned %+.2f per contract)' % (k, v, (1 - v) ** 2 if yes else v ** 2, -0.24 if yes else 0.76))
print('  n_eff 1: the touch rule that was frozen (a 12-30 print under 4.90 against 7.5% would kill drift A) did NOT fire; drifts A and B were too small for the realised -2.68c on 12-31 (the perp had fallen); C was right.')
