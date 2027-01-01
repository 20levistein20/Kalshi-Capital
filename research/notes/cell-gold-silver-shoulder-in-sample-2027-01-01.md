# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2027-01-01 18:48Z by `scripts/cell.py`. Series: KXGOLDD, KXSILVERD. Spread at most 5c. Cells the caller says were tried before this one: 800.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +6.17c over 41 close days, t 1.46 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | 29 | 29 | 16.4c | 0.10 | +4.26c | 0.76 | 3 | -84.0c | +6.43c | +2.24c |
| KXSILVERD | 28 | 28 | 16.4c | 0.07 | +7.34c | 1.48 | 2 | -86.8c | +7.17c | +7.51c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 41 | 57 | +6.17c | 1.46 | 4 | -86.8c | +6.62c | +5.74c |
| mirror (YES 75-90c) | 40 | 50 | -1.54c | -0.27 | 7 | -89.7c | -5.86c | +2.78c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 41 | +6.17c | 1.46 | 40 | -1.54c | -0.27 |
| 2 | 62 | -1.79c | -0.39 | 60 | -3.61c | -0.74 |
| 3 | 65 | -1.77c | -0.44 | 66 | -5.39c | -1.13 |
| 6 | 67 | +7.34c | 2.65 | 67 | +2.24c | 0.65 |

## Recorded books (the engine's own frames: real quotes with displayed size)

3 events on 3 close days, 3 rungs: net -20.81c a day, 1 losing days, worst -88.7c. Displayed size at the quote taken: median 42, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXGOLDD-26DEC2917 +14.1c x1; K:KXGOLDD-26DEC3017 -88.7c x1; K:KXGOLDD-26DEC3117 +12.2c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 4 | +10.55c | 0 | 5 | 12.2c | 40 | 6 |
| 90 | 2 | +10.78c | 0 | 3 | 12.5c | 0 | 0 |
| 75 | 2 | +17.45c | 0 | 2 | 19.0c | 287 | 49 |
| 60 | 4 | -11.60c | 1 | 5 | 15.5c | 511 | 73 |
| 45 | 3 | -22.39c | 1 | 4 | 12.1c | 272 | 37 |
| 30 | 3 | -17.00c | 1 | 3 | 18.2c | 1055 | 1025 |
| 20 | 1 | -89.69c | 1 | 1 | 12.0c | 18 | 18 |
| 10 | 1 | +18.88c | 0 | 1 | 22.0c | 565 | 565 |

