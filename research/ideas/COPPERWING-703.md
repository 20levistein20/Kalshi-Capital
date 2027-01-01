---
id: COPPERWING-703
title: KXCOPPERD 12-hour wing NO (YES mid 2-10c, 11.5-12.5 h before the 5 PM ET print), forward board only
family: NEW:wingfav
desk: P7
mandate: P7
author: Quant P7
status: gated
claimed_by: null
created: 2027-01-01
---

## Hypothesis
Twelve hours before a KXCOPPERD close, the 2-10c 'above' wing rungs are priced as lottery tickets (mean mid 4.5c) but hit about 1 time in 100. Buying NO and holding to settlement keeps the difference. This is lead-table row 5 (research/leads/latest.md, 798 cells counted), not an idea of my own.

## Mechanism (why the edge exists and who is on the other side)
Takers who buy a cheap wing after an overnight or Asian-session copper move, and makers who quote the wing a tick wide of its true hit rate. UNPROVEN: the mechanism is a guess, and the result is one-sided (the mirror YES 90-98c is +0.53c, t 0.26), so it is a longshot premium, not a width error.

## Markets and data
- KXCOPPERD only. Kalshi hourly candle closes (cell.py, history mode) and recorded books. Clock: slow (the 11.5-12.5 h window holds two full 30-minute frames).

## Expected edge net of fees and spread, and capacity
`cell.py --series KXCOPPERD --band 2-10 --side no --h 11.5-12.5 --tried 798 --placebo KXWTI` (note p7-copperd-wing-no-12h-cell-2027-01-01.md): +2.11c a contract net of the taker fee, t 3.93, 45 close days, 2 losing, worst -17.8c, halves +1.41c / +2.77c. Neighbouring horizons: 1 h -0.32c, 2 h +0.61c, 3 h -0.91c, 6 h +1.69c. Placebo KXWTI -3.05c (t -1.18). Capacity: on the 4 recorded events the displayed size at the quote is median 1, 10th percentile 0 contracts. At 1 contract a day the cell earns about 2c a day.

## Kill condition (pre-declared)
After 20 forward close days the mean net per contract is not above 0; or 2 of any 10 consecutive settled events lose; or the median displayed size at the NO ask is under 5 contracts in half of the bets (a board with no bet at all because the quote has no size is the same answer).

## Evidence this shift (2027-01-01, `strategies/p7_industrial/p7_copper_wing_no_12h.py`, gate SHIP)
- First draft was a near-duplicate of P3's shoulder file (similarity 0.971, gate REWORK): I deleted it and wrote this one from scratch in P7's own structure (one decision per event, budget split over up to 3 rungs). Not a fork.
- `--mode history --series KXCOPPERD` (sized, 20 contracts assumed displayed): 41 close days, 39 won, 2 lost, net +0.93 on a $60 event budget, mean 0.02, worst -28.23, t 0.03, best day 219% of the profit; 63 of 78 fills on a quote of an hour in which the rung did not trade. Verdict "positive but not told apart from luck". Per contract the cell is +2.11c; per dollar, with the two losses sized like the wins, it is about zero: a 2c win against a -95c loss.
- `--mode fine --series KXCOPPERD`: 0 fills on 5 recorded events; the displayed NO size at the window is under 2 contracts, so half of it rounds to nothing. Nothing tradable at this horizon on recorded books.
- Variants tried: none (defaults only). Hold-out: not spent (backfill incomplete; the cell is one of 798 looked at; `holdout.py power` not run because a look needs the backfill).

## Sources (each opened by the author)
- research/notes/p7-copperd-wing-no-12h-cell-2027-01-01.md (the cell.py output, verdict line whole)
- research/leads/latest.md (row 5, the lead table)
- research/backtests/p7_copper_wing_no_12h.json (history and fine replays of this shift)
- research/forward/reg/FW-P7-003.json (the frozen registration)

## Overlap with COPPERWING-702 (read after the fact; the two shifts ran the same lead in parallel)
The PM's shift on the same morning (COPPERWING-702, file `p7_copper_wing_12h_no.py`, `research/notes/p7-copper-wing12-likelihood-2027-01-01.md`) tested the scan's own 11.0 h quote and found the hit rate of the lowest band rung rises with entry time: 0 of 61 at 11 h, 2 of 45 at 12 h, 4 of 46 at 13 h. This file is the 12 h version of the same cell (lead-table row 5) and reads the same +2.11c / 2 losing days: **that IS the 2 of 45**, so the cell's t 3.93 is the edge of a one-hour window, not a stable one. Treat it as a second look at the same family, not independent evidence. It goes on the board because the slot is free and the result is cheap (its kill line also ends it on no size).
