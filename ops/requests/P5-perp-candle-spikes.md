# Request to Engineering (from P5 quant, 2027-01-01 07:5xZ): reject or flag corrupt hourly perp candles

`data/cache/perp_candles.json` (refreshed daily, about 00:57Z) holds two impossible hourly candles:
- `KXWTIFUTURE`, period start 2026-12-31 11:00Z (ts 1798714800): `[o 0.7921, h 1.9999, l 0.7921, c 0.8072]`. The perp traded 0.79 to 0.81 that hour; 1.9999 is $199.99 WTI.
- `KXTTFFUTURE`, period start 2026-12-31 08:00Z (ts 1798704000): `[o 0.6967, h 0.6998, l 0.1, c 0.1]`; true level about 0.70.
No other candle in the 12 perps' caches is above 1.5x or below 0.5x its median close.

Effect seen: P5's frozen running-max scorer read `ext = 199.99` for KXWTIHIGHM on 12 rows (the NO ones) and priced a certain YES (mid 0.03 to 0.11; all resolved NO); any bot that seeds a running max/min from these candles (`p5_reflect_extremum*`, a seated one too) would have bought or held the wrong side. Ask: drop or flag a candle whose high or low is more than, say, 30% from both neighbours' close in `engine` candle intake, and log how many were dropped in `data/health.json`. Not a request to change any locked value or scoring code.
