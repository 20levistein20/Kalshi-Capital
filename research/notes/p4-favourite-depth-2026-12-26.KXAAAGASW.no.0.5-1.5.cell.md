# Cell drill-down: buy NO on rungs with a YES mid of 1-5c, 0.5-1.5 h before the close

Generated 2026-12-26 09:32Z by `scripts/cell.py`. Series: KXAAAGASW. Spread at most 5c. Cells the caller says were tried before this one: 16.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 10 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASW | 10 | 12 | 2.8c | 0.00 | +1.91c | 9.46 | 0 | +0.9c | +2.14c | +1.67c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 1-5c) | 10 | 10 | +1.91c | 9.46 | 0 | +0.9c | +2.14c | +1.67c |
| mirror (YES 95-99c) | 5 | 5 | +1.95c | 4.58 | 0 | +0.9c | +2.56c | +1.55c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 10 | +1.91c | 9.46 | 5 | +1.95c | 4.58 |
| 2 | 10 | +1.95c | 6.67 | 4 | +1.40c | 5.20 |
| 3 | 12 | +1.80c | 6.94 | 6 | +1.60c | 5.46 |
| 6 | 9 | +1.28c | 5.90 | 7 | +1.73c | 4.04 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

