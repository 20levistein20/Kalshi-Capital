# Cell drill-down: buy YES on rungs with a YES mid of 50-75c, 2.5-3.5 h before the close

Generated 2027-01-01 10:50Z by `scripts/cell.py`. Series: KXDIESELD; placebo (never pooled): KXAAAGASD. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +18.62c a contract, t 2.75, 3 losing of 23 close days, worst -69.5c, halves +12.54c / +24.21c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELD | 23 | 26 | 65.4c | 0.88 | +18.62c | 2.75 | 3 | -69.5c | +12.54c | +24.21c |
| KXAAAGASD (placebo) | 29 | 29 | 65.5c | 0.66 | -2.60c | -0.29 | 10 | -76.3c | -11.17c | +5.40c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 50-75c) | 23 | 23 | +18.62c | 2.75 | 3 | -69.5c | +12.54c | +24.21c |
| mirror (NO 25-50c) | 22 | 22 | -4.99c | -0.51 | 9 | -78.2c | -15.80c | +5.81c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 15 | +5.49c | 0.47 | 17 | -4.94c | -0.44 |
| 2 | 23 | +11.00c | 1.21 | 18 | +6.79c | 0.71 |
| 3 | 23 | +18.62c | 2.75 | 22 | -4.99c | -0.51 |
| 6 | 28 | +3.57c | 0.44 | 38 | -5.91c | -0.78 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | -71.47c | 1 | 1 | 69.5c | 274 | 274 |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

