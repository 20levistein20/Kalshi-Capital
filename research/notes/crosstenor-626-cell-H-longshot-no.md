# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.05-0.5 h before the close

Generated 2026-12-29 00:21Z by `scripts/cell.py`. Series: KXPLATINUMH, KXPALLADIUMH; placebo (never pooled): KXGOLDD. Spread at most 12c. Cells the caller says were tried before this one: 30.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 0 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXPLATINUMH | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXPALLADIUMH | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXGOLDD (placebo) | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 0 | 0 | n/a | n/a | 0 | n/a | n/a | n/a |
| mirror (YES 75-90c) | 0 | 0 | n/a | n/a | 0 | n/a | n/a | n/a |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 0.25 | 0 | n/a | n/a | 0 | n/a | n/a |
| 0.5 | 0 | n/a | n/a | 0 | n/a | n/a |
| 1 | 0 | n/a | n/a | 0 | n/a | n/a |
| 2 | 0 | n/a | n/a | 0 | n/a | n/a |

## Recorded books (the engine's own frames: real quotes with displayed size)

10 events on 1 close days, 30 rungs: net +8.56c a day, 0 losing days, worst +8.6c. Displayed size at the quote taken: median 14, 10th percentile 8 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXPALLADIUMH-26DEC2719 +6.8c x3; K:KXPLATINUMH-26DEC2719 +12.7c x8; K:KXPALLADIUMH-26DEC2720 +8.7c x4; K:KXPLATINUMH-26DEC2720 +11.1c x5; K:KXPALLADIUMH-26DEC2722 +12.2c x1; K:KXPLATINUMH-26DEC2722 +7.5c x2; K:KXPALLADIUMH-26DEC2723 +8.0c x4; K:KXPALLADIUMH-26DEC2801 +5.6c x1; K:KXPLATINUMH-26DEC2807 +6.5c x1; K:KXPALLADIUMH-26DEC2813 +6.5c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 1 | -4.34c | 1 | 121 | 14.3c | 14 | 1 |
| 45 | 2 | -17.91c | 1 | 132 | 15.3c | 14 | 1 |
| 30 | 2 | -11.54c | 2 | 130 | 14.5c | 14 | 1 |
| 20 | 2 | +1.23c | 1 | 78 | 13.9c | 14 | 1 |
| 10 | 1 | -13.64c | 1 | 21 | 13.7c | 15 | 5 |

