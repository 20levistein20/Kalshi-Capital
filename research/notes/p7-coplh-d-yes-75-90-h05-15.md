# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 0.5-1.5 h before the close

Generated 2026-12-29 02:11Z by `scripts/cell.py`. Series: KXCOPPERD; placebo (never pooled): KXGOLDD, KXSILVERD. Spread at most 5c. Cells the caller says were tried before this one: 8.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +6.50c over 22 close days, t 1.04 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 22 | 22 | 82.2c | 0.91 | +6.50c | 1.04 | 2 | -88.7c | +16.54c | -3.54c |
| KXGOLDD (placebo) | 25 | 25 | 82.9c | 0.88 | +3.26c | 0.50 | 3 | -87.8c | +6.89c | -0.10c |
| KXSILVERD (placebo) | 24 | 24 | 82.8c | 0.79 | -5.57c | -0.65 | 5 | -89.7c | -9.54c | -1.60c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 22 | 22 | +6.50c | 1.04 | 2 | -88.7c | +16.54c | -3.54c |
| mirror (NO 10-25c) | 22 | 22 | +4.46c | 0.69 | 2 | -89.7c | +3.21c | +5.71c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 22 | +6.50c | 1.04 | 22 | +4.46c | 0.69 |
| 2 | 33 | +1.90c | 0.34 | 38 | +1.58c | 0.30 |
| 3 | 41 | -3.93c | -0.64 | 50 | +5.42c | 1.44 |
| 6 | 62 | -1.62c | -0.36 | 61 | +1.27c | 0.32 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 1 | +10.31c | 0 | 1 | 87.5c | 500 | 500 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 1 | +10.31c | 0 | 1 | 87.5c | 501 | 501 |

