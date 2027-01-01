# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 11.5-12.5 h before the close

Generated 2027-01-01 14:58Z by `scripts/cell.py`. Series: KXSILVERD; placebo (never pooled): KXCOPPERD. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +2.28c a contract, t 3.53, 2 losing of 51 close days, worst -22.8c, halves +1.83c / +2.70c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXSILVERD | 51 | 272 | 4.4c | 0.01 | +2.28c | 3.53 | 2 | -22.8c | +1.83c | +2.70c |
| KXCOPPERD (placebo) | 45 | 287 | 4.5c | 0.01 | +2.11c | 3.93 | 2 | -17.8c | +1.41c | +2.77c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 51 | 51 | +2.28c | 3.53 | 2 | -22.8c | +1.83c | +2.70c |
| mirror (YES 90-98c) | 50 | 50 | -0.26c | -0.12 | 4 | -82.4c | -3.41c | +2.89c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 47 | +3.08c | 10.30 | 45 | -1.25c | -0.41 |
| 2 | 65 | +1.52c | 0.98 | 66 | -5.04c | -1.53 |
| 3 | 67 | -0.95c | -0.43 | 67 | -2.61c | -1.03 |
| 6 | 66 | -0.21c | -0.11 | 67 | +1.24c | 0.78 |

## Recorded books (the engine's own frames: real quotes with displayed size)

8 events on 8 close days, 25 rungs: net +4.04c a day, 0 losing days, worst +2.8c. Displayed size at the quote taken: median 44, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXSILVERD-26DEC2117 +4.7c x3; K:KXSILVERD-26DEC2217 +2.8c x5; K:KXSILVERD-26DEC2317 +3.1c x3; K:KXSILVERD-26DEC2413 +5.6c x2; K:KXSILVERD-26DEC2817 +4.2c x2; K:KXSILVERD-26DEC2917 +4.7c x3; K:KXSILVERD-26DEC3017 +3.3c x4; K:KXSILVERD-26DEC3117 +4.0c x3.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 2 | +3.26c | 0 | 3 | 4.2c | 62 | 6 |
| 90 | 2 | +1.63c | 0 | 3 | 2.6c | 45 | 0 |
| 75 | 2 | +3.26c | 0 | 2 | 4.0c | 308 | 74 |
| 60 | 2 | +3.73c | 0 | 2 | 5.0c | 356 | 173 |
| 45 | 1 | +3.73c | 0 | 1 | 4.5c | 27 | 27 |
| 30 | 2 | +3.27c | 0 | 2 | 5.0c | 785 | 530 |
| 20 | 1 | +5.60c | 0 | 1 | 6.5c | 500 | 500 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

