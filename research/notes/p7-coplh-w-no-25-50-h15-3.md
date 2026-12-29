# Cell drill-down: buy NO on rungs with a YES mid of 25-50c, 1.5-3 h before the close

Generated 2026-12-29 02:11Z by `scripts/cell.py`. Series: KXCOPPERW; placebo (never pooled): KXWTIW, KXNATGASW. Spread at most 5c. Cells the caller says were tried before this one: 8.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 6 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERW | 6 | 6 | 35.5c | 0.50 | -17.71c | -0.85 | 3 | -68.5c | -1.87c | -33.55c |
| KXWTIW (placebo) | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXNATGASW (placebo) | 2 | 2 | 29.0c | 0.00 | +26.59c | n/a | 0 | +23.7c | +29.50c | +23.68c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 25-50c) | 6 | 6 | -17.71c | -0.85 | 3 | -68.5c | -1.87c | -33.55c |
| mirror (YES 50-75c) | 5 | 5 | +31.49c | 8.23 | 0 | +24.6c | +40.78c | +25.30c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 2 | -66.59c | n/a | 5 | +34.78c | 29.32 |
| 2 | 6 | -17.71c | -0.85 | 5 | +31.49c | 8.23 |
| 3 | 1 | -57.73c | n/a | 13 | +16.70c | 1.66 |
| 6 | 10 | -7.15c | -0.42 | 11 | +16.05c | 1.31 |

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

