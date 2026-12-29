# Cell drill-down: buy YES on rungs with a YES mid of 50-75c, 2.5-3.5 h before the close

Generated 2026-12-29 00:24Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 138.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +8.20c over 47 close days, t 1.39 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 29 | 29 | 65.5c | 0.66 | -2.60c | -0.29 | 10 | -76.3c | -11.17c | +5.40c |
| KXDIESELD | 23 | 26 | 65.4c | 0.88 | +18.62c | 2.75 | 3 | -69.5c | +12.54c | +24.21c |
| KXWTI (placebo) | 74 | 88 | 62.0c | 0.69 | +1.83c | 0.34 | 26 | -74.4c | -3.82c | +7.49c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 50-75c) | 47 | 52 | +8.20c | 1.39 | 12 | -76.3c | -4.89c | +20.75c |
| mirror (NO 25-50c) | 48 | 54 | -8.24c | -1.29 | 22 | -75.3c | -4.39c | -12.08c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 31 | +11.36c | 1.70 | 38 | +2.82c | 0.40 |
| 2 | 42 | +5.97c | 0.88 | 40 | +3.77c | 0.55 |
| 3 | 47 | +8.20c | 1.39 | 48 | -8.24c | -1.29 |
| 6 | 46 | +7.70c | 1.29 | 57 | -1.36c | -0.25 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +32.42c a day, 0 losing days, worst +32.4c. Displayed size at the quote taken: median 39, 10th percentile 39 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC22 +32.4c x1.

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

