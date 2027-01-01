# Cell drill-down: buy YES on rungs with a YES mid of 90-98c, 2.5-3.5 h before the close

Generated 2027-01-01 08:51Z by `scripts/cell.py`. Series: KXAAAGASD; placebo (never pooled): KXDIESELD. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +3.01c a contract, t 3.65, 1 losing of 64 close days, worst -46.7c, halves +2.01c / +4.02c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 64 | 71 | 95.1c | 0.99 | +3.01c | 3.65 | 1 | -46.7c | +2.01c | +4.02c |
| KXDIESELD (placebo) | 66 | 83 | 95.0c | 0.99 | +2.26c | 1.44 | 1 | -98.1c | +3.45c | +1.07c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 90-98c) | 64 | 64 | +3.01c | 3.65 | 1 | -46.7c | +2.01c | +4.02c |
| mirror (NO 2-10c) | 72 | 72 | +1.11c | 0.59 | 2 | -92.5c | +0.63c | +1.59c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 53 | +0.88c | 0.42 | 71 | +3.73c | 17.67 |
| 2 | 59 | +1.91c | 1.09 | 71 | +2.32c | 1.71 |
| 3 | 64 | +3.01c | 3.65 | 72 | +1.11c | 0.59 |
| 6 | 68 | +1.26c | 0.61 | 74 | +1.11c | 0.57 |

## Recorded books (the engine's own frames: real quotes with displayed size)

4 events on 4 close days, 4 rungs: net +4.43c a day, 0 losing days, worst +3.7c. Displayed size at the quote taken: median 2040, 10th percentile 773 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXAAAGASD-26DEC23 +3.7c x1; K:KXAAAGASD-26DEC26 +4.7c x1; K:KXAAAGASD-26DEC27 +4.7c x1; K:KXAAAGASD-26DEC30 +4.7c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 3 | +2.79c | 0 | 3 | 96.5c | 2941 | 1017 |
| 90 | 4 | +4.43c | 0 | 5 | 94.8c | 2058 | 1066 |
| 75 | 1 | +1.86c | 0 | 1 | 97.5c | 3668 | 3668 |
| 60 | 3 | +4.67c | 0 | 3 | 94.5c | 3133 | 1013 |
| 45 | 2 | +2.33c | 0 | 2 | 97.0c | 2030 | 1513 |
| 30 | 4 | +2.33c | 0 | 5 | 97.0c | 1810 | 261 |
| 20 | 2 | +2.33c | 0 | 2 | 97.0c | 1308 | 1024 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

