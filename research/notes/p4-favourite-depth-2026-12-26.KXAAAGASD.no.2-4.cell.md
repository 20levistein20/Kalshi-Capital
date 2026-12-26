# Cell drill-down: buy NO on rungs with a YES mid of 1-5c, 2-4 h before the close

Generated 2026-12-26 09:31Z by `scripts/cell.py`. Series: KXAAAGASD. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): unproven: no losing day in 62 (a short-tail book has shown nothing until it has lost).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 62 | 76 | 2.3c | 0.00 | +1.58c | 15.14 | 0 | +0.9c | +1.50c | +1.65c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 1-5c) | 62 | 62 | +1.58c | 15.14 | 0 | +0.9c | +1.50c | +1.65c |
| mirror (YES 95-99c) | 59 | 59 | +1.67c | 15.06 | 0 | +0.9c | +1.78c | +1.57c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 62 | +1.67c | 15.06 | 48 | +1.65c | 12.32 |
| 2 | 70 | +1.68c | 14.73 | 56 | +1.03c | 1.68 |
| 3 | 62 | +1.58c | 15.14 | 59 | +1.67c | 15.06 |
| 6 | 64 | +0.05c | 0.03 | 62 | +0.03c | 0.02 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 4 rungs: net -23.61c a day, 1 losing days, worst -99.1c. Displayed size at the quote taken: median 1040, 10th percentile 923 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC20 +0.9c x1; K:KXAAAGASD-26DEC21 -99.1c x1; K:KXAAAGASD-26DEC22 +0.9c x1; K:KXAAAGASD-26DEC25 +2.8c x1.

