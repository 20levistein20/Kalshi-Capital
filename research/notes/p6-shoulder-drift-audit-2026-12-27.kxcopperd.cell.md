# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-27 02:39Z by `scripts/cell.py`. Series: KXCOPPERD. Spread at most 5c. Cells the caller says were tried before this one: 146.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +4.59c over 23 close days, t 0.74 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 23 | 23 | 15.5c | 0.09 | +4.59c | 0.74 | 2 | -89.7c | +3.21c | +5.86c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 23 | 23 | +4.59c | 0.74 | 2 | -89.7c | +3.21c | +5.86c |
| mirror (YES 75-90c) | 22 | 22 | +6.50c | 1.04 | 2 | -88.7c | +16.54c | -3.54c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 23 | +4.59c | 0.74 | 22 | +6.50c | 1.04 |
| 2 | 37 | +3.74c | 0.75 | 36 | +2.39c | 0.46 |
| 3 | 52 | +5.24c | 1.45 | 46 | -4.89c | -0.84 |
| 6 | 62 | +0.89c | 0.23 | 61 | -2.44c | -0.53 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 2 rungs: net +12.69c a day, 0 losing days, worst +9.4c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2217 +16.0c x1; K:KXCOPPERD-26DEC2413 +9.4c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +17.92c | 0 | 1 | 20.0c | 500 | 500 |
| 90 | 1 | +18.88c | 0 | 1 | 21.0c | 500 | 500 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 1 | +9.37c | 0 | 1 | 10.5c | 500 | 500 |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 1 | +8.42c | 0 | 1 | 10.0c | 110 | 110 |

