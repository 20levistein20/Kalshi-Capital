# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 0.5-1.5 h before the close

Generated 2027-01-02 01:13Z by `scripts/cell.py`. Series: KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXNATGASD, KXSILVERD, KXTTFD, KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +2.09c a contract, t 3.95, 6 losing of 114 close days, worst -46.7c, halves +2.11c / +2.07c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 75 | 90 | 4.5c | 0.00 | +3.41c | 16.52 | 0 | +0.9c | +3.12c | +3.71c |
| KXBRENTD | 52 | 78 | 4.3c | 0.00 | +2.92c | 10.36 | 0 | +0.9c | +3.56c | +2.28c |
| KXCOPPERD | 54 | 88 | 3.7c | 0.02 | -0.32c | -0.16 | 2 | -98.1c | +0.97c | -1.61c |
| KXDIESELD | 70 | 92 | 4.3c | 0.01 | +1.84c | 1.27 | 1 | -96.3c | +2.88c | +0.79c |
| KXGOLDD | 46 | 58 | 4.4c | 0.00 | +3.26c | 10.57 | 0 | +0.9c | +2.61c | +3.90c |
| KXNATGASD | 52 | 180 | 4.4c | 0.01 | +1.59c | 1.68 | 1 | -46.3c | +1.00c | +2.19c |
| KXSILVERD | 47 | 64 | 4.3c | 0.00 | +3.08c | 10.30 | 0 | +0.9c | +3.18c | +2.99c |
| KXTTFD | 1 | 1 | 3.5c | 0.00 | +1.86c | n/a | 0 | +1.9c | n/a | +1.86c |
| KXWTI | 75 | 100 | 4.6c | 0.02 | +1.49c | 1.02 | 2 | -92.5c | -0.69c | +3.61c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 114 | 472 | +2.09c | 3.95 | 6 | -46.7c | +2.11c | +2.07c |
| mirror (YES 90-98c) | 105 | 463 | +1.24c | 2.40 | 13 | -28.4c | +2.24c | +0.25c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 114 | +2.09c | 3.95 | 105 | +1.24c | 2.40 |
| 2 | 114 | +1.58c | 2.53 | 106 | +0.73c | 0.97 |
| 3 | 108 | -0.17c | -0.18 | 108 | +1.13c | 1.99 |
| 6 | 111 | +0.58c | 0.66 | 113 | +0.81c | 0.81 |

## Recorded books (the engine's own frames: real quotes with displayed size)

52 events on 13 close days, 78 rungs: net +0.10c a day, 2 losing days, worst -16.6c. Displayed size at the quote taken: median 500, 10th percentile 13 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXDIESELD-26DEC20 +0.9c x1; K:KXDIESELD-26DEC21 +0.9c x1; K:KXBRENTD-26DEC2117 +2.8c x1; K:KXCOPPERD-26DEC2117 +8.4c x1; K:KXGOLDD-26DEC2117 +1.9c x1; K:KXNATGASD-26DEC2117 +2.5c x3; K:KXWTI-26DEC2118 +0.9c x1; K:KXAAAGASD-26DEC22 +3.7c x1; K:KXDIESELD-26DEC22 +2.8c x1; K:KXBRENTD-26DEC2217 +0.9c x1; K:KXCOPPERD-26DEC2217 +0.9c x1; K:KXGOLDD-26DEC2217 +1.9c x1; K:KXNATGASD-26DEC2217 +1.9c x3; K:KXWTI-26DEC2218 +1.9c x2; K:KXDIESELD-26DEC23 +2.8c x2; K:KXCOPPERD-26DEC2317 -96.3c x1; K:KXGOLDD-26DEC2317 +5.6c x1; K:KXNATGASD-26DEC2317 +2.8c x2; K:KXWTI-26DEC2318 +1.9c x1; K:KXAAAGASD-26DEC24 +5.6c x1; K:KXDIESELD-26DEC24 +1.9c x1; K:KXGOLDD-26DEC2413 +0.9c x1; K:KXSILVERD-26DEC2413 +1.9c x1; K:KXNATGASD-26DEC2417 +3.0c x5; K:KXAAAGASD-26DEC25 +6.5c x1; K:KXDIESELD-26DEC25 +1.9c x1; K:KXAAAGASD-26DEC26 +1.9c x1; K:KXDIESELD-26DEC26 +3.7c x1; K:KXAAAGASD-26DEC27 +3.7c x1; K:KXDIESELD-26DEC27 +2.3c x2; K:KXBRENTD-26DEC2817 +1.9c x1; K:KXGOLDD-26DEC2817 +8.4c x1; K:KXNATGASD-26DEC2817 +2.5c x3; K:KXSILVERD-26DEC2817 +3.7c x1; K:KXWTI-26DEC2818 +2.8c x1; K:KXDIESELD-26DEC29 +2.8c x1; K:KXCOPPERD-26DEC2917 +4.7c x1; K:KXNATGASD-26DEC2917 +1.9c x4; K:KXSILVERD-26DEC2917 +3.7c x1; K:KXWTI-26DEC2918 +1.9c x2; K:KXAAAGASD-26DEC30 +2.8c x1; K:KXDIESELD-26DEC30 +2.8c x1; K:KXCOPPERD-26DEC3017 -99.1c x1; K:KXNATGASD-26DEC3017 +2.5c x3; K:KXSILVERD-26DEC3017 +8.4c x1; K:KXWTI-26DEC3018 +3.3c x2; K:KXAAAGASD-26DEC31 +3.7c x1; K:KXDIESELD-26DEC31 +2.8c x1; K:KXBRENTD-26DEC3117 +4.7c x1; K:KXNATGASD-26DEC3117 +1.5c x5; K:KXWTI-26DEC3118 +2.3c x2; K:KXAAAGASD-27JAN01 +2.8c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 11 | +1.01c | 1 | 65 | 4.0c | 500 | 32 |
| 90 | 10 | +0.18c | 1 | 58 | 4.2c | 500 | 45 |
| 75 | 11 | +1.61c | 1 | 54 | 4.0c | 500 | 54 |
| 60 | 11 | +1.39c | 1 | 50 | 3.9c | 538 | 163 |
| 45 | 10 | +0.75c | 1 | 47 | 4.1c | 500 | 12 |
| 30 | 12 | +2.94c | 0 | 50 | 4.1c | 534 | 1 |
| 20 | 7 | -0.18c | 1 | 36 | 3.9c | 500 | 70 |
| 10 | 10 | +2.45c | 0 | 43 | 3.6c | 500 | 367 |

