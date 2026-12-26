# Cell drill-down: buy NO on rungs with a YES mid of 1-5c, 2-4 h before the close

Generated 2026-12-26 09:33Z by `scripts/cell.py`. Series: KXDIESELW. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 3 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELW | 3 | 3 | 3.7c | 0.00 | +1.55c | 5.00 | 0 | +0.9c | +1.86c | +1.40c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 1-5c) | 3 | 3 | +1.55c | 5.00 | 0 | +0.9c | +1.86c | +1.40c |
| mirror (YES 95-99c) | 2 | 2 | +1.86c | n/a | 0 | +0.9c | +0.93c | +2.79c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 0 | n/a | n/a | 2 | +1.40c | n/a |
| 2 | 0 | n/a | n/a | 3 | +1.24c | 4.00 |
| 3 | 3 | +1.55c | 5.00 | 2 | +1.86c | n/a |
| 6 | 2 | +1.86c | n/a | 3 | +1.24c | 4.00 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

