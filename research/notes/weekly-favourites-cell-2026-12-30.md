# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 2-6 h before the close

Generated 2026-12-30 13:03Z by `scripts/cell.py`. Series: KXBRENTW, KXNATGASW, KXGOLDW, KXSILVERW, KXCOPPERW; placebo (never pooled): KXWTIW, KXBRENTD, KXNATGASD, KXGOLDD. Spread at most 5c. Cells the caller says were tried before this one: 60.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 13 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTW | 5 | 5 | 82.2c | 1.00 | +16.21c | 7.03 | 0 | +10.3c | +17.46c | +15.38c |
| KXNATGASW | 4 | 4 | 84.4c | 1.00 | +13.87c | 7.93 | 0 | +9.4c | +14.10c | +13.64c |
| KXGOLDW | 5 | 5 | 81.3c | 1.00 | +16.97c | 9.76 | 0 | +12.2c | +13.62c | +19.20c |
| KXSILVERW | 3 | 3 | 84.7c | 1.00 | +13.15c | 13.89 | 0 | +11.3c | +14.10c | +12.68c |
| KXCOPPERW | 5 | 5 | 80.7c | 1.00 | +17.16c | 12.57 | 0 | +13.2c | +14.10c | +19.20c |
| KXWTIW (placebo) | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXBRENTD (placebo) | 50 | 50 | 83.7c | 0.92 | +6.36c | 1.66 | 4 | -90.6c | +10.19c | +2.53c |
| KXNATGASD (placebo) | 55 | 130 | 83.4c | 0.87 | +2.77c | 0.68 | 8 | -88.7c | -2.50c | +7.84c |
| KXGOLDD (placebo) | 52 | 54 | 84.4c | 0.81 | -5.44c | -0.98 | 10 | -90.6c | -8.71c | -2.17c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 13 | 22 | +15.65c | 15.56 | 0 | +9.4c | +14.77c | +16.41c |
| mirror (NO 10-25c) | 13 | 19 | +3.29c | 0.38 | 2 | -87.8c | +6.89c | +0.20c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 9 | +14.91c | 10.60 | 11 | +4.94c | 0.54 |
| 2 | 13 | +15.41c | 14.81 | 13 | +3.40c | 0.39 |
| 3 | 14 | +6.80c | 0.97 | 16 | +8.87c | 2.00 |
| 4 | 17 | +3.72c | 0.54 | 15 | +2.59c | 0.35 |
| 5 | 16 | +1.33c | 0.19 | 17 | +6.16c | 1.24 |
| 6 | 17 | +2.06c | 0.36 | 17 | -1.30c | -0.19 |
| 9 | 17 | -2.70c | -0.40 | 17 | +6.37c | 1.52 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 1 close days, 2 rungs: net +14.12c a day, 0 losing days, worst +14.1c. Displayed size at the quote taken: median 360, 10th percentile 220 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERW-26DEC2413 +18.9c x1; K:KXGOLDW-26DEC2413 +9.4c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +16.96c | 0 | 1 | 81.5c | 6 | 6 |
| 90 | 1 | +11.26c | 0 | 1 | 87.0c | 500 | 500 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 1 | +8.42c | 0 | 1 | 89.5c | 500 | 500 |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

