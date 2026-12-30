---
id: MAKER-821
title: Fast-clock flat-perp maker on a DISJOINT book (rungs 3-4 of each event) - a measured probe next to P8-05, NOT an edge claim
family: maker
desk: P8
mandate: P8
author: Quant P8 bell C 2026-12-29
status: rejected
claimed_by: null
created: 2026-12-29
---

**Read this first.** This is a mutant of P8-06 (`p8_fastclock_flat_maker_m2.py`, itself a mutant of P8-05, idea MAKER-811) with ONE change. No edge is claimed. It exists to fix the measurement, not to add a return.

## Hypothesis
The half-spread of a one-tick-inside post-only quote on a far-dated, wide-book commodity daily rung, quoted only while the underlying perp is flat or shut, is a measured probe. Quoted on the next two rungs of each event (rungs 3-4 by distance from 50c, `RUNG_SKIP = 2`) instead of the nearest two, its book is disjoint from P8-05's and P8-06's, so its fills are independent of theirs. P8-05 and P8-06 quote identical orders on identical rungs and the broker serves the older equal order first (oldest resting order, tie by roster order), so P8-06 only receives leftovers: that comparison measured the tie-break, not the inventory skew. The prediction is unchanged from MAKER-811: none claimed beyond the registered kill line.

## Mechanism (why an edge might exist, who is on the other side)
Same counterparty as MAKER-811 (copied from it, not strengthened): a retail taker who crosses a 3-4 tick spread on a rung of a far-dated daily event while the underlying is not moving. In a flat window nobody has seen the underlying move toward the strike, so the taker pays a spread for convenience, not for information. This is the only maker counterparty the ledger's flat cells supported, and MAKER-811 measured it as at or below zero on the 30-minute clock: in its test cell (spread of 4 ticks or more, more than 12 h, perp flat or shut) the +1-step bid-marked markout was -0.82c [-1.55, -0.13] on 11 fills and 2 independent posting days, mid +0.74c [-0.05, +1.40]; the half-spread about equals the leak. The 30-minute ledger could not replay a quote re-priced every 2 minutes, which is the whole reason the probe is seated. The loss on passive daily-ladder quotes may be a stale-quote loss that a 2-minute re-price avoids (MAKER-806 audit: 176 of 204 fills were triggered by a print strictly through the quote); that is the hypothesis under test, not a finding. Prior: negative. Maker fee is 0 on these six series, so any positive number is half-spread, not a rebate.

## Markets and data
- Series: the six commodity dailies of P8-05 (KXGOLDD, KXWTI, KXBRENTD, KXSILVERD, KXCOPPERD, KXNATGASD) with their perps, as P8-05 and P8-06; rungs ranked by distance of the book mid from 50c among the rungs that pass the spread, price and hours filters, then the third and fourth (`RUNG_SKIP = 2`, `rungs = 2`).
- Data: the 2-minute perp tape (`ctx.perp_hist(..., "tape")`), the ladder books, `ctx.positions`; fills and bid marks from the ledger. No outside data. Nothing dated or price-level is hard-coded.
- Clock: fast (2 min), as P8-05, so the quote is re-priced and pulled on a perp move.

## Expected edge net of fees and spread, and capacity
None claimed, a probe. Maker fee 0 on the six series. Static half-spread of a one-tick-inside quote in a 4-tick book is +1.0c mid and -1.0c bid mark with nothing moving (MAKER-811 PM terms), so only the markout of filled quotes says anything. Capacity: 10 lots a side per rung, 24 wanted quotes at most, ladder cap 50 contracts per series shared with the other P8-05-lineage bots' own caps; it is hundreds of contracts a day at the very most and likely fewer on rungs 3-4. Worst case per rung 10 x 0.65 = $6.50 against the 0.5%-of-capital market limit.

## Variants tried
1 (`RUNG_SKIP = 2`). Pre-registered and tried once; no other value is looked at. SKEW_AT stays 10 and everything else is byte-identical to P8-06.

## Pre-registered comparison
Once each bot (P8-05, P8-06, this mutant) has 30 fills, compare the bid-marked markout and the half-spread captured by rung rank (1-2 vs 3-4), contract-weighted, clusters (event, frame), 95% cluster bootstrap. This is a comparison of rungs, not a verdict on inventory skew: the skew is untested until the books are disjoint and each has fills of its own.

## Kill condition (pre-declared; the MAKER-811 line, kept verbatim, plus the fill floor)
Wrong if, after 100 maker fills or by 2027-01-14, the bid-marked markout of its fills is below +0.3c per contract or its cluster-bootstrap lower bound is below -1.0c, or if fewer than 30 fills arrive, or if the freeze reopen costs more than the half-spread earned in the freeze. (MAKER-811's PM later replaced the metric with the next-frame mid markout; the corrected line governs if the PM applies it to the family. This mutant inherits whichever line P8-05 is held to and adds nothing.)

## Risks and failure modes
- Rungs 3-4 may have less flow and fill rarely: they sit further from 50c, where books are wider and thinner and "wide books are wide because nobody trades them" (LESSONS, template books). A bot that does not fill is not a maker: fewer than 30 fills by 2027-01-14 retires it. A separate measurement of rung 3-4 eligibility is being written by another desk member (`research/notes/p8-rung34-eligibility-2026-12-29.md`); this idea does not rely on it and does not cite it.
- The book shares per-subject limits and the per-subject cap with P8-05 (same series and events), so inventory in P8-05's rungs 1-2 reduces the room this bot has, and the reverse.
- Rungs 3-4 are not independent in outcome: all rungs of an event settle on the same print, so the independent unit is the event-day, not the rung or the fill (LESSONS P8-01); any P&L on fewer than 10 independent settled subject-days is unproven.
- Same stale-quote risk as MAKER-811: the reopen print can land before the first 2-minute perp row; the 3 h pre-reopen pull is the guard.
- The gate and backtests cannot test it: sim, snaps, episodes and candles fill takers only, so 0 fills for a post-only bot there is expected and means nothing.

## Sources
- `research/ideas/MAKER-811.md` (repo file): mechanism, counterparty, test cell, kill line and measured census, reused here without strengthening.
- `strategies/p8_flow/p8_fastclock_flat_maker_m2.py` and `p8_fastclock_flat_maker.py` (repo files): the parent and grandparent read in full for this mutant.
