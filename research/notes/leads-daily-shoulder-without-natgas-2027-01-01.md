# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2027-01-01 06:52Z by `scripts/cell.py`. Series: KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXSILVERD, KXTTFD, KXWTI; placebo (never pooled): KXNATGASD. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +6.93c a contract, t 3.44, 12 losing of 88 close days, worst -81.1c, halves +7.96c / +5.90c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 39 | 40 | 16.2c | 0.05 | +9.10c | 2.56 | 2 | -86.8c | +13.99c | +4.45c |
| KXBRENTD | 34 | 35 | 15.7c | 0.06 | +7.98c | 2.01 | 2 | -85.9c | +8.24c | +7.73c |
| KXCOPPERD | 23 | 23 | 15.5c | 0.09 | +4.59c | 0.74 | 2 | -89.7c | +3.21c | +5.86c |
| KXDIESELD | 27 | 28 | 15.0c | 0.04 | +9.16c | 2.57 | 1 | -81.1c | +13.13c | +5.48c |
| KXGOLDD | 29 | 29 | 16.4c | 0.10 | +4.26c | 0.76 | 3 | -84.0c | +6.43c | +2.24c |
| KXSILVERD | 28 | 28 | 16.4c | 0.07 | +7.34c | 1.48 | 2 | -86.8c | +7.17c | +7.51c |
| KXTTFD | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXWTI | 32 | 32 | 16.3c | 0.12 | +2.09c | 0.37 | 4 | -85.9c | +7.63c | -3.44c |
| KXNATGASD (placebo) | 49 | 91 | 16.0c | 0.02 | +10.85c | 4.98 | 2 | -86.8c | +9.42c | +12.21c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 88 | 212 | +6.93c | 3.44 | 12 | -81.1c | +7.96c | +5.90c |
| mirror (YES 75-90c) | 87 | 178 | +1.80c | 0.62 | 20 | -89.7c | -2.18c | +5.70c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 88 | +6.93c | 3.44 | 87 | +1.80c | 0.62 |
| 2 | 103 | +3.84c | 1.80 | 97 | +1.26c | 0.58 |
| 3 | 106 | +2.74c | 1.36 | 99 | +1.19c | 0.56 |
| 6 | 112 | +2.61c | 1.31 | 101 | +2.17c | 1.09 |

## Recorded books (the engine's own frames: real quotes with displayed size)

15 events on 8 close days, 16 rungs: net +6.29c a day, 1 losing days, worst -39.7c. Displayed size at the quote taken: median 431, 10th percentile 42 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXWTI-26DEC2118 +12.2c x1; K:KXCOPPERD-26DEC2217 +16.0c x1; K:KXWTI-26DEC2218 +12.2c x1; K:KXAAAGASD-26DEC23 +13.2c x1; K:KXWTI-26DEC2318 +14.1c x1; K:KXCOPPERD-26DEC2413 +9.4c x1; K:KXCOPPERD-26DEC2817 +16.0c x1; K:KXWTI-26DEC2818 +13.2c x1; K:KXAAAGASD-26DEC29 +9.4c x1; K:KXGOLDD-26DEC2917 +14.1c x1; K:KXWTI-26DEC2918 +13.2c x1; K:KXBRENTD-26DEC3017 +9.4c x1; K:KXGOLDD-26DEC3017 -88.7c x1; K:KXGOLDD-26DEC3117 +12.2c x1; K:KXWTI-26DEC3118 +15.6c x2.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 6 | -0.91c | 1 | 12 | 15.9c | 174 | 8 |
| 90 | 6 | +12.49c | 0 | 12 | 14.1c | 500 | 0 |
| 75 | 6 | +11.66c | 0 | 8 | 13.8c | 500 | 49 |
| 60 | 6 | -2.76c | 1 | 11 | 16.3c | 501 | 296 |
| 45 | 7 | +6.20c | 1 | 11 | 14.1c | 239 | 43 |
| 30 | 4 | +4.47c | 1 | 6 | 18.5c | 1040 | 52 |
| 20 | 3 | -18.89c | 1 | 3 | 16.2c | 209 | 18 |
| 10 | 2 | +15.78c | 0 | 3 | 17.8c | 110 | 21 |

