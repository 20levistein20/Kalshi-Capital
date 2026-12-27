# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 0.5-1.5 h before the close

Generated 2026-12-27 00:19Z by `scripts/cell.py`. Series: KXNATGASW, KXBRENTW, KXGOLDW, KXSILVERW, KXCOPPERW. Spread at most 5c. Cells the caller says were tried before this one: 112.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 9 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASW | 2 | 2 | 81.0c | 1.00 | +16.49c | n/a | 0 | +13.2c | +19.83c | +13.15c |
| KXBRENTW | 4 | 4 | 79.1c | 1.00 | +18.88c | 24.15 | 0 | +17.0c | +19.83c | +17.92c |
| KXGOLDW | 2 | 2 | 86.8c | 1.00 | +11.26c | n/a | 0 | +11.3c | +11.26c | +11.26c |
| KXSILVERW | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXCOPPERW | 2 | 2 | 87.5c | 1.00 | +10.79c | n/a | 0 | +10.3c | +10.31c | +11.26c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 9 | 10 | +14.91c | 10.60 | 0 | +10.3c | +15.31c | +14.59c |
| mirror (NO 10-25c) | 11 | 13 | +4.94c | 0.54 | 1 | -84.9c | +12.98c | -1.77c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 9 | +14.91c | 10.60 | 11 | +4.94c | 0.54 |
| 2 | 13 | +15.41c | 14.81 | 13 | +3.40c | 0.39 |
| 3 | 14 | +6.80c | 0.97 | 16 | +8.87c | 2.00 |
| 6 | 17 | +2.06c | 0.36 | 17 | -1.30c | -0.19 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +8.42c a day, 0 losing days, worst +8.4c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERW-26DEC2413 +8.4c x1.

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

