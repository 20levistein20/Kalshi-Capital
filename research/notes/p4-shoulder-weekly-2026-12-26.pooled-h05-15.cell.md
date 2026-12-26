# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-26 22:02Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD, KXAAAGASW, KXDIESELW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 5.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +7.77c a contract, t 2.58, 4 losing of 56 close days, worst -86.8c, halves +8.78c / +6.75c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 39 | 40 | 16.2c | 0.05 | +9.10c | 2.56 | 2 | -86.8c | +13.99c | +4.45c |
| KXDIESELD | 27 | 28 | 15.0c | 0.04 | +9.16c | 2.57 | 1 | -81.1c | +13.13c | +5.48c |
| KXAAAGASW | 4 | 6 | 14.4c | 0.17 | -13.03c | -0.53 | 1 | -86.8c | -37.79c | +11.73c |
| KXDIESELW | 3 | 3 | 10.5c | 0.00 | +9.05c | 28.59 | 0 | +8.4c | +9.37c | +8.89c |
| KXWTI (placebo) | 31 | 31 | 16.2c | 0.13 | +1.55c | 0.26 | 4 | -85.9c | +7.64c | -4.16c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 56 | 73 | +7.77c | 2.58 | 4 | -86.8c | +8.78c | +6.75c |
| mirror (YES 75-90c) | 42 | 50 | -1.75c | -0.33 | 8 | -89.7c | -12.67c | +9.18c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 56 | +7.77c | 2.58 | 42 | -1.75c | -0.33 |
| 2 | 62 | +7.37c | 2.52 | 58 | +1.53c | 0.42 |
| 3 | 74 | +5.31c | 1.75 | 55 | +4.08c | 1.15 |
| 6 | 90 | +3.29c | 1.10 | 65 | +3.18c | 0.90 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +13.15c a day, 0 losing days, worst +13.2c. Displayed size at the quote taken: median 1134, 10th percentile 1134 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC23 +13.2c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 2 | +16.52c | 0 | 2 | 18.0c | 1591 | 1109 |
| 90 | 2 | +9.84c | 0 | 2 | 11.2c | 1032 | 1012 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 1 | +13.15c | 0 | 1 | 14.5c | 1134 | 1134 |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 1 | +16.01c | 0 | 1 | 17.5c | 2030 | 2030 |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

