# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-26 11:01Z by `scripts/cell.py`. Series: KXNATGASW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 48.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 3 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASW | 3 | 3 | 16.8c | 0.00 | +14.42c | 45.53 | 0 | +14.1c | +15.05c | +14.10c |
| KXWTI (placebo) | 30 | 30 | 16.2c | 0.13 | +1.10c | 0.18 | 4 | -85.9c | +7.14c | -4.93c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 3 | 3 | +14.42c | 45.53 | 0 | +14.1c | +15.05c | +14.10c |
| mirror (YES 75-90c) | 2 | 2 | +16.49c | n/a | 0 | +13.2c | +19.83c | +13.15c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 3 | +14.42c | 45.53 | 2 | +16.49c | n/a |
| 2 | 2 | +10.31c | n/a | 4 | +13.87c | 7.93 |
| 3 | 2 | +11.73c | n/a | 2 | +15.55c | n/a |
| 6 | 6 | +13.79c | 9.43 | 4 | +10.31c | 8.05 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

