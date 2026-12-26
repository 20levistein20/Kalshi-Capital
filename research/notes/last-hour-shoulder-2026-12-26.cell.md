# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-26 06:55Z by `scripts/cell.py`. Series: KXNATGASD, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 12.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +8.41c a contract, t 3.91, 6 losing of 49 close days, worst -37.6c, halves +8.35c / +8.46c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 35 | 70 | 15.9c | 0.01 | +12.39c | 12.22 | 1 | -19.8c | +12.32c | +12.45c |
| KXBRENTD | 28 | 29 | 15.4c | 0.03 | +9.96c | 2.76 | 1 | -85.9c | +13.57c | +6.36c |
| KXGOLDD | 24 | 24 | 16.7c | 0.08 | +6.61c | 1.19 | 2 | -84.0c | +6.66c | +6.57c |
| KXSILVERD | 22 | 22 | 16.9c | 0.09 | +5.88c | 0.94 | 2 | -86.8c | +6.06c | +5.71c |
| KXCOPPERD | 18 | 18 | 15.7c | 0.11 | +2.21c | 0.28 | 2 | -89.7c | -10.22c | +14.64c |
| KXWTI (placebo) | 23 | 23 | 16.6c | 0.17 | -2.45c | -0.32 | 4 | -85.9c | +5.11c | -9.38c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 49 | 127 | +8.41c | 3.91 | 6 | -37.6c | +8.35c | +8.46c |
| mirror (YES 75-90c) | 48 | 110 | +3.61c | 1.05 | 10 | -84.5c | -0.97c | +8.19c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 49 | +8.41c | 3.91 | 48 | +3.61c | 1.05 |
| 2 | 51 | +1.96c | 0.72 | 50 | +1.18c | 0.36 |
| 3 | 51 | +0.81c | 0.32 | 51 | +1.86c | 0.64 |
| 6 | 51 | +2.99c | 1.21 | 51 | +1.94c | 0.71 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 2 close days, 5 rungs: net +14.71c a day, 0 losing days, worst +14.1c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2217 +16.0c x1; K:KXNATGASD-26DEC2217 +14.6c x2; K:KXCOPPERD-26DEC2413 +9.4c x1; K:KXNATGASD-26DEC2417 +18.9c x1.

