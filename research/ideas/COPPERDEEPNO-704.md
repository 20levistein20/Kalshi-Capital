---
id: COPPERDEEPNO-704
title: KXCOPPERD deep-longshot NO (YES mid under 10c, 0.5-2 h before the 5 PM ET print), the P7 share of HO-FUND-003
family: NEW:deepno
desk: P7
mandate: P7
author: Quant P7
status: rejected
claimed_by: null
created: 2027-01-01
---

## Hypothesis
In the last two hours before a KXCOPPERD close, a rung the perp has left far out of the money (YES mid under 10c, spread at most 5c) expires worthless more often than its price says, so buying NO at the ask and holding to settlement keeps a small premium. This is the copper part of the pooled cell HO-FUND-003 confirmed (research/holdout/results/HO-FUND-003.md), which the CIO allocated to P7 for this series (ops/cio/NOTES.md, last section). It is a taker of about 1-3c against a loss of about 95-99c, so the claim is sized by the worst event.

## Mechanism (why the edge exists and who is on the other side)
Takers who buy a cheap rung as a lottery ticket when the perp is still some way from the strike, and makers who quote a rung a tick wide of its true hit rate. UNPROVEN on copper: the mechanism is a guess, and the series-level evidence disagrees with the pool (below). A NO at 90c or more is a short-tail position: its premium is the compensation for a rare -97c day, and a run with no loss cannot tell a premium from a tail that has not arrived yet.

## Markets and data
- KXCOPPERD only, 'above' rungs. Kalshi hourly candle closes (history mode) and recorded books (fine mode). Clock: slow (the 0.5-2 h window holds 3-4 full 30-minute frames; the bot takes the first frame with a rung in the band and size to buy).

## Expected edge net of fees and spread, and capacity
- Hold-out (HO-FUND-003, copper, candle quotes, per event): +2.30c, t 11.46, 0 losing of 41 (the t is the absence of variance).
- In sample (`scripts/cell.py --series KXCOPPERD --band 0-10 --side no --h 0-2 --no-write`): -0.32c a contract, t -0.17, 2 losing of 55 close days, worst -98c.
- Recorded books: 6 events, displayed NO size at the quote median 12, 10th percentile 0; one loss of -99.1c on the 12-30 event.
- Arithmetic: a NO at 0.95 pays 5c less a fee of ceil(0.07 x 0.95 x 0.05) = 1c, so +4c if YES misses; at 0.99 the win is 1c less a 1c fee, about zero. A loss costs the price plus the fee (96-100c). Break-even YES hit rate is about 2-4%. One loss is 25-50 wins.
- Stated edge at the fill is about minus the fee by design (fair = the rung's own YES mid); the claim lives in the held-to-settlement outcome alone.
- Capacity and sizing: a loss budget of $30 an event (quantity = budget / (price + fee)), capped at half the displayed NO size and 100 contracts. The worst event costs the budget, about 0.3% of a $10,000 sandbox.

## Kill condition (pre-declared)
ANY lost event on the forward board or a seat (a single -97c day against +1-4c wins), OR the median displayed NO size at the ask under 10 contracts in half of the bets, OR 20 forward close days with a mean net per contract not above 0.

## Evidence this shift (2027-01-01, `strategies/p7_industrial/p7_copper_deep_no_2h.py`, gate SHIP on the first run)
- `--mode history --series KXCOPPERD` (20 contracts assumed displayed): 66 close days, 65 won, 1 lost, net -0.04 on the $30 budget, mean -0.0 a day, worst -9.54, best 0.56, t -0.0, 23 of 66 fills on a quote of an hour with no trade. Verdict line: "LOSES on Kalshi's history: -0.04 over 66 close days (mean -0.0 a day)".
- `--mode fine --series KXCOPPERD` (recorded books 2026-12-27 to 2027-01-01, 5 events): 3 taker fills, 62 contracts got of 1003.01 displayed (6%), median displayed 500, 1 fill under 5 contracts. Close days: 12-29 won +1.44 (31 lots at 0.95), 12-30 LOST -29.73 (30 lots at 0.99), 12-31 0.00 (1 lot at 0.99, a win that the fee erases). Net -28.29, t -0.93. One tick later: 2 at the same price, 1 with no quote left, +0.00c. Verdict: "LOSES on the recorded books: -28.29 over 3 close days (mean -9.43 each)". The Wrong-if line fired on the recorded books.
- What looked wrong: the "largest displayed NO size" rule picks the YES-bid 1c rung (NO ask 0.99) on two of three days, where the win is about zero after the 1c fee and the loss is the whole price; the displayed size there (500) is not the 12 the CIO's cell table shows (which is over every rung in the band). That is a property of the rule the brief fixed, not tuned after seeing the result.
- Variants tried: none. Defaults only; nothing changed after a replay.
- Not registered on the forward board and not seated: the PM decides.

## Risks and failure modes
The 12-30 loss is this cell's known failure (LESSONS: a short-tail book that has been paid for weeks). The hold-out and the in-sample copper rows disagree in sign. Candle quotes have no size.

## Sources (each opened by the author)
- research/holdout/results/HO-FUND-003.md (the confirmed pooled cell and the copper row)
- ops/cio/NOTES.md (last section: the allocation and the recorded-book sizes)
- research/backtests/p7_copper_deep_no_2h.json (history and fine replays of this shift)
