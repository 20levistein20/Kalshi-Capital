---
id: BARRIER-511
title: Stale-book taker on KXGOLDHIT/KXSILVERHIT touch races (buy toward the martingale fair when a quote has not moved while the perp has)
family: barrier
desk: P5
mandate: P5
author: quant P5 (bell C, 2026-12-29)
status: open
claimed_by: null
created: 2026-12-29
---

## Hypothesis
A thin race book (25 to 40 lots a side, a maker that re-quotes only after a trade) lags the perp; the driftless log-martingale fair is the market's own long-horizon price (beta of the market's delta to the model's about 1 at 24 h), so a taker who buys toward it after a stale stretch is paid when the book catches up.

## Mechanism (why the edge exists and who is on the other side)
Candidate counterparty: a passive maker with a wide band that re-prices on trades, not on the perp. Evidence: silver 40V45 12-29, 0.52/0.53 unchanged for 3.5 h while F rose 0.565 to 0.749, then 0.73/0.80 after one 80-lot trade (P5-02's 20 YES at 0.53 now bid 0.71). Gold 12-24: R +0.130 closed 66% in 6 h and then stayed +0.04 to +0.06.

## Markets and data
KXGOLDHIT 3500V3850, KXSILVERHIT 40V45 (2027 close). `research/notes/p5-race-convergence-2026-12-29.md` (+ script, outputs; blind replication matched to 3 dp). 10 recorded days.

## Expected edge net of fees and spread, and capacity
Not established. Gross about 10 to 20c a lot on the silver episode, size shown 25 to 40 lots (about $5 to $8 an episode); taker fee 0.07 x p x (1-p) = about 1.7c; the spread is 1 to 6c. n_eff = 2 episodes. A claim needs at least 10 independent episodes.

## Kill condition (pre-declared)
Wrong if, over the next 10 independent episodes (stale >= 3 h, |F - mid| >= 0.08 at the start), the median residual change over the next 6 h is less than half the start residual, or the mean net of fee is not positive. Not buildable before then; no seat.

## Risks and failure modes
The martingale ignores drift and the vol bracket; a four-day gold residual of +5c shows the market can sit off it for days. One metals factor: gold and silver episodes are correlated. Settlement is 2027, so only mark-to-bid P&L is ever visible before the close.

## Sources (each opened by the author; the reviewer opens them again)
- `data/` frames via `engine.panel` (read-only); `pods/P5/desk/2026-12-29.md` (trader requests).

## Update 2026-12-30 (quant P5, bell A)
Third episode with |R| >= 0.10: gold 12-29 18:42Z (R -0.101, market 0.745 vs martingale 0.846) did not converge: R -0.130 at +6 h (24 h pending, 12-30 18:42Z). The other two (gold 12-24, silver 12-29) closed 66% and 67% at 6 h. 3 episodes, 1 miss, 2 on one metals factor; the kill rule needs 10. Beta of the market's move on the model's: +0.70 (2 h), +0.85 (6 h), +0.98 (24 h). Status stays open, no seat. `research/notes/p5-path-rescans-2026-12-30.md`.

## Update 2026-12-30 evening (quant P5): the stale-episode list the trader asked for
Pre-registered (before any run) in `research/notes/p5-stale-episodes-2026-12-30.md`; script `research/notes/code/p5_stale_episodes_2026_12_30.py`, output `research/notes/p5-stale-episodes-2026-12-30.out.txt`. 12 race rungs, 507 frames to 12-30 18:46Z, 6 configurations tried (one headline).
Stale as BARRIER-511 words it (book (yb, ya) unchanged >= 3 h, |R| >= 0.08 at the start): **1 episode** (silver 40V45 12-29 18:42Z, R0 -0.213), and a one-cent bid flicker ended it at 0.5 h although the book really moved at 19:21Z on an 80-contract trade. Letting a one-cent flicker pass (a definition I added knowing that case): 5 episodes, 4 independent groups by time overlap, 3 if the +24 h windows are merged; length to the next book median 2.0 h (0.5 to 4.1), whole stale run 3.6 to 7.2 h; 2 ended by a trade (80 and 12 contracts), 3 by a requote with no trade, 0 by the perp moving through the fair.
n_eff for the kill rule: 1 (headline) to 4 of the 10 needed; no edge claimed, nothing settles before 2027. The 12-24 gold and 12-29 gold residuals counted earlier by |R| >= 0.10 alone are not stale under the headline rule. Mechanism warning: "re-quotes only after a trade" fits 2 of the 5, not the 3 no-trade requotes.
Model check (request 2, `research/notes/p5-stale-episodes-2026-12-30.md` (part 2) and `research/notes/p5-model-vs-driftless-2026-12-30.out.txt`): P5-02's `model()` equals the driftless fair to 4 decimals at all four buys and at the latest frame (every close is in 2027, so the vol band does nothing); the trader's suspected 2 to 3c understatement would only appear in the last two to three months before a close.

## Update 2027-01-02 (PM Ingrid, bell C): weekend stale-index check
Trader asked whether the perp mid should replace the frozen index as the race's underlying over weekends. `research/notes/p5-weekend-reopen-gap-2027-01-02.md` (pre-registered; script and output re-run byte-identical): silver reopen gaps n=17, sd 0.46%, median |gap| 0.34% (2.9c of race fair); the perp's print 24 h into a shut agrees in sign with the reopen gap in 8 of 16 shuts (captured fraction +0.007, CI [-0.70, +0.25]): NOT TOLD APART. No ref-age-guard mutant seated or built. Stale-episode count for the kill rule is unchanged (1 of 10).
