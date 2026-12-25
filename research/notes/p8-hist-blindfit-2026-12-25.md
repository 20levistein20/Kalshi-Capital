# P8 blind history fit: ladder centre and width against the settlement print (2026-12-25)

Code: `research/notes/p8-hist-blindfit-2026-12-25.py` (run once, nothing tuned afterwards). Per-event rows: `p8-hist-blindfit-2026-12-25-events.csv`. Source: `engine.panel.history_frames / history_markets / prints` on `data/`. Frames are Kalshi hourly candles: `yb`/`ya` are the CLOSING best bid/ask of the hour ending at the frame ts (one quote an hour, dollar units 0.01-0.99, no sizes). Fit: mid = 1 - Phi((K-c)/s), least squares, scipy `least_squares` (trf) over (c, ln s), 5 starts, best SSE. z = (print - c)/s. Bootstrap: 10,000 resamples of events (percentile CI), seed 20261225. Train = event close (UTC date) before 2026-12-01, test = on/after.

If the ladder were an unbiased, calibrated forecast, mean z would be 0 and sd z 1 (mean (print-c)/c 0). Events are not independent across series (same day, shared macro shocks), so the pooled event-bootstrap CI is too narrow; the pooled tables add a day-cluster bootstrap column.


## Horizon 2h


### H=2h, split=all

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 29 | -0.26 [-0.72, +0.16] | 1.22 [0.78, 1.59] | -3.8 [-19.9, +13.3] | -0.00 | 3.8 | |
| KXSILVERD | 23 | -0.37 [-1.01, +0.22] | 1.52 [0.91, 2.04] | -14.4 [-54.8, +24.9] | -0.12 | 4.9 | |
| KXCOPPERD | 25 | +0.00 [-0.44, +0.40] | 1.13 [0.71, 1.49] | +2.9 [-10.6, +16.9] | -0.01 | 3.4 | |
| KXWTI | 33 | +0.03 [-0.34, +0.39] | 1.07 [0.77, 1.32] | +3.2 [-25.8, +32.6] | +0.06 | 2.5 | |
| KXBRENTD | 22 | +0.11 [-0.15, +0.37] | 0.65 [0.46, 0.78] | +8.2 [-8.3, +24.5] | +0.21 | 1.2 | |
| KXNATGASD | 19 | +0.10 [-0.16, +0.36] | 0.60 [0.44, 0.70] | +7.6 [-10.6, +25.9] | +0.19 | 1.1 | |
| **pooled** | 151 | -0.07 [-0.25, +0.10] | 1.10 [0.90, 1.28] | +0.4 [-9.9, +11.0] | +0.05 | 4.9 | -0.33, +0.18 |

### H=2h, split=train

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 18 | -0.17 [-0.79, +0.39] | 1.31 [0.55, 1.84] | -3.1 [-23.6, +18.1] | +0.08 | 3.8 | |
| KXSILVERD | 14 | -0.22 [-1.17, +0.53] | 1.71 [0.58, 2.42] | -9.6 [-63.7, +38.7] | +0.07 | 4.9 | |
| KXCOPPERD | 16 | +0.10 [-0.56, +0.67] | 1.29 [0.64, 1.77] | +3.6 [-13.2, +18.3] | +0.17 | 3.4 | |
| KXWTI | 20 | +0.08 [-0.40, +0.60] | 1.16 [0.78, 1.44] | +9.1 [-31.4, +50.6] | +0.05 | 2.4 | |
| KXBRENTD | 15 | +0.15 [-0.20, +0.48] | 0.70 [0.45, 0.86] | +10.6 [-12.2, +32.0] | +0.22 | 1.2 | |
| KXNATGASD | 12 | -0.10 [-0.39, +0.21] | 0.56 [0.33, 0.69] | -5.4 [-26.4, +18.2] | -0.13 | 0.9 | |
| **pooled** | 95 | -0.02 [-0.26, +0.21] | 1.17 [0.89, 1.43] | +1.5 [-12.1, +15.1] | +0.08 | 4.9 | -0.38, +0.33 |

### H=2h, split=test

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 11 | -0.42 [-1.04, +0.21] | 1.11 [0.70, 1.33] | -5.1 [-30.5, +25.4] | -0.48 | 2.1 | |
| KXSILVERD | 9 | -0.60 [-1.34, +0.18] | 1.24 [0.62, 1.54] | -21.9 [-77.9, +45.2] | -0.79 | 2.3 | |
| KXCOPPERD | 9 | -0.17 [-0.65, +0.36] | 0.81 [0.37, 1.07] | +1.7 [-19.7, +31.4] | -0.36 | 1.4 | |
| KXWTI | 13 | -0.05 [-0.59, +0.41] | 0.97 [0.39, 1.34] | -5.8 [-47.3, +28.1] | +0.18 | 2.5 | |
| KXBRENTD | 7 | +0.04 [-0.36, +0.40] | 0.57 [0.22, 0.76] | +2.9 [-15.7, +19.9] | +0.10 | 1.0 | |
| KXNATGASD | 7 | +0.44 [+0.06, +0.78] | 0.54 [0.20, 0.74] | +30.0 [+2.3, +52.8] | +0.39 | 1.1 | |
| **pooled** | 56 | -0.16 [-0.41, +0.09] | 0.96 [0.78, 1.10] | -1.5 [-17.4, +14.6] | -0.09 | 2.5 | -0.45, +0.18 |

## Horizon 4h


### H=4h, split=all

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 29 | -0.10 [-0.55, +0.35] | 1.27 [0.82, 1.61] | -1.2 [-24.9, +25.2] | -0.45 | 3.2 | |
| KXSILVERD | 28 | -0.10 [-0.61, +0.40] | 1.40 [0.85, 1.86] | -3.8 [-55.0, +48.9] | -0.26 | 4.2 | |
| KXCOPPERD | 29 | +0.12 [-0.28, +0.52] | 1.12 [0.81, 1.40] | +6.8 [-11.2, +25.3] | +0.01 | 2.9 | |
| KXWTI | 34 | -0.36 [-0.72, -0.02] | 1.07 [0.76, 1.35] | -41.9 [-92.3, +4.0] | -0.47 | 3.5 | |
| KXBRENTD | 27 | +0.03 [-0.30, +0.35] | 0.88 [0.65, 1.05] | +6.1 [-23.0, +35.4] | +0.14 | 1.6 | |
| KXNATGASD | 19 | +0.22 [-0.01, +0.45] | 0.53 [0.33, 0.67] | +33.4 [-2.1, +67.6] | +0.24 | 1.1 | |
| **pooled** | 166 | -0.06 [-0.23, +0.10] | 1.11 [0.95, 1.26] | -3.4 [-19.4, +12.1] | -0.04 | 4.2 | -0.31, +0.19 |

### H=4h, split=train

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 18 | -0.20 [-0.78, +0.42] | 1.34 [0.52, 1.83] | -7.2 [-36.4, +27.7] | -0.50 | 3.2 | |
| KXSILVERD | 17 | -0.18 [-0.91, +0.52] | 1.53 [0.55, 2.16] | -12.1 [-78.0, +58.4] | -0.33 | 4.2 | |
| KXCOPPERD | 18 | -0.01 [-0.58, +0.53] | 1.24 [0.82, 1.57] | +0.5 [-23.8, +25.2] | +0.00 | 2.9 | |
| KXWTI | 20 | -0.43 [-0.96, +0.07] | 1.20 [0.71, 1.59] | -53.6 [-131.0, +14.7] | -0.47 | 3.5 | |
| KXBRENTD | 16 | +0.13 [-0.32, +0.57] | 0.94 [0.60, 1.15] | +15.1 [-28.0, +58.6] | +0.09 | 1.6 | |
| KXNATGASD | 12 | +0.02 [-0.26, +0.28] | 0.50 [0.26, 0.63] | +2.8 [-37.6, +39.1] | +0.16 | 1.0 | |
| **pooled** | 101 | -0.13 [-0.36, +0.10] | 1.19 [0.95, 1.41] | -11.1 [-33.6, +10.3] | -0.12 | 4.2 | -0.50, +0.23 |

### H=4h, split=test

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 11 | +0.05 [-0.60, +0.73] | 1.18 [0.69, 1.47] | +8.4 [-30.0, +48.8] | +0.14 | 2.2 | |
| KXSILVERD | 11 | +0.02 [-0.69, +0.73] | 1.25 [0.73, 1.58] | +9.1 [-67.0, +87.3] | -0.05 | 2.1 | |
| KXCOPPERD | 11 | +0.33 [-0.18, +0.85] | 0.93 [0.44, 1.20] | +17.2 [-9.2, +44.2] | +0.28 | 2.0 | |
| KXWTI | 14 | -0.27 [-0.72, +0.18] | 0.88 [0.64, 1.03] | -25.2 [-74.1, +23.2] | -0.50 | 1.6 | |
| KXBRENTD | 11 | -0.10 [-0.58, +0.33] | 0.82 [0.41, 1.01] | -7.0 [-42.0, +25.1] | +0.17 | 1.6 | |
| KXNATGASD | 7 | +0.57 [+0.29, +0.83] | 0.40 [0.19, 0.51] | +85.9 [+42.6, +129.1] | +0.55 | 1.1 | |
| **pooled** | 65 | +0.05 [-0.19, +0.29] | 0.97 [0.81, 1.11] | +8.5 [-13.2, +30.1] | +0.14 | 2.2 | -0.27, +0.40 |

## Horizon 24h


### H=24h, split=all

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 28 | -0.19 [-0.66, +0.28] | 1.30 [1.02, 1.53] | -21.2 [-91.5, +47.5] | -0.20 | 2.6 | |
| KXSILVERD | 28 | -0.16 [-0.61, +0.27] | 1.21 [0.97, 1.37] | -36.8 [-160.5, +88.6] | -0.05 | 2.2 | |
| KXCOPPERD | 29 | -0.40 [-0.89, +0.08] | 1.36 [0.92, 1.73] | -57.3 [-130.1, +12.7] | +0.02 | 4.3 | |
| KXWTI | 34 | -0.29 [-0.74, +0.15] | 1.34 [1.01, 1.60] | -68.4 [-164.7, +24.2] | +0.09 | 3.4 | |
| KXBRENTD | 27 | -0.15 [-0.71, +0.38] | 1.47 [1.06, 1.78] | -159.1 [-445.6, +54.8] | -0.02 | 3.3 | |
| KXNATGASD | 17 | +0.37 [-0.09, +0.90] | 1.07 [0.49, 1.40] | +95.0 [-74.8, +275.6] | +0.16 | 2.9 | |
| **pooled** | 163 | -0.18 [-0.38, +0.02] | 1.31 [1.16, 1.45] | -50.9 [-112.0, +4.4] | +0.01 | 4.3 | -0.42, +0.06 |

### H=24h, split=train

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 17 | -0.32 [-0.99, +0.33] | 1.43 [1.03, 1.72] | -27.3 [-116.0, +64.6] | -0.17 | 2.6 | |
| KXSILVERD | 17 | -0.29 [-0.86, +0.28] | 1.24 [0.90, 1.46] | -55.0 [-201.5, +99.7] | -0.43 | 2.0 | |
| KXCOPPERD | 18 | -0.67 [-1.32, -0.08] | 1.38 [0.74, 1.88] | -96.3 [-186.1, -14.3] | -0.46 | 4.3 | |
| KXWTI | 20 | -0.42 [-0.95, +0.08] | 1.21 [0.84, 1.43] | -103.4 [-234.9, +17.5] | +0.06 | 2.7 | |
| KXBRENTD | 16 | -0.42 [-1.15, +0.24] | 1.50 [0.93, 1.83] | -298.1 [-762.8, +39.1] | -0.01 | 3.3 | |
| KXNATGASD | 12 | +0.40 [-0.03, +0.93] | 0.89 [0.37, 1.26] | +108.1 [-73.8, +295.2] | +0.21 | 2.7 | |
| **pooled** | 100 | -0.33 [-0.59, -0.08] | 1.31 [1.12, 1.48] | -86.7 [-181.1, -8.7] | -0.03 | 4.3 | -0.59, -0.06 |

### H=24h, split=test

| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z | day-cluster CI of mean z (pooled) |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 11 | +0.02 [-0.61, +0.63] | 1.10 [0.71, 1.34] | -11.7 [-119.4, +85.0] | -0.23 | 1.8 | |
| KXSILVERD | 11 | +0.04 [-0.64, +0.68] | 1.18 [0.65, 1.47] | -8.6 [-231.8, +189.3] | +0.17 | 2.2 | |
| KXCOPPERD | 11 | +0.05 [-0.65, +0.73] | 1.25 [0.66, 1.54] | +6.5 [-114.8, +117.8] | +0.31 | 2.0 | |
| KXWTI | 14 | -0.11 [-0.89, +0.65] | 1.54 [0.90, 2.00] | -18.5 [-155.0, +116.7] | +0.09 | 3.4 | |
| KXBRENTD | 11 | +0.25 [-0.53, +1.02] | 1.40 [0.85, 1.71] | +43.0 [-96.4, +185.9] | -0.05 | 2.5 | |
| KXNATGASD | 5 | +0.29 [-0.67, +1.63] | 1.54 [0.26, 2.07] | +63.6 [-260.0, +474.6] | -0.25 | 2.9 | |
| **pooled** | 63 | +0.06 [-0.26, +0.37] | 1.28 [1.06, 1.48] | +6.0 [-61.5, +73.2] | +0.16 | 3.4 | -0.37, +0.46 |

## Robustness (specified before running): pooled, excluding events with a non-nominal close or close != exp

| H | split | n | mean z [95% CI] | sd z [95% CI] | mean bp [95% CI] |
|---|---|---|---|---|---|
| 2h | train | 92 | -0.01 [-0.27, +0.22] | 1.19 [0.90, 1.46] | +1.9 [-11.9, +15.9] |
| 2h | test | 56 | -0.16 [-0.41, +0.08] | 0.96 [0.78, 1.10] | -1.5 [-17.4, +14.3] |
| 4h | train | 98 | -0.12 [-0.36, +0.11] | 1.20 [0.95, 1.42] | -9.9 [-32.6, +12.4] |
| 4h | test | 64 | +0.07 [-0.16, +0.30] | 0.97 [0.81, 1.10] | +9.6 [-12.1, +31.2] |
| 24h | train | 97 | -0.35 [-0.61, -0.09] | 1.32 [1.12, 1.50] | -92.3 [-184.6, -11.7] |
| 24h | test | 62 | +0.06 [-0.27, +0.38] | 1.29 [1.07, 1.49] | +5.8 [-60.9, +74.6] |

## Fit quality and coverage

| H | series | events with frames | fitted | rms fit error (price units 0-1) | mean usable rungs | mean actual horizon, h (frame end to close) | s at bound |
|---|---|---|---|---|---|---|---|
| 2 | KXGOLDD | 29 | 29 | 0.0124 | 5.1 | 2.02 | 0 |
| 2 | KXSILVERD | 28 | 23 | 0.0101 | 4.6 | 2.02 | 0 |
| 2 | KXCOPPERD | 29 | 25 | 0.0304 | 4.6 | 2.02 | 0 |
| 2 | KXWTI | 34 | 33 | 0.0138 | 6.1 | 2.50 | 0 |
| 2 | KXBRENTD | 27 | 22 | 0.0144 | 5.3 | 2.00 | 0 |
| 2 | KXNATGASD | 26 | 19 | 0.0263 | 19.7 | 2.00 | 0 |
| 4 | KXGOLDD | 29 | 29 | 0.0136 | 8.2 | 4.02 | 0 |
| 4 | KXSILVERD | 28 | 28 | 0.0141 | 7.0 | 4.02 | 0 |
| 4 | KXCOPPERD | 29 | 29 | 0.0255 | 7.1 | 4.02 | 0 |
| 4 | KXWTI | 34 | 34 | 0.0132 | 9.4 | 4.50 | 0 |
| 4 | KXBRENTD | 27 | 27 | 0.0140 | 7.7 | 4.00 | 0 |
| 4 | KXNATGASD | 26 | 19 | 0.0240 | 35.2 | 4.00 | 0 |
| 24 | KXGOLDD | 29 | 28 | 0.0139 | 22.4 | 24.02 | 0 |
| 24 | KXSILVERD | 28 | 28 | 0.0104 | 18.9 | 24.02 | 0 |
| 24 | KXCOPPERD | 29 | 29 | 0.0088 | 12.9 | 24.02 | 0 |
| 24 | KXWTI | 34 | 34 | 0.0152 | 16.4 | 24.50 | 0 |
| 24 | KXBRENTD | 27 | 27 | 0.0518 | 14.5 | 24.00 | 1 |
| 24 | KXNATGASD | 26 | 17 | 0.0261 | 27.7 | 24.00 | 0 |

### Events not fitted, by horizon and reason (events with frames, after de-duplication)

| H | reason | count |
|---|---|---|
| 2 | event has <4 usable rungs in the frame (frame holds none) | 1 |
| 2 | event has <4 usable rungs in the frame (frame holds some) | 21 |
| 4 | event has <4 usable rungs in the frame (frame holds some) | 7 |
| 24 | event has <4 usable rungs in the frame (frame holds none) | 2 |
| 24 | event has <4 usable rungs in the frame (frame holds some) | 8 |

## Data audit (counts from the code)

- history markets (all series): 27713
- events in the six series: 411
- frames (hourly), first/last: 1351, 2026-10-23 22:00 / 2026-12-19 04:00
- frame ts not on the hour: 0
- yb/ya min, max (units: dollars of a $1 payout): 0.01, 0.99
- (series, close) groups with >1 event id: {'KXWTI 2026-11-03 19:30': ['K:KXWTI-26NOV03', 'K:KXWTI-26NOV0314']}
- events with several prints among rungs: 0
- events with a close that differs between rungs: 0
- events with a rung whose close != exp: ['K:KXCOPPERD-26NOV2614', 'K:KXWTI-26NOV03']
- events whose close time-of-day is not the series' nominal one: [('K:KXCOPPERD-26NOV2614', '19:30'), ('K:KXGOLDD-26NOV2614', '19:30'), ('K:KXSILVERD-26NOV2614', '19:30'), ('K:KXWTI-26DEC1818', '23:30')]
- events with no print: []
- print source: {'history': 411}
- rung strike types (all events): {'greater': 18331}
- rungs checked res vs (print > floor); mismatches; print == floor ties: 18331; 0; 53
- settle ts minus close, minutes (min, median, max) over events: 60, 71, 4331
- events with any candle frame: 174 of 411
- earliest close of an event with frames: 2026-10-29 21:00
- fits: 480
- fits with s at optimiser bound: 1
- fits where optimiser reported not-success: 0
- fits with duplicate strikes in the rung set: 0
- fits with c <= 0: 0

### Excluded as duplicates

- K:KXWTI-26NOV03: duplicate of K:KXWTI-26NOV0314 (same series and close)

## Reading (prose only; every number above is from the script; nothing was tuned after the first run)

- Pooled, 2h and 4h: mean z within about 0.2 of zero in every split (CIs include 0), sd z about 1.0 to 1.2 (CIs include 1), mean (print-c)/c within the bootstrap noise of 0 bp. A null on centre and width at these horizons.
- Pooled, 24h: sd z about 1.3 in all three splits (all CI [1.16, 1.45]; test [1.06, 1.48]), i.e. the ladder's fitted s is too narrow for the print's dispersion one day out, and it does not depend on the split. Mean z at 24h is -0.33 in train (CI excludes 0, day-cluster CI [-0.59, -0.06]) and +0.06 in test: not replicated, so not a finding.
- Per series cells (18 per split) are small (5 to 34 events) and many; the only test-split cell with a CI away from 0 is KXNATGASD (2h +0.44, 4h +0.57, n = 7), with sd z about 0.5 in every split (ladder wider than the print's dispersion; rms fit error 0.024 to 0.026 there, the worst of the fits besides copper at 2h/4h and Brent at 24h). Treat as a lead only.
- Events are cross-correlated by day (same shocks across commodities); the pooled event bootstrap is therefore too narrow, the day-cluster column is the safer pooled CI for mean z.
- Coverage: only 174 of the 411 events have candles (the venue serves them from 2026-10-29), so "train" is 2026-10-29 to 2026-11-30 and "test" is 2026-12-01 to 2026-12-18 (about 13 trading days). The test sample is 5 to 14 events per series.

## Data defects and ambiguities, and handling
1. Units: `yb`/`ya` are dollars of a $1 payout (min 0.01, max 0.99), not cents; mid in (0.03, 0.97) is in these units. Strikes and prints are in the underlying's own units (USD/oz, USD/lb, USD/bbl, USD/MMBtu).
2. Frame timing: frames are hourly, ts = END of the hour, quote = the hour's closing bid/ask. "Last frame at or before close - H" therefore sits 0 to 1h before the target: closes at :00 give an exact H (2.00/4.00/24.00 mean actual horizon), WTI closes at :30 give H + 0.5h (2.50/4.50/24.50), and the three Nov 26 half-session events (close 19:30Z, with the :30 offset) 2.5/4.5/24.5. Stated, not adjusted.
3. Events with several prints: none (every rung of every event carries the same `v`; no event lacks a print; all 411 prints come from the history file, none from `settle_values.json`). Res agrees with (print > strike) on all 18,331 rungs; 53 rungs have print == strike and all settled NO.
4. Strike types: all 18,331 rungs of the six series are 'greater' (the 'between'/'less' types exist only in KXWTIW, outside this task). The code still filters on type 'greater'.
5. Duplicate event: K:KXWTI-26NOV03 (75 rungs, opened 2026-05-06, rungs' `exp` 2026-11-04 15:00Z while `close` is 2026-11-03 19:30Z, 191 frames) and K:KXWTI-26NOV0314 (40 rungs, close = exp, 92 frames) share series, close and print 96.09. Rule fixed in code: keep the event whose rungs all have close == exp, drop the other (K:KXWTI-26NOV03). Sensitivity (dupcheck script and out file): fitting either changes z by at most 0.04 at each horizon (2h 0.06 vs 0.10, 4h 0.09 vs 0.07, 24h -0.07 vs -0.06), immaterial.
6. Closes that differ from nominal (nominal = 5pm ET metals, Brent, gas; 2:30pm ET WTI): K:KXGOLDD/SILVERD/COPPERD-26NOV2614 close 19:30Z (Thanksgiving early close; for COPPERD the rungs' `exp` is 21:00Z, so close != exp), and K:KXWTI-26DEC1818 closes 23:30Z (18:30 ET instead of 14:30 ET; close = exp, the print is its stored value). I used the market `close` field (the earlier of close and exp, so a horizon is never shortened by an assumed later close). Their frames are 4.5h/24.5h (or 2.5h) before the close. The robustness table drops them (these four events flagged): conclusions unchanged.
7. Stale / missing quotes: a rung appears in a frame only if its hour has a candle with a quote; one-sided or locked/crossed rungs (not ya > yb > 0), or mids outside (0.03, 0.97), are dropped. At 2h 22 of the events with frames (one with no rung at all in the frame) have fewer than 4 usable rungs, 7 at 4h, 10 at 24h (8 + 2 with none); the ladders are tight near the close, so the 2h sample is selected on ladder width (not on the outcome). Frames are the global last frame; no carrying back to an earlier hour.
8. Sizes are 0 in history frames and there are no perps in them; irrelevant for a mid-fit, but nothing here is executable.
9. Optimiser: 480 fits, none flagged not-success, 1 with s at the ln s bound (KXBRENTD at 24h, rms 0.0518, the worst fit); brute-force grid check (optcheck script) found no lower SSE on any of the 480. No fit has duplicate strikes or c <= 0. No trimming or winsorising of z; max |z| is shown per cell.
10. Recorded frames from 2026-12-19 on (`panel.frames`) were not used: events closing from 2026-12-19 have no history candles, and recorded frames are intra-hour snapshots (a different quote basis) as the docstring warns.
