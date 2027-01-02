# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 8.5-9.5 h before the close

Generated 2027-01-02 01:04Z by `scripts/cell.py`. Series: KXCOPPERD, KXSILVERD, KXGOLDD; placebo (never pooled): KXWTI, KXBRENTD, KXAAAGASD. Spread at most 5c. Cells the caller says were tried before this one: 860.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +2.40c a contract, t 7.76, 7 losing of 67 close days, worst -8.6c, halves +2.20c / +2.58c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 64 | 379 | 4.5c | 0.01 | +2.20c | 4.44 | 2 | -25.9c | +2.38c | +2.02c |
| KXSILVERD | 67 | 328 | 4.4c | 0.01 | +2.49c | 4.75 | 2 | -30.5c | +1.62c | +3.33c |
| KXGOLDD | 65 | 316 | 4.6c | 0.01 | +2.39c | 3.99 | 3 | -22.2c | +2.50c | +2.29c |
| KXWTI (placebo) | 79 | 303 | 4.8c | 0.05 | -2.34c | -1.05 | 9 | -96.9c | -4.00c | -0.72c |
| KXBRENTD (placebo) | 54 | 204 | 5.0c | 0.03 | -0.24c | -0.11 | 4 | -96.7c | -0.48c | +0.00c |
| KXAAAGASD (placebo) | 87 | 110 | 4.8c | 0.07 | -0.93c | -0.42 | 4 | -96.1c | -0.84c | -1.03c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 67 | 196 | +2.40c | 7.76 | 7 | -8.6c | +2.20c | +2.58c |
| mirror (YES 90-98c) | 67 | 191 | -1.58c | -1.04 | 13 | -56.9c | -0.92c | -2.22c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 6 | 67 | +0.94c | 0.76 | 67 | +1.17c | 1.32 |
| 9 | 67 | +2.40c | 7.76 | 67 | -1.58c | -1.04 |
| 12 | 52 | +1.96c | 3.26 | 51 | +1.01c | 0.94 |
| 15 | 67 | +2.49c | 10.03 | 67 | -4.01c | -1.96 |
| 18 | 67 | +1.06c | 0.86 | 67 | -4.57c | -1.95 |
| 24 | 66 | +0.08c | 0.06 | 66 | -6.85c | -2.40 |

## Recorded books (the engine's own frames: real quotes with displayed size)

22 events on 8 close days, 70 rungs: net +3.95c a day, 0 losing days, worst +3.0c. Displayed size at the quote taken: median 525, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2117 +5.6c x1; K:KXGOLDD-26DEC2117 +3.1c x6; K:KXSILVERD-26DEC2117 +3.1c x3; K:KXCOPPERD-26DEC2217 +3.1c x6; K:KXGOLDD-26DEC2217 +3.5c x4; K:KXSILVERD-26DEC2217 +2.5c x3; K:KXCOPPERD-26DEC2317 +4.0c x3; K:KXGOLDD-26DEC2317 +4.0c x3; K:KXSILVERD-26DEC2317 +4.4c x4; K:KXCOPPERD-26DEC2413 +6.5c x1; K:KXGOLDD-26DEC2413 +5.6c x2; K:KXSILVERD-26DEC2413 +6.1c x2; K:KXCOPPERD-26DEC2817 +3.3c x4; K:KXGOLDD-26DEC2817 +5.0c x3; K:KXSILVERD-26DEC2817 +3.7c x3; K:KXCOPPERD-26DEC2917 +1.9c x2; K:KXGOLDD-26DEC2917 +3.7c x2; K:KXSILVERD-26DEC2917 +3.5c x4; K:KXGOLDD-26DEC3017 +4.0c x4; K:KXSILVERD-26DEC3017 +3.1c x3; K:KXGOLDD-26DEC3117 +4.2c x4; K:KXSILVERD-26DEC3117 +3.4c x3.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 5 | -6.67c | 1 | 14 | 4.4c | 281 | 0 |
| 90 | 4 | -8.88c | 1 | 10 | 4.9c | 360 | 0 |
| 75 | 4 | -9.24c | 1 | 9 | 4.1c | 498 | 0 |
| 60 | 3 | -30.69c | 1 | 4 | 3.5c | 356 | 2 |
| 45 | 4 | -22.20c | 1 | 6 | 4.7c | 264 | 2 |
| 30 | 3 | +2.74c | 0 | 8 | 3.8c | 515 | 0 |
| 20 | 2 | -47.44c | 1 | 3 | 4.5c | 500 | 0 |
| 10 | 4 | +2.10c | 0 | 6 | 3.6c | 504 | 99 |

