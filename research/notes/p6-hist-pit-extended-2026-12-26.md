# P6: gold/silver ladder width, centre and bias on the full history (67 closes per metal), 2026-12-26

Quant P6, bell E (claim quant:P6:2026122615). Re-run of the pre-registered 12-25 study (`p6-hist-pit-2026-12-25.prereg.txt`) after Kalshi's candle backfill reached 2026-08-24: 67 gold and 67 silver daily closes, 17 + 17 weekly, instead of 29 + 29 and 8 + 8.

- Script `research/notes/code/p6_hist_pit_v2.py` (the 12-25 script plus two empty-`min`/`max` guards; nothing else) -> `research/notes/p6_hist_pit_v2.out.txt`. Placebo `research/notes/code/p6_hist_pit_placebo.py` (WTI, Brent, copper, natgas daily) -> `research/notes/p6_hist_pit_placebo.out.txt`. Both deterministic, read only.
- Caveats carried: hourly CLOSING quotes, sizes 0, no perps, taker fill at the touch assumed, 24.6% of two-sided records repeat the prior hour.

| result | 12-25 (29 closes) | 12-26 (67 closes) |
|---|---|---|
| std z, daily pooled, 2 / 4 / 8 / 24 h | 1.26 / 1.31 / 1.03 / 1.25 (gold-silver mix) | 1.09 / 1.14 / 0.96 / 1.29 |
| gold daily std z, 2 h | 1.26 | 1.16 [0.98, 1.43] |
| silver daily std z, 2 h | 1.31 | 1.00 [0.84, 1.24] |
| cells reaching the bar (t >= 3.47) | 0 of 96 | 0 of 96 (largest abs t 1.94) |
| LOO taker entries, daily 2 h, 5c margin | 0-2 per cell | 25 entries / 15 clusters, -4.35c, t -0.62 |

Reading: the width lead was a 29-close draw; at 2-8 h the ladders' width is right to within the 95% interval (about +-0.15). Residue, unproven: at 8 h and 24 h the metals ladder centre sits 25 / 44 bp above the print (mean z -0.20 / -0.27, t -1.8, same sign in both halves, gold and silver correlated +0.9 so one series); WTI, Brent, copper and natgas do not show it (mean z -0.03 to +0.32), so it is not a fit artefact, but 66 closes and 24 looked-at cells do not make an edge, and the implied trade (NO at 8-24 h) nets about +1c before knowing depth.

Forward test and kill condition: LADDERFAIR-616.
