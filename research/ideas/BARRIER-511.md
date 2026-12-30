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
