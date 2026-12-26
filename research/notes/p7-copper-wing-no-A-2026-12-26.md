# P7 copper wings: selling the far-OTM YES wing (buy NO as a taker, hold to settlement) on KXCOPPERD / KXCOPPERW, per independent close (2026-12-26, variant A)

Desk P7 (industrials and fundamentals), quant researcher. **Measurement only**: paper fund, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched, no Kalshi tool called, no git command run.
Script: `research/notes/code/p7_copper_wing_no_A.py` (read-only, numpy + scipy; reads `data/` only through `engine.panel` and `engine.fees`). Output: `research/notes/p7_copper_wing_no_A.out.txt`.
Two consecutive runs `cmp`-identical (and a third with `PYTHONHASHSEED=7` gives the same hash); **sha256 of the output `d621a0eea051cacf988e097c695003bf7f782cf2a7e95c5a57564c963ac05f98`**.
Every number below is pasted from that output by program (tables are extracted, not retyped); prose figures are quoted from them. Arithmetic of mine is marked `(arithmetic)`.
Follows `research/notes/p7-hist-pit-copper-2026-12-25.md`, which did not test a wings/tails entry.

## 0. Answer in four lines

- **Question**: does buying NO on the far-OTM YES wing of the copper ladders earn a positive net P&L per contract after the taker fee, per independent close? **Primary cell (24 h before the close, daily + weekly pooled): 38 closes, 95 rungs, 4 YES hits (2 closes, both weekly), mean net +0.28c per contract, SE 3.13c, t = +0.1; 2 losing closes. Fund-rule verdict: `no edge` (n >= 10, |t| < 1) - meaning the data cannot tell the edge from zero (95% CI -6.1 .. +6.6c), not that the edge has been shown to be absent.**
- **The calibration-table premise ("0 hits, +2.4c") is a DAILY-only fact.** The daily wing at 24 h has 27 closes, 68 rungs, 0 hits, +4.92c, `unproven` (27 < 30 closes, no losing close). The weekly wing at 24 h has 11 closes, 27 rungs, 4 hits in 2 closes (-95.8c and -61.7c cluster means) and a mean of -11.1c. Pooling them (as pre-registered) moves the answer from "+4.9c, never lost" to "about zero, lost twice".
- **How much it is worth if it is a pure daily story**: the fee wall is small (0.33c of a ~4.8c gross win, 6.7%), the problem is the other side: one YES hit costs about 95.5c = 21.6 average wins. Break-even YES hit rate is 4.66% (primary) and 3.69% at 8 h; the 95% upper bounds on the hit rate (9.4% by rungs, 15.7% by closes in the primary cell) are above it.
- **Nothing here is a `candidate`**: no cell has t >= 3.34 together with a losing close. The cells with t = +5.5 to +41 are the zero-loss cells, whose t is an artefact of having no variance from losses (a cell without a loss is `unproven`, never a candidate).

## 1. Design (pre-registered, fixed before any result was seen; nothing tuned afterwards)

- Series KXCOPPERD and KXCOPPERW. Sample = Kalshi's own history hourly candle frames (`panel.history_frames`) plus the fund's recorded frames from 2026-12-19 (`panel.frames`) for the events that are not in the history (disjoint: 0 overlapping records). Outcomes: `panel.outcomes`.
- Cluster = one close timestamp (the daily and the weekly sharing a close are ONE cluster; strikes of a close are ONE bet). Only one shared close exists in the sample (2026-12-24 18:45Z, recorded).
- Horizons H = 24 h, 8 h, 2 h: the last frame with ts <= close - H, no more than 90 minutes older than that instant (asserted: no look-ahead), else the event has no observation at H.
- Candidate rungs in that frame: two-sided quote (yb and ya present, ya >= yb), YES bid >= 0.02, YES mid <= 0.10.
- Entry: buy 1 NO at the taker NO ask = 1 - YES bid (YES/NO bid-ladder convention; the recorded frames' `na` field equals 1 - yb on every candidate, 0 mismatches), hold to settlement. Net cents per contract = 100 x (NO payout - NO ask) - fee, fee = `engine.fees.kalshi_fee(p, 100)` (dollars on a 100-lot = cents per contract; my own ceil(7 p (1-p)) formula agrees at all 99 prices).
- Cluster P&L = equal-weight mean over the cluster's candidate rungs; worst single rung reported with it.
- 3 horizons x 3 groups (DAILY, WEEKLY, POOLED) = **9 cells = the multiple-comparison family**; PRIMARY = 24 h POOLED. Bonferroni (two-sided 5% / 9) z = 2.773 < the fund bar 3.34, so the bar used is **3.34**.
- Verdict rule (fund): `candidate` = >= 30 clusters, mean > 0, t >= 3.34 AND >= 1 losing cluster (cluster mean net P&L < 0; clusters with at least one rung hit are printed too and coincide here); `no edge` = >= 10 clusters and |t| < 1; else `unproven`.
- Primary cell also split first/second half by close date and repeated with the NO ask shifted +1c adversely (fee recomputed at the shifted price).
- Added (descriptive only, declared): 95% CI of the primary mean, the market's own average YES mid vs outcome, caveat counters, zero-hit closes arithmetic.

## 2. Tables (pasted from the output)

#### Table 1. The 9 cells (cluster = one close; mean/SE/t over cluster means, cents per contract net of the taker fee)

| H | group | clusters | rungs | YES hits rungs | hit rate rungs | clusters with a hit | hit rate clusters | mean net c | SE | t | losing clusters | worst rung c | worst cluster c | CP95 upper (rungs) | CP95 upper (clusters) | avg NO price | avg fee c | break-even YES rate | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 24h | DAILY | 27 | 68 | 0 | 0.00% | 0 | 0.00% | +4.92 | 0.212 | +23.2 | 0 | +1.86 | +3.42 | 4.31% | 10.50% | 0.9473 | 0.351 | 4.92% | unproven |
| 24h | WEEKLY | 11 | 27 | 4 | 14.81% | 2 | 18.18% | -11.11 | 10.343 | -1.1 | 2 | -97.21 | -95.81 | 30.76% | 47.01% | 0.9567 | 0.292 | 4.04% | unproven |
| 24h | POOLED (PRIMARY) | 38 | 95 | 4 | 4.21% | 2 | 5.26% | +0.28 | 3.134 | +0.1 | 2 | -97.21 | -95.81 | 9.38% | 15.66% | 0.9500 | 0.334 | 4.66% | no edge |
| 8h | DAILY | 44 | 131 | 0 | 0.00% | 0 | 0.00% | +3.68 | 0.098 | +37.5 | 0 | +1.86 | +2.33 | 2.26% | 6.58% | 0.9605 | 0.268 | 3.68% | unproven |
| 8h | WEEKLY | 11 | 21 | 0 | 0.00% | 0 | 0.00% | +3.73 | 0.227 | +16.4 | 0 | +1.86 | +2.33 | 13.29% | 23.84% | 0.9600 | 0.272 | 3.73% | unproven |
| 8h | POOLED | 55 | 152 | 0 | 0.00% | 0 | 0.00% | +3.69 | 0.090 | +41.1 | 0 | +1.86 | +2.33 | 1.95% | 5.30% | 0.9604 | 0.268 | 3.69% | unproven |
| 2h | DAILY | 40 | 59 | 2 | 3.39% | 2 | 5.00% | -0.26 | 2.811 | -0.1 | 2 | -98.14 | -98.14 | 10.29% | 14.92% | 0.9626 | 0.254 | 3.49% | no edge |
| 2h | WEEKLY | 9 | 9 | 0 | 0.00% | 0 | 0.00% | +3.21 | 0.586 | +5.5 | 0 | +1.86 | +1.86 | 28.31% | 28.31% | 0.9656 | 0.234 | 3.21% | unproven |
| 2h | POOLED | 48 | 68 | 2 | 2.94% | 2 | 4.17% | +0.33 | 2.348 | +0.1 | 2 | -98.14 | -98.14 | 8.97% | 12.54% | 0.9629 | 0.252 | 3.46% | no edge |

Verdict reasons:
- 24h DAILY: unproven (27 clusters < 30; no losing cluster observed)
- 24h WEEKLY: unproven (11 clusters < 30; mean not favourable; t -1.07 < bar 3.34)
- 24h POOLED: no edge (n>=10 and |t|<1)
- 8h DAILY: unproven (no losing cluster observed)
- 8h WEEKLY: unproven (11 clusters < 30; no losing cluster observed)
- 8h POOLED: unproven (no losing cluster observed)
- 2h DAILY: no edge (n>=10 and |t|<1)
- 2h WEEKLY: unproven (9 clusters < 30; no losing cluster observed)
- 2h POOLED: no edge (n>=10 and |t|<1)

### Table 2. Primary cell (24 h, DAILY+WEEKLY pooled): the market's own pricing vs the outcome

- clusters 38, rungs 95, YES hits 4 rungs / 2 clusters; losing clusters 2
- average YES mid of the candidate rungs (cluster-weighted) = 6.75%; sum of the rung mids = 6.21 expected rung-hits if the ladder were calibrated and rungs independent (observed 4)
- average NO price paid: cluster-weighted 95.00c, rung-weighted 95.21c; average fee 0.334c per contract; cost incl. fee 95.34c
- break-even YES hit rate (1 - cost) = 4.66%; absorbable YES-hit clusters at 38 clusters = 1; absorbable hit rungs at 95 rungs = 4
- average win per rung 4.43c; loss if one rung hits = -95.54c (one hit repays 21.6 average wins)
- worst single rung -97.21c (a YES hit); worst cluster mean -95.81c; best rung +8.42c
- 95% CI of the cluster mean (t, df 37): -6.07 .. +6.63 c per contract; one-sided 95% lower bound -5.01 c
- simple rung-weighted mean +0.26c per contract (for reference; clusters are the unit)

### Primary-cell clusters (24 h)

| close | series | weekday of the observation | obs frame | frame age vs target (min) | src | rungs | strikes (YES bid c) | YES hits | mean net c |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-08 21:00Z | D | Wed | 2026-10-07 21:00Z | 0 | hist | 3 | 6.70(8) 6.72(5) 6.74(2) | 0 | +4.67 |
| 2026-10-09 21:00Z | W | Thu | 2026-10-08 21:00Z | 0 | hist | 2 | 6.66(6) 6.69(3) | 2 | -95.81 |
| 2026-10-13 21:00Z | D | Mon | 2026-10-12 21:00Z | 0 | hist | 3 | 6.90(8) 6.92(5) 6.94(2) | 0 | +4.67 |
| 2026-10-14 21:00Z | D | Tue | 2026-10-13 21:00Z | 0 | hist | 2 | 6.88(8) 6.90(5) | 0 | +6.07 |
| 2026-10-15 21:00Z | D | Wed | 2026-10-14 21:00Z | 0 | hist | 2 | 6.80(6) 6.82(3) | 0 | +4.20 |
| 2026-10-16 21:00Z | W | Thu | 2026-10-15 21:00Z | 0 | hist | 1 | 6.81(3) | 0 | +2.79 |
| 2026-10-20 21:00Z | D | Mon | 2026-10-19 21:00Z | 0 | hist | 2 | 6.74(8) 6.76(4) | 0 | +5.61 |
| 2026-10-21 21:00Z | D | Tue | 2026-10-20 21:00Z | 0 | hist | 2 | 6.78(7) 6.80(4) | 0 | +5.13 |
| 2026-10-23 21:00Z | W | Thu | 2026-10-22 21:00Z | 0 | hist | 2 | 6.60(6) 6.63(3) | 0 | +4.20 |
| 2026-10-26 21:00Z | D | Sun | 2026-10-25 21:00Z | 0 | hist | 3 | 6.68(8) 6.70(5) 6.72(2) | 0 | +4.67 |
| 2026-10-27 21:00Z | D | Mon | 2026-10-26 21:00Z | 0 | hist | 1 | 6.74(6) | 0 | +5.60 |
| 2026-10-28 21:00Z | D | Tue | 2026-10-27 21:00Z | 0 | hist | 3 | 6.84(7) 6.86(4) 6.88(2) | 0 | +4.04 |
| 2026-10-29 21:00Z | D | Wed | 2026-10-28 21:00Z | 0 | hist | 2 | 6.86(8) 6.88(5) | 0 | +6.07 |
| 2026-10-30 21:00Z | W | Thu | 2026-10-29 21:00Z | 0 | hist | 2 | 6.77(7) 6.80(3) | 0 | +4.66 |
| 2026-11-02 22:00Z | D | Sun | 2026-11-01 22:00Z | 0 | hist | 2 | 6.72(6) 6.74(4) | 0 | +4.67 |
| 2026-11-03 22:00Z | D | Mon | 2026-11-02 22:00Z | 0 | hist | 2 | 6.72(7) 6.76(2) | 0 | +4.20 |
| 2026-11-05 22:00Z | D | Wed | 2026-11-04 22:00Z | 0 | hist | 2 | 6.62(8) 6.64(6) | 0 | +6.54 |
| 2026-11-06 22:00Z | W | Thu | 2026-11-05 22:00Z | 0 | hist | 3 | 6.42(7) 6.45(5) 6.48(2) | 0 | +4.35 |
| 2026-11-13 22:00Z | W | Thu | 2026-11-12 22:00Z | 0 | hist | 3 | 6.41(6) 6.44(3) 6.50(2) | 0 | +3.42 |
| 2026-11-18 22:00Z | D | Tue | 2026-11-17 22:00Z | 0 | hist | 1 | 6.20(6) | 0 | +5.60 |
| 2026-11-19 22:00Z | D | Wed | 2026-11-18 22:00Z | 0 | hist | 4 | 5.88(8) 5.90(5) 5.92(3) 5.94(2) | 0 | +4.20 |
| 2026-11-20 22:00Z | W | Thu | 2026-11-19 22:00Z | 0 | hist | 3 | 5.81(7) 5.84(3) 5.87(2) | 0 | +3.73 |
| 2026-11-23 22:00Z | D | Sun | 2026-11-22 22:00Z | 0 | hist | 2 | 5.78(6) 5.82(3) | 0 | +4.20 |
| 2026-11-24 22:00Z | D | Mon | 2026-11-23 22:00Z | 0 | hist | 3 | 5.82(8) 5.84(6) 5.86(4) | 0 | +5.60 |
| 2026-11-25 22:00Z | D | Tue | 2026-11-24 22:00Z | 0 | hist | 3 | 5.62(8) 5.64(5) 5.66(3) | 0 | +4.98 |
| 2026-11-27 19:45Z | W | Thu | 2026-11-26 19:00Z | 45 | hist | 3 | 5.57(9) 5.60(5) 5.63(2) | 2 | -61.69 |
| 2026-11-30 22:00Z | D | Sun | 2026-11-29 22:00Z | 0 | hist | 5 | 5.78(7) 5.80(5) 5.82(4) 5.84(3) 5.86(2) | 0 | +3.92 |
| 2026-12-01 22:00Z | D | Mon | 2026-11-30 22:00Z | 0 | hist | 5 | 5.68(7) 5.70(5) 5.72(4) 5.74(2) 5.80(2) | 0 | +3.73 |
| 2026-12-02 22:00Z | D | Tue | 2026-12-01 22:00Z | 0 | hist | 3 | 5.70(8) 5.72(4) 5.74(3) | 0 | +4.67 |
| 2026-12-03 22:00Z | D | Wed | 2026-12-02 22:00Z | 0 | hist | 3 | 5.78(6) 5.80(4) 5.82(2) | 0 | +3.73 |
| 2026-12-04 22:00Z | W | Thu | 2026-12-03 22:00Z | 0 | hist | 2 | 5.83(6) 5.86(3) | 0 | +4.20 |
| 2026-12-07 22:00Z | D | Sun | 2026-12-06 22:00Z | 0 | hist | 2 | 5.78(7) 5.80(4) | 0 | +5.13 |
| 2026-12-08 22:00Z | D | Mon | 2026-12-07 22:00Z | 0 | hist | 3 | 5.68(6) 5.70(3) 5.72(2) | 0 | +3.42 |
| 2026-12-09 22:00Z | D | Tue | 2026-12-08 22:00Z | 0 | hist | 3 | 5.70(6) 5.72(3) 5.74(2) | 0 | +3.42 |
| 2026-12-10 22:00Z | D | Wed | 2026-12-09 22:00Z | 0 | hist | 1 | 5.84(6) | 0 | +5.60 |
| 2026-12-11 22:00Z | W | Thu | 2026-12-10 22:00Z | 0 | hist | 4 | 5.66(6) 5.69(3) 5.72(3) 5.75(2) | 0 | +3.26 |
| 2026-12-14 22:00Z | D | Sun | 2026-12-13 22:00Z | 0 | hist | 1 | 5.62(9) | 0 | +8.42 |
| 2026-12-18 22:00Z | W | Thu | 2026-12-17 22:00Z | 0 | hist | 2 | 5.60(8) 5.66(2) | 0 | +4.67 |

### Table 3. Primary cell: first half vs second half by close date, and the 1c adverse entry shift

| variant | clusters | rungs | hits (rungs) | losing clusters | mean net c | SE | t | avg NO price | break-even YES rate | CP95 upper (rungs) |
|---|---|---|---|---|---|---|---|---|---|---|
| full | 38 | 95 | 4 | 2 | +0.28 | 3.134 | +0.1 | 0.9500 | 4.66% | 9.38% |
| first half (2026-10-08..2026-11-13) | 19 | 42 | 2 | 1 | -0.54 | 5.297 | -0.1 | 0.9494 | 4.72% | 14.24% |
| second half (2026-11-18..2026-12-18) | 19 | 53 | 2 | 1 | +1.09 | 3.499 | +0.3 | 0.9507 | 4.60% | 11.41% |
| full, NO ask +1c | 38 | 95 | 4 | 2 | -0.66 | 3.134 | -0.2 | 0.9600 | 3.73% | 9.38% |

Primary cell with the entry shifted 1c adversely, also in the other cells (mean net c / t):
- 24h DAILY: +3.98 / t +18.8, break-even YES rate 3.98%
- 24h WEEKLY: -12.04 / t -1.2, break-even YES rate 3.11%
- 24h POOLED: -0.66 / t -0.2, break-even YES rate 3.73%
- 8h DAILY: +2.75 / t +28.1, break-even YES rate 2.75%
- 8h WEEKLY: +2.80 / t +12.3, break-even YES rate 2.80%
- 8h POOLED: +2.76 / t +30.8, break-even YES rate 2.76%
- 2h DAILY: -1.20 / t -0.4, break-even YES rate 2.55%
- 2h WEEKLY: +2.28 / t +3.9, break-even YES rate 2.28%
- 2h POOLED: -0.60 / t -0.3, break-even YES rate 2.52%

### Table 4. The fee wall (primary cell): NO price paid and the taker fee

| NO price bucket | rungs | avg NO price c | fee c per contract (100-lot) | fee as % of the gross win (1-p) | gross win c | net win c |
|---|---|---|---|---|---|---|
| 0.90-0.93 | 14 | 91.86 | 0.529 | 6.5% | 8.14 | 7.61 |
| 0.93-0.95 | 25 | 93.64 | 0.422 | 6.6% | 6.36 | 5.94 |
| 0.95-0.97 | 21 | 95.48 | 0.307 | 6.8% | 4.52 | 4.22 |
| 0.97-0.99 | 35 | 97.51 | 0.174 | 7.0% | 2.49 | 2.31 |
| all | 95 | 95.21 | 0.321 | 6.7% | 4.79 | 4.47 |

NO ask range in the primary cell: 91c: 2, 92c: 12, 93c: 9, 94c: 16, 95c: 11, 96c: 10, 97c: 17, 98c: 18

### Table 5. Expected net cents per contract if the true YES hit rate were q (primary cell cost: cluster-weighted NO price + fee)

| q | EV net c / contract (as quoted) | EV net c (entry +1c) | EV per $ risked (as quoted) |
|---|---|---|---|
| 0.00% | +4.66 | +3.73 | +0.049 |
| 1.00% | +3.66 | +2.73 | +0.038 |
| 2.00% | +2.66 | +1.73 | +0.028 |
| 3.00% | +1.66 | +0.73 | +0.017 |
| 4.00% | +0.66 | -0.27 | +0.007 |
| 4.66% (break-even) | +0.00 | -0.94 | +0.000 |
| 5.00% | -0.34 | -1.27 | -0.004 |
| 6.00% | -1.34 | -2.27 | -0.014 |
| 8.00% | -3.34 | -4.27 | -0.035 |
(break-even with the entry shifted 1c: 3.73%)

### Table 6. Rule-of-three arithmetic: closes with zero hits needed for the 95% upper bound to fall under the break-even rate

| basis | break-even q | zero-hit n needed (1-0.05^(1/n) < q*) | n observed | further n needed with zero hits | 95% bound now (0 hits) |
|---|---|---|---|---|---|
| closes (clusters), as quoted | 4.66% | 63 | 38 | n/a (hits seen) | 15.66% |
| closes (clusters), entry +1c | 3.73% | 79 | 38 | n/a (hits seen) | 15.66% |
| rungs (if they were independent; they are not), as quoted | 4.66% | 63 | 95 | n/a (hits seen) | 9.38% |
| rungs (if they were independent; they are not), entry +1c | 3.73% | 79 | 95 | n/a (hits seen) | 9.38% |

Same arithmetic for every cell that has ZERO YES hits (clusters are the independent unit):

| cell | clusters | break-even q* | zero-hit n needed | further closes with zero hits needed | 95% bound now (clusters) | rule of three 3/n |
|---|---|---|---|---|---|---|
| 24h DAILY | 27 | 4.92% | 60 | 33 | 10.50% | 11.11% |
| 8h DAILY | 44 | 3.68% | 80 | 36 | 6.58% | 6.82% |
| 8h POOLED | 55 | 3.69% | 80 | 25 | 5.30% | 5.45% |
| 8h WEEKLY | 11 | 3.73% | 79 | 68 | 23.84% | 27.27% |
| 2h WEEKLY | 9 | 3.21% | 92 | 83 | 28.31% | 33.33% |

rule of three (for reference; it applies only to a cell with ZERO hits, and the primary cell has 2 hit clusters): 3/n = 7.89% at n = 38 clusters; closes needed with zero hits about 3/q* = 64.
Closes arrive at about one per trading day (daily) plus the weekly; the closes needed here are in addition to those listed.

### Table 7. Caveat counters

| H | group | clusters | observation on Sat/Sun UTC | observation on Sun, close on Mon | recorded-source clusters | rungs whose (yb, ya) repeat the previous frame (hist only) | max frame age vs target (min) | median frame age (min) |
|---|---|---|---|---|---|---|---|---|
| 24h | DAILY | 27 | 6 | 6 | 0 | 19/68 (28%) | 0 | 0 |
| 24h | WEEKLY | 11 | 0 | 0 | 0 | 8/27 (30%) | 45 | 0 |
| 24h | POOLED | 38 | 6 | 6 | 0 | 27/95 (28%) | 45 | 0 |
| 8h | DAILY | 44 | 0 | 0 | 4 | 9/122 (7%) | 30 | 0 |
| 8h | WEEKLY | 11 | 0 | 0 | 0 | 5/21 (24%) | 45 | 0 |
| 8h | POOLED | 55 | 0 | 0 | 4 | 14/143 (10%) | 45 | 0 |
| 2h | DAILY | 40 | 0 | 0 | 4 | 6/55 (11%) | 30 | 0 |
| 2h | WEEKLY | 9 | 0 | 0 | 1 | 0/8 (0%) | 45 | 0 |
| 2h | POOLED | 48 | 0 | 0 | 4 | 6/63 (10%) | 45 | 0 |

primary-cell clusters by close weekday: Fri 11, Mon 6, Thu 7, Tue 7, Wed 7
primary-cell clusters by close time UTC: 19:45 1, 21:00 14, 22:00 23

Every history quote is the CLOSING best bid/ask of an hour (depth unknown, sizes 0); a taker fill at the touch of 1 contract is an ASSUMPTION, not an observation.

## 3. The four numbers you asked for

1. **Fee wall.** Primary cell: average NO price paid **95.00c cluster-weighted (95.21c rung-weighted)**, average taker fee **0.334c per contract** (0.321c rung-weighted) on a 100-lot; cost with fee 95.34c. The fee is 6.7% of the gross win (4.79c rung-weighted) in every price bucket (Table 4): the risk is the 95.5c loss on a hit, not the fee. At the +1c adverse entry the break-even YES rate falls from 4.66% to 3.73%.
2. **Expected net cents at a true YES hit rate q** (primary-cell cost): q = 1%: **+3.66c** (+2.73c at +1c entry); q = 2%: **+2.66c** (+1.73c); q = 3%: **+1.66c** (+0.73c); break-even 4.66% (3.73% at +1c). The realised primary-cell hit rate is 4.21% of rungs / 5.26% of closes, i.e. at the break-even, so realised mean +0.28c. The ladder itself priced the wing at an average YES mid of 6.75% (sum of rung mids 6.21 expected rung hits, observed 4): there is no sign that the wing is priced much above its realised frequency in the pooled sample; the daily subset, with 0 hits of 68 rungs, is the part that looks overpriced.
3. **Verdict (fund rule).** Primary (24 h POOLED): **no edge** (38 clusters, t +0.1, a loss observed). 24 h DAILY: **unproven** (27 clusters < 30, no losing cluster; mean +4.92c, t +23.2 is meaningless without a loss). 24 h WEEKLY: unproven (11 clusters, mean -11.1c, t -1.1). 8 h DAILY / POOLED: unproven (0 hits, 44 / 55 closes, +3.68c / +3.69c). 2 h DAILY / POOLED: no edge (2 hits, t -0.1 / +0.1). 2 h WEEKLY: unproven. **No cell is a candidate.** A cell without a loss is `unproven`, never a candidate.
4. **Rule of three: closes with zero hits needed for the 95% upper bound to fall under the break-even rate** (needs n with 1 - 0.05^(1/n) < q*): the primary cell has hits, so the arithmetic restarts at zero hits and does not apply to it. For the cells with zero hits (Table 6): **24 h DAILY needs 60 closes at zero hits, has 27, so 33 further** (bound now 10.5%, break-even 4.92%); **8 h DAILY 80 closes (44 held, 36 further); 8 h POOLED 80 (55 held, 25 further)**; 8 h WEEKLY 79 (68 further); 2 h WEEKLY 92 (83 further). With the entry 1c worse the daily 24 h break-even falls to 3.98% and 74 zero-hit closes are needed (arithmetic: smallest n with 1 - 0.05^(1/n) < 3.98%), i.e. 47 further. 33 further daily closes is more than 33 trading days, since not every close has a quotable wing (14 of the historic events had no candidate at 24 h), and a single hit resets the count.

## 4. Reading it, and what the data cannot say

- **Per rung is not per close.** The primary cell has 95 rungs but 38 closes; nested strikes hit together (both hits were two adjacent strikes of one weekly). 4 hit rungs / 2 hit closes. Rung-based Clopper-Pearson bounds treat the rungs as independent and are too optimistic; the close-based bound is the honest one.
- **The two losing closes are both weeklies, observed on a Thursday for a Friday close.** 2026-10-09 (print 6.74; the 6.66 and 6.69 rungs, bids 6c and 3c, finished YES) and 2026-11-27 (half-session day after Thanksgiving, close 19:45Z; the 5.57 and 5.60 rungs, bids 9c and 5c, finished YES). The pre-registered 'mid <= 10c' filter treats both ladders alike; I did not test why the weekly wing hit (a weekly ladder's horizon spans a longer move than a daily's, but I did not measure it). This is a description of 2 events, not a tested hypothesis; the daily/weekly split was part of the 9-cell design, not tuned.
- **Halves:** first half -0.54c (19 closes, 1 loss), second half +1.09c (19 closes, 1 loss): one loss each; no stability can be claimed from 2 events.
- **+1c adverse entry:** primary mean -0.66c (break-even 3.73% vs 4.21%/5.26% realised). The DAILY wing survives the shift on the 0-hit record (+3.98c at 24 h, +2.75c at 8 h) only because it has no hits.
- **Power.** One hit among 38 closes costs about 95.8c in that cluster mean (2.5c of the 38-cluster mean), so the sample is nowhere near able to certify a +2c edge with a 5% hit rate; the primary SE is 3.1c.

## 5. Caveats (all of them)

1. **Hourly closing quotes.** History frames carry the CLOSING best bid/ask of the hour, one quote an hour; 28% of the primary cell's candidate rungs repeat the previous hour's (yb, ya) exactly (Table 7; a stale quote is a quote you could not necessarily have hit), against a fund-wide figure of 20.5%.
2. **Depth unknown.** History sizes are 0. A taker fill of 1 contract at the touch is an assumption. The wings are the thinnest part of a ladder; scaling beyond a few contracts is unsupported. The +1c shift is a crude stress, not a depth measure.
3. **One regime, about ten weeks.** Candle frames carrying a copper rung start 2026-10-02 22:00Z; the 32 events that closed 2026-08-24..2026-10-07 have results but no quotes and are dropped; the primary cell spans closes 2026-10-08..2026-12-18. The strikes in Table 2 fall from about 6.7-6.9 USD/lb in October to about 5.6-5.8 in December (copper fell through the window); a falling market is a regime in which an upside wing should do well, so the zero-hit daily record may be regime-specific. The 7 recorded-only events (2026-12-21..) contribute 0 clusters to the primary cell (5 had no candidate rung at 24 h; 2 are unsettled).
4. **Daily and weekly share closes.** In the history the dailies close Monday-Thursday (16/17/17/17 events) and the weeklies on Friday (17 events), so they never share a close; the only shared close in the sample is 2026-12-24 (recorded; Christmas Eve half session), which has no candidate at 24 h. The pooled cell is therefore the daily cell plus the weekly cell side by side (27 + 11 clusters), a mixture of two ladders, not one process.
5. **Monday closes are observed on Sunday.** 6 of the 27 daily clusters at 24 h are Monday closes whose 24 h frame is Sunday 21:00/22:00 UTC (Table 7), when the copper market is shut or only just reopening, so the quote is a weekend one; all 6 had no hit.
6. **Frame age.** The last frame at or before close - H may be up to 90 minutes old; the maximum used was 45 minutes (the Thanksgiving weekly, whose 19:45Z half-session close was not on the hour) and the median 0.
7. **Selection.** 19 events with a frame had no candidate rung at 24 h (no rung with bid >= 2c and mid <= 10c, or crossed/one-sided quotes) and are not counted; whether the far wing is quotable is itself uncertain (14 history, 5 recorded).
8. **No hit has been seen in the DAILY cells; that is not evidence of a hit rate of zero.** Exact 95% one-sided bounds on the daily 24 h hit rate: 4.31% by rungs, 10.50% by closes, against a break-even of 4.92%.
9. Multiple cells: 9 were looked at (nothing else); the Bonferroni bar is below the fund's 3.34, so 3.34 applies. No parameter (0.02, 0.10, 90 minutes, the horizons) was changed after seeing results.
10. Fee schedule as in `engine/fees.py` (7 July 2026); taker only, no maker order considered; the settlement is held to expiry, no early exit.

## 6. Bugs found and fixed while building (declared)

- One print line I had written before seeing results ("smallest win, nothing has lost") assumed a zero-loss primary cell; once the output showed 4 hits it was made conditional. No computation changed. A rule-of-three line likewise now says it applies only to a zero-hit cell, and a table of the zero-hit cells was added (descriptive). Rerun, identical-output check redone on the final script.

## 7. Verdict

**No cell is a candidate. The primary cell (24 h, daily + weekly pooled) is `no edge` by the fund rule (t +0.1, 38 clusters, 2 losing clusters): +0.28c per contract with a standard error of 3.1c. The daily-only wing (27 closes, 0 hits, +4.92c) is `unproven`; it needs about 33 further closes with zero hits for the exact 95% bound to fall under its 4.92% break-even, a single hit resets it, and a 1c adverse entry takes the break-even to 3.98% and the requirement to 74 zero-hit closes (arithmetic).** The weekly wing, with 4 hits in 27 rungs, is the part that should not be sold on this evidence.
