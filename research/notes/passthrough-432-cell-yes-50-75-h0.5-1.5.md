# Cell drill-down: buy YES on rungs with a YES mid of 50-75c, 0.5-1.5 h before the close

Generated 2026-12-29 00:26Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 138.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +11.36c over 31 close days, t 1.7 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 19 | 19 | 64.5c | 0.79 | +11.73c | 1.34 | 4 | -70.5c | +11.02c | +12.37c |
| KXDIESELD | 15 | 17 | 64.8c | 0.71 | +5.49c | 0.47 | 4 | -73.4c | -11.10c | +20.01c |
| KXWTI (placebo) | 35 | 35 | 62.1c | 0.60 | -4.80c | -0.57 | 14 | -75.3c | -13.85c | +3.75c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 50-75c) | 31 | 34 | +11.36c | 1.70 | 8 | -70.5c | +6.37c | +16.03c |
| mirror (NO 25-50c) | 38 | 41 | +2.82c | 0.40 | 12 | -76.3c | +11.26c | -5.62c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 31 | +11.36c | 1.70 | 38 | +2.82c | 0.40 |
| 2 | 42 | +5.97c | 0.88 | 40 | +3.77c | 0.55 |
| 3 | 47 | +8.20c | 1.39 | 48 | -8.24c | -1.29 |
| 6 | 46 | +7.70c | 1.29 | 57 | -1.36c | -0.25 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | -71.47c | 1 | 1 | 69.5c | 274 | 274 |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

