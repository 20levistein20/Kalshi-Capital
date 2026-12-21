"""Storage-release hour test on the HH perp's hourly candles (data/cache/perp_candles.json, read-only).
Compares |log return| of the hourly candle that contains the storage release with the same clock-hour on other weekdays
and with all other hours. Prints every number it uses. No look-ahead: pure description of past candles.
Usage: python3 -I research/notes/storage_release_hour.py <perp_candles.json> [TICKER YYYY-MM-DD,YYYY-MM-DD,... HOUR_UTC]
Default: KXHHGASFUTURE, Thursdays 2026-12-03,10,17 at 15:30Z (EIA gas storage 10:30 ET). WTI check: KXWTIFUTURE 2026-12-02,2026-12-09,2026-12-16 15 (EIA WPSR Wed 10:30 ET).
"""
import json, sys, math, datetime as dt, statistics as st
path = sys.argv[1]
d = json.load(open(path))
TK = sys.argv[2] if len(sys.argv) > 2 else 'KXHHGASFUTURE'
cs = d['candles'][TK]
HR = int(sys.argv[4]) if len(sys.argv) > 4 else 15
UTC = dt.timezone.utc
rows = [(dt.datetime.fromtimestamp(t, UTC), o, h, l, c, v) for t, o, h, l, c, v in cs]
print('file ts', dt.datetime.fromtimestamp(d['ts'], UTC), 'n candles', len(rows), 'first', rows[0][0], 'last', rows[-1][0])
# hourly log return open->close of each candle (the candle's own trades); skip flat zero-range candles with no vol
def ret(r): return math.log(r[4] / r[1]) if r[1] > 0 and r[4] > 0 else None
by = {r[0]: r for r in rows}
rel_days = [dt.date.fromisoformat(x) for x in (sys.argv[3].split(',') if len(sys.argv) > 3 else ['2026-12-03', '2026-12-10', '2026-12-17'])]   # release days, 15:30Z (10:30 ET)
print(TK, 'release days:', rel_days, '(Nov 25/26 skipped: Thanksgiving-week schedule not opened)')
out = []
for day in rel_days:
    t = dt.datetime(day.year, day.month, day.day, HR, tzinfo=UTC)
    r = by.get(t)
    print(day, 'candle %02d:00Z' % HR, None if r is None else (round(r[1],4), round(r[4],4), 'ret %.3f%%' % (100*ret(r)), 'range %.3f%%' % (100*math.log(r[2]/r[3])), 'vol', r[5]))
    if r: out.append(abs(ret(r)))
# baseline: same 15:00Z candle on non-release weekdays Mon-Fri, and all candles Mon-Fri 13:00-20:00Z
same, allh = [], []
for t, r in by.items():
    x = ret(r)
    if x is None: continue
    if t.weekday() < 5 and t.date() not in rel_days:
        if t.hour == HR: same.append(abs(x))
        if 13 <= t.hour <= 20: allh.append(abs(x))
def s(a): return 'n=%d mean|r| %.3f%% median %.3f%% rms %.3f%%' % (len(a), 100*st.mean(a), 100*st.median(a), 100*math.sqrt(st.mean([x*x for x in a]))) if a else 'n=0'
print('release-hour |r|      :', s(out))
print('same hour, other days :', s(same))
print('13-20Z, other days    :', s(allh))
print('ratio rms release / same-hour-other-days: %.2f' % (math.sqrt(st.mean([x*x for x in out])) / math.sqrt(st.mean([x*x for x in same]))))
# also the candle after (16:00Z) in case the release hits at the end of the first print
for day in rel_days:
    t = dt.datetime(day.year, day.month, day.day, HR + 1, tzinfo=UTC); r = by.get(t)
    print(day, 'candle %02d:00Z' % (HR + 1), None if r is None else 'ret %.3f%%' % (100*ret(r)))
