# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 23.5-24.5 h before the close

Generated 2026-12-26 11:01Z by `scripts/cell.py`. Series: KXNATGASW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 49.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 9 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASW | 9 | 9 | 16.7c | 0.00 | +14.32c | 12.10 | 0 | +8.4c | +15.30c | +13.54c |
| KXWTI (placebo) | 69 | 178 | 16.9c | 0.21 | -7.45c | -1.55 | 18 | -87.3c | -11.48c | -3.54c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 9 | 9 | +14.32c | 12.10 | 0 | +8.4c | +15.30c | +13.54c |
| mirror (YES 75-90c) | 6 | 6 | -3.34c | -0.19 | 1 | -90.6c | -23.01c | +16.34c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 3 | +14.42c | 45.53 | 2 | +16.49c | n/a |
| 3 | 2 | +11.73c | n/a | 2 | +15.55c | n/a |
| 6 | 6 | +13.79c | 9.43 | 4 | +10.31c | 8.05 |
| 12 | 11 | -4.51c | -0.38 | 6 | -7.14c | -0.43 |
| 24 | 9 | +14.32c | 12.10 | 6 | -3.34c | -0.19 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +14.10c a day, 0 losing days, worst +14.1c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASW-26DEC2417 +14.1c x1.

