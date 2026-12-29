# Cell drill-down: buy YES on rungs with a YES mid of 90-100c, 0.5-1.5 h before the close

Generated 2026-12-29 02:11Z by `scripts/cell.py`. Series: KXCOPPERD; placebo (never pooled): KXGOLDD, KXSILVERD. Spread at most 5c. Cells the caller says were tried before this one: 8.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): unproven: no losing day in 55 (a short-tail book has shown nothing until it has lost).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 55 | 112 | 96.9c | 1.00 | +1.76c | 14.57 | 0 | +0.9c | +1.65c | +1.88c |
| KXGOLDD (placebo) | 64 | 91 | 96.2c | 0.98 | +0.43c | 0.24 | 2 | -99.1c | +3.23c | -2.38c |
| KXSILVERD (placebo) | 59 | 85 | 96.4c | 0.96 | -2.47c | -0.86 | 3 | -99.1c | +2.68c | -7.44c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 90-100c) | 55 | 55 | +1.76c | 14.57 | 0 | +0.9c | +1.65c | +1.88c |
| mirror (NO 0-10c) | 55 | 55 | -0.26c | -0.14 | 2 | -98.1c | +2.08c | -2.52c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 55 | +1.76c | 14.57 | 55 | -0.26c | -0.14 |
| 2 | 65 | +0.52c | 0.31 | 65 | +0.59c | 0.38 |
| 3 | 66 | -0.71c | -0.39 | 66 | -0.86c | -0.46 |
| 6 | 59 | +0.64c | 0.51 | 65 | +1.85c | 3.03 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 7 rungs: net +3.19c a day, 0 losing days, worst +0.9c. Displayed size at the quote taken: median 500, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2117 +2.5c x3; K:KXCOPPERD-26DEC2217 +0.9c x1; K:KXCOPPERD-26DEC2413 +8.4c x1; K:KXCOPPERD-26DEC2817 +0.9c x2.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 2 | +2.56c | 0 | 3 | 96.1c | 0 | 0 |
| 90 | 2 | +1.40c | 0 | 2 | 97.5c | 7 | 0 |
| 75 | 2 | +1.24c | 0 | 5 | 97.5c | 190 | 0 |
| 60 | 2 | +4.67c | 0 | 2 | 94.2c | 250 | 0 |
| 45 | 2 | +1.94c | 0 | 5 | 97.1c | 39 | 0 |
| 30 | 2 | +2.80c | 0 | 2 | 95.8c | 500 | 500 |
| 20 | 1 | +0.93c | 0 | 1 | 97.5c | 500 | 500 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

