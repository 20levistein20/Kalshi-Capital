"""STORAGE-306: what does a taker pay on the nearest-the-money rung of the HH ladders, from the recorded frames? (read-only; python3 -I from the repo root)
For every frame and every KXNATGASD / KXNATGASW / KXNATGASMON event with >= 6 h to its close: the two-sided rung whose mid is closest to 0.50
(mid in [0.35,0.65]); report spread, ask size and the exact taker fee from engine/fees.fee for 100 contracts at the ask."""
import json, gzip, glob, sys, statistics as st, collections, datetime as dt
sys.path.insert(0, '.')
from engine import fees
UTC = dt.timezone.utc
res = collections.defaultdict(list)
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt')); ts = d['ts']
    evs = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in ('KXNATGASD', 'KXNATGASW', 'KXNATGASMON'): evs[m['event']].append(m)
    for e, ms in evs.items():
        close = ms[0].get('close')
        if not close or close - ts < 6 * 3600: continue
        c = [m for m in ms if m.get('yb') and m.get('ya') and m['ya'] < 1 and 0.35 <= (m['yb'] + m['ya']) / 2 <= 0.65]
        if not c: continue
        m = min(c, key=lambda m: abs((m['yb'] + m['ya']) / 2 - 0.5))
        fee100 = fees.fee({}, m, m['ya'], 100)
        res[m['series']].append((m['ya'] - m['yb'], m.get('yas') or 0, m.get('ybs') or 0, fee100 / 100.0, m['ya']))
for s, v in res.items():
    sp = sorted(x[0] for x in v)
    print('%-12s n=%3d frames-events  spread median %.1fc p90 %.1fc | ask size median %.0f | bid size median %.0f | taker fee/ct at ask median %.2fc | all-in (half spread + fee) median %.2fc'
          % (s, len(v), 100*st.median(sp), 100*sp[int(0.9*(len(sp)-1))], st.median(x[1] for x in v), st.median(x[2] for x in v), 100*st.median(x[3] for x in v), 100*st.median(x[0]/2+x[3] for x in v)))
print('check: fee for 100 contracts at 0.50 =', fees.kalshi_fee(0.5, 100), 'USD (engine/fees.py docstring: 1.75)')
