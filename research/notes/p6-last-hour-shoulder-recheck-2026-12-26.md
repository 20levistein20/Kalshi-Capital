# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-26 13:19Z by `scripts/cell.py`. Series: KXGOLDD, KXSILVERD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 8.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +5.98c over 40 close days, t 1.38 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | 28 | 28 | 16.6c | 0.11 | +4.11c | 0.71 | 3 | -84.0c | +7.04c | +1.18c |
| KXSILVERD | 27 | 27 | 16.3c | 0.07 | +6.91c | 1.35 | 2 | -86.8c | +6.27c | +7.51c |
| KXWTI (placebo) | 30 | 30 | 16.2c | 0.13 | +1.10c | 0.18 | 4 | -85.9c | +7.14c | -4.93c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 40 | 55 | +5.98c | 1.38 | 4 | -86.8c | +6.73c | +5.23c |
| mirror (YES 75-90c) | 37 | 47 | -0.03c | -0.01 | 6 | -88.7c | -2.34c | +2.16c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 40 | +5.98c | 1.38 | 37 | -0.03c | -0.01 |
| 2 | 58 | -1.14c | -0.24 | 56 | -5.04c | -0.97 |
| 3 | 61 | -1.96c | -0.46 | 62 | -6.69c | -1.33 |
| 6 | 63 | +7.72c | 2.65 | 63 | +1.52c | 0.42 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +9.37c | 0 | 1 | 10.5c | 6 | 6 |
| 90 | 1 | +10.31c | 0 | 1 | 12.5c | 0 | 0 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 1 | +18.88c | 0 | 1 | 22.0c | 565 | 565 |

