# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 23-25 h before the close

Generated 2027-01-02 12:13Z by `scripts/cell.py`. Series: KXHORMUZWEEKLY. Spread at most 5c. Cells the caller says were tried before this one: 12.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 17 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXHORMUZWEEKLY | 17 | 37 | 4.9c | 0.08 | -1.51c | -0.36 | 2 | -63.6c | +4.06c | -6.46c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 17 | 17 | -1.51c | -0.36 | 2 | -63.6c | +4.06c | -6.46c |
| mirror (YES 90-98c) | 15 | 15 | +3.17c | 7.39 | 0 | +0.9c | +3.06c | +3.26c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 9 | -6.13c | -0.76 | 11 | +2.51c | 9.05 |
| 2 | 14 | -9.22c | -1.15 | 14 | +2.97c | 8.89 |
| 3 | 13 | -9.82c | -1.14 | 13 | +0.02c | 0.00 |
| 6 | 16 | -6.83c | -0.96 | 14 | -0.05c | -0.02 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 5 rungs: net +3.26c a day, 0 losing days, worst +1.9c. Displayed size at the quote taken: median 2844, 10th percentile 31 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXHORMUZWEEKLY-26DEC20 +1.9c x2; K:KXHORMUZWEEKLY-26DEC27 +4.7c x3.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 1 | +2.79c | 0 | 1 | 3.5c | 196 | 196 |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 1 | +2.79c | 0 | 1 | 3.5c | 99 | 99 |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

