# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-27 00:18Z by `scripts/cell.py`. Series: KXNATGASD, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 112.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +7.40c a contract, t 3.25, 8 losing of 64 close days, worst -78.2c, halves +6.51c / +8.28c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 49 | 91 | 16.0c | 0.02 | +10.85c | 4.98 | 2 | -86.8c | +9.42c | +12.21c |
| KXBRENTD | 34 | 35 | 15.7c | 0.06 | +7.98c | 2.01 | 2 | -85.9c | +8.24c | +7.73c |
| KXGOLDD | 29 | 29 | 16.4c | 0.10 | +4.26c | 0.76 | 3 | -84.0c | +6.43c | +2.24c |
| KXSILVERD | 28 | 28 | 16.4c | 0.07 | +7.34c | 1.48 | 2 | -86.8c | +7.17c | +7.51c |
| KXCOPPERD | 23 | 23 | 15.5c | 0.09 | +4.59c | 0.74 | 2 | -89.7c | +3.21c | +5.86c |
| KXWTI (placebo) | 31 | 31 | 16.2c | 0.13 | +1.55c | 0.26 | 4 | -85.9c | +7.64c | -4.16c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 64 | 163 | +7.40c | 3.25 | 8 | -78.2c | +6.51c | +8.28c |
| mirror (YES 75-90c) | 64 | 147 | +4.32c | 1.53 | 13 | -84.5c | +0.96c | +7.69c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 64 | +7.40c | 3.25 | 64 | +4.32c | 1.53 |
| 2 | 67 | +1.74c | 0.70 | 66 | -0.99c | -0.33 |
| 3 | 67 | +0.96c | 0.44 | 67 | -2.26c | -0.78 |
| 6 | 67 | +2.24c | 1.05 | 67 | +0.50c | 0.20 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 2 close days, 5 rungs: net +14.71c a day, 0 losing days, worst +14.1c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2217 +16.0c x1; K:KXNATGASD-26DEC2217 +14.6c x2; K:KXCOPPERD-26DEC2413 +9.4c x1; K:KXNATGASD-26DEC2417 +18.9c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +13.64c | 0 | 2 | 15.2c | 253 | 6 |
| 90 | 1 | +14.59c | 0 | 2 | 16.8c | 250 | 0 |
| 75 | 1 | +16.02c | 0 | 2 | 18.0c | 500 | 500 |
| 60 | 1 | +9.37c | 0 | 1 | 10.5c | 500 | 500 |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 2 | +15.38c | 0 | 4 | 17.8c | 375 | 110 |

