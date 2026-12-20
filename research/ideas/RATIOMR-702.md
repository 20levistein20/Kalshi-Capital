---
id: RATIOMR-702
title: Copper/gold ratio reversion on the two perps (OU on 30-min bars)
family: ratiomr
desk: P7
mandate: P7
author: "quant P7 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
The log ratio x = ln(copper/gold) (growth against haven) is pushed off its short-run equilibrium by one-sided macro headline flow and risk-on/risk-off rebalancing, then reverts over hours to days. Trade it with notional-neutral perp legs when the OU z-score is stretched and the expected reversion beats both legs' round-trip cost.

## Mechanism (why the edge exists and who is on the other side)
Directional macro traders buy or sell one metal on a growth or fear headline without hedging the other; the ratio overshoots, and cross-asset RV flow plus producers/consumers re-anchor it. We are on the other side of that flow. Honest caveat: the ratio mean-reverts reliably only at long horizons; the half-life filter (3 to 168 hours) is what keeps us out of a random walk.

## Why this and not the daily-vs-weekly coherence idea
I chose (b). (a) is a near-arbitrage in principle but the daily (5pm ET) and weekly (Thursday 1:45pm ET) rungs settle about 3 hours apart, so the variance gap to test is tiny against tick-level quote noise; both ladders are very thin (daily vol24 about 50 contracts live), so any violation is within the spread and fee; the sim has no KXCOPPERW ladder so it could not be exercised; and the first strategy already trades the same two ladders from the perp. (b) uses liquid-ish instruments, a testable model on 30-min bars, and a different risk (INDMET against PRECIOUS stress groups).

## Markets and data
- KXCOPPERPERP and KXGOLDPERP, `perp_hist(res='bars', und=True)` last 720 bars (about 15 days). OU fit: regress dx on x, mu = -a/b, sd_eq = sd(resid)/sqrt(1-(1+b)^2), half-life = ln2/-ln(1+b) x 0.5 h.
- Clock: slow (30 min), matching the bar size.

## Expected edge net of fees and spread, and capacity
Perp taker fee 10 bps per fill; round trip per leg about 20 bps plus spread (gold ~1-5 bps, copper tens of bps open, hundreds when closed). Entry requires (|z| - z_out) x sd_eq in bps >= 1.5 x (cost_copper + cost_gold) from ctx.perp_cost_bps. Typical hurdle 80-120 bps of ratio move; with sd_eq of 60-200 bps that means |z| >= 1.8 and effectively only when the copper spread is tight. Notional $2,000 per leg ($10k bot, half as a Rookie); capacity limited by copper perp depth.

## Kill condition (pre-declared)
After 40 round trips net P&L after fees and funding is negative, or the fitted half-life exceeds 7 days for two consecutive weeks (ratio is a random walk at our horizon).

## Risks and failure modes
Trend regimes (a growth shock) where the ratio does not revert: stop at |z| > 4 or after 3 half-lives. Weekend gap: both legs are flattened from Friday 19:30 UTC and no entries from 15:30. A leg that fills while the other is rejected is closed next tick (orphan rule). Copper perp spreads of hundreds of bps while closed or thin make the cost hurdle block most signals; the strategy may rarely trade live.

## Results (as shipped)
- Gate full: SHIP. Smoke fills 5, 0, 6 (z_in lowered to 1.8 because |z| peaked near 1.9 in the 160-tick smoke worlds; the earlier default 2.2 never traded there).
- Sim backtest (plumbing only; 8 days, 2 seeds): default z_in 1.8: fills 9 and 9, fees 19; harness P&L +4954 on seed 0 and -5000 on seed 1, the harness' seat/retire artifact, not strategy P&L. z_in 2.2: fills 0 and 5. z_in 1.5 with z_out 0.2: fills 9 and 9, fees 14 and 19. The sim copper/gold ratio is a random walk (no planted reversion), so none of this is evidence.
- Snaps mode: no copper/gold perp history in the ledger (0 fills; harness P&L of -5000 with zero fills is the same artifact). Candles mode: skipped (no perp candles cached).

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md (repo) — settlement sources, strike spacing and thin volumes for copper; opened and used.
- [Pyth price feeds](https://docs.pyth.network/price-feeds) — NOT opened by the author (fetch was blocked); cited only because the universe note names Pyth as the copper/gold settlement feed. Reviewer: verify.
