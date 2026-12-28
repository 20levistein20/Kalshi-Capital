# Cell drill-down: buy YES on rungs with a YES mid of 50-75c, 5.5-6.5 h before the close

Generated 2026-12-28 20:18Z by `scripts/cell.py`. Series: KXNATGASD; placebo (never pooled): KXWTI, KXBRENTD. Spread at most 5c. Cells the caller says were tried before this one: 210.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +2.38c over 56 close days, t 0.41 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 56 | 359 | 62.8c | 0.70 | +2.38c | 0.41 | 20 | -68.5c | +2.10c | +2.67c |
| KXWTI (placebo) | 82 | 149 | 63.0c | 0.62 | -4.00c | -0.80 | 35 | -69.5c | +2.73c | -10.72c |
| KXBRENTD (placebo) | 64 | 111 | 63.5c | 0.61 | -4.83c | -0.81 | 26 | -74.4c | -5.55c | -4.10c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 50-75c) | 56 | 56 | +2.38c | 0.41 | 20 | -68.5c | +2.10c | +2.67c |
| mirror (NO 25-50c) | 52 | 52 | -8.88c | -1.39 | 24 | -68.0c | -4.81c | -12.96c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 51 | +0.78c | 0.12 | 49 | +6.89c | 1.14 |
| 2 | 54 | -1.26c | -0.20 | 52 | -3.61c | -0.60 |
| 3 | 52 | +1.30c | 0.21 | 51 | -5.56c | -0.87 |
| 6 | 56 | +2.38c | 0.41 | 52 | -8.88c | -1.39 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 31 rungs: net -3.02c a day, 2 losing days, worst -43.9c. Displayed size at the quote taken: median 500, 10th percentile 1 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASD-26DEC2117 +35.0c x7; K:KXNATGASD-26DEC2217 -43.9c x9; K:KXNATGASD-26DEC2317 -38.3c x7; K:KXNATGASD-26DEC2417 +35.1c x8.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 1 | +33.40c | 0 | 1 | 63.0c | 505 | 505 |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 1 | +31.45c | 0 | 1 | 66.5c | 500 | 500 |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 1 | +24.65c | 0 | 1 | 72.5c | 500 | 500 |

