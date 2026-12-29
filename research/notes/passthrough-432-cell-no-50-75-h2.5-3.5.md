# Cell drill-down: buy NO on rungs with a YES mid of 50-75c, 2.5-3.5 h before the close

Generated 2026-12-29 00:25Z by `scripts/cell.py`. Series: KXAAAGASD, KXDIESELD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 138.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): LOSES: -13.84c a contract over 47 close days.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 29 | 29 | 65.5c | 0.66 | -2.72c | -0.31 | 19 | -46.7c | +5.71c | -10.58c |
| KXDIESELD | 23 | 26 | 65.4c | 0.88 | -24.61c | -3.60 | 20 | -51.7c | -18.77c | -29.96c |
| KXWTI (placebo) | 74 | 88 | 62.0c | 0.69 | -6.72c | -1.24 | 48 | -53.8c | -1.22c | -12.22c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 50-75c) | 47 | 52 | -13.84c | -2.35 | 35 | -47.7c | -1.03c | -26.11c |
| mirror (YES 25-50c) | 48 | 54 | +2.36c | 0.37 | 26 | -51.7c | -1.92c | +6.65c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 31 | -17.23c | -2.57 | 38 | -9.08c | -1.28 |
| 2 | 42 | -11.78c | -1.73 | 40 | -9.84c | -1.44 |
| 3 | 47 | -13.84c | -2.35 | 48 | +2.36c | 0.37 |
| 6 | 46 | -13.94c | -2.37 | 57 | -4.16c | -0.76 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net -36.60c a day, 1 losing days, worst -36.6c. Displayed size at the quote taken: median 2172, 10th percentile 2172 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC22 -36.6c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +67.50c | 0 | 1 | 69.5c | 18 | 18 |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

