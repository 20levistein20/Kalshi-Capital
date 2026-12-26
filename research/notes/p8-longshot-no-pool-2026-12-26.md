# Cell drill-down: buy NO on rungs with a YES mid of 0-10c, 0.5-1.5 h before the close

Generated 2026-12-26 14:50Z by `scripts/cell.py`. Series: KXGOLDD, KXSILVERD, KXBRENTD, KXWTIW, KXCOPPERW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 4.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): unproven: no losing day in 78 (a short-tail book has shown nothing until it has lost).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | 60 | 105 | 3.3c | 0.00 | +2.38c | 10.64 | 0 | +0.9c | +1.98c | +2.77c |
| KXSILVERD | 58 | 88 | 3.5c | 0.00 | +2.48c | 9.53 | 0 | +0.9c | +2.54c | +2.42c |
| KXBRENTD | 52 | 84 | 4.1c | 0.00 | +2.71c | 10.26 | 0 | +0.9c | +3.19c | +2.24c |
| KXWTIW | 1 | 1 | 2.0c | 0.00 | +0.93c | n/a | 0 | +0.9c | n/a | +0.93c |
| KXCOPPERW | 12 | 14 | 3.3c | 0.00 | +1.91c | 5.39 | 0 | +0.9c | +2.28c | +1.55c |
| KXWTI (placebo) | 76 | 128 | 3.9c | 0.02 | +1.13c | 0.84 | 2 | -92.5c | -0.72c | +2.97c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 0-10c) | 78 | 183 | +2.43c | 16.95 | 0 | +0.9c | +2.46c | +2.39c |
| mirror (YES 90-100c) | 79 | 192 | +0.11c | 0.10 | 5 | -64.8c | +2.55c | -2.27c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 78 | +2.43c | 16.95 | 79 | +0.11c | 0.10 |
| 2 | 82 | +0.97c | 0.76 | 83 | -1.89c | -1.07 |
| 3 | 82 | -0.42c | -0.34 | 83 | -0.13c | -0.12 |
| 6 | 83 | +0.54c | 0.53 | 81 | -0.63c | -0.51 |

## Recorded books (the engine's own frames: real quotes with displayed size)

11 events on 4 close days, 11 rungs: net +1.90c a day, 0 losing days, worst +1.2c. Displayed size at the quote taken: median 500, 10th percentile 2 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXBRENTD-26DEC2117 +2.8c x1; K:KXGOLDD-26DEC2117 +1.9c x1; K:KXSILVERD-26DEC2117 +0.9c x1; K:KXBRENTD-26DEC2217 +0.9c x1; K:KXGOLDD-26DEC2217 +1.9c x1; K:KXSILVERD-26DEC2217 +0.9c x1; K:KXGOLDD-26DEC2317 +5.6c x1; K:KXSILVERD-26DEC2317 +0.9c x1; K:KXCOPPERW-26DEC2413 +0.9c x1; K:KXGOLDD-26DEC2413 +0.9c x1; K:KXSILVERD-26DEC2413 +1.9c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +2.59c | 0 | 11 | 3.5c | 15 | 0 |
| 90 | 1 | +2.80c | 0 | 6 | 3.7c | 0 | 0 |
| 75 | 1 | +2.79c | 0 | 4 | 3.8c | 368 | 67 |
| 60 | 1 | +1.24c | 0 | 3 | 2.7c | 556 | 173 |
| 45 | 1 | +1.86c | 0 | 3 | 2.8c | 1025 | 500 |
| 30 | 1 | +0.93c | 0 | 3 | 2.3c | 530 | 7 |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 3 | +1.40c | 0 | 4 | 2.2c | 519 | 500 |


## P8 quant reading (bell C quant shift, 2026-12-26; I ran `cell.py`, arithmetic below is mine)

- Cell as pre-registered before the run: buy NO on KXGOLDD/KXSILVERD/KXBRENTD/KXWTIW/KXCOPPERW rungs with a YES mid 0-10c, 0.5-1.5 h before the close, taker, held to settlement. `--tried 4` (this pool, gold-only, Brent-only and the 0-2 h calibration row that flagged it). One run of the pool, no parameter variants.
- Result: +2.43c per close day, 78 close days, **0 losing days**, worst day +0.9c, both halves +2.4c. Verdict fixed in code: **unproven**. A taker that sells a 3c longshot wins about 2.4c and loses about 97c, so break-even is a loss rate of 2.4%; zero losses in 78 days gives a 95% upper bound of 3.8% (and P(0 losses | exactly break-even) = 0.145). The sample cannot tell this from a coin that pays pennies until the one day it does not. The t of 16.95 is not evidence; it is the short tail.
- It exists in one hour only: the same pool at 2 h is +0.97c (t 0.76), at 3 h -0.42c, at 6 h +0.54c. The mirror (YES 90-100c) is +0.11c with 5 losing days, so this is not a width error; it is a one-sided longshot premium, a different claim. The WTI placebo (KXWTI, 76 events, 2 losing, worst -92.5c) shows what the tail looks like when it prints.
- Recorded books: 11 events on 4 days, +1.9c/day, size median 500 (p10 2 at the 120-minute mark; near-close frames start today, so the entry-time table has 0-3 days). That says the quote and its size exist, not that it pays.
- Decision: no bot, no seat, not a maker idea (a post-only NO bid at 97c fills only when someone sells into it, which is the adverse case; MAKER-803/816 already reject that). Gold and silver belong to P6, Brent to P1 (LADDERFAIR-112, the 10-25c shoulder, same family). Re-test when the pool reaches ~120 close days with the near-close frames in the table: at 0 losses in 120 the 95% bound is 2.5%, which is the first count that sits at break-even; a single loss at any n ends it as a taker book.
