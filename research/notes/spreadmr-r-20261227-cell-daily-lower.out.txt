# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 0.5-1.5 h before the close

Generated 2026-12-27 00:18Z by `scripts/cell.py`. Series: KXNATGASD, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 112.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +4.01c over 64 close days, t 1.29 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 50 | 84 | 82.7c | 0.87 | +3.86c | 0.87 | 6 | -88.3c | +3.18c | +4.53c |
| KXBRENTD | 22 | 22 | 84.0c | 0.91 | +5.03c | 0.81 | 2 | -86.8c | +4.42c | +5.63c |
| KXGOLDD | 25 | 25 | 82.9c | 0.88 | +3.26c | 0.50 | 3 | -87.8c | +6.89c | -0.10c |
| KXSILVERD | 24 | 24 | 82.8c | 0.79 | -5.57c | -0.65 | 5 | -89.7c | -9.54c | -1.60c |
| KXCOPPERD | 22 | 22 | 82.2c | 0.91 | +6.50c | 1.04 | 2 | -88.7c | +16.54c | -3.54c |
| KXWTI (placebo) | 35 | 35 | 83.1c | 0.86 | +0.89c | 0.15 | 5 | -86.8c | +3.13c | -1.23c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 64 | 143 | +4.01c | 1.29 | 13 | -84.5c | +0.02c | +7.99c |
| mirror (NO 10-25c) | 64 | 161 | +6.90c | 2.97 | 11 | -78.2c | +6.29c | +7.52c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 64 | +4.01c | 1.29 | 64 | +6.90c | 2.97 |
| 2 | 66 | -0.41c | -0.13 | 67 | +1.73c | 0.68 |
| 3 | 67 | -1.76c | -0.62 | 67 | +0.20c | 0.09 |
| 6 | 67 | +0.62c | 0.25 | 67 | +2.03c | 0.90 |

## Recorded books (the engine's own frames: real quotes with displayed size)

6 events on 4 close days, 7 rungs: net -22.19c a day, 2 losing days, worst -84.9c. Displayed size at the quote taken: median 500, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASD-26DEC2117 +14.1c x1; K:KXSILVERD-26DEC2117 +20.8c x1; K:KXNATGASD-26DEC2217 -84.9c x2; K:KXGOLDD-26DEC2317 +18.9c x1; K:KXNATGASD-26DEC2317 -82.1c x1; K:KXNATGASD-26DEC2417 +10.3c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +22.72c | 0 | 1 | 75.0c | 12 | 12 |
| 90 | 1 | +15.55c | 0 | 2 | 82.2c | 250 | 1 |
| 75 | 1 | +18.74c | 0 | 4 | 79.6c | 500 | 42 |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 1 | +17.45c | 0 | 2 | 81.0c | 520 | 500 |
| 30 | 1 | +18.88c | 0 | 1 | 79.5c | 6 | 6 |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 2 | +11.49c | 0 | 3 | 86.3c | 18 | 11 |

