# Do P5 path-rung quotes lag the underlying perp? (desk P5, 2026-12-27, run A)

Paper only. Read-only: recorded frames via `engine.panel`, the unchanged scorer (`p5-prereg-score-2026-12-31/score_extrema.py`) for candles, vol, ref age and the touched check. Script `p5-pathquote-leadlag-2026-12-27-A.py` (3 s, deterministic, re-run byte-identical), output `.out.txt`. No Kalshi tool called; nothing outside the three new files touched.

## Question and design (pre-registered, unchanged)
Does a path rung's mid keep adjusting to a perp move that happened in the previous 30-minute frame interval? Unit: a rung in three consecutive recorded frames t-1, t, t+1 (all ok, gaps 20-45 min, active, two-sided at all three). At t: mid in [0.05, 0.95], spread <= 0.08, > 24 h to close, barrier not yet crossed by the perp record (scorer's `seed`: hourly candles + tape/frame ticks; an unseedable row is dropped), 14-day hourly-candle vol with >= 100 candles. Perp `open`==1 and `ref` age <= 3 h at all three frames. x_prev, x_next = ln of the perp ref ratios; dm_prev, dm_next = mid changes. d = dP/dlnS by central difference (step 1e-3): the scorer's `reflect` (unchanged) for single-barrier rungs (HIGHM, LOWM, KXWHEN*HIT), and my own infinite-horizon martingale first-passage formula for the three two-barrier "A before B" series (KXGOLDHIT, KXSILVERHIT, KXWTIHIT; marked two-barrier). Pooled no-intercept regression `dm_next - d*x_next = beta * d*x_prev`; beta > 0 = rung lags. Cluster bootstrap by UTC day x underlying, 4000 resamples, seed 20261227, 90% percentile.

## Data actually available
- 347 recorded frames, 12-19 23:36Z to 12-27 08:41Z, none with ok != true, median gap 30.6 min (one gap of 46.6 min); 343 usable triples.
- 11,915 rung-frames of the 18 listed series entered; 605 rows survive. Main losers: not two-sided at all three frames 7,369 (most far rungs show one side), spread > 0.08 at t 2,815, not in all three frames 473, perp not open 372 (WTI/Brent/natgas/copper perps closed nights and weekend), ref stale 28. The touched and unseeded stages drop 0 rows only because crossed barriers already fail the earlier mid/two-sided tests (the check itself flags 30+ crossed rungs in the last frame).
- Used rows by series: KXGOLDHIT 206, KXGOLDHIGHM 112, KXWHENWTIHIT 84, KXSILVERHIT 78, KXWHENGOLDHIT 44, KXWTIHIGHM 36, KXBRENTLOWM 20, KXGOLDLOWM 19, KXBRENTHIGHM 6. Zero rows: copper (both), natgas (both), silver HIGHM/LOWM (ref frozen since 12-24 18:45Z), WTILOWM, KXWHENSILVERHIT, KXWTIHIT.
- By underlying: gold 381 rows (5 rungs, 8 day-clusters), WTI 120 (4 rungs, 4), silver 78 (1 rung, 5), Brent 26 (3 rungs, 2). Total 13 distinct rungs, 19 (day, underlying) clusters over 8 days (12-20 to 12-27); 41% of dm_prev are exactly 0 (tick granularity, median spread 7c).
- Median |d| 8.2 (price points per unit lnS), median |x_prev| 0.09%, median time to close 100 days (the two-barrier and KXWHEN rungs are long-dated).

## Results (beta; 90% cluster-bootstrap interval)
| cut | n | clusters | beta | gamma (dm_prev on d*x_prev) | beta/gamma |
|---|---|---|---|---|---|
| **pooled (primary)** | 605 | 19 | +0.051 [-0.008, +0.104] | +0.665 [+0.442, +0.863] | +0.076 |
| gold | 381 | 8 | +0.076 [-0.005, +0.152] | +0.673 | +0.114 |
| silver | 78 | 5 | +0.099 [-0.116, +0.134] | +0.984 | +0.100 |
| WTI | 120 | 4 | -0.021 [-0.046, +0.125] | +0.224 | -0.092 |
| Brent | 26 | 2 | -0.806 [-0.933, -0.632] (G=2, meaningless) | +0.638 | -1.263 |
| first half (to 12-23 06:03Z) | 304 | 13 | +0.017 [-0.059, +0.087] | +0.659 | +0.025 |
| second half | 301 | 9 | +0.116 [+0.064, +0.165] | +0.677 | +0.172 |
| single-barrier only | 321 | 12 | -0.022 [-0.104, +0.073] | | |
| two-barrier only | 284 | 12 | +0.094 [+0.039, +0.127] | | |

The contemporaneous check is far from 1: gamma = 0.67 pooled (0.22 for WTI, 0.98 for silver). The model delta overstates what the quotes do in a frame (stale or coarse quotes, perp not the venue's source, fixed-tick mids). Scaled by gamma the pooled beta is +0.08, still small. Economics, rows with |d*x_prev| >= 0.01 (211 rows, 15 clusters): gross sign(d*x_prev)*dm_next pooled +0.0025 [+0.0001, +0.0047] (gold +0.0013, silver +0.0069, WTI -0.0031, Brent +0.0200 on 5 rows); cost A (half spread + fee at mid, exit at the next mid) 0.040, net -0.037; cost B (in and out at the quotes) 0.081, net -0.078. First half gross +0.0036, second half +0.0007. After removing the model-implied contemporaneous move the signal P&L is -0.0002 [-0.0037, +0.0019]. No cell clears either cost; the best cell (silver) is 3.9c short of cost A on 5 clusters.

Tried: 25 intervals, all printed (beta pooled, 4 underlyings, 2 halves, 3 sensitivities; economics pooled, 4 underlyings, 2 halves under cost A and cost B, plus one residual; each beta also carried a gamma interval). The primary spec is the first line; the sensitivities were fixed in the script before the run.

## Verdict
**No edge: the pooled beta is +0.05 with a 90% interval [-0.01, +0.10] that includes 0 (it excludes 0 only in the second half and in the two-barrier subset, not in the first half), and the gross move (+0.25c per contract) is a fraction of the 4-8c cost.**

## Caveats
- Small sample: 605 rows are 13 rungs and 19 day-underlying clusters, about 8 days of one regime, 63% of rows gold and 47% two-barrier rungs (KXGOLDHIT and KXSILVERHIT are 1-year first-passage rungs whose delta is nearly a constant, S/(U-L)). Per-cut cluster counts run from 2 to 19, and a percentile bootstrap on few clusters is too narrow. The sample is too small to detect a lag of a few percent of the model delta and says nothing about natgas, copper or silver HIGHM/LOWM.
- Recorded frames are 30 minutes apart; a lag shorter than that is invisible, and one quote at each frame is not the book. Weekends, holidays and nights leave few open-perp rows (372 rung-triples dropped for a closed perp). Rows are selected on two-sidedness at t+1, which can bias dm_next toward active quotes.
- The perps are not the venue's source. Path rungs settle on Pyth one-minute closes (natgas basis to the HH perp sd 338 bp per the 12-26 note); the perp ref moves differently from the rung's index, which lowers gamma and beta alike. KXWHEN* rungs use the same tests but reflect, built for the perp, is a proxy.
- Hourly candle highs understate touches; the 3 h freshness uses the recorded ref_ts or, where missing, time since the ref last changed. Vol is trailing realised (calendar-time); the model near the money is too high at 24 h per the 12-27 calibration, which moves d, not the sign of beta.
- Re-run when the sample has 30+ days and an up-leg; nothing here is a seat for a bot.
