# Cell drill-down: buy YES on rungs with a YES mid of 75-90c, 1-2 h before the close

Generated 2026-12-30 14:50Z by `scripts/cell.py`. Series: KXBRENTD; placebo (never pooled): KXWTI, KXBRENTW, KXNATGASD, KXGOLDD. Spread at most 5c. Cells the caller says were tried before this one: 70.

Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was there, the size behind it is unknown).

**Verdict (pool by close day): positive but not told apart from luck: +5.03c over 22 close days, t 0.81 (bar 2.0).**

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTD | 22 | 22 | 84.0c | 0.91 | +5.03c | 0.81 | 2 | -86.8c | +4.42c | +5.63c |
| KXWTI (placebo) | 65 | 71 | 83.0c | 0.89 | +3.04c | 0.74 | 8 | -89.7c | +6.08c | +0.09c |
| KXBRENTW (placebo) | 4 | 4 | 79.1c | 1.00 | +18.88c | 24.15 | 0 | +17.0c | +19.83c | +17.92c |
| KXNATGASD (placebo) | 50 | 84 | 82.7c | 0.87 | +3.86c | 0.87 | 6 | -88.3c | +3.18c | +4.53c |
| KXGOLDD (placebo) | 26 | 26 | 83.0c | 0.88 | +3.67c | 0.59 | 3 | -87.8c | +7.08c | +0.27c |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (YES 75-90c) | 22 | 22 | +5.03c | 0.81 | 2 | -86.8c | +4.42c | +5.63c |
| mirror (NO 10-25c) | 34 | 34 | +5.46c | 1.16 | 3 | -85.9c | +8.46c | +2.46c |

A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a centre bias or a longshot premium on one side, and a different claim.

## The same pool at other horizons (window = centre +/- 0.5 h)

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 22 | +5.03c | 0.81 | 34 | +5.46c | 1.16 |
| 2 | 50 | +6.36c | 1.66 | 49 | +8.53c | 2.47 |
| 3 | 54 | +4.15c | 1.04 | 54 | +2.14c | 0.51 |
| 4 | 63 | -0.90c | -0.20 | 61 | -0.12c | -0.03 |
| 6 | 63 | -2.10c | -0.46 | 61 | -3.32c | -0.70 |
| 9 | 57 | +1.26c | 0.32 | 61 | -3.71c | -0.84 |

## Recorded books (the engine's own frames: real quotes with displayed size)

2 events on 2 close days, 2 rungs: net +17.46c a day, 0 losing days, worst +12.2c. Displayed size at the quote taken: median 609, 10th percentile 500 contracts (the paper engine fills half of what is displayed; history mode assumes 20).
This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.

Events: K:KXBRENTD-26DEC2117 +22.7c x1; K:KXBRENTD-26DEC2817 +12.2c x1.

## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)

The same cell at fixed minutes before the close (the newest frame within 5 minutes of each mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.
It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.

| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |
|---|---|---|---|---|---|---|---|
| 120 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |
| 90 | 1 | +8.42c | 0 | 1 | 89.5c | 757 | 757 |
| 75 | 2 | +22.24c | 0 | 2 | 76.0c | 578 | 500 |
| 60 | 1 | +15.05c | 0 | 1 | 83.5c | 500 | 500 |
| 45 | 1 | +14.10c | 0 | 1 | 84.0c | 508 | 508 |
| 30 | 1 | +12.20c | 0 | 1 | 86.5c | 646 | 646 |
| 20 | 1 | +16.01c | 0 | 1 | 82.5c | 1165 | 1165 |
| 10 | 0 | n/a | 0 | 0 | n/a | n/a | n/a |


## PM reading and the frozen forward test (W. Achebe-Ross, P1 PM, 2026-12-30 bell C)

Paper only, read-only; no bot, no seat. The command above is the whole analysis (`--tried 70`: the 60 cells of the weekly-favourite
scan plus the ten I looked at here, so the bar is not 2.0).

What the table says, in my words:
- The cell the weekly-favourite lead (WEEKFAV-701) points at, on MY series, is **not told apart from luck**: YES 75-90c, 1-2 h out,
  +5.03c a close day, t 0.81, 22 days, 2 losing days, worst day -86.8c (one loss wipes about 17 winners at +5c).
- At the 2 h window both sides pay: cell +6.36c (t 1.66, 50 days), mirror NO 10-25c +8.53c (t 2.47, 49 days). A result that pays on
  both rows is a width error ("the ladder is too wide for the move left two hours out"), the same mechanism the Brent shoulder bot
  (`p1_brent_last_hour_shoulder`) is built on, not a new one. It is gone at 3 h on the mirror (+2.14c), at 4 h (-0.12c) and at 6 h
  (-3.32c) and reversed at 9 h: a one-window effect on a two-window scan, with the placebo series (WTI +3.04c t 0.74, natgas +3.86c,
  gold +3.67c) showing the same sign and size, which a Brent-only width story does not predict. With 70 cells tried, t 2.47 is not
  a result; it is a lead.
- Recorded books: 2 events on 2 days, +17.46c, 500 to 1,165 lots displayed. Days, not months.

**Frozen now, before the new closes exist (scored from the 12-31 Brent daily close, 22:00Z, forward only):**
Pool: KXBRENTD, YES mid 75-90c and NO (YES mid 10-25c), newest frame in the 1.5-2.5 h window, spread <= 5c, taker fee on a 100 lot,
held to settlement, one observation per rung at the frame, nested rungs one bet, one UTC close day one unit, both rows reported.
Wrong if: after 20 forward close days the pooled both-row mean is <= +2c a day, or either row has a loss day worse than -90c that is
not offset, or the one-tick-later line (`backtest.py --mode fine`) turns it negative. Seat bar (unchanged): 5+ independent event-days
on recorded books AND 20+ forward close days AND a `--mode fine` verdict that is not LOSES/luck. Earliest read: about 01-20.
Nothing in this note changes the Brent shoulder's registered `h_hi` 1.5 variant (10 recorded closes, ~01-12).
