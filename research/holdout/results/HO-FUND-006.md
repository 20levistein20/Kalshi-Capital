# Hold-out look HO-FUND-006 (FUND, cell)

Run 2027-01-02T01:51:18Z at commit 8330368877; registration spec 95fdc4fbe6949977; look 7 fund-wide, bar t 3.02. History markets closing before 2026-08-22 only, candle days 2025-12-22 to 2026-08-21.

**Hold-out verdict: REJECTED: -1.53 a close day over 76 hold-out close days.**

The tool's own line on this partition: LOSES: -1.53c a contract over 76 close days.

Hypothesis as registered: Metals overnight longshot premium: on the three metals dailies (copper P7, silver and gold P6) pooled by close day, a rung whose YES mid is 2-10c at the last hourly quote about 9 h before the close (the quote the YES bidder is paying, about 3.2c bid on a rung that settles YES about 1 time in 100) is overpriced, and buying NO there, held to settlement, earns more than the taker fee. It is one claim across three ladders, not three edges, and it is one-sided (the mirror YES 90-98c loses 1.58c, t -1.04) and metals-only (WTI, Brent and AAA gasoline on the same cell: -2.34c, -0.24c, -0.93c). It is NOT the cell of HO-FUND-003 (NO 0-10c in the last 2 h, nine dailies, CONFIRMED) nor of HO-FUND-005 (NO 10-25c 1 h out): other band, other horizon (the same metals pool at 6 h is +0.94c t 0.76 and at 24 h +0.08c t 0.06), and its close-day nets correlate -0.03 with HO-FUND-003's in sample. How it was found: the 2027-01-01 lead table had two rows of it (KXCOPPERD NO 2-10c 12 h, SURVIVES, +2.11c t 3.93; KXSILVERD NO 2-10c 12 h, LEAD, +2.28c t 3.53); reading the horizons around 12 h on the three metals (research/notes/code/hofund850_b_metals.out.txt) shows one plateau, NO 2-10c at 9, 11, 12 and 15 h is +2.4, +2.3, +2.0 and +2.5c pooled with every half positive and each of the three ladders positive alone at 9 and 15 h, while the other six dailies are -0.2c to -2.1c on the same four cells. The 9 h point is registered because it is the first point of the plateau with the full day count (67 of 75 close days) and the look is asked ONCE for the plateau: a NOT CONFIRMED at 9 h closes the plateau, the 11, 12 and 15 h readings are not registered afterwards. At least 56 horizon x pool readings of mine were added to the lead table's 798 cells (tried 860).

In sample, as registered: scripts/cell.py --tried 860, hold-out excluded, 2027-01-02: holds on candle quotes: +2.40c a contract, t 7.76, 7 losing of 67 close days, worst -8.6c, halves +2.20c / +2.58c (196 events on three ladders, 1,023 rungs of which 10 settled YES = 0.98%; mean YES bid 3.16c, NO price 96.84c, fee 0.21c a contract on a 100 lot; break-even YES rate about 3.0% of rungs; recorded books since 12-19: 22 events on 8 close days, +3.95c a day, 0 losing days, displayed size median 525 contracts, 10th percentile 0). holdout.py power on this spec: CAN PASS (about 75 hold-out close days with a bet expected; t about 8.2 if the in-sample mean and sd held, 100 in 100; at HALF the mean t about 4.1, 86 in 100; a losing day in the hold-out is near certain).

Before the look (in sample and close-day counts only): power: CAN PASS. In sample the spec bet on 67 of 75 close days of its series; the hold-out holds 84 such days, so about 75 with a bet (a count of close days: no hold-out quote or outcome was read). if the in-sample mean and sd held there: t about 8.2, clears 3.02 about 100 times in 100; at HALF the in-sample mean (the number was selected, so expect less): t about 4.1, about 86 in 100. At the in-sample rate the bar needs about 10 close days with a bet.

If it fails, as registered: REJECTED or NOT CONFIRMED: the metals overnight plateau is closed for takers; no metals NO-wing bot is built or seated at any horizon from 9 to 15 h, and 11, 12 and 15 h are not registered 'to see'; the lead table's KXCOPPERD 12 h and KXSILVERD 12 h rows are marked measured nulls. CONFIRMED: one gated file for the three ladders through admit.py, backtest.py --mode history and --mode fine, on the forward board the same shift, then a Rookie seat sized on the WORST day of an event (all nested rungs of one metal at once: a metals jump hits several rungs together), not on the mean, and on the displayed size of recorded books (median 525 a rung), not on the 20 lots history mode assumes; the CIO says which desk (P6 for gold and silver, P7 for copper) runs it.

---
# Cell drill-down: buy NO on rungs with a YES mid of 2-10c, 8.5-9.5 h before the close

Generated 2027-01-02 01:51Z by `scripts/cell.py`. Series: KXCOPPERD, KXSILVERD, KXGOLDD. Spread at most 5c. Cells the caller says were tried before this one: 1.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): LOSES: -1.53c a contract over 76 close days.**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 52 | 198 | 5.0c | 0.04 | -0.64c | -0.23 | 3 | -96.0c | -5.30c | +4.02c |
| KXSILVERD | 67 | 437 | 4.5c | 0.04 | -1.66c | -0.65 | 4 | -97.6c | -3.77c | +0.40c |
| KXGOLDD | 74 | 415 | 4.5c | 0.04 | -2.23c | -0.87 | 6 | -97.5c | -5.23c | +0.77c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 2-10c) | 76 | 193 | -1.53c | -0.76 | 7 | -95.3c | -4.85c | +1.79c |
| mirror (YES 90-98c) | 77 | 196 | +0.30c | 0.24 | 8 | -60.4c | +0.43c | +0.18c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 75 | +2.47c | 4.91 | 76 | +1.27c | 1.49 |
| 2 | 77 | +0.67c | 0.43 | 78 | -1.05c | -0.61 |
| 3 | 77 | +0.93c | 0.65 | 76 | -0.67c | -0.37 |
| 6 | 79 | +1.24c | 0.94 | 81 | +1.09c | 1.19 |

## Recorded books (the engine's own frames: real quotes with displayed size)

22 events on 8 close days, 70 rungs: net +3.95c a day, 0 losing days, worst +3.0c. Displayed size at the quote taken: median 525, 10th percentile 0 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXCOPPERD-26DEC2117 +5.6c x1; K:KXGOLDD-26DEC2117 +3.1c x6; K:KXSILVERD-26DEC2117 +3.1c x3; K:KXCOPPERD-26DEC2217 +3.1c x6; K:KXGOLDD-26DEC2217 +3.5c x4; K:KXSILVERD-26DEC2217 +2.5c x3; K:KXCOPPERD-26DEC2317 +4.0c x3; K:KXGOLDD-26DEC2317 +4.0c x3; K:KXSILVERD-26DEC2317 +4.4c x4; K:KXCOPPERD-26DEC2413 +6.5c x1; K:KXGOLDD-26DEC2413 +5.6c x2; K:KXSILVERD-26DEC2413 +6.1c x2; K:KXCOPPERD-26DEC2817 +3.3c x4; K:KXGOLDD-26DEC2817 +5.0c x3; K:KXSILVERD-26DEC2817 +3.7c x3; K:KXCOPPERD-26DEC2917 +1.9c x2; K:KXGOLDD-26DEC2917 +3.7c x2; K:KXSILVERD-26DEC2917 +3.5c x4; K:KXGOLDD-26DEC3017 +4.0c x4; K:KXSILVERD-26DEC3017 +3.1c x3; K:KXGOLDD-26DEC3117 +4.2c x4; K:KXSILVERD-26DEC3117 +3.4c x3.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 5 | -6.67c | 1 | 14 | 4.4c | 281 | 0 |
| 90 | 4 | -8.88c | 1 | 10 | 4.9c | 360 | 0 |
| 75 | 4 | -9.24c | 1 | 9 | 4.1c | 498 | 0 |
| 60 | 3 | -30.69c | 1 | 4 | 3.5c | 356 | 2 |
| 45 | 4 | -22.20c | 1 | 6 | 4.7c | 264 | 2 |
| 30 | 3 | +2.74c | 0 | 8 | 3.8c | 515 | 0 |
| 20 | 2 | -47.44c | 1 | 3 | 4.5c | 500 | 0 |
| 10 | 4 | +2.10c | 0 | 6 | 3.6c | 504 | 99 |

