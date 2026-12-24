# P4: AAA series through 12-24, D24 closing-ladder score, 12-28 marks (2026-12-24, MEASUREMENT, NO EDGE CLAIMED)

A new folder because `p4-aaa-history-2026-12-24/` (series through 12-23) already exists; neither it nor the 12-22 folder was changed. Scripts: `build_series.py`, `momentum_stats.py`, `score_and_marks.py`; each has its `.out.txt`. No connector calls; inputs are the committed CSVs, `data/meta/settled.json` and `data/snaps`.

## 1. Series
Gas and diesel: 59 days each, 10-27..12-24. 12-24 prints: **gas (3.350, 3.355]** (-0.50c on bin mids), **diesel (4.985, 4.990]** (-1.50c). 12-22 and 12-23 match `settled.json`.

## 2. Momentum (12-22 estimators)
| | gas 12-22 (n=50 changes) | gas 12-24 (n=58) | gas 11-01..12-24 (n=53) | diesel 12-22 (n=50) | diesel 12-24 (n=58) | diesel 11-01..12-24 (n=53) |
|---|---|---|---|---|---|---|
| up days > +0.25c | 3 | 5 | 5 | 0 | 0 | 0 |
| lag-1 autocorr of daily change | +0.53 | +0.59 | +0.59 | -0.12 | +0.04 | -0.09 |
| 1-day mean / sd, c | -1.66 / 1.21 | -1.57 / 1.22 | -1.55 / 1.27 | -2.56 / 1.10 | -2.35 / 1.16 | -2.48 / 1.12 |
| 7-day mean / sd, c | -12.01 / 5.94 | -11.55 / 5.92 | -11.41 / 6.20 | -18.17 / 2.74 | -17.21 / 3.92 | -18.17 / 2.69 |
| latest 7-day change, c | -7.25 | -1.75 | -1.75 | -22.00 | -16.00 | -16.00 |

sd is population sd. 7-day windows overlap (n=52 at 12-24, about 8 independent blocks); 0 of them are positive for either fuel. The 59-day columns add 5 late-October days, which moves diesel autocorrelation and 7-day sd; compare with the 11-01 column for like with like. All of it is **one falling regime**.

## 3. Closing daily ladder, D22..D24
D24 frame: 04:30:57Z, **28.0 min before the 04:59Z close**. Crossing: gas 3.3529 (+0.04c vs bin mid, in bin, mass on bin 0.900); diesel 4.9876 (+0.01c, in bin, mass 0.930).

Mean absolute error vs bin mid, c (in bin):
| method | gas, n=3 | diesel, n=3 | pooled, n=6 | D24 only, n=2 |
|---|---|---|---|---|
| D ladder crossing | 0.05 (3/3) | 0.13 (2/3) | **0.09 (5/6)** | 0.02 |
| previous print | 0.67 (0/3) | 1.17 (0/3) | 0.92 (0/6) | 1.00 |
| previous print + mean of last 5 changes | 0.98 (0/3) | 1.77 (0/3) | 1.37 (0/6) | 0.92 |

Caveats: the bin mid is uncertain by +-0.25c, so ladder errors below that are not resolved. The 6 events are 3 dates x 2 correlated fuels. Frames are 1.7 min (12-22) and 28 min (12-23, 12-24) before close. The baselines only know the previous print; the ladder has everything public up to its frame.

## 4. Pre-registered 12-28 marks against the W-28 ladder (frame 12-24 15:13:51Z; thresholds unchanged)
Gas 0.5 crossing **3.3334**; diesel **4.9284**.

| mark | ladder probability |
|---|---|
| PASSTHROUGH-405 S supported, >= 3.405 | 0.010 (upper bound) |
| S beats ladder, > 3.393 | 0.010 (upper bound) |
| S falsified, <= 3.380 | 0.990 (lower bound) |
| persistence P 3.295: print above / at or below | >= 0.980 / <= 0.020 |
| diesel <= 4.90 (supports persistence) | 0.060 |
| diesel > 4.95 (falsifies) | 0.100 |
| diesel > 4.9488 (P4-05 midpoint) | 0.109 |

Method: rung mids, linear in strike; a one-sided rung uses its single quote. Above 3.36 the gas rungs are ask-only at 0.01-0.02, hence the bounds. 3.295 is below the lowest rung in range (3.30, bid 0.98). Spreads are ignored; the 4.92 rung is 0.70/0.80. These are market prices, not my forecast, and tail prices are coarse.

| change, c | gas | diesel |
|---|---|---|
| realised 7-day, 12-17..12-24 | -1.75 | -16.00 |
| W-28 implied 7-day, 12-21 print to 12-28 | -0.91 | -9.41 |
| realised part, 12-21..12-24 | +1.00 | -3.50 |
| implied remaining, 12-24..12-28 | -1.91 | -5.91 |
| sample 4-day changes (n=55, overlapping), mean / sd | -6.43 / 3.77 | -9.68 / 2.75 |
| 4-day windows at or above implied remaining | 8 of 55 | 6 of 55 |
| 7-day windows at or above implied 7-day (n=52) | 0 | 4 |

Both W-28 ladders price a slower fall than the sample average. 12-28 is one weekly date (n=1 per fuel, correlated), so no verdict from it can be significant.
