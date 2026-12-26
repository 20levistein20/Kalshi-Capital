#!/usr/bin/env python3
"""P6 quant: is each gold LOWM strike already below the lowest recorded gold perp price inside the rule window?
Read-only. Window: 1-min closes after 2026-12-09 17:20 ET (22:20Z) and before 2027-01-01 00:00 ET. Perp candles are HOURLY
(ts_end, o, h, l, c, vol); the settlement feed is Pyth Metal.Index.1OZGOLD/USD, NOT the perp, so this is a proxy."""
import sys, calendar
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel
START = calendar.timegm((2026, 12, 9, 22, 20, 0))
c = panel.perp_candles(str(ROOT / "data"))
rows = [r for r in c["GOLD"] if r[0] > START] if "GOLD" in c else [r for k, v in c.items() if "GOLD" in k and "SILVER" not in k for r in v if r[0] > START]
print("hourly candles after window start:", len(rows), "first end", rows[0][0], "last end", rows[-1][0])
lo_close = min(rows, key=lambda r: r[4]); lo_low = min(rows, key=lambda r: r[3])
print("min hourly close %.4f (ts_end %d)  min hourly low %.4f (ts_end %d)  [perp prices in $1000s]" % (lo_close[4], lo_close[0], lo_low[3], lo_low[0]))
for k in (3650, 3700, 3750, 3800):
    print("strike %d: perp min close %.1f -> %.2f%% under strike; min low -> %.2f%% under" % (k, lo_close[4]*1000, 100*(k-lo_close[4]*1000)/k, 100*(k-lo_low[3]*1000)/k))
