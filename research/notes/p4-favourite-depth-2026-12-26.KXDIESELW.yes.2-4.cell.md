# Cell drill-down: buy YES on rungs with a YES mid of 95-99c, 2-4 h before the close

Generated 2026-12-26 09:32Z by `scripts/cell.py`. Series: KXDIESELW. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 2 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELW | 2 | 2 | 96.0c | 1.00 | +1.86c | n/a | 0 | +0.9c | +0.93c | +2.79c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 95-99c) | 2 | 2 | +1.86c | n/a | 0 | +0.9c | +0.93c | +2.79c |
| mirror (NO 1-5c) | 4 | 4 | +2.10c | 3.57 | 0 | +0.9c | +1.86c | +2.33c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 2 | +1.40c | n/a | 1 | +3.73c | n/a |
| 2 | 3 | +1.24c | 4.00 | 1 | +3.73c | n/a |
| 3 | 2 | +1.86c | n/a | 4 | +2.10c | 3.57 |
| 6 | 3 | +1.24c | 4.00 | 2 | +1.86c | n/a |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +2.79c a day, 0 losing days, worst +2.8c. Displayed size at the quote taken: median 49, 10th percentile 49 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXDIESELW-26DEC21 +2.8c x1.

