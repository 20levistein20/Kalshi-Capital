"""P7 copper artefact check, part (c): did the other perps move with copper? 1-hour log returns 02:30->03:30Z of
2026-12-31 for all perps: from the tape (bid/ask mid, last, ref; 11 perps) and from the hourly candles (12 perps, incl. TTF).
Scale: each perp's std of 1-hour log returns of the hourly-candle closes over the prior 14 days (2026-12-17..12-31 02:00)."""
import sys, math, datetime as dt, statistics as st
sys.path.insert(0, '.')
from pathlib import Path
from engine import perptape, panel
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%m-%d %H:%M')
t0, t1 = U('2026-12-31 02:30'), U('2026-12-31 03:30')
tape = perptape.stitch(D, start=t0 - 600, end=t1 + 600)
def at(rows, t):  # last tick at or before t
    c = [r for r in rows if r[0] <= t]
    return c[-1]
cand = panel.perp_candles(D)
print('candle keys', list(cand)[:14] if isinstance(cand, dict) else type(cand))
def mid(r): return (r[1] + r[2]) / 2
res = []
print('\n== 1h log return 02:30 -> 03:30Z, tape (pct) and z vs 14-day hourly sigma (candle closes)')
print('%-16s %9s %9s %9s %9s %9s %7s' % ('perp', 'ref0', 'ref1', 'lr_ref%', 'lr_mid%', 'lr_last%', 'z_ref'))
names = sorted(set(list(tape)) | set(cand))
for k in names:
    # hourly sigma from candle closes
    rows = cand.get(k) or []
    cl = [(r[0], r[4]) for r in rows if U('2026-12-17 00:00') <= r[0] <= U('2026-12-31 02:00')]
    lr = [math.log(b[1] / a[1]) for a, b in zip(cl, cl[1:]) if b[0] - a[0] == 3600]
    sd = st.pstdev(lr) if len(lr) > 20 else float('nan')
    if k in tape and tape[k]:
        a, b = at(tape[k], t0), at(tape[k], t1)
        r_ref, r_mid, r_last = (math.log(b[4] / a[4]), math.log(mid(b) / mid(a)), math.log(b[3] / a[3]))
        print('%-16s %9.4f %9.4f %9.3f %9.3f %9.3f %7.1f   (sigma_1h=%.3f%%, n=%d; ticks %s / %s)' % (k, a[4], b[4], 100 * r_ref, 100 * r_mid, 100 * r_last, r_ref / sd if sd == sd else float('nan'), 100 * sd, len(lr), Z(a[0])[6:], Z(b[0])[6:]))
        res.append((k, r_ref))
    else:
        print('%-16s not on the tape' % k)
print('\nNOTE: the hourly candles on file end at the 01:00Z candle of 2026-12-31 (daily refresh) and TTF is on neither the tape, the frames nor the prints, so TTF has no 02:30-03:30 return here.')
