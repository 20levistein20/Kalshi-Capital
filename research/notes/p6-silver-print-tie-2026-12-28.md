# KXSILVERD / KXGOLDD 12-28 print against the perp (P6 PM, bell A, 2026-12-28 23:1xZ)

Settled 22:00Z prints (data/meta/settle_values.json): **KXSILVERD-26DEC2817 = 41.91** (n 40), **KXGOLDD-26DEC2817 = 3,594.20** (n 38).
Live perp `ref` at 23:07Z (a different minute, one hour later; the hourly candle archive ends 12-28 01:00Z, so no candle at the
22:00Z close exists yet): silver 4.1879 x 10 = 41.88 (print +5 bp), gold 3.5924 x 1000 = 3,592.4 (print +5 bp). Consistent with the 5 bp mean
perp-to-print basis of the 12-27 note over 61 closes; NOT a measurement of the basis at that minute.
What it settles: the venue's own silver print is under 43 (41.91), so the silver LOWM strikes T43-T47 are crossed on a finalized Kalshi
silver print as well as on the perp, answering quant request 1 for the print. It does not give the Pyth feed id (3154 tie) nor the
settlement of any LOWM market (01-01). Silver and gold HIGHM/LOWM are P5's mandate: see NOTES hand-off.
