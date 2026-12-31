---
id: COPPERFAV-701
title: KXCOPPERD last-hour cleared favourite (YES mid 90-100c, 0.5-1.5 h before the 5 PM ET print), forward board only
family: NEW:weekfav
desk: P7
mandate: P7
author: Quant P7
status: gated
claimed_by: null
created: 2026-12-31
---

## Hypothesis
In the last 0.5-1.5 h before a KXCOPPERD close the end rungs the perp has cleared (YES mid 90-100c) pay a small premium over their taker cost. UNPROVEN: no losing close day yet.

## Mechanism (why the edge exists and who is on the other side)
Takers sell a nearly certain rung to lock in cents; makers quote it a tick or two inside the true probability. A premium of 1-2c is the compensation for a rare -97c day. If that day has not come, the data cannot tell a premium from a short-tail book that has not blown up.

## Markets and data
- KXCOPPERD only. Kalshi hourly candle quotes (history mode) and the recorded books. Clock: slow (the window holds 2-3 full 30-minute frames).

## Expected edge net of fees and spread, and capacity
Candle cell (`p7-coplh-summary-2026-12-29.md` b2): +1.76c a contract on 55 close days, 0 lost, positive at 0.5-1.5 h only (2 h +0.52c, 3 h -0.71c, 6 h +0.64c); mirror NO 0-10c -0.26c with two losing days; earlier pooled history -0.5c on 316 events. Break-even loss rate about 1.8%; 0 of 55 bounds it only below 5.3%. Capacity: displayed size at the quote median 500, 10th percentile 0; the paper engine fills about a third.

## Kill condition (pre-declared)
First lost favourite on any board close day; or median displayed size at the ask under 10 in half the bets; or 40 close days with no loss and t under 3.12.

## Evidence this shift (2026-12-31, `strategies/p7_industrial/p7_copper_lasthour_fav.py`, gate SHIP)
- `--mode history --series KXCOPPERD`: 54 bets, 54 won, 0 lost, net +12.58 on assumed size, mean 0.23 a close, t 9.71 (absence of variance), 3 of 54 fills on a quote of an hour with no trade; verdict "quotes-only evidence ... not proof of an edge".
- `--mode fine`: 1 bet in 4 recorded events (153 of 500 displayed, +2.85, the one-tick-later line identical). The live last hour quotes only 2-4 rungs two-sided, so the first design (fair from a leave-one-out ladder fit, min 6 rungs) made 0 fills on recorded books and was replaced before registration by "LOO fit if both neighbours are quoted, else the rung's own mid". Variants tried: two (the LOO-only one, the final one); no parameter variants.
- Not a hold-out candidate: HO-FUND-003 already spends one look on the pooled nine-daily deep favourite. Registered on the forward board as FW-P7-002. NOT seated: a replay of 54 wins is the same "no loss yet" state the 12-26 notes recorded.

## Sources (each opened by the author)
- research/notes/p7-coplh-summary-2026-12-29.md (cell b2, the candle cell and its caveats)
- research/backtests/p7_copper_lasthour_fav.json (history and fine replays of this shift)
- research/forward/reg/FW-P7-002.json (the frozen registration)
