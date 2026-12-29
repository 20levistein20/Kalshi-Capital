# Cell drill-down: buy YES on rungs with a YES mid of 25-50c, 2.5-3.5 h before the close

Generated 2026-12-29 00:24Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 138.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +1.45c over 49 close days, t 0.23 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 32 | 33 | 36.5c | 0.42 | +4.47c | 0.52 | 18 | -51.7c | -8.08c | +17.02c |
| KXDIESELD | 23 | 23 | 35.8c | 0.35 | -4.21c | -0.45 | 15 | -50.7c | +5.37c | -12.99c |
| KXWTI (placebo) | 72 | 81 | 36.3c | 0.32 | -5.47c | -1.02 | 47 | -51.7c | -9.01c | -1.93c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 25-50c) | 49 | 55 | +1.45c | 0.23 | 27 | -51.7c | -2.54c | +5.29c |
| mirror (NO 50-75c) | 46 | 51 | -14.98c | -2.56 | 35 | -47.7c | -4.26c | -25.70c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 38 | -11.31c | -1.66 | 32 | -15.50c | -2.28 |
| 2 | 40 | -9.55c | -1.40 | 42 | -12.90c | -1.95 |
| 3 | 49 | +1.45c | 0.23 | 46 | -14.98c | -2.56 |
| 6 | 56 | -5.25c | -0.98 | 45 | -15.62c | -2.62 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net -51.75c a day, 1 losing days, worst -51.7c. Displayed size at the quote taken: median 3809, 10th percentile 3809 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC28 -51.8c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 1 | -34.55c | 1 | 1 | 32.5c | 88 | 88 |
| 75 | 1 | -40.67c | 1 | 1 | 36.5c | 1045 | 1045 |
| 60 | 1 | -30.45c | 1 | 1 | 28.5c | 7 | 7 |
| 45 | 1 | -38.64c | 1 | 1 | 36.5c | 1006 | 1006 |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 1 | -31.47c | 1 | 1 | 28.5c | 421 | 421 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

