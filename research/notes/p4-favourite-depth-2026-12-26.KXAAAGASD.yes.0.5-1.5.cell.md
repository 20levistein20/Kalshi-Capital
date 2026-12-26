# Cell drill-down: buy YES on rungs with a YES mid of 95-99c, 0.5-1.5 h before the close

Generated 2026-12-26 09:31Z by `scripts/cell.py`. Series: KXAAAGASD. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): unproven: no losing day in 49 (a short-tail book has shown nothing until it has lost).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 49 | 56 | 97.5c | 1.00 | +1.67c | 12.56 | 0 | +0.9c | +1.67c | +1.67c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 95-99c) | 49 | 49 | +1.67c | 12.56 | 0 | +0.9c | +1.67c | +1.67c |
| mirror (NO 1-5c) | 64 | 64 | +1.75c | 14.88 | 0 | +0.9c | +1.93c | +1.57c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 49 | +1.67c | 12.56 | 64 | +1.75c | 14.88 |
| 2 | 56 | +1.03c | 1.68 | 70 | +1.69c | 14.92 |
| 3 | 59 | +1.67c | 15.06 | 64 | +1.64c | 14.76 |
| 6 | 62 | +0.05c | 0.03 | 64 | +0.07c | 0.05 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 5 rungs: net +2.10c a day, 0 losing days, worst +0.9c. Displayed size at the quote taken: median 3597, 10th percentile 261 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC22 +2.8c x2; K:KXAAAGASD-26DEC23 +3.7c x1; K:KXAAAGASD-26DEC24 +0.9c x1; K:KXAAAGASD-26DEC25 +0.9c x1.

