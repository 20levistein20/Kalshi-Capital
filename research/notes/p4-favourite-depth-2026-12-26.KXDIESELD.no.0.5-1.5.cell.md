# Cell drill-down: buy NO on rungs with a YES mid of 1-5c, 0.5-1.5 h before the close

Generated 2026-12-26 09:32Z by `scripts/cell.py`. Series: KXDIESELD. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): LOSES: -0.09c a contract over 66 close days.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELD | 66 | 92 | 2.2c | 0.01 | -0.09c | -0.06 | 1 | -96.3c | +1.28c | -1.46c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 1-5c) | 66 | 66 | -0.09c | -0.06 | 1 | -96.3c | +1.28c | -1.46c |
| mirror (YES 95-99c) | 59 | 59 | -0.11c | -0.07 | 1 | -99.1c | -1.72c | +1.44c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 66 | -0.09c | -0.06 | 59 | -0.11c | -0.07 |
| 2 | 72 | -0.02c | -0.02 | 56 | -0.29c | -0.16 |
| 3 | 70 | +1.39c | 17.30 | 62 | +0.07c | 0.04 |
| 6 | 79 | +0.28c | 0.22 | 64 | -0.18c | -0.11 |

## Recorded books (the engine's own frames: real quotes with displayed size)

6 events on 6 close days, 8 rungs: net +1.86c a day, 0 losing days, worst +0.9c. Displayed size at the quote taken: median 4000, 10th percentile 3000 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXDIESELD-26DEC20 +0.9c x2; K:KXDIESELD-26DEC21 +0.9c x1; K:KXDIESELD-26DEC22 +2.8c x1; K:KXDIESELD-26DEC23 +2.8c x2; K:KXDIESELD-26DEC24 +1.9c x1; K:KXDIESELD-26DEC25 +1.9c x1.

