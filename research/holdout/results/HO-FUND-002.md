# Hold-out look HO-FUND-002 (FUND, cell)

Run 2027-01-01T15:54:07Z at commit 11670a41e9; registration spec e59098b7ee9dd782; look 2 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: NOT CONFIRMED: +2.52 a close day, t 0.40 on 26 hold-out close days, under the fund's bar 3.02: a lead to carry forward, not evidence.**

The tool's own line on this partition: positive but not told apart from luck: +2.52c over 26 close days, t 0.4 (bar 2.0).

Hypothesis as registered: WEEKFAV-701: on the weekly commodity ladders, a rung that is a favourite (YES mid 75-90c) at the last hourly quote 0.5-2.5 h before the close wins more often than its price: buying YES there, held to settlement, earns more than the taker fee. Found in sample after about 60 cells were looked at; the 12-30 drill showed it lives 1 to 2 h before the 5 PM ET close, is one-sided, and is not shared by the dailies or by the Hormuz and release ladders.

In sample, as registered: scripts/cell.py, hold-out excluded, 2026-12-31: not evidence yet: 13 close days, 20 needed (14 events, +14.15c a close day, no losing day; the five-series pool at h 2-6 was 13 days, +15.65c, no loss).

Before the look (in sample and close-day counts only): power: NOT READABLE: no losing day in sample, so the in-sample t is the t of wins only and falls when the first loss arrives. In sample the spec bet on 13 of 40 close days of its series; the hold-out holds 71 such days, so about 23 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 15.3, clears 3.02 about 100 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 7.6, about 100 in 100. At the in-sample rate the bar needs about 1 close days with a bet. the look reads NOT CONFIRMED unless the hold-out shows a losing day, and the t above is not to be believed: judge it by the size of one loss against the win (price paid against 100c). about 23 close days is near the floor of 20: fewer spends the look on TOO FEW DAYS.

If it fails, as registered: REJECTED, NOT CONFIRMED or TOO FEW DAYS: WEEKFAV-701 stays a forward test on recorded books under its own kill rule (20 closes and one observed loss before any seat) and no desk seats it on the candle result. CONFIRMED (needs a losing day): a capped Rookie seat on recorded books is justified for the desk that holds the series.

---
# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 0.5-2.5 h before the close

Generated 2027-01-01 15:54Z by `scripts/cell.py`. Series: KXBRENTW, KXNATGASW, KXGOLDW, KXSILVERW, KXCOPPERW, KXAAAGASW, KXDIESELW, KXWTIW, KXTTFW. Spread at most 5c. Cells the caller says were tried before this one: 1.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +2.52c over 26 close days, t 0.4 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTW | 3 | 3 | 82.3c | 1.00 | +15.70c | 6.33 | 0 | +11.3c | +19.83c | +13.64c |
| KXNATGASW | 1 | 1 | 87.5c | 1.00 | +11.26c | n/a | 0 | +11.3c | n/a | +11.26c |
| KXGOLDW | 5 | 5 | 85.4c | 0.80 | -7.79c | -0.37 | 1 | -91.6c | -41.11c | +14.43c |
| KXSILVERW | 4 | 4 | 83.0c | 0.50 | -35.16c | -1.17 | 2 | -88.7c | -33.01c | -37.32c |
| KXCOPPERW | 5 | 5 | 82.0c | 1.00 | +15.64c | 8.82 | 0 | +10.3c | +13.16c | +17.29c |
| KXAAAGASW | 11 | 12 | 83.8c | 0.92 | +4.81c | 0.56 | 1 | -80.2c | -6.84c | +14.51c |
| KXDIESELW | 1 | 1 | 89.5c | 1.00 | +8.42c | n/a | 0 | +8.4c | n/a | +8.42c |
| KXWTIW | 1 | 1 | 75.5c | 1.00 | +20.79c | n/a | 0 | +20.8c | n/a | +20.79c |
| KXTTFW | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 26 | 31 | +2.52c | 0.40 | 3 | -90.2c | -0.90c | +5.95c |
| mirror (NO 10-25c) | 25 | 26 | +10.65c | 2.82 | 1 | -78.2c | +12.21c | +9.21c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 26 | +2.52c | 0.40 | 25 | +10.65c | 2.82 |
| 2 | 28 | +1.63c | 0.27 | 30 | +6.64c | 1.42 |
| 3 | 30 | +0.47c | 0.08 | 36 | +7.49c | 1.93 |
| 6 | 31 | +5.72c | 1.31 | 37 | +11.15c | 3.92 |

## Recorded books (the engine's own frames: real quotes with displayed size)

1 events on 1 close days, 1 rungs: net +8.42c a day, 0 losing days, worst +8.4c. Displayed size at the quote taken: median 500, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERW-26DEC2413 +8.4c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 1 | +16.96c | 0 | 1 | 81.5c | 6 | 6 |
| 90 | 1 | +11.26c | 0 | 1 | 87.0c | 500 | 500 |
| 75 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 60 | 1 | +8.42c | 0 | 1 | 89.5c | 500 | 500 |
| 45 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 30 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 20 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |

