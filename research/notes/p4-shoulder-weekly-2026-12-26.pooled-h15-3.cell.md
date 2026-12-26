# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 1.5-3 h before the close

Generated 2026-12-26 22:03Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD, KXAAAGASW, KXDIESELW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 6.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +7.37c a contract, t 2.52, 5 losing of 62 close days, worst -85.9c, halves +10.47c / +4.27c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 39 | 40 | 16.9c | 0.10 | +4.70c | 0.94 | 4 | -89.7c | +8.90c | +0.71c |
| KXDIESELD | 40 | 40 | 15.2c | 0.03 | +10.38c | 4.08 | 1 | -85.9c | +12.79c | +7.97c |
| KXAAAGASW | 3 | 4 | 15.5c | 0.25 | -19.86c | -0.58 | 1 | -87.8c | -87.80c | +14.11c |
| KXDIESELW | 1 | 1 | 20.0c | 0.00 | +16.96c | n/a | 0 | +17.0c | n/a | +16.96c |
| KXWTI (placebo) | 57 | 57 | 16.8c | 0.16 | -0.67c | -0.14 | 9 | -86.8c | +4.59c | -5.75c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 62 | 83 | +7.37c | 2.52 | 5 | -85.9c | +10.47c | +4.27c |
| mirror (YES 75-90c) | 58 | 71 | +1.53c | 0.42 | 10 | -84.9c | -1.83c | +4.89c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 2 | 62 | +7.37c | 2.52 | 58 | +1.53c | 0.42 |
| 3 | 74 | +5.31c | 1.75 | 55 | +4.08c | 1.15 |
| 6 | 90 | +3.29c | 1.10 | 65 | +3.18c | 0.90 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 2 rungs: net +16.52c a day, 0 losing days, worst +10.3c. Displayed size at the quote taken: median 1591, 10th percentile 1109 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC23 +22.7c x1; K:KXAAAGASD-26DEC24 +10.3c x1.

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

