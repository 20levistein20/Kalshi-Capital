#!/usr/bin/env python3
"""P6 measurement: metals path markets (HIGHM / LOWM / HIT) whose barrier was ALREADY crossed.
Reads data/ only (latest snapshot + hourly perp candle cache).  Nothing is written.  Run: python3 -I this.py
Candle row = [ts_end, open, high, low, close, vol] in perp $ (underlying = price / cs).
A barrier is 'closed-through' when an hourly CLOSE is beyond it, 'wick-only' when only a high/low is."""
import glob, gzip, json, os, re, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
PERP = {'GOLD': ('KXGOLDPERP', 0.001), 'SILVER': ('KXSILVERPERP', 0.1),
        'PLATINUM': ('KXPLATINUMPERP', 0.001), 'PALLADIUM': ('KXPALLADIUMPERP', 0.001)}
cand = json.load(open(os.path.join(R, 'data/cache/perp_candles.json')))['candles']
snap = sorted(glob.glob(os.path.join(R, 'data/snaps/*/*.json.gz')))[-1]
d = json.load(gzip.open(snap, 'rt'))
print('snapshot', snap.split('data/')[1], 'ts', d['ts'])
for m in sorted(d['markets'], key=lambda m: m['id']):
    s = m.get('series') or ''
    mm = re.match(r'KX(GOLD|SILVER|PLATINUM|PALLADIUM)(HIGHM|LOWM|HIT)$', s)
    if not mm: continue
    metal, kind = mm.groups(); t, cs = PERP[metal]
    rows = [r for r in cand[t] if r[0] > m['open']]
    cl = [r[4] / cs for r in rows]; hi = [r[2] / cs for r in rows]; lo = [r[3] / cs for r in rows]
    st = m.get('strike') or {}; K = st.get('floor') if st.get('floor') is not None else st.get('cap')
    if K is None: continue
    up = kind == 'HIGHM' or (kind == 'HIT' and 'above' in m['title'].lower() or 'reach' in m['title'].lower())
    print(f"{m['id']:44s} K={K:<8} yb={m.get('yb')} ya={m.get('ya')} oi={m.get('oi')}"
          f"  window closes[{min(cl):.2f},{max(cl):.2f}] wicks[{min(lo):.2f},{max(hi):.2f}] n={len(rows)}  title={m['title'][:60]}")
