# P4: AAA gas and diesel history extended to 58 days (10-27 .. 12-23), momentum re-run, perp overlap, and the PASSTHROUGH-405 kill rule (Quant P4, 2026-12-24, MEASUREMENT, NO EDGE CLAIMED)

All numbers below come from scripts in this directory run on 2026-12-24 (outputs saved as `*.out.txt`) or from `get_market` responses received 2026-12-24 01:10-01:12Z and transcribed to `connector_results_2026-12-24.json`. Public connector reads only (get_market); no account/perps-account tool was called; nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or the idea file was edited.

## 1. The extended series

| | gas | diesel |
|---|---|---|
| first date / last date | 2026-10-27 / 2026-12-23 | 2026-10-27 / 2026-12-23 |
| days (daily changes) | 58 (57), contiguous, asserted | 58 (57), contiguous, asserted |
| added vs the 12-22 series | +5 days before (10-27..10-31), +2 after (12-22, 12-23) | same |
| level | 4.2650 -> 3.3575 (-90.7c) | 6.3525 -> 5.0025 (-135.0c) |
| bracket width | 48 rows 0.5c, 10 rows 1-2c or exact (the 12-10..12-20 fixtures/page figures carried over) | all 58 rows 0.5c |

New brackets (lo, hi], YES iff print > strike, derived by `build_series.py` from rung results:

| date | gas | diesel |
|---|---|---|
| 10-27 | (4.260, 4.270] | (6.350, 6.355] |
| 10-28 | (4.240, 4.250] | (6.345, 6.350] |
| 10-29 | (4.225, 4.230] | (6.330, 6.335] |
| 10-30 | (4.200, 4.205] | (6.320, 6.325] |
| 10-31 | (4.180, 4.185] | (6.310, 6.315] |
| 12-22 | (3.350, 3.355] | (5.015, 5.020] |
| 12-23 | (3.355, 3.360] | (5.000, 5.005] |

(The 10-30 gas lower bound, 4.20 YES, and the 10-31 gas upper rung 4.19 NO are carried from the 12-22 run's `gas_results.json`, not re-read today; flagged in `build_series.py` output and the CSV `source` column. 10-27 gas is 1c wide: 4.26 YES and 4.27 NO, no 4.265 rung probed.)

**Limits, stated plainly.**
- **12-24 is not finalized.** `KXAAAGASD-26DEC24-3.3600` returned `status active`, empty `result`, close 12-24 04:59Z (read at 01:10Z on 12-24). Not retried; the series ends at 12-23.
- **The backward extension stopped at 10-27, by a stop rule and a connector wall, not because the data ends there.** Every probe for 10-26 (gas 4.25-4.30, diesel 6.35-6.40) and 10-25 (gas 4.30, diesel 6.35) returned HTTP 404; a first probe of 10-21, 10-14 and 10-07 (gas 4.20, 4.30, 4.40; 9 calls) was all 404; the one 10-25 call that could still tell me something (4.25) returned HTTP 429, and per the rules I stopped there with no retry. A 404 means that strike is not in that day's ladder, so it says nothing about whether the day is finalized. **Discrepancy to flag:** the 12-22 run recorded `KXAAAGASD-26OCT25-4.3000` -> result no; today the same ticker returns 404. Unexplained (I did not probe further). Nobody has a level for 10-25/10-26 yet; my guess (not data) is that the ladder on those dates sits outside 4.25-4.30, i.e. a level that was above or below that window.
- Cost: 78 get_market calls today: 54 finalized rung results (21 yes, 33 no), 1 active (12-24, no result), 22 HTTP 404, 1 HTTP 429. Every call is in the JSON.
- The gas fixture rows 12-10..12-18 carried over from the 12-22 series are still up to 1-2c wide, so any daily change that touches them carries up to +-0.5c to +-1c of rounding. 12-19/12-20 are AAA page figures quoted in CROSSTENOR-403.

## 2. Momentum statistics on the longer series (`momentum_stats_2026-12-24.py`, output `momentum_stats_2026-12-24.out.txt`)

The original script (`p4-aaa-history-2026-12-22/momentum_stats.py`, untouched) was re-run on its own 51-day inputs and reproduces the 12-22 table (gas ac1 0.53, diesel -0.12). The extended copy is the same arithmetic plus the tests requested.

**Regimes (mean daily change, c; days = changes in the window)**

| window | gas mean (sd), n | diesel mean (sd), n |
|---|---|---|
| 10-28 .. 11-30 | -2.23 (0.93), 34 | -2.12 (0.95), 34 |
| 12-01 .. 12-23 | -0.65 (1.03), 23 | -2.74 (1.38), 23 |
| full 10-28..12-23 | -1.59 (1.24), 57 | -2.37 (1.17), 57 |

Gas: a fast steady slew down (about -2.2c/day) through November, then a slow regime in December (-0.65c/day) that contains all five up days, the last two being the first consecutive up days at the end of the series. Diesel: one regime, never up, accelerating (-1.75c/day Oct28-Nov14, -2.5 Nov15-30, -2.7 in December; 12-19 -7.0c the largest).

**(a) Lag-1 autocorrelation of the daily change**

| | gas | diesel |
|---|---|---|
| full sample, n=57 changes, 56 pairs | **+0.58** | **+0.03** |
| 12-22 note on 51 days | +0.53 | -0.12 |
| 10-28..11-30 (n=34) | +0.43 | +0.45 |
| 12-01..12-23 (n=23) | +0.16 | -0.39 |
| 12-10..12-23 (n=14) | +0.48 | -0.45 |
| shuffle null, no drift (ignores the trend) p | 0.000 | 0.80 |
| drift-aware null: keep the data's own 15-day rolling-mean path, shuffle residuals (5000 sims): null mean [p5,p95] / p | +0.41 [+0.23,+0.57] / **0.044** | +0.20 [-0.03,+0.40] / 0.94 |
| detrended (minus centred 15-day mean) ac1, null mean (the detrend biases ac1 negative) / p | +0.22 vs -0.06 / 0.115 | -0.31 vs -0.08 / 0.034 |

Reading: the naive gas autocorrelation (+0.58, "p = 0.000") is mostly the regime drift (-2.2c/day then -0.65c/day): a drift-only null already gives +0.41 on average, and the excess is borderline (p 0.04 raw, 0.12 detrended; one regime change, not many independent trials). Diesel has no autocorrelation of changes in the full sample; on the within-regime detrended view it is mildly negative (-0.31, p 0.03: after a big drop the next change tends to be smaller, consistent with 12-19 -7.0c then -2.0c). Neither is an edge: the 2/sqrt(n) band is +-0.26 on the full sample and +-0.34 to +-0.53 on the sub-samples.

**(b) 7-day change distribution (cents)**

| | gas | diesel |
|---|---|---|
| overlapping windows, n | 51 (about 7-8 independent) | 51 (about 7-8 independent) |
| mean / sd (sample) | -11.74 / 5.87 | -17.24 / 3.99 |
| min, p10, p25, median, p75, p90, max | -20.00, -19.50, -17.25, -12.50, -5.88, -4.00, -1.75 | -22.50, -22.00, -19.50, -17.50, -16.25, -11.00, -6.50 |
| windows with change > 0 | **0 of 51** | **0 of 51** |
| non-overlapping blocks (offset 0 / 3 / 6): n, mean, sd | 8 / 7 / 7: -11.4 6.3; -12.0 6.1; -11.8 6.3 | 8 / 7 / 7: -16.7 4.9; -16.8 3.8; -18.1 3.4 |
| windows starting Oct27..Nov30: n, mean, sd | 35, -14.41, 4.96 | 35, -15.63, 3.70 |
| windows starting Dec 1..Dec 16: n, mean, sd | 16, -5.90, 2.48 | 16, -20.75, 1.70 |
| next-7d change on trailing-7d change, slope (n=44 overlapping) | 0.69 (12-22 note: 0.65) | 0.30 (12-22 note: 0.17) |

The 5.8c sd of the gas 7-day change quoted in the 12-22 note mixes two regimes (mean -14.4c then -5.9c); within a regime it is 5.0c (November, 35 overlapping windows, about 5 independent) and 2.5c (December, 16 windows, about 2 independent). No 7-day window in 58 days is positive for either series.

**(c) Is there an up-day regime for rockets-and-feathers? Only a thin one, in gas, and it looks like the opposite of "rockets" so far.**

| gas (n=57 changes, threshold +-0.25c) | count |
|---|---|
| up days | **5**: 12-02 +1.0, 12-03 +0.5, 12-09 +0.5, **12-22 +1.0, 12-23 +0.5** (12-10 is +0.25c on a 1c-wide fixture, not counted) |
| flat | 4 |
| down days | **48** |
| mean up move / mean down move | **+0.70c / -1.97c** (largest up +1.0c) |
| after a down day (n=48): next down / flat / up | 44 / 2 / 2: **P(down | down) = 0.92** |
| after an up day (n=4 that have a successor): next up / flat / down | 2 / 1 / 1: P(up | up) = 0.50 (n=4: no information) |
| longest run | down 35 days; up-runs of length 2, 1, 2 |

Diesel (n=57): up days **0**, flat 1, down 56, mean down move -2.41c, P(down | down) = 54/55 = 0.98. No up regime exists in diesel at all.

So: the sample has down persistence (strong, but mostly because the whole window is one downtrend, as the 12-22 note warned) and an up side of **5 days in gas, 0 in diesel**, with up moves about a third the size of down moves (+0.70c vs -1.97c, n = 5 vs 48). That is neither evidence for "rockets" (fast up) nor against it: all five up days fall in the slow December regime; I have no wholesale data for 12-02/03/09 (perp candles start 12-10), and 12-22/23 came after the RBOB perp rebounded about +15.6c over 12-15..12-21. Rockets-and-feathers is still **untestable** here; 5 up days in one wholesale episode cannot size an asymmetry. Not an edge claim.

## 3. Overlap with the wholesale perps (`perp_lag_overlap.py`, output `perp_lag_overlap.out.txt`; `data/` read only)

- `data/cache/perp_candles.json`: KXRBOBFUTURE and KXDIESELFUTURE, **221 hourly candles each, 2026-12-10 16:00Z .. 2026-12-24 00:00Z**; no candles on weekends (12-12/13, 12-19/20) nor 12-17 08-11Z. (Timestamps are candle start; I use the candle stamped 22:00Z as the day's close, forward-filled, as PASSTHROUGH-405 did.)
- `data/meta/perp_bars.json`: 196 thirty-minute bars, **2026-12-19 23:30Z .. 2026-12-24 01:00Z** (about 4 days).
- AAA daily prints overlapping the candles: **14 (12-10..12-23)**; only 10 of those days have a wholesale 22Z candle (the rest are weekend fills). Overlapping the 30-min bars: **4 (12-20..12-23)**.
- Wholesale trading-day moves in the window, RBOB (c): 12-11 -12.6, 12-14 -0.5, 12-15 -1.1, 12-16 +8.8, 12-17 +4.2, 12-18 +0.7, 12-21 +1.8, 12-22 +2.4, 12-23 -3.6 (4 of 9 are at least 3c, and they are one down shock and one up shock). Diesel perp: 12-11 -10.9, 12-14 -6.1, 12-16 +11.8, 12-17 +8.7, 12-22 +5.3, 12-23 -13.2.

**Verdict: the overlap is too short to identify a lag.** 14 daily prints, about two wholesale shocks, 9 trading-day observations per series. Evidence:
- Correlation of the daily AAA change on D with the wholesale one-day change ending D-k (RBOB perp): k=1..8: +0.48, +0.11, -0.04, +0.46, +0.76, +0.56, +0.51, +0.65 with n = 12, 11, 10, 9, 8, 7, 6, 5 and 2/sqrt(n) = 0.58 to 0.89. Only k=5 (+0.76, n=8, band 0.71) exceeds its own band, among 8 lags tried (no multiplicity adjustment), with only 6 nonzero wholesale-change days behind it. Diesel perp: -0.25 to +0.60, nothing beyond its band. The multi-day-window version rises with k (0.14 at k=1 to 0.91 at k=5 for gas, n=10 to 6, overlapping windows, effective n about a third) but it is the same single episode seen from different offsets.
- The level-margin sd metric used in PASSTHROUGH-405 (sd of AAA(D) minus W(D-k), over the same dates) reproduces the 405 finding on its own window (D = 12-17..12-21: lag 6 sd 0.91c, the lowest of lags 0-7; lag 0 1.96c, lags 2-4 6.6-7.6c), but on **D = 12-17..12-23 (7 dates)** the lag-6 sd rises to **4.84c** vs lag 0 **2.22c**, lag 1 3.32c, lag 7 4.58c: the lag-6 plateau did not survive the two new days. The lag-6 margin itself fell from 1.015 (12-21) to 0.937 (12-22) to 0.899 (12-23): the RBOB +8.8c/+4.2c rebound days (12-16/12-17) entering at lag 6 did not show up in the retail print (+1.0c, +0.5c). (An earlier-table comparison across lags on all available dates is misleading: n shrinks from 14 to 5 as k grows, so the sd falls mechanically. The same-date table is the fair one.)
- Diesel margin over D=12-17..12-23: lag-7 sd 6.04c is lowest among lags 0-7, lag 0 7.57c, lag 6 10.70c: no consistent lag.

What would identify a lag: several independent wholesale shocks with daily AAA prints behind them; the hourly candles start on 12-10, so this requires waiting (or a connector source of perp history, which is not part of the allowed reads). One shock and two data points per lag cannot.

## 4. What the longer sample changes for the PASSTHROUGH-405 kill rule (`kill_rule_arith.py`, `kill_rule_arith.out.txt`). No threshold is altered.

Thresholds stay exactly as pre-registered for the 12-28 print x: **S beats the ladder iff x > 3.393; supported iff x >= 3.405; falsified iff x <= 3.380; inconclusive between.** Rule 2 (r) and rule 3 (Monday weeklies) unchanged. The idea file was not edited.

1. **The two new prints were read after the registration and are not 12-28 outcomes.** Observed: 12-22 (3.350, 3.355] mid 3.3525 (+1.00c), 12-23 (3.355, 3.360] mid 3.3575 (+0.50c). Against the table in the idea file: S 3.3539 / 3.3654 (errors +0.14c, +0.79c; 12-23 is above the bracket), E at margin 1.014 3.3468 / 3.3530 (-0.57c, -0.45c), R 3.3424 (-1.01c, -1.51c), L's D-22 crossing 3.3524 (-0.01c), full lag-6 pass-through 3.4296 / 3.4721 (+7.7c, +11.5c, dead), the 2.3c/day "rockets" slew 3.3654 / 3.3884 (+1.3c, +3.1c). Day 1 never discriminated (as the idea said); day 2 leans to E over S, by 0.3c, inside the rounding of a 0.5c bracket. This is not scoring and adds no independent cluster: 12-22 and 12-23 sit in the same weekly cluster as 12-28.
2. **What the thresholds now ask of the retail print.** From the 12-23 mid 3.3575 and five days to 12-28: x > 3.393 needs +3.55c = 0.71c/day; x >= 3.405 needs +4.75c = 0.95c/day (0.86x the 1.11c fall speed); x <= 3.380 needs at most +2.25c = 0.45c/day; S's own 3.4229 needs +6.54c = 1.31c/day. For comparison, the largest up-day in 57 changes is +1.0c, the mean up day +0.70c (n=5), the longest up-run 2 days, and the two latest averaged +0.75c/day. S's slew cap (1.15c/day) is above every up move on record, and "supported" needs 5 straight days at nearly the largest one. This is context for how hard the supported zone is; **I assign no probability** and the up-regime sample (5 days, one episode) is too small to estimate one.
3. **Rockets rule (r).** With p22 mid 3.3525 over 6 days to 12-28: r = 0.5 at x = 3.3858, r = 1.5 at x = 3.4524; the S point 3.4229 gives r = 1.06, x = 3.393 gives 0.61, x = 3.405 gives 0.79. p22 carries about +-0.04 of r from bracket rounding. The up-speed realised so far (0.75c/day, 0.68 of the fall speed) sits in the "symmetric" band if it continued.
4. **The 12-22 note's "5.8c vs 3.5c" point is weaker than stated.** The 5.8c sd is a two-regime figure; within regime it is 5.0c (November) and 2.5c (December), and neither regime is one in which the retail print turns up. 405's 3.5c lies between them; the sample cannot say which applies to a turn. So the longer history neither confirms nor refutes "over-confident rung arithmetic"; it removes the support the 12-22 note gave that claim.
5. **The lag-6 mechanism under S is less supported than when it was registered** (section 3: lag-6 margin sd 0.91c on 5 dates -> 4.84c on 7; margin 1.015 -> 0.899). S as written is slew-limited and its target stays above retail, so S's path is mechanically unchanged; this is a statement about the evidence for its premise, not a reason to change it. If 12-28 lands >= 3.405 the lag-6 story is helped; if <= 3.380 S dies, as pre-registered.
6. **Power is unchanged.** Still 4 independent weekly clusters by Jan 18 (best sign test 1/16 = 0.0625), still one wholesale episode behind the S/E/L comparison. More history does not add clusters to a 12-28 test. It does give a base rate for the drift-persistence null: **0 of 51 seven-day windows were positive** in either series. The window ending 12-28 starts at 12-21 (3.3425), so it is positive for every x > 3.3425, which includes the whole 'falsified' band 3.3425-3.380; a positive 7-day window by itself is therefore not evidence for S.
7. **P (trailing-7d persistence rule) from the 12-22 note**, 12-28 forecast about 3.295: from the 12-23 mid 3.3575 that needs -6.25c in 5 days = -1.25c/day, against December's mean -0.65c/day (Dec 1-23, n=23) and -1.00c/day over Dec 10-21 (n=12), with the last two days +1.0 and +0.5. Persistence is not dead but is now running against the two most recent prints. Scored on 12-28 exactly as pre-registered.

## 5. Not done / open

- Back-fill before 10-27: blocked (404 on probed strikes, then one HTTP 429; stopped as instructed). If someone wants October, ladders for 10-26/10-25 may need strikes outside 4.25-4.30 (gas) and 6.35-6.40 (diesel); the 12-22 run recorded a 10-25 4.30 result that today returns 404.
- 12-24 print: finalizes after 04:59Z on 12-24; extend with `build_series.py` after adding its rungs to `connector_results_*.json`.
- Nothing here suggests a model, bot or edge. Counterparty: none identified. No look-ahead: every figure is a finalized `result` (not 12-24) or a ledger perp candle before the AAA date it is compared to (k >= 1).

## Files
`/home/claude/kalshi-capital/research/notes/p4-aaa-history-2026-12-24/`: `gas_prints.csv`, `diesel_prints.csv` (58 rows each; `source` column flags provenance), `connector_results_2026-12-24.json` (every call), `build_series.py`, `momentum_stats_2026-12-24.py` + `.out.txt`, `perp_lag_overlap.py` + `.out.txt`, `kill_rule_arith.py` + `.out.txt`, this file.
