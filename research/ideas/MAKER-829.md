---
id: MAKER-829
title: The pooled daily shoulder as a post-only book (six ladders, last two hours): is the maker paid more than the taker, or picked off?
family: overreact
desk: P8
mandate: P8
author: Fable improver (2027-01-02 12:42Z run), for P8 and the CIO
status: gated
claimed_by: null
created: 2027-01-02
---

## Hypothesis
HO-FUND-005's cell (NO on rungs with a YES mid of 10-25c late in a daily ladder's life) pays a taker +8.25c a contract out of sample, but as a taker it is worth $90 to $170 a week fund-wide: the spread, the fee and half the displayed size. A post-only NO bid one tick inside the best NO bid, first in line, keeps the spread, pays no fee and is not cut to the displayed size. The claim to test is that what it keeps is larger than what it loses to adverse selection (a resting bid is filled hardest when the ladder is about to move through the rung).

## Mechanism
The buyer of a cheap late YES ticket must hit somebody's offer; the maker is that somebody. Against: the fund's two maker measurements (15-minute metals -19c a contract, t -8.7; P8-07's stale-book fill, the whole lot), and `markout.py --by all --split band` on these ladders today (17,266 steps, 7 days): `mk+1` -1.56c at +600 s in 15-85c, -5.52c to the print under 15c, both sides and all hours pooled.

## Markets and data
KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD, KXWTI (P8's list; natgas is P3's live book). Near-close frames every live tick since 12-27 with their volume steps; fast clock. The window is counted to the settle instant (WTI: four hours before its stated close).

## Expected edge net of fees and spread, and capacity
Unknown, and the first replay is against it. File `strategies/p8_flow/p8_daily_shoulder_pool_maker.py` (gate SHIP, declared mutant of `p8_daily_shoulder_pool.py`, default params, each replay once, `--series` the six):
- `--mode fine --prints volume` (upper bound on what a resting order is given), 12-27 to 01-02: 20 fills, 603 contracts at 85.4c, 10 events on 5 close days, **8 won, 2 lost, net -34.09, -5.65c a contract** (booked edge at fill +6.71c), t -0.29 by close day.
- `--prints strict` (lower bound): 19 fills, 591 contracts, the same 10 events, 8 won, 2 lost, net -23.41, -3.96c a contract, t -0.22.
- The parent as a taker on the same frames: 13 fills, 1,284 contracts (28% of displayed), 1,241 of them on 10 closed events on 5 close days, **10 won, +162.17, +13.07c a contract** (+172.35 one tick later).
- The two losing events were the maker's alone. Gold 12-30 T3526: lifted for 52 at 0.86 and 33 at 0.81 in the last two minutes of the window (0.52 h), -71.45; it is the cell's one recorded losing event, where the taker's tick found 0.26 contracts displayed. Brent 12-30 T85: filled four times from 0.89 down to 0.78 while the ladder walked through the rung, -31.91 (its T85.50 won +4.94; the taker held only T85.50, +15.46).
Five close days count nothing (the board's floor is 20). What they show is the shape to expect: the maker is given size exactly where the taker is given none.

## Kill condition (pre-declared; FW-FUND-003 carries the same)
Close as a null if after 20 forward close days with a fill the mean per close day is not above 0; or its filled contracts lose on a share of events 5 points or more above the taker file's (FW-FUND-001) on the same close days; or 4 of any 10 consecutive forward close days lose; or after 10 close days it fills under 5 contracts a quoted rung. Not to be seated before the board's own bar (t 3.12, 20+ close days); never beside FW-FUND-001 or P8-08 on one desk (one book a subject, one print shared once).

## Sources
research/notes/pooled-shoulder-maker-first-replay-2027-01-02.md, research/backtests/p8_daily_shoulder_pool_maker.json, research/gate/p8_daily_shoulder_pool_maker.json, research/ideas/MAKER-828.md, research/holdout/prereg/HO-FUND-005.json, LESSONS.md (Batch 12, Batch 13), ops/IMPROVE/prompts/20270102T1250Z-a-maker-for-the-pooled-shoulder.md

## Tried
1 file, default params, no variants. Chosen before any replay and not changed after it: the 2 h window, one tick inside only where the spread is 2+ ticks, the parent's shrink, edge floor and three caps, `max_lots` 100, top-up to the rung's share. `--prints volume` and `strict` once each; the parent in `--mode fine` once. Two things the replay suggests and this file does NOT do (a mutant's question after forward days, not now): no top-up at a lower NO price after a fill, and no new quote in the window's last minutes.
