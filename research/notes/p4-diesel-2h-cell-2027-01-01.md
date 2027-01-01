# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 1.5-2.5 h before the close

Generated 2027-01-01 08:50Z by `scripts/cell.py`. Series: KXDIESELD; placebo (never pooled): KXAAAGASD. Spread at most 5c. Cells the caller says were tried before this one: 798.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +10.38c a contract, t 4.08, 1 losing of 40 close days, worst -85.9c, halves +12.79c / +7.97c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXDIESELD | 40 | 40 | 15.2c | 0.03 | +10.38c | 4.08 | 1 | -85.9c | +12.79c | +7.97c |
| KXAAAGASD (placebo) | 39 | 40 | 16.9c | 0.10 | +4.70c | 0.94 | 4 | -89.7c | +8.90c | +0.71c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 40 | 40 | +10.38c | 4.08 | 1 | -85.9c | +12.79c | +7.97c |
| mirror (YES 75-90c) | 29 | 29 | -0.17c | -0.03 | 4 | -84.9c | +6.57c | -6.46c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 27 | +9.16c | 2.57 | 19 | +3.79c | 0.53 |
| 2 | 40 | +10.38c | 4.08 | 29 | -0.17c | -0.03 |
| 3 | 45 | +5.15c | 1.25 | 29 | +7.17c | 1.53 |
| 6 | 49 | +6.42c | 1.61 | 40 | +6.13c | 1.45 |

## Recorded books (the engine's own frames: real quotes with displayed size)

0 events on 0 close days, 0 rungs: net n/a a day, 0 losing days, worst n/a. Displayed size at the quote taken: median n/a, 10th percentile n/a contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

