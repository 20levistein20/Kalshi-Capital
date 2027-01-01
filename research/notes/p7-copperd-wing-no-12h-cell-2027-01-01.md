# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 11.5-12.5 h before the close

Generated 2027-01-01 12:10Z by `scripts/cell.py`. Series: KXCOPPERD; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +2.11c a contract, t 3.93, 2 losing of 45 close days, worst -17.8c, halves +1.41c / +2.77c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 45 | 287 | 4.5c | 0.01 | +2.11c | 3.93 | 2 | -17.8c | +1.41c | +2.77c |
| KXWTI (placebo) | 79 | 296 | 5.0c | 0.06 | -3.05c | -1.18 | 7 | -96.9c | -7.13c | +0.92c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 45 | 45 | +2.11c | 3.93 | 2 | -17.8c | +1.41c | +2.77c |
| mirror (YES 90-98c) | 41 | 41 | +0.53c | 0.26 | 2 | -72.9c | -2.29c | +3.21c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 54 | -0.32c | -0.16 | 54 | +1.80c | 14.48 |
| 2 | 65 | +0.61c | 0.40 | 65 | +0.48c | 0.29 |
| 3 | 66 | -0.91c | -0.48 | 65 | -0.97c | -0.52 |
| 6 | 65 | +1.69c | 2.78 | 59 | +0.98c | 0.81 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 12 rungs: net +4.37c a day, 0 losing days, worst +3.0c. Displayed size at the quote taken: median 1, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2217 +3.7c x4; K:KXCOPPERD-26DEC2317 +4.7c x2; K:KXCOPPERD-26DEC2817 +3.0c x4; K:KXCOPPERD-26DEC2917 +6.1c x2.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 4 | -22.20c | 1 | 5 | 4.5c | 2 | 0 |
| 90 | 2 | -48.14c | 1 | 2 | 3.8c | 360 | 204 |
| 75 | 3 | -30.54c | 1 | 4 | 4.0c | 250 | 0 |
| 60 | 1 | -99.07c | 1 | 1 | 2.0c | 2 | 2 |
| 45 | 4 | -21.27c | 1 | 4 | 5.1c | 256 | 2 |
| 30 | 3 | +2.48c | 0 | 4 | 3.6c | 7 | 0 |
| 20 | 2 | -48.14c | 1 | 2 | 3.5c | 250 | 0 |
| 10 | 4 | +1.16c | 0 | 4 | 2.5c | 503 | 99 |

