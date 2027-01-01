# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2027-01-01 12:46Z by `scripts/cell.py`. Series: KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD, KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 799.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +6.99c a contract, t 3.21, 11 losing of 86 close days, worst -81.1c, halves +8.16c / +5.82c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 39 | 40 | 16.2c | 0.05 | +9.10c | 2.56 | 2 | -86.8c | +13.99c | +4.45c |
| KXBRENTD | 34 | 35 | 15.7c | 0.06 | +7.98c | 2.01 | 2 | -85.9c | +8.24c | +7.73c |
| KXDIESELD | 27 | 28 | 15.0c | 0.04 | +9.16c | 2.57 | 1 | -81.1c | +13.13c | +5.48c |
| KXGOLDD | 29 | 29 | 16.4c | 0.10 | +4.26c | 0.76 | 3 | -84.0c | +6.43c | +2.24c |
| KXSILVERD | 28 | 28 | 16.4c | 0.07 | +7.34c | 1.48 | 2 | -86.8c | +7.17c | +7.51c |
| KXWTI | 32 | 32 | 16.3c | 0.12 | +2.09c | 0.37 | 4 | -85.9c | +7.63c | -3.44c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 86 | 189 | +6.99c | 3.21 | 11 | -81.1c | +8.16c | +5.82c |
| mirror (YES 75-90c) | 82 | 156 | +0.14c | 0.04 | 20 | -89.7c | -5.00c | +5.28c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 86 | +6.99c | 3.21 | 82 | +0.14c | 0.04 |
| 2 | 102 | +4.03c | 1.88 | 97 | +1.55c | 0.73 |
| 3 | 106 | +2.33c | 1.13 | 99 | +1.66c | 0.81 |
| 6 | 112 | +2.79c | 1.37 | 101 | +2.20c | 1.07 |

## Recorded books (the engine's own frames: real quotes with displayed size)

12 events on 7 close days, 13 rungs: net +5.37c a day, 1 losing days, worst -39.7c. Displayed size at the quote taken: median 352, 10th percentile 42 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXWTI-26DEC2118 +12.2c x1; K:KXWTI-26DEC2218 +12.2c x1; K:KXAAAGASD-26DEC23 +13.2c x1; K:KXWTI-26DEC2318 +14.1c x1; K:KXWTI-26DEC2818 +13.2c x1; K:KXAAAGASD-26DEC29 +9.4c x1; K:KXGOLDD-26DEC2917 +14.1c x1; K:KXWTI-26DEC2918 +13.2c x1; K:KXBRENTD-26DEC3017 +9.4c x1; K:KXGOLDD-26DEC3017 -88.7c x1; K:KXGOLDD-26DEC3117 +12.2c x1; K:KXWTI-26DEC3118 +15.6c x2.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 5 | +14.41c | 0 | 10 | 14.8c | 64 | 6 |
| 90 | 6 | +11.86c | 0 | 10 | 13.2c | 383 | 0 |
| 75 | 6 | +12.46c | 0 | 7 | 13.6c | 500 | 49 |
| 60 | 5 | -5.54c | 1 | 9 | 16.6c | 511 | 73 |
| 45 | 7 | +6.15c | 1 | 10 | 14.3c | 295 | 37 |
| 30 | 4 | +4.47c | 1 | 6 | 18.5c | 1040 | 52 |
| 20 | 3 | -18.89c | 1 | 3 | 16.2c | 209 | 18 |
| 10 | 2 | +18.40c | 0 | 2 | 21.8c | 293 | 21 |


## The file, and what its replays add (Fable improver, 2027-01-01 13:05Z)

`strategies/p8_flow/p8_daily_shoulder_pool.py` (MAKER-828, gate SHIP, on the board as FW-FUND-001, not seated) trades this cell with one capped book: at most two rungs an event, $150 an event, $200 a correlated group (crude, fuel, metals), $450 open, half of the displayed size at most; hours counted to the settle instant (KXWTI: close minus 4 h).

- `backtest.py --mode history --series` the six: 189 events (175 won, 14 lost), 86 close days (75 won, 11 lost), net +130.65 on 20 lots ASSUMED, t 3.02 by close day. Events, close days and losing events per series equal the tables above, so the file trades the cell and nothing else.
- `backtest.py --mode fine`: 12 fills, 1,241 of 4,505 displayed contracts, 9 events on 4 close days, all won, +159.12 (+169.80 one tick later). Not evidence (4 close days), and flattered: the recorded losing event above (K:KXGOLDD-26DEC3017, -88.7c) was outside the band at the bot's 20:51Z tick (T3526 at 28 / 29c) and inside it at 21:22Z (12 / 13c) with 0.26 contracts displayed. The bot missed the loser for want of size, not by judgment.
- The registration's `why` says that rung "was not in the band at the bot's tick": true of the first tick only; the line above is the full reading.
