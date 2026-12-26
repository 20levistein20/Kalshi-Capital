# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 1.5-3 h before the close

Generated 2026-12-26 22:02Z by `scripts/cell.py`. Series: KXAAAGASW, KXDIESELW; placebo (never pooled): KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 4.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): not evidence yet: 4 close days, 20 needed.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASW | 3 | 4 | 15.5c | 0.25 | -19.86c | -0.58 | 1 | -87.8c | -87.80c | +14.11c |
| KXDIESELW | 1 | 1 | 20.0c | 0.00 | +16.96c | n/a | 0 | +17.0c | n/a | +16.96c |
| KXWTI (placebo) | 57 | 57 | 16.8c | 0.16 | -0.67c | -0.14 | 9 | -86.8c | +4.59c | -5.75c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 4 | 4 | -10.65c | -0.41 | 1 | -87.8c | -37.32c | +16.02c |
| mirror (YES 75-90c) | 5 | 5 | +14.40c | 7.39 | 0 | +10.3c | +11.98c | +16.02c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 2 | 4 | -10.65c | -0.41 | 5 | +14.40c | 7.39 |
| 3 | 5 | -4.74c | -0.23 | 5 | +12.59c | 10.29 |
| 6 | 9 | +1.32c | 0.11 | 5 | +14.30c | 8.23 |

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

