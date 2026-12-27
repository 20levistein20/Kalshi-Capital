# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2026-12-27 00:19Z by `scripts/cell.py`. Series: KXNATGASD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 112.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +10.85c a contract, t 4.98, 2 losing of 49 close days, worst -86.8c, halves +9.42c / +12.21c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 49 | 91 | 16.0c | 0.02 | +10.85c | 4.98 | 2 | -86.8c | +9.42c | +12.21c |
| KXWTI (placebo) | 31 | 31 | 16.2c | 0.13 | +1.55c | 0.26 | 4 | -85.9c | +7.64c | -4.16c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 49 | 49 | +10.85c | 4.98 | 2 | -86.8c | +9.42c | +12.21c |
| mirror (YES 75-90c) | 51 | 51 | +3.48c | 0.81 | 6 | -88.3c | +2.79c | +4.15c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 49 | +10.85c | 4.98 | 51 | +3.48c | 0.81 |
| 2 | 52 | +0.06c | 0.01 | 55 | +2.41c | 0.60 |
| 3 | 50 | -5.85c | -1.20 | 51 | -0.35c | -0.08 |
| 6 | 51 | -5.00c | -0.95 | 51 | +6.27c | 1.78 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 3 rungs: net +16.74c a day, 0 losing days, worst +14.6c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASD-26DEC2217 +14.6c x2; K:KXNATGASD-26DEC2417 +18.9c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 1 | +16.02c | 0 | 2 | 18.0c | 500 | 500 |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 2 | +17.44c | 0 | 2 | 19.5c | 375 | 250 |

