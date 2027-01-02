# Cell drill-down: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close

Generated 2027-01-02 00:53Z by `scripts/cell.py`. Series: KXPALLADIUMH. Spread at most 10c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 0 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXPALLADIUMH | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 0-10c) | 0 | 0 | n/a | n/a | 0 | n/a | n/a | n/a |
| mirror (YES 90-100c) | 0 | 0 | n/a | n/a | 0 | n/a | n/a | n/a |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 0 | n/a | n/a | 0 | n/a | n/a |
| 2 | 0 | n/a | n/a | 0 | n/a | n/a |
| 3 | 0 | n/a | n/a | 0 | n/a | n/a |
| 6 | 0 | n/a | n/a | 0 | n/a | n/a |

## Recorded books (the engine's own frames: real quotes with displayed size)

25 events on 4 close days, 85 rungs: net +1.89c a day, 0 losing days, worst +1.5c. Displayed size at the quote taken: median 15, 10th percentile 13 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXPALLADIUMH-26DEC2719 +2.1c x8; K:KXPALLADIUMH-26DEC2720 +2.8c x4; K:KXPALLADIUMH-26DEC2722 +1.2c x4; K:KXPALLADIUMH-26DEC2723 +0.9c x5; K:KXPALLADIUMH-26DEC2801 +1.2c x4; K:KXPALLADIUMH-26DEC2812 +0.9c x2; K:KXPALLADIUMH-26DEC2817 +1.4c x2; K:KXPALLADIUMH-26DEC2823 +0.9c x4; K:KXPALLADIUMH-26DEC2911 +2.8c x2; K:KXPALLADIUMH-26DEC2912 +2.8c x1; K:KXPALLADIUMH-26DEC2913 +1.9c x1; K:KXPALLADIUMH-26DEC2914 +2.8c x3; K:KXPALLADIUMH-26DEC2923 +0.9c x3; K:KXPALLADIUMH-26DEC3005 +2.8c x1; K:KXPALLADIUMH-26DEC3006 +3.7c x1; K:KXPALLADIUMH-26DEC3012 +1.9c x2; K:KXPALLADIUMH-26DEC3013 +1.4c x2; K:KXPALLADIUMH-26DEC3023 +2.2c x19; K:KXPALLADIUMH-26DEC3100 +1.1c x5; K:KXPALLADIUMH-26DEC3101 +1.2c x3; K:KXPALLADIUMH-26DEC3111 +0.9c x4; K:KXPALLADIUMH-26DEC3112 +0.9c x1; K:KXPALLADIUMH-26DEC3113 +3.7c x1; K:KXPALLADIUMH-26DEC3114 +0.9c x1; K:KXPALLADIUMH-26DEC3117 +2.3c x2.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 4 | -0.36c | 2 | 484 | 5.1c | 15 | 14 |
| 45 | 4 | -2.47c | 3 | 589 | 5.2c | 15 | 14 |
| 30 | 4 | -2.17c | 3 | 475 | 5.3c | 15 | 14 |
| 20 | 4 | -1.12c | 3 | 333 | 5.2c | 15 | 14 |
| 10 | 4 | -1.10c | 2 | 174 | 5.2c | 15 | 7 |

