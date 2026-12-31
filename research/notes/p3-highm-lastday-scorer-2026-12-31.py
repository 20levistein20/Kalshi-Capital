#!/usr/bin/env python3
"""P3 forward scorer for KXNATGASHIGHM-31DEC26 (frozen 2026-12-31 08:15Z, before the window closes).
Read-only: data/meta/settled.json only. Run after 2027-01-01 05:00Z (close 04:59:59Z) once the engine has filed the
settlements.  Prediction frozen in research/notes/p3-highm-lastday-2026-12-31.md; no variant allowed.
Prints per rung: frozen prediction, settled result, whether the frozen 'no edge' call held, and the P&L a NO taker at
the frozen NO price would have had (shown only as arithmetic for the note, nothing is traded)."""
import json, math, sys
PRED = {  # rung: (frozen P(YES) band lo, hi, frozen reading)
 'T3P5': (0.97, 1.00, 'YES decided (Pyth max > 3.5, venue bid 0.99)'),
 'T3P6': (0.90, 1.00, 'YES decided (venue 0.96/0.99)'),
 'T3P7': (0.00, 0.20, 'open: venue 0.08 ask, no bid; basis estimate puts it at 10-20%'),
 'T3P8': (0.00, 0.15, 'open: venue 0.04 ask'),
 'T3P9': (0.00, 0.05, 'open: venue 0.02 ask'),
 'T4P1': (0.00, 0.05, 'open'),
}
NO_PRICE = {'T3P7': 0.92, 'T3P8': 0.96, 'T3P9': 0.98}   # frozen NO bids 12-31 08:10Z (a taker could not buy NO: no YES bid)
def fee(c, p): return math.ceil(0.07 * c * p * (1 - p) * 100) / 100
d = json.load(open('data/meta/settled.json'))
n = 0
for r, (lo, hi, why) in PRED.items():
    k = f'K:KXNATGASHIGHM-31DEC26-{r}'
    v = d.get(k)
    if v is None:
        print(f'{r}: not settled yet ({why})'); continue
    y = v[0]; n += 1
    held = lo <= y <= hi
    s = f'{r}: settled YES={y:.0f} frozen band [{lo},{hi}] -> {"held" if held else "MISSED"}'
    if r in NO_PRICE:
        p = NO_PRICE[r]; pnl = (1 - y) - p - fee(100, p) / 100
        s += f' | NO at {p:.2f}: {pnl*100:+.1f}c a contract after fee (100 lots)'
    print(s)
print(f'{n} of {len(PRED)} rungs settled; ONE event = ONE independent bet whatever the rung count.')
