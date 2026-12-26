# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-26 06:55Z by `scripts/cell.py`. Series: KXNATGASD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 12.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +12.39c a contract, t 12.22, 1 losing of 35 close days, worst -19.8c, halves +12.32c / +12.45c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 35 | 70 | 15.9c | 0.01 | +12.39c | 12.22 | 1 | -19.8c | +12.32c | +12.45c |
| KXWTI (placebo) | 23 | 23 | 16.6c | 0.17 | -2.45c | -0.32 | 4 | -85.9c | +5.11c | -9.38c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 35 | 35 | +12.39c | 12.22 | 1 | -19.8c | +12.32c | +12.45c |
| mirror (YES 75-90c) | 37 | 37 | +1.58c | 0.30 | 5 | -88.3c | -8.58c | +11.20c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 35 | +12.39c | 12.22 | 37 | +1.58c | 0.30 |
| 2 | 38 | +1.69c | 0.36 | 40 | +4.39c | 1.03 |
| 3 | 37 | -4.76c | -0.88 | 38 | +3.34c | 0.77 |
| 6 | 35 | -3.19c | -0.51 | 35 | +10.36c | 3.45 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 3 rungs: net +16.74c a day, 0 losing days, worst +14.6c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASD-26DEC2217 +14.6c x2; K:KXNATGASD-26DEC2417 +18.9c x1.

