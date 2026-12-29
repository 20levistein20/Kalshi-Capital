# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-29 02:11Z by `scripts/cell.py`. Series: KXCOPPERW; placebo (never pooled): KXWTIW, KXNATGASW. Spread at most 5c. Cells the caller says were tried before this one: 8.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 5 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERW | 5 | 5 | 14.4c | 0.20 | -7.41c | -0.38 | 1 | -84.9c | +12.21c | -20.50c |
| KXWTIW (placebo) | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXNATGASW (placebo) | 3 | 3 | 16.8c | 0.00 | +14.42c | 45.53 | 0 | +14.1c | +15.05c | +14.10c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 5 | 5 | -7.41c | -0.38 | 1 | -84.9c | +12.21c | -20.50c |
| mirror (YES 75-90c) | 2 | 2 | +10.79c | n/a | 0 | +10.3c | +10.31c | +11.26c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 5 | -7.41c | -0.38 | 2 | +10.79c | n/a |
| 2 | 6 | -21.44c | -1.03 | 5 | +16.39c | 11.17 |
| 3 | 12 | +5.38c | 0.64 | 4 | +16.25c | 9.76 |
| 6 | 15 | +0.02c | 0.00 | 15 | -2.87c | -0.32 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

