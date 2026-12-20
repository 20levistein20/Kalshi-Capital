---
id: SPREADMR-201
title: Brent-WTI OU reversion on the crude perps
family: spreadmr
desk: P2
mandate: P2
author: "quant P2 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
The Brent minus WTI spread is a stationary process around a slowly moving mean; moves of 2 stationary sds are reversed by arbitrage within days.

## Mechanism (why the edge exists and who is on the other side)
Physical arbitrage (waterborne crude, export capacity, refinery slate) pulls the spread back; the other side is outright crude flow, roll and venue-specific shocks that push one leg without regard to the other. A dollar-neutral two-leg book removes the crude beta, which the stress risk gate rewards.

## Markets and data
- Perps: KXBRENTFUTURE (long-spread leg) and KXWTIFUTURE. Underlying = perp price / contract size. 30-minute bars from ctx.perp_hist(res='bars', und=True), live mids for the current spread.
- Model: OLS of ds on s over the last n bars (default 336, minimum 96): b<0, t-stat <= -1.5, half-life = ln2/-ln(1+b) inside [4, 240] bars, long-run mean mu=-a/b (rejected if more than 2 sd from the sample mean), stationary sd = sqrt(resid var/(1-phi^2)).
- Entry |z| >= z_in (2.0) and < z_stop (4.0), expected reversion (1 - z_out/|z|) x |s - mu| in bps of leg notional must exceed margin (1.1) x (sum of both legs' ctx.perp_cost_bps). Exit |z| < z_out (0.3), stop |z|>4, time stop 3 half-lives, cooldown 8h after a stop. No entries in the last 6h before Fri 22:00 UTC; flat from 2h before. Legs repaired or flattened if a partial fill unbalances them.
- Clock: slow (30 min); the signal lives on 30-min bars.

## Expected edge net of fees and spread, and capacity
Round trip on two legs costs about 2 x (2 x 10 bps fee + spread) = 64 bps of notional per leg at a 12 bps spread. At z=2 the spread is 2 stationary sds off its mean; the trade needs the move back to be worth more than about 70 bps of notional (about $0.55 per bbl at $80 crude after capture). Edge is therefore only in large dislocations: fewer than a few trades per week is expected, and the idle rule (5 days without a fill retires a bot) is a real risk. Capacity: perp books are thin (the real book showed top-of-book size of a few contracts to tens of contracts); the bot caps size at 40% of the top-3 displayed depth and 45% of free cash per leg.

## Kill condition (pre-declared)
After 40 round trips net P&L after fees and funding is negative, or the realised reversion half-life is more than 3x the entry estimate, or no entry in 5 days (idle rule) means the hurdle is mis-set.

## Risks and failure modes
Structural breaks (pipeline, export-ban, sanctions) so the spread does not revert and the stop at z=4 realises the loss; the fit is a weak test (low power for slow half-lives, t-stat bound is only -1.5); funding is not modelled; weekend flatten pays the cost twice a week so effective horizon is under a week; perp 'front-month' roll steps can look like spread jumps; partial fills at the 50% per level cap leave one leg briefly open (repaired next tick).

## Backtests (sim = plumbing only; sim equity baseline shows the rookie half-allocation, so read pnl as printed minus 5000)
- default params, sim 3 seeds: pnl +61 / +73 / 0 trades (fills 31/23/0)
- variant 1 z_in=1.6: pnl +73 / +47 (fills 59/48)
- variant 2 z_in=2.5: 0 fills both seeds
- variant 3 hl_max=480: identical to default (+61/+73)
- snaps mode: 318 steps, 0 fills (the ledger holds no energy-perp snapshots yet). candles mode: skipped, no cached perp candles.
- Gate: full run SHIP (research/gate/p2_brent_wti_ou.json); warning "never traded in three synthetic worlds" because the gate sim's spread noise (about $0.2/bbl sd) cannot clear the 64 bps two-leg round-trip cost. Logic was exercised in a copy of the sim with spread noise scaled up (entries, take-profit, time stop, weekend flatten, partial-fill repair all fired, no errors).
- NO real-data evidence yet. Treat as unproven until it has live paper round trips.

## Sources
- [EIA Today in Energy, crack spreads](https://www.eia.gov/todayinenergy/detail.php?id=3710) — opened: WTI-based 3:2:1 crack spreads averaged about $27/bbl in 2011 versus about $8 on LLS, i.e. crack and crude-differential levels depend on the benchmark and drift (so the mean must be re-estimated, not hard-coded).
- Fund docs: STRATEGY_GUIDE.md section 5; research/notes/commodity-universe-2026-12-19.md.
