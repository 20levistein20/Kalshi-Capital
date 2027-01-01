# Hold-out look HO-FUND-003 (FUND, cell)

Run 2027-01-01T15:55:08Z at commit 11670a41e9; registration spec c2ac7d780bccb3c5; look 3 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: CONFIRMED out of sample: +2.03 a close day, t 7.72 on 146 hold-out close days against the fund's bar 3.02, 10 losing days, worst -21.27. Evidence on quotes and outcomes; size is shown only by a seat on recorded books.**

The tool's own line on this partition: holds on candle quotes: +2.03c a contract, t 7.72, 10 losing of 146 close days, worst -21.3c, halves +1.86c / +2.20c. A lead to confirm on recorded books, not a seat on its own.

Hypothesis as registered: Pooled deep favourite: on the nine daily ladders, a rung whose YES mid is under 10c at the last hourly quote inside the final 2 h is still overpriced: buying NO at 90c or more, held to settlement, earns more than the taker fee. It is ONE fat-tailed bet pooled across ladders (a losing day costs 40 to 98c against a mean under 2c), not nine edges; the 12-30 run's own pooling gave +1.27c, t 1.48 on 119 days with 4 losing days, the fund's cell tool gives the line below on the same months.

In sample, as registered: scripts/cell.py, hold-out excluded, 2026-12-31: holds on candle quotes: +1.68c a contract, t 3.64, 5 losing of 120 close days, worst -47.2c (541 events on eight ladders; KXTTFD adds one event). Two pooling rules disagree on the size (t 1.48 against 3.64), which is why it is asked once, here.

Before the look (in sample and close-day counts only): power: CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN. In sample the spec bet on 120 of 133 close days of its series; the hold-out holds 165 such days, so about 149 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 4.1, clears 3.02 about 85 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 2.0, about 16 in 100. At the in-sample rate the bar needs about 83 close days with a bet.

If it fails, as registered: REJECTED or NOT CONFIRMED: the family (NO on sub-10c rungs near the close) is closed in LESSONS for takers, and the five 'no losing event' lines of the 12-30 scan are not re-opened. CONFIRMED: one pooled bot through admit.py and backtest.py --mode history, sized as the tail bet it is (worst day, not mean), then a Rookie seat on recorded books.

---
# Cell drill-down: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close

Generated 2027-01-01 15:55Z by `scripts/cell.py`. Series: KXWTI, KXBRENTD, KXNATGASD, KXGOLDD, KXSILVERD, KXCOPPERD, KXAAAGASD, KXDIESELD, KXTTFD. Spread at most 5c. Cells the caller says were tried before this one: 1.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +2.03c a contract, t 7.72, 10 losing of 146 close days, worst -21.3c, halves +1.86c / +2.20c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTI | 110 | 257 | 3.4c | 0.02 | -0.03c | -0.02 | 4 | -96.3c | -1.28c | +1.22c |
| KXBRENTD | 74 | 174 | 4.1c | 0.01 | +1.35c | 0.98 | 2 | -95.3c | -0.20c | +2.90c |
| KXNATGASD | 62 | 315 | 4.2c | 0.01 | +2.14c | 2.58 | 1 | -47.4c | +3.28c | +1.00c |
| KXGOLDD | 66 | 129 | 3.7c | 0.00 | +2.41c | 12.56 | 0 | +0.9c | +2.74c | +2.08c |
| KXSILVERD | 63 | 148 | 3.6c | 0.01 | +1.45c | 1.68 | 2 | -48.1c | +2.49c | +0.44c |
| KXCOPPERD | 41 | 96 | 3.3c | 0.00 | +2.30c | 11.46 | 0 | +0.9c | +2.24c | +2.36c |
| KXAAAGASD | 106 | 170 | 4.2c | 0.01 | +1.96c | 2.12 | 1 | -93.5c | +2.81c | +1.10c |
| KXDIESELD | 10 | 24 | 4.2c | 0.00 | +3.29c | 5.12 | 0 | +0.9c | +2.66c | +3.92c |
| KXTTFD | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 0-10c) | 146 | 532 | +2.03c | 7.72 | 10 | -21.3c | +1.86c | +2.20c |
| mirror (YES 90-100c) | 147 | 559 | +0.39c | 0.40 | 12 | -96.3c | -1.35c | +2.11c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 146 | +2.03c | 7.72 | 147 | +0.39c | 0.40 |
| 2 | 151 | +2.03c | 6.34 | 151 | +0.97c | 1.30 |
| 3 | 152 | +2.19c | 8.06 | 151 | +0.97c | 1.26 |
| 6 | 147 | +1.89c | 4.66 | 147 | +1.69c | 4.18 |

## Recorded books (the engine's own frames: real quotes with displayed size)

55 events on 13 close days, 83 rungs: net -0.46c a day, 2 losing days, worst -17.9c. Displayed size at the quote taken: median 525, 10th percentile 238 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXDIESELD-26DEC20 +0.9c x2; K:KXAAAGASD-26DEC21 -93.5c x1; K:KXDIESELD-26DEC21 +1.9c x1; K:KXBRENTD-26DEC2117 +0.9c x1; K:KXCOPPERD-26DEC2117 +0.9c x1; K:KXNATGASD-26DEC2117 +2.2c x3; K:KXWTI-26DEC2118 +1.9c x1; K:KXAAAGASD-26DEC22 +2.8c x1; K:KXDIESELD-26DEC22 +2.8c x1; K:KXNATGASD-26DEC2217 +0.9c x1; K:KXWTI-26DEC2218 +3.4c x3; K:KXAAAGASD-26DEC23 +0.9c x1; K:KXDIESELD-26DEC23 +2.8c x2; K:KXBRENTD-26DEC2317 +0.9c x1; K:KXCOPPERD-26DEC2317 +0.9c x1; K:KXGOLDD-26DEC2317 +1.9c x1; K:KXNATGASD-26DEC2317 +1.4c x2; K:KXWTI-26DEC2318 +1.9c x2; K:KXAAAGASD-26DEC24 +3.7c x2; K:KXDIESELD-26DEC24 +2.8c x1; K:KXCOPPERD-26DEC2413 +1.4c x2; K:KXGOLDD-26DEC2413 +0.9c x1; K:KXSILVERD-26DEC2413 +0.9c x1; K:KXBRENTD-26DEC2417 +1.9c x1; K:KXNATGASD-26DEC2417 +4.7c x2; K:KXAAAGASD-26DEC25 +7.5c x1; K:KXDIESELD-26DEC25 +1.9c x1; K:KXAAAGASD-26DEC26 +0.9c x1; K:KXDIESELD-26DEC26 +3.7c x1; K:KXAAAGASD-26DEC27 +1.9c x2; K:KXDIESELD-26DEC27 +2.3c x2; K:KXDIESELD-26DEC28 +1.9c x1; K:KXCOPPERD-26DEC2817 +1.9c x2; K:KXGOLDD-26DEC2817 +2.8c x1; K:KXNATGASD-26DEC2817 +1.9c x3; K:KXSILVERD-26DEC2817 +0.9c x1; K:KXWTI-26DEC2818 +2.8c x2; K:KXAAAGASD-26DEC29 +4.7c x1; K:KXDIESELD-26DEC29 +2.8c x1; K:KXBRENTD-26DEC2917 +7.5c x1; K:KXCOPPERD-26DEC2917 +2.8c x1; K:KXNATGASD-26DEC2917 +0.9c x2; K:KXSILVERD-26DEC2917 +3.7c x1; K:KXWTI-26DEC2918 +2.8c x2; K:KXAAAGASD-26DEC30 +2.8c x1; K:KXDIESELD-26DEC30 +2.8c x1; K:KXCOPPERD-26DEC3017 -99.1c x1; K:KXNATGASD-26DEC3017 +2.8c x2; K:KXWTI-26DEC3018 +1.4c x2; K:KXAAAGASD-26DEC31 +3.7c x1; K:KXDIESELD-26DEC31 +1.3c x5; K:KXBRENTD-26DEC3117 +1.9c x1; K:KXNATGASD-26DEC3117 +2.6c x4; K:KXAAAGASD-27JAN01 +2.8c x1; K:KXDIESELD-27JAN01 +0.9c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 11 | -0.87c | 1 | 84 | 3.4c | 500 | 9 |
| 90 | 11 | -0.32c | 1 | 71 | 3.4c | 500 | 45 |
| 75 | 11 | +1.05c | 1 | 64 | 3.5c | 500 | 54 |
| 60 | 11 | +1.05c | 1 | 60 | 3.4c | 549 | 163 |
| 45 | 10 | +0.31c | 1 | 56 | 3.5c | 500 | 12 |
| 30 | 12 | +2.48c | 0 | 64 | 3.5c | 896 | 13 |
| 20 | 8 | -0.41c | 1 | 47 | 3.4c | 539 | 238 |
| 10 | 10 | +2.21c | 0 | 51 | 3.2c | 500 | 367 |

