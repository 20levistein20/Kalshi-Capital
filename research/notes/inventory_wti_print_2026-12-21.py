"""WTI perp (KXWTIFUTURE) hourly candle containing the EIA crude print (Wed 15:30Z) vs the signed consensus error. Read-only; python3 -I <this> <repo>
Surprises (actual - expected, million bbl) from newsquawk headlines (see inventory_crude_surprise_2026-12-21.py): wk Nov27 +3.688, wk Dec4 +1.062, wk Dec11 -2.974.
Prints with n=3 are a plausibility check, NOT a test. Candles start 2026-11-23, so no earlier print is in the ledger."""
import json, sys, math, datetime as dt
d = json.load(open(sys.argv[1] + '/data/cache/perp_candles.json'))
by = {dt.datetime.fromtimestamp(r[0], dt.timezone.utc): r for r in d['candles']['KXWTIFUTURE']}
for day, s in (('2026-12-02', 3.688), ('2026-12-09', 1.062), ('2026-12-16', -2.974)):
    y, m, dd = map(int, day.split('-'))
    out = []
    for h in (14, 15, 16):
        r = by.get(dt.datetime(y, m, dd, h, tzinfo=dt.timezone.utc))
        out.append('%02dZ ret %+.3f%%' % (h, 100 * math.log(r[4] / r[1])) if r else '%02dZ none' % h)
    print(day, 'surprise %+.2f' % s, ' | '.join(out))
print('round-trip paper cost at 12 bps per fill = 24 bps = 0.24%')
