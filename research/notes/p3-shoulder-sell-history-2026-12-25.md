# P3: KXNATGASD shoulder NO-sell 0.5-2h before close, Kalshi history + recorded frames (2026-12-25): NOT SUPPORTED (4 of 5 pre-registered tests pass; T3 fails)

Files: `.prereg.txt` (written first), `.py`, `.out.txt` (every number below is a line of it; re-run byte-identical, sha256 6d9edfc2...). Measurement only; no bot, no seat.

**Rule (pre-registered):** KXNATGASD, YES mid in [10c,50c) two-sided, spread <= 5c, the frame nearest 1h before close (0.5-2h window), buy NO at the ask, fee ceil(0.07*C*P*(1-P)), hold. Unit = the event (mean over its kept rungs). 31 events with a usable frame (27 candle, 4 recorded), 30 in the cell, 116 rungs, 13 YES hits.

## Headline
Net per contract **+14.09c, 90% event bootstrap [+7.69, +19.86]** (30 events, 10,000 resamples, seed 20261225). Rung-pooled +12.73c. Event-weighted YES hit rate 0.102 vs mean mid 0.271: hit-minus-mid -16.97c [-22.78, -10.61]. Net = 16.97 gross - 1.65 half-spread - 1.23 fee. Buckets: [10,25) 29 events/58 rungs/1 hit/mid 16.5c/net +12.77c; [25,50) 30/58/12/37.3c/+15.74c. Logistic YES on logit(mid): intercept -0.587, slope 2.018 [1.55, 2.99]; offset-only c = -1.257 [-2.16, -0.68].

## Pre-registered tests
| test | result | value |
|---|---|---|
| T1 first-half interval lower bound > 0 | PASS | 15 events 10-19..11-12: +10.48c [+0.86, +18.87] |
| T2 second-half interval lower bound > 0 | PASS | 15 events 11-16..12-24: +17.71c [+8.91, +25.24] |
| T3 LOO net per contract > 0 | **FAIL** | -3.59c [-3.79, -3.40]; 30/30 events, 116/116 rungs scored (all have >= 5 other two-sided rungs) |
| T4 loss share < break-even | PASS | 5 of 30 events lose = 0.1667 vs break-even 0.4442 (avg win +22.55c, avg loss -28.22c) |
| T5 natgas minus pooled placebo, lower bound > 0 | PASS | +12.67c [+4.74, +20.05] |

Verdict by the pre-declared rule: **NOT SUPPORTED** (one failed test is a failed rule). On T3: the prereg declared it uses no outcome and measures whether a rung is cheap against a normal fit to the other rungs of the same ladder; the fit inherits the ladder's width, so it sits at about -(half-spread + fee). It did: -3.59c. On the same rungs the realised net is +14.09c, (NO outcome - fit P(NO)) +17.68c, (NO outcome - market (1-mid)) +16.97c. T3 is not softened; it says the single-rung relative value is nil, and the edge, if any, is in the whole ladder's width.

## Detail
- Worst events: 26NOV05 -40.31c (3 rungs, 2 YES), 26NOV12 -36.76c (5 rungs, 3 YES), 26NOV23 -28.16c (6 rungs, 3 YES). Worst three mean -35.08c. Losing events 5 (also 26OCT28 -8.92c, 26DEC15 -26.94c).
- Source split: recorded-frame events 4, +25.49c (n < 5, no interval); candle-frame events 26, +12.34c [+4.97, +18.93].
- Weekday (descriptive): Mon 9 events +15.29c; Tue 6 +16.30c; Wed 6 +17.84c; Thu 9 +8.92c. No Friday or weekend events in the set.
- Reconciliation: calibration.py's own cells reproduce the lead's counts (10-25: 30 events/60 rungs/1 hit; 25-50: 31/59/12). Its event-weighted NO net is +12.74c and +16.09c; the lead quoted +12.1c and +13.6c (probably per-observation means; not printed, not checked). My event-frame rule with no spread filter gives the same counts and nets; the 5c cap drops 3 rungs (2 in 10-25, 1 in 25-50) and 1 event (31 to 30; 119 to 116 rungs).
- Executability: of 119 two-sided rungs with mid in [10,50) 97.5% have spread <= 5c (98.3% <= 10c), median spread 4.0c, mean 3.48c. NO ask exists for every two-sided rung; 154 of 1158 one-sided settled rungs in the chosen frames have a YES ask in [10c,50c] and no YES bid (no NO ask: not tradable, and absent from the sample). Recorded frames: 15 kept rungs, displayed NO-ask size median 500, min 0, max 501; 14 of 15 have 50% of displayed >= the sized contracts. Candle frames: depth unknown.
- Sizing ($150 NO cost per event, split by rung): 205 contracts per event (187-240); cost+fees $151.19 mean, $152.76 max = worst-case event loss; largest single rung $76.38 (limit per market $474). Event P&L mean +$29.81 (+0.60% of a $5,000 Rookie, +0.031% of $94,800), worst -$93.95 (-1.88%, -0.099%), 5th percentile -$75.83 (-1.52%, -0.080%); event-sum +$894.28; 7 of 30 events negative. Budget at which the worst-case event loss is $470: $462.

## Control (same rule, spread <= 5c)
| series | events in cell | rungs | net c [90%] | hit - mid | loss share |
|---|---|---|---|---|---|
| KXBRENTD | 30 | 33 | +8.83 [-0.94, +17.37] | -11.12 | 0.133 |
| KXGOLDD | 32 | 35 | +2.81 [-8.88, +13.52] | -4.77 | 0.219 |
| KXSILVERD | 30 | 31 | +3.83 [-8.38, +15.10] | -5.84 | 0.200 |
| KXCOPPERD | 26 | 26 | +0.49 [-11.99, +12.55] | -3.00 | 0.231 |
| KXDIESELD | 19 | 20 | -2.51 [-18.39, +12.25] | +0.07 | 0.263 |
| KXWTI | 42 | 58 | -2.89 [-13.71, +7.26] | +0.95 | 0.333 |
| KXAAAGASD | 15 | 15 | -2.47 [-20.37, +13.30] | +0.73 | 0.200 |
Pooled placebo (194 events, all seven qualify) +1.42c [-3.15, +5.82]. Natgas is +12.67c above it [+4.74, +20.05]. Same sign but milder for Brent; metals and others near zero. The natgas effect is not the pooled placebo effect. Same-day events across series are treated as independent by the bootstrap.

## Exploratory variant (spread <= 10c; the only one)
117 rungs, headline +13.93c [+7.57, +19.67]; halves +10.48 [+0.86, +18.87] and +17.39 [+8.67, +24.86]; loss share 0.1667 vs 0.4421; LOO -3.58c; natgas minus pooled placebo (197 events) +12.24c [+4.53, +19.56]. Same 4 of 5. No change to the verdict.

## Multiple-testing count
89 statistic lines (11 reconciliation, 48 primary, 30 variant); 5 decision tests; 1 exploratory variant; no correction applied.

## Caveats
One regime (2026-10-19 to 12-24). Closing quotes only: one best bid/ask per hour, candle sizes 0, no depth. Short-tail seller: the NO seller wins 50-90c per contract and loses 10-50c on a miss; 5 losing events averaged -28c, the worst three -35c; each losing event had 1-3 YES hits among its 3-6 kept rungs (nested rungs lose together). Pyth NATGAS settlement vs the HHGAS1M perp is unchecked. Candle frames exist only for traded markets (one-sided rungs, 154 with a YES ask in range, are out). 30 independent days is low power; first-half lower bound is +0.86c. The cell was found on this same sample (the lead), so T1/T2 and the control are the only protection; a fresh forward test on recorded frames with depth is the only evidence that would count. 26 of 30 events are candle-only; the 4 recorded days were already known to the desk.
