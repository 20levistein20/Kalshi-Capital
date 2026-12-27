# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-27 00:19Z by `scripts/cell.py`. Series: KXNATGASW, KXBRENTW, KXGOLDW, KXSILVERW, KXCOPPERW. Spread at most 5c. Cells the caller says were tried before this one: 112.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 10 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASW | 3 | 3 | 16.8c | 0.00 | +14.42c | 45.53 | 0 | +14.1c | +15.05c | +14.10c |
| KXBRENTW | 3 | 3 | 16.0c | 0.00 | +14.12c | 3.92 | 0 | +8.4c | +8.42c | +16.97c |
| KXGOLDW | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXSILVERW | 1 | 1 | 18.5c | 0.00 | +16.96c | n/a | 0 | +17.0c | n/a | +16.96c |
| KXCOPPERW | 5 | 5 | 14.4c | 0.20 | -7.41c | -0.38 | 1 | -84.9c | +12.21c | -20.50c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 10 | 12 | +3.25c | 0.33 | 1 | -84.9c | +12.22c | -5.71c |
| mirror (YES 75-90c) | 9 | 10 | +14.91c | 10.60 | 0 | +10.3c | +15.31c | +14.59c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 10 | +3.25c | 0.33 | 9 | +14.91c | 10.60 |
| 2 | 12 | +1.79c | 0.19 | 12 | +14.80c | 16.14 |
| 3 | 16 | +7.60c | 1.76 | 14 | +6.43c | 0.92 |
| 6 | 17 | -3.44c | -0.50 | 17 | +1.82c | 0.32 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +9.37c | 0 | 1 | 12.0c | 1 | 1 |
| 90 | 1 | +8.42c | 0 | 1 | 10.0c | 1 | 1 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

