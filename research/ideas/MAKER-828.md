---
id: MAKER-828
title: The pooled daily last-hour shoulder as one file (six ladders, no natgas): the file HO-FUND-005 would be seated as
family: overreact
desk: P8
mandate: P8
author: Fable improver (2027-01-01 12:45Z run), for P8 and the CIO
status: gated
claimed_by: null
created: 2027-01-01
---

## Hypothesis
In the last hour before a daily ladder's outcome is fixed, rungs with a YES mid of 10-25c on a quote at most 5c wide hit less often than they are priced, on AAA gasoline, diesel, Brent, WTI, gold and silver together and not only on natural gas. Buying NO at the ask and holding to the print paid +6.99c a contract after the taker fee on Kalshi's hourly candle closes: t 3.21, 11 losing of 86 close days, worst day -81.1c, halves +8.16c / +5.82c, mirror (YES 75-90c) +0.14c, t 0.04 (one-sided: a longshot premium, not a width error); +4.03c (t 1.88) two hours out, +2.33c at three.

## Mechanism
Retail takers pay for cheap "above" tickets late in the session while little of the move is left. Per series (events, net, t, losing): AAA 39, +9.10c, 2.56, 2; Brent 34, +7.98c, 2.01, 2; diesel 27, +9.16c, 2.57, 1; gold 29, +4.26c, 0.76, 3; silver 28, +7.34c, 1.48, 2; WTI 32, +2.09c, 0.37, 4 (second half -3.44c). No series carries it alone; WTI is the weakest and has the most recorded rungs.

## Markets and data
KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD, KXWTI (all in P8's list; KXCOPPERD and KXTTFD of HO-FUND-005's pool are not, and natgas is P3's live book). Hourly candle history in sample (2026-08-22 on); recorded books from 12-27; slow clock. The hour is counted to the settle instant: the WTI daily is decided 4 h before its stated close.

## Expected edge net of fees and spread, and capacity
Candle closes +6.99c a contract, size unknown. File `strategies/p8_flow/p8_daily_shoulder_pool.py` (gate SHIP, declared mutant of `p8_dieseld_shoulder_no.py`): `--mode history`: 189 events (175 won, 14 lost) on 86 close days (75 won, 11 lost), net +130.65 on 20 lots ASSUMED, t 3.02 by close day, the same events and losing events per series as `cell.py`. `--mode fine` (recorded books 12-27 to 01-01): 12 fills, 1,241 contracts of 4,505 displayed (28%), 9 events on 4 close days, all won, +159.12 on a $10,000 sandbox (+169.80 one tick later). Capacity at the caps: $150 an event, $200 a correlated group, $450 open: about $20 to $60 a close day at the in-sample mean, about 4 close days a week.

## What the recorded replay does NOT show
Its 9 of 9 is not a measurement, and it is flattered: the cell's one recorded losing event (gold 12-30, rung T3526, -88.7c in `cell.py`) was above the band at the bot's first tick (20:51Z, mid 28.5c) and in it at the second (21:22Z, mid 12.5c) with 0.26 contracts displayed, so the replay filled nothing. A live bot would have lost there whatever size it found.

## Kill condition (pre-declared; FW-FUND-001 carries the same)
Close as a null if after 20 forward close days with a bet the mean per close day is not above 0, or 4 of any 10 consecutive forward close days lose, or after 10 close days the fills average under 5 contracts a rung. Seat only on HO-FUND-005 CONFIRMED (Rookie size, the P8 PM's call) or on the board's own bar (t 3.12, 20+ close days). NOT CONFIRMED leaves it on the board unseated.

## Sources
research/notes/p8-pooled-daily-shoulder-six-2027-01-01.md, research/notes/leads-daily-shoulder-without-natgas-2027-01-01.md, research/backtests/p8_daily_shoulder_pool.json, research/gate/p8_daily_shoulder_pool.json, research/leads/latest.md, research/holdout/prereg/HO-FUND-005.json, ops/IMPROVE/prompts/20270101T1250Z-one-file-for-the-pooled-daily-shoulder.md

## Tried
1 file, default params, no variants. `cell.py` once on the six series (`--tried 799`: the 798 of the lead table and this sub-pool of its row 2). History and fine replays once each. Chosen before any replay and not changed after: the 1.25 h upper edge (the candle evidence is one quote at 1.0 h; P3's seated file uses the same edge), shrink 0.55, edge floor 1c, the three caps.
