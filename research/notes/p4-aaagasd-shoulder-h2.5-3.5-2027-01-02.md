# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 2.5-3.5 h before the close

Generated 2027-01-02 17:53Z by `scripts/cell.py`. Series: KXAAAGASD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 801.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +5.39c over 46 close days, t 1.33 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 46 | 47 | 15.9c | 0.09 | +5.39c | 1.33 | 4 | -86.8c | +10.25c | +0.53c |
| KXWTI (placebo) | 78 | 89 | 16.2c | 0.12 | +0.45c | 0.12 | 11 | -88.7c | +1.37c | -0.47c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 46 | 46 | +5.39c | 1.33 | 4 | -86.8c | +10.25c | +0.53c |
| mirror (YES 75-90c) | 34 | 34 | +0.47c | 0.09 | 5 | -88.7c | -9.25c | +10.20c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 39 | +9.10c | 2.56 | 27 | -6.91c | -0.90 |
| 2 | 39 | +4.70c | 0.94 | 37 | -2.59c | -0.43 |
| 3 | 46 | +5.39c | 1.33 | 34 | +0.47c | 0.09 |
| 6 | 68 | +0.10c | 0.02 | 41 | +0.64c | 0.12 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 2 rungs: net +11.73c a day, 0 losing days, worst +10.3c. Displayed size at the quote taken: median 1074, 10th percentile 91 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC23 +13.2c x1; K:KXAAAGASD-26DEC24 +10.3c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 2 | +16.52c | 0 | 2 | 18.0c | 1591 | 1109 |
| 90 | 2 | +9.84c | 0 | 2 | 11.2c | 1032 | 1012 |
| 75 | 1 | +19.83c | 0 | 1 | 21.5c | 50 | 50 |
| 60 | 3 | +16.65c | 0 | 3 | 18.7c | 88 | 79 |
| 45 | 2 | +15.53c | 0 | 2 | 17.8c | 1020 | 1 |
| 30 | 2 | +12.21c | 0 | 2 | 14.2c | 1022 | 13 |
| 20 | 1 | +7.48c | 0 | 1 | 10.0c | 13 | 13 |
| 10 | 1 | +11.26c | 0 | 1 | 14.0c | 1 | 1 |

