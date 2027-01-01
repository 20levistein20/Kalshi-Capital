# Hold-out look HO-FUND-005 (FUND, cell)

Run 2027-01-01T15:56:04Z at commit 11670a41e9; registration spec 12c3c320fbd8fc9e; look 4 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: CONFIRMED out of sample: +8.25 a close day, t 5.61 on 124 hold-out close days against the fund's bar 3.02, 18 losing days, worst -85.90. Evidence on quotes and outcomes; size is shown only by a seat on recorded books.**

The tool's own line on this partition: holds on candle quotes: +8.25c a contract, t 5.61, 18 losing of 124 close days, worst -85.9c, halves +9.76c / +6.74c. A lead to confirm on recorded books, not a seat on its own.

Hypothesis as registered: The natgas last-hour shoulder (HO-FUND-001) is not a natgas fact but a daily-ladder fact: on the EIGHT OTHER daily ladders pooled by close day, a rung whose YES mid is 10-25c at the last hourly quote 0.5-1.5 h before the close is overpriced, and buying NO there, held to settlement, earns more than the taker fee. KXNATGASD is left out on purpose, so this look shares no market with HO-FUND-001 and is a replication of that cell on other series, not a second reading of it. It is the pooled form of three desk registrations that each cover a part of it and each read UNLIKELY TO PASS alone (HO-P1-001 Brent 20 in 100, HO-P4-001 AAA and diesel 48, HO-P6-001 gold and silver 7): one look with power instead of three without. How it was found: the 2027-01-01 lead table ran one declared grid of 3,360 cells (798 counted, scan bar t 3.84); its row 'DAILY NO 10-25c 1h' is +7.85c, t 4.54 on 90 close days WITH natgas, and the weakest leave-one-out reading is +5.92c, t 2.52 (without KXAAAGASD). The spec below is that row without natgas, run once with scripts/cell.py (research/notes/leads-daily-shoulder-without-natgas-2027-01-01.md): every one of the seven quoted series is positive alone (+2.09c WTI to +9.16c diesel; KXTTFD has no rung in the band), the mirror cell (YES 75-90c) is not (+1.80c, t 0.62), and the effect fades with the horizon (2 h +3.84c t 1.80, 3 h +2.74c, 6 h +2.61c).

In sample, as registered: scripts/cell.py, hold-out excluded, 2027-01-01: holds on candle quotes: +6.93c a contract, t 3.44, 12 losing of 88 close days, worst -81.1c, halves +7.96c / +5.90c (212 events; after a declared grid of 798 counted cells, whose own bar of t 3.84 this pool does NOT clear without natgas; recorded books since 12-19: 15 events on 8 close days, +6.29c a day, 1 losing day, displayed size median 431 contracts, 10th percentile 42).

Before the look (in sample and close-day counts only): power: CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN. In sample the spec bet on 88 of 133 close days of its series; the hold-out holds 165 such days, so about 109 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 3.8, clears 3.02 about 79 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 1.9, about 13 in 100. At the in-sample rate the bar needs about 68 close days with a bet.

If it fails, as registered: REJECTED or NOT CONFIRMED: the shoulder stays a natgas cell; no pooled daily shoulder bot is built or seated, HO-P1-001, HO-P4-001 and HO-P6-001 are not then made 'to see' (each is a part of this pool with less power), and the lead table's DAILY 10-25c 1h row is marked carried forward on recorded books only. CONFIRMED: the three desk looks on its parts are left unspent for good (the pooled answer covers them); each desk may trade the cell on ITS OWN series with one file through admit.py, backtest.py --mode history and --mode fine, on the forward board the same shift, then a Rookie seat sized on the displayed size of recorded books (not on the 20 lots history mode assumes); the CIO says which desk runs the pooled file if one is wanted.

---
# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2027-01-01 15:56Z by `scripts/cell.py`. Series: KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXSILVERD, KXTTFD, KXWTI. Spread at most 5c. Cells the caller says were tried before this one: 1.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): holds on candle quotes: +8.25c a contract, t 5.61, 18 losing of 124 close days, worst -85.9c, halves +9.76c / +6.74c. A lead to confirm on recorded books, not a seat on its own.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 69 | 78 | 15.7c | 0.06 | +6.42c | 2.04 | 5 | -91.6c | +3.78c | +8.99c |
| KXBRENTD | 48 | 54 | 16.4c | 0.09 | +3.90c | 0.89 | 5 | -87.8c | +6.86c | +0.94c |
| KXCOPPERD | 14 | 14 | 15.3c | 0.14 | -1.06c | -0.11 | 2 | -85.9c | -0.45c | -1.66c |
| KXDIESELD | 2 | 2 | 13.0c | 0.50 | -38.27c | n/a | 1 | -85.9c | +9.37c | -85.90c |
| KXGOLDD | 36 | 37 | 16.0c | 0.00 | +13.97c | 22.28 | 0 | +8.4c | +13.45c | +14.48c |
| KXSILVERD | 43 | 52 | 16.0c | 0.00 | +13.92c | 23.65 | 0 | +8.4c | +14.49c | +13.38c |
| KXTTFD | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |
| KXWTI | 55 | 57 | 15.8c | 0.09 | +4.78c | 1.25 | 5 | -88.7c | +7.15c | +2.50c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 124 | 267 | +8.25c | 5.61 | 18 | -85.9c | +9.76c | +6.74c |
| mirror (YES 75-90c) | 117 | 250 | +2.86c | 1.23 | 27 | -88.4c | +2.75c | +2.96c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 124 | +8.25c | 5.61 | 117 | +2.86c | 1.23 |
| 2 | 129 | +8.84c | 6.79 | 128 | +0.93c | 0.39 |
| 3 | 129 | +6.80c | 4.42 | 130 | -1.01c | -0.43 |
| 6 | 127 | +4.53c | 2.65 | 130 | +1.10c | 0.51 |

## Recorded books (the engine's own frames: real quotes with displayed size)

16 events on 9 close days, 17 rungs: net +6.94c a day, 1 losing days, worst -39.7c. Displayed size at the quote taken: median 362, 10th percentile 42 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXWTI-26DEC2118 +12.2c x1; K:KXCOPPERD-26DEC2217 +16.0c x1; K:KXWTI-26DEC2218 +12.2c x1; K:KXAAAGASD-26DEC23 +13.2c x1; K:KXWTI-26DEC2318 +14.1c x1; K:KXCOPPERD-26DEC2413 +9.4c x1; K:KXCOPPERD-26DEC2817 +16.0c x1; K:KXWTI-26DEC2818 +13.2c x1; K:KXAAAGASD-26DEC29 +9.4c x1; K:KXGOLDD-26DEC2917 +14.1c x1; K:KXWTI-26DEC2918 +13.2c x1; K:KXBRENTD-26DEC3017 +9.4c x1; K:KXGOLDD-26DEC3017 -88.7c x1; K:KXGOLDD-26DEC3117 +12.2c x1; K:KXWTI-26DEC3118 +15.6c x2; K:KXAAAGASD-27JAN01 +12.2c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 6 | -0.91c | 1 | 12 | 15.9c | 174 | 8 |
| 90 | 6 | +12.49c | 0 | 12 | 14.1c | 500 | 0 |
| 75 | 6 | +11.66c | 0 | 8 | 13.8c | 500 | 49 |
| 60 | 7 | +0.46c | 1 | 12 | 16.9c | 501 | 88 |
| 45 | 8 | +7.66c | 1 | 12 | 14.7c | 220 | 37 |
| 30 | 5 | +5.26c | 1 | 7 | 17.4c | 1025 | 13 |
| 20 | 4 | -12.30c | 1 | 4 | 14.6c | 114 | 13 |
| 10 | 3 | +14.28c | 0 | 4 | 16.9c | 66 | 1 |

