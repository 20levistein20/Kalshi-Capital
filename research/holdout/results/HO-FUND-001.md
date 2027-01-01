# Hold-out look HO-FUND-001 (FUND, cell)

Run 2027-01-01T15:53:13Z at commit 11670a41e9; registration spec d7d2fd511f49c6c2; look 1 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: NOT CONFIRMED: +2.25 a close day, t 0.56 on 52 hold-out close days, under the fund's bar 3.02: a lead to carry forward, not evidence.**

The tool's own line on this partition: positive but not told apart from luck: +2.25c over 52 close days, t 0.56 (bar 2.0).

Hypothesis as registered: On the KXNATGASD daily ladder, a rung whose YES mid is 10-25c at the last hourly quote 0.5-1.5 h before the close is overpriced: buying NO there, held to settlement, earns more than the taker fee. Found in sample by the 12-26 calibration scan (two cells passed Bonferroni of 812) and drilled by P3 with 7 variant looks; seated as P3-03 and P3-04.

In sample, as registered: scripts/cell.py, hold-out excluded, 2026-12-31: holds on candle quotes: +10.85c a contract, t 4.98, 2 losing of 49 close days, worst -86.8c, halves +9.42c / +12.21c (after 7 variant looks on the cell and a scan of 812 cells; live so far: P3-03 +33.57 on 1 event, P3-04 -12.88 on 2 events).

Before the look (in sample and close-day counts only): power: CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN. In sample the spec bet on 49 of 72 close days of its series; the hold-out holds 81 such days, so about 55 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 5.3, clears 3.02 about 99 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 2.6, about 35 in 100. At the in-sample rate the bar needs about 18 close days with a bet. a losing day is needed too: at the in-sample rate the hold-out shows one about 90 times in 100.

If it fails, as registered: REJECTED or NOT CONFIRMED: P3-03 and P3-04 keep their Rookie caps, no allocation above $2,500 on this cell, and the idea file LADDERFAIR-321 records the cell as not out-of-sample. CONFIRMED: the PM may size the slow-clock seat to the displayed size on recorded books; the fast-clock entry rule stays on its own pre-declared 5-event test.

---
# Cell drill-down: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close

Generated 2027-01-01 15:53Z by `scripts/cell.py`. Series: KXNATGASD. Spread at most 5c. Cells the caller says were tried before this one: 1.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +2.25c over 52 close days, t 0.56 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 52 | 78 | 15.9c | 0.12 | +2.25c | 0.56 | 8 | -91.6c | +2.41c | +2.08c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 52 | 52 | +2.25c | 0.56 | 8 | -91.6c | +2.41c | +2.08c |
| mirror (YES 75-90c) | 54 | 54 | +8.19c | 2.45 | 4 | -90.6c | +9.42c | +6.96c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 52 | +2.25c | 0.56 | 54 | +8.19c | 2.45 |
| 2 | 56 | +3.61c | 0.96 | 55 | +4.70c | 1.23 |
| 3 | 59 | +8.07c | 2.70 | 62 | +0.98c | 0.23 |
| 6 | 57 | +1.54c | 0.36 | 50 | +4.55c | 1.15 |

## Recorded books (the engine's own frames: real quotes with displayed size)

5 events on 5 close days, 6 rungs: net +16.30c a day, 0 losing days, worst +14.6c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXNATGASD-26DEC2217 +14.6c x2; K:KXNATGASD-26DEC2417 +18.9c x1; K:KXNATGASD-26DEC2917 +15.1c x1; K:KXNATGASD-26DEC3017 +15.1c x1; K:KXNATGASD-26DEC3117 +17.9c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 3 | -17.79c | 1 | 6 | 17.6c | 500 | 5 |
| 90 | 4 | +1.97c | 1 | 8 | 16.8c | 500 | 500 |
| 75 | 2 | +15.87c | 0 | 5 | 17.9c | 500 | 500 |
| 60 | 3 | +16.01c | 0 | 3 | 18.3c | 500 | 250 |
| 45 | 4 | +13.28c | 0 | 5 | 15.2c | 500 | 6 |
| 30 | 3 | +11.90c | 0 | 3 | 13.5c | 500 | 500 |
| 20 | 3 | +20.79c | 0 | 3 | 23.2c | 500 | 500 |
| 10 | 3 | +17.92c | 0 | 3 | 20.3c | 500 | 250 |

