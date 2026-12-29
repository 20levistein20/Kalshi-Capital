# Cell drill-down: buy NO on rungs with a YES mid of 25-50c, 0.5-1.5 h before the close

Generated 2026-12-29 00:25Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 138.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +5.00c over 38 close days, t 0.74 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 24 | 24 | 34.0c | 0.21 | +10.08c | 1.18 | 5 | -76.3c | +12.61c | +7.55c |
| KXDIESELD | 19 | 19 | 34.7c | 0.32 | -0.09c | -0.01 | 6 | -67.6c | +6.88c | -6.37c |
| KXWTI (placebo) | 44 | 44 | 37.1c | 0.39 | -4.29c | -0.58 | 17 | -76.3c | -7.12c | -1.46c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 25-50c) | 38 | 43 | +5.00c | 0.74 | 11 | -76.3c | +13.09c | -3.09c |
| mirror (YES 50-75c) | 32 | 36 | +9.62c | 1.42 | 9 | -77.3c | +0.76c | +18.48c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 38 | +5.00c | 0.74 | 32 | +9.62c | 1.42 |
| 2 | 40 | +3.49c | 0.51 | 42 | +7.10c | 1.08 |
| 3 | 49 | -7.30c | -1.15 | 46 | +9.34c | 1.59 |
| 6 | 56 | -0.27c | -0.05 | 45 | +9.42c | 1.57 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 1 | +30.47c | 0 | 1 | 32.5c | 1050 | 1050 |
| 75 | 1 | +32.42c | 0 | 1 | 36.5c | 15 | 15 |
| 60 | 1 | +26.58c | 0 | 1 | 28.5c | 52 | 52 |
| 45 | 1 | +34.38c | 0 | 1 | 36.5c | 2 | 2 |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 1 | +25.62c | 0 | 1 | 28.5c | 37 | 37 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

