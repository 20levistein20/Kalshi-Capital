---
id: MAKER-823
title: Post-only quote one tick inside the touch, measured on the new volume-step rows (`pv`) of every far-from-close market - REJECTED as filed (pre-declared AAA/diesel cell -1.12c at +5 min, 18 units); one post-hoc lead (wide book behind a >100-contract wall, +1.8c at the mid, -1.3c if closed at the touch, selection p 0.19) frozen for a dated re-test on 2027-01-06
family: maker
desk: P8
mandate: P8
author: Researcher subagent for the Head of Research (Sonnet; bandit pick maker)
status: rejected
claimed_by: null
created: 2026-12-29
---

## Hypothesis
Pre-declared in the header of `research/notes/code/maker823_stepmarkout.py` before any markout was printed. **H (cell P1):** on the zero-maker-fee national AAA gasoline and diesel ladders (KXAAAGASD, KXAAAGASW, KXDIESELD, KXDIESELW), when the book before a trade was at least 3 ticks wide, a post-only quote one tick inside the touch (bid on a step that hit the bid, ask on a step that lifted the ask, pooled) earns at least +0.50c a contract against the mid 5 minutes after the frame that shows the trade, net of the maker fee. Lead only if: 30 or more independent units, 4 or more series clusters, cluster-t of 2 or more, both sides at 0 or more.
**Result: H is rejected.** P1 is 22 steps = 18 independent units on 3 series (KXAAAGASW has none), net **-1.12c** (capture +0.85c, adverse -1.97c), both sides negative (bid fills -0.89c, ask fills -1.35c). It misses the unit count, the cluster count and the sign.

## Mechanism (why the edge exists and who is on the other side)
The claim tested: a flow-paying counterparty (a taker who crosses a 3+ tick spread on a thin ladder) pays more in half-spread than the mid moves against the maker afterwards. The measurement says the counterparty on the AAA and diesel ladders is **informed or moving with the underlying**, not a payer: the mid keeps going the aggressor's way after a print. Where the spread is wide the capture is large and the adverse move is larger: AAA state "daily change" books capture +5.8c and give back -9.9c (net -4.1c at the next full frame, t -5.6, 42 series clusters, 5 hours; that matches MAKER-813's -7.1c on outcomes). Only one pocket looked different, and it has a stated mechanism that the data cannot yet separate from luck: a **resting wall of more than 100 contracts at our side of the touch with the opposite side at least 4 ticks away** (cell P2). The wall belongs to a standing liquidity provider who anchors the mid, so a step smaller than the wall leaves the mid where it was (adverse about 0 to -1c), while our quote one tick in front of the wall keeps the capture (+2 to +3c). The takers are small-to-medium prints that pay a wide spread because the quoted ladder is sparse. This is a hypothesis about P2, not a finding.

## Markets and data
- All active commodity markets outside their last 3 h that traded since the tick before, from 2026-12-29 19:00Z: `panel.frames(DATA, fine=True, steps=True)`, rows carrying `pv`. Zero-fee series (every commodity series except KXAAAGASM, which charges the maker fee per `config/fund.json` `fees.maker_series`).
- **Window (stated, not hidden):** 169 frames, 2026-12-29 19:00Z to 2026-12-30 00:04Z = 5.07 hours, one UTC day, US evening only. 2,507 step rows; 2,009 classified (last price at or through the old bid = "hit", at or through the old ask = "lift"; 64 of them on the fee series KXAAAGASM, 1,945 zero-fee); 217 steps had a one-sided book before and 281 traded inside the spread (both dropped). Earlier frames (12-27 to 12-29 19:00Z) undercount far-market trades and carry no `pv`, so they are not used.
- Marks: mid of the observation nearest to t+h (h = 2, 5, 15, 30 minutes; **h = 1 is not observable** on a 2-minute grid). Coverage among classified steps: h2 44%, h5 31%, h15 42%, h30 56%. A far market with no later trade and no 30-minute frame has no mark, so those marks are **selected by "something traded again"**. `nf` = the next 30-minute full frame at least 2 minutes later: 93% coverage, unselected, but the elapsed time is 2 to 32 minutes. The ceil-rounded 10-lot fee is used.
- Independent units: (event, side, 15-minute bucket), nested rungs and bursts averaged. Clusters: series-day (one day here, so a series) and, as the conservative cut, the clock hour (all series of one hour are one cluster, at most 6). Cluster t is printed only with 4 or more clusters.
- Perp clock: the script reads no perp. Any later gate on a perp ref must pair the ladder quote of tick k with the perp ref of tick k-1, never the same frame's.
- Clock: fast (2 min) for the quote; slow frames are the mark.

## Expected edge net of fees and spread, and capacity
Arithmetic per contract (cents, `research/notes/code/maker823_stepmarkout.out.txt`): net = capture (mid before the trade minus fill price, with fill = touch +/- 1 tick) + adverse (mid at the mark minus mid before) - maker fee. Maker fee 0 on every series except KXAAAGASM (0.0175 x P(1-P) x 10 lots, ceil: 0.5c at 50c; if charged on all zero-fee steps, 0.30c a contract, taking the pool from -1.14c to -1.43c at +5 min).

| cell (improved quote) | mark | units | clusters | capture | adverse | net at the mid | t series / hour | closed at the touch |
|---|---|---|---|---|---|---|---|---|
| **P1** AAA/diesel D,W, spread >= 3 ticks | +5 min | 18 | 3 | +0.85 | -1.97 | **-1.12** | n/a / -2.1 | -2.50 |
| AAA/diesel D,W, spread >= 2 | +5 min / nf | 29 / 59 | 4 | +0.47 / +0.51 | -1.46 / -0.87 | -1.00 / -0.36 | -6.8 / -2.4 | -2.22 / -1.54 |
| AAA state change | nf | 308 | 42 | +5.83 | -9.94 | -4.11 | -5.6 / -6.5 | -14.4 |
| gold/silver | +5 min / nf | 90 / 147 | 5 / 9 | +0.35 / +1.22 | -0.10 / -0.61 | +0.25 / +0.61 | +2.1 / +1.6 | -1.04 / -1.41 |
| oil/gas ladders | +5 min / nf | 37 / 90 | 8 / 12 | +1.88 / +1.97 | -1.70 / -1.05 | +0.18 / +0.93 | +0.2 / +2.0 | -2.56 / -1.77 |
| join the touch, all zero-fee | +5 min / nf | 140 / 423 | 37 / 68 | +3.13 / +4.27 | -4.89 / -6.79 | -1.75 / -2.51 | -2.1 / -3.8 | n/a |
| **P2** (post hoc) queue on our side > 100 and spread >= 4 ticks, zero fee | +5 min / nf | 25 / 76 | 10 / 24 | +1.77 / +2.77 | +0.05 / -0.99 | **+1.82 / +1.78** | +1.4 / +2.0 (hour +2.0 / +1.7) | -1.02 / -1.33 |

Reading. (1) How the mid moves after a print (Section 0b): the print's own impact (mid before to mid after) is +1.3 to +4.6c in the aggressor's direction, but from the post-print mid the **drift** is -0.4 to +0.6c on average at every horizon and size class (sizes 1-10, 11-100, over 100 contracts): no average continuation or reversal to harvest after the print. Exceptions are single-event: KXNATGASD and the weekly EIA crude ladder move 5 to 15c with the underlying. (2) The improved quote is not paid on the AAA and diesel ladders (capture +0.5c against adverse -0.9 to -1.5c), and is not told apart from zero on gold/silver and oil/gas at the mid (t about +2, 5 and 9 series, 1 UTC day, evening only), and is **negative in every group if the position is closed at the touch** (-1.0 to -14c): the mid result is only what an inventory-neutral two-sided maker would see, and the fund's bots carry inventory to settlement. (3) P2 at a 10-lot: 749 contracts filled in 5.1 hours, +$13.28 at the mid; a US-evening sample, no daily capacity can be quoted. P2 is a lead and **not a result**: it was picked out of **176 printed cells** (looks), it halves to +0.79c (t 1.0) on steps whose book confirms the print, hour 19Z of the five hours is negative (-1.83c), the permutation test (150 shuffles of the mid moves within series x side, best cell of 22) gives p = 0.01 at the +5 min mark (a selected mark) and **p = 0.19 at the unselected next-full-frame mark**, and it needs at least -1.3c more than the mid shows to survive a close at the touch.

## Kill condition (pre-declared)
- **MAKER-823 as filed (P1): killed now**, on 18 units and -1.12c. No seat, no mutant, no bot is justified by this file.
- **P2 forward test, frozen today:** zero-fee series, queue on the quoted side > 100 contracts, pre-trade spread >= 4 ticks, quote one tick inside the touch, mark `nf` and +5 min. Re-run `python3 research/notes/code/maker823_stepmarkout.py --from 2026-12-30T00:05 > ...` on or after **2027-01-06** (at least 6 further UTC days; every row is then out of sample, the 12-29 evening is the sample P2 was picked on). P2 is **killed for good** unless all of: at least 150 independent units, at least 5 UTC days each with 10 or more units, net at the mid >= +1.0c at `nf` and at +5 min, hour-cluster t >= 2 over at least 5 days, both sides >= 0, and the selection p (the script's Section 9 permutation) <= 0.05 at `nf`. Passing buys one thing: a successor idea that builds a bot, which still faces the paper bar (30 days, 50 settled trades) and a live fill count; the exit-at-touch column must also be above -0.5c, else only an inventory-neutral two-sided bot is allowed.
- If the maker fee is charged on the zero-fee series (it is not in `config/fund.json` today), P2 loses 0.3c and is re-judged.

## Risks and failure modes
- **One UTC day, five evening hours**: every cell is one calendar window; series in one hour are not independent (the AAA national price drives 45 state books). Cluster-by-series t overstates independence; the hour cluster is the sober one; with 4 to 10 clusters t must be read against t(3) to t(9), not 1.96.
- Mark selection (31% at +5 min) and side from `last` alone: a step can hold several prints on both sides (45% of intervals on the replay tape); 73 to 93% of steps show the print on their own side of the book after (confirmed). Confirmed-only cells are smaller (P2 +0.79c).
- A quote one tick better changes the flow and the mid; the markout uses the real mid, not the mid with our quote in the book. No queue (an improved quote is first in line), no latency, no cancel race, no inventory limit.
- Repeats LESSONS entries on adverse selection near informative flow (MAKER-803/810/813/816) and on pooling ladders as independent bets; none of the 176 cells survives as a claim.
- No look-ahead: marks come strictly after the frame that shows the trade; the pre-trade book is the recorded `pv`; no perp and no outcome is read.

## Sources (each opened by the author; the reviewer opens them again)
- No external web source was opened for this idea: a fetch of `https://docs.kalshi.com/getting_started/fee_rounding.md` was blocked (permission not answered), so the fee formula is taken from `engine/fees.py` and `config/fund.json` (`fees.kalshi` taker 0.07, maker 0.0175, `fees.maker_series`), both read in this session, and not independently confirmed against Kalshi's page.
- Repo files read in this session: `roles/_COMMON.md` ("A book before every trade"), `engine/fine.py`, `engine/panel.py`, `research/notes/p8-ladder-printmarkout-2026-12-29-rerun.md`, `research/notes/maker-replay-first-output-2026-12-29.md`, `research/notes/p8-05-funnel-and-rejects-2026-12-29.md`, `research/ideas/MAKER-803/806/810/812/813/814/816.md` (headers; 816 and 810 for the standard).
- Script and output: `research/notes/code/maker823_stepmarkout.py`, `research/notes/code/maker823_stepmarkout.out.txt` (deterministic on the ledger as of tick 470, 2026-12-30 00:04Z).

## Review (source check, 2026-12-30)
VERIFIED WITH CORRECTIONS. The idea cites no external page (the Kalshi fee page fetch was blocked); the fee formula rests on `engine/fees.py` and `config/fund.json` and is not confirmed against Kalshi's page. Rejected as filed is the right status: the pre-declared cell P1 nets -1.12c on 18 units; P2 is post-hoc (176 printed cells looked at). Window is one UTC evening. Re-test on or after 2027-01-06 with the stated gates only.
