# Cell drill-down: buy YES on rungs with a YES mid of 95-99c, 2-4 h before the close

Generated 2026-12-26 09:32Z by `scripts/cell.py`. Series: KXDIESELD. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +0.14c over 63 close days, t 0.09 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELD | 63 | 92 | 97.5c | 0.99 | +0.14c | 0.09 | 1 | -98.1c | -1.52c | +1.76c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 95-99c) | 63 | 63 | +0.14c | 0.09 | 1 | -98.1c | -1.52c | +1.76c |
| mirror (NO 1-5c) | 71 | 71 | +1.43c | 16.53 | 0 | +0.9c | +1.28c | +1.58c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 62 | +0.06c | 0.04 | 66 | -0.07c | -0.05 |
| 2 | 60 | +0.03c | 0.02 | 72 | -0.02c | -0.01 |
| 3 | 63 | +0.14c | 0.09 | 71 | +1.43c | 16.53 |
| 6 | 66 | -0.04c | -0.03 | 79 | +0.32c | 0.25 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 5 rungs: net +2.33c a day, 0 losing days, worst +0.9c. Displayed size at the quote taken: median 2010, 10th percentile 1001 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXDIESELD-26DEC20 +3.7c x1; K:KXDIESELD-26DEC21 +2.8c x1; K:KXDIESELD-26DEC23 +1.9c x1; K:KXDIESELD-26DEC24 +0.9c x2.

