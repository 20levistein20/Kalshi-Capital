---
id: SPREADMR-223
title: Brent-WTI perp reversion on the full candle archive with the 12-25 pre-registered rule re-run - REJECTED, the decision cell (k=2, h=8) mean is 15.0 bp on 4 day clusters and can never reach the 30 bp lower-bound bar; the family needs a 2x larger effect, not more days
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-26 bell C)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
SPREADMR-219 (12-25) left one door open: "reopen only with >= 8 day clusters (about 01-09) AND recorded prints showing non-negative maker markout". This tests the first half with all the data that exists today (permanent perp-candle archive, Brent from 11-16, WTI from 10-14) and asks whether more days could ever flip the pre-registered verdict.

## Mechanism (why the edge would exist and who is on the other side)
Brent-WTI log spread reverts to a trailing 168-bar mean (OU half-life hours to days); the payer would be flow that dislocates one leg on a roll or a thin hour. Measured gross reversion is real but small and the wall is not.

## Markets and data
KXBRENTFUTURE and KXWTIFUTURE hourly closes via `engine.panel.perp_candles('data')`, 632 joint bars 11-16..12-24. Harness `research/notes/p2_spread_wall_harness_2026_12_26.py`, output `.out.txt`, same signal, drops and grid as `p2-maker-wall-2026-12-25.prereg.txt`.

## Expected edge net of fees and spread
Gross (bp of per-leg notional), all 9 cells reported, none chosen after looking: k=2,h=8 15.0 (SE 7.2 with the G/(G-1) fix, lo80 5.9, 4 clusters); k=1,h=8 14.1 (18 clusters, lo80 8.3, both halves 13.6 / 14.3); k=1.5,h=24 31.1 (10 clusters, lo80 16.6); spike-cleaned window k=2,h=24 32.3 (7 clusters, lo80 21.1). Walls: maker both ways 20 bp, maker-in/taker-out 34, taker 48 plus spreads; maker markout measured on 12-25 is -1.6 to -11 bp at 30 min. Cluster bootstrap of the 4 observed clusters: P(lo80 >= 30 bp) = 0.000 at C = 8, 12 and 20: the mean is about 15 bp at any sample size, so the rule cannot pass by adding days.

## Kill condition (pre-declared)
Rejected now. Reopen only if a harness run shows a (k=2,h=8) mean >= 30 bp with >= 8 clusters, or the first recorded perp prints show maker markout >= 0 at 30 min. Calendar re-runs on more days are not a reason to reopen.

## Risks and failure modes
Blind replication (separate code, spec only) matches every cell to within one or two observations (n 121 vs 129 at k=1,h=8 from a different gap-margin reading) and gives the same bootstrap 0.000. An independent audit found no look-ahead; it found (a) the 11-24 22:00Z Brent bad print (-1,105 bp step) staying in the rolling window for about 9 days (fixed: clean-window grid added), (b) no small-sample correction on the day-clustered SE (fixed: G/(G-1)), (c) day-clustered SE 14-26% under a 3-day block bootstrap. The 11-16..11-23 days add no k=2 signal because the 168-bar warm-up consumes them. Early Brent bars are thin: 25 bars under 1,000 volume, 07-08Z mostly; dropping signals on them leaves the k=2,h=8 cell at 14.4 bp. Spread level is on a normalised price scale (about 850 bp).
