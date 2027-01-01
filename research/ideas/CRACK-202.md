---
id: CRACK-202
title: Diesel and RBOB crack reversion against WTI
family: crack
desk: P2
mandate: P2
author: "quant P2 (launch)"
status: killed
claimed_by: null
created: 2026-12-19
---

## Hypothesis
Crack = 42 x product - WTI ($/bbl) is stationary around a slowly moving mean; stretched cracks revert within days.

## Mechanism (why the edge exists and who is on the other side)
Refiners change run rates and product slates and blenders arbitrage margins, which closes stretched cracks; the other side is outright product or crude flow that ignores the margin. Legs are one barrel of product against one barrel of crude; the bot picks the product with the largest qualifying |z|.

## Markets and data
- Perps: KXDIESELFUTURE or KXRBOBFUTURE (long-crack leg, 42 contracts per bbl) versus KXWTIFUTURE (100 contracts per bbl). Underlying = perp price / contract size. 30-minute bars from ctx.perp_hist(res='bars', und=True), live mids for the current spread.
- Model: OLS of ds on s over the last n bars (default 336, minimum 96): b<0, t-stat <= -1.5, half-life = ln2/-ln(1+b) inside [4, 240] bars, long-run mean mu=-a/b (rejected if more than 2 sd from the sample mean), stationary sd = sqrt(resid var/(1-phi^2)).
- Entry |z| >= z_in (2.0) and < z_stop (4.0), expected reversion (1 - z_out/|z|) x |s - mu| in bps of leg notional must exceed margin (1.1) x (sum of both legs' ctx.perp_cost_bps). Exit |z| < z_out (0.3), stop |z|>4, time stop 3 half-lives, cooldown 8h after a stop. No entries in the last 6h before Fri 22:00 UTC; flat from 2h before. Legs repaired or flattened if a partial fill unbalances them.
- Clock: slow (30 min); the signal lives on 30-min bars.

## Expected edge net of fees and spread, and capacity
Round trip on two legs costs about 2 x (2 x 10 bps fee + spread) = 64 bps of notional per leg at a 12 bps spread. At z=2 the spread is 2 stationary sds off its mean; the trade needs the move back to be worth about 70 bps of the average leg value. Edge is therefore only in large dislocations: fewer than a few trades per week is expected, and the idle rule (5 days without a fill retires a bot) is a real risk. Capacity: perp books are thin (the real diesel book showed a few contracts of top depth, so size is depth-capped and often small); the bot caps size at 40% of the top-3 displayed depth and 45% of free cash per leg.

## Kill condition (pre-declared)
After 40 round trips net P&L after fees and funding is negative, or the realised reversion half-life is more than 3x the entry estimate, or no entry in 5 days (idle rule) means the hurdle is mis-set.

## Risks and failure modes
Structural breaks (pipeline, export-ban, sanctions) so the spread does not revert and the stop at z=4 realises the loss; the fit is a weak test (low power for slow half-lives, t-stat bound is only -1.5); funding is not modelled; weekend flatten pays the cost twice a week so effective horizon is under a week; perp 'front-month' roll steps can look like spread jumps; partial fills at the 50% per level cap leave one leg briefly open (repaired next tick).

## Backtests (sim = plumbing only; sim equity baseline shows the rookie half-allocation, so read pnl as printed minus 5000)
- default params, sim 3 seeds: pnl +50 / -69 / 0 trades (fills 25/19/0)
- variant 1 z_in=1.6: pnl +117 / -68 (fills 43/42)
- variant 2 z_in=2.5: timed out at 100 s, not recorded
- variant 3 hl_max=480: identical to default (+50/-69)
- snaps mode: 318 steps, 0 fills (the ledger holds no energy-perp snapshots yet). candles mode: skipped, no cached perp candles.
- Gate: full run SHIP (research/gate/p2_crack_ou.json); warning "never traded in three synthetic worlds" because the gate sim's spread noise (about $0.2/bbl sd) cannot clear the 64 bps two-leg round-trip cost. Logic was exercised in a copy of the sim with spread noise scaled up (entries, take-profit, time stop, weekend flatten, partial-fill repair all fired, no errors).
- NO real-data evidence yet. Treat as unproven until it has live paper round trips.

## Sources
- [EIA Today in Energy, crack spreads](https://www.eia.gov/todayinenergy/detail.php?id=3710) — opened: WTI-based 3:2:1 crack spreads averaged about $27/bbl in 2011 versus about $8 on LLS, i.e. crack and crude-differential levels depend on the benchmark and drift (so the mean must be re-estimated, not hard-coded).
- Fund docs: STRATEGY_GUIDE.md section 5; research/notes/commodity-universe-2026-12-19.md.

## Kill (Head of Research sweep, 2027-01-01)
Prong fired: "no entry in 5 days (idle rule) means the hurdle is mis-set". Evidence, all from the ledger (`data/fund/events.jsonl`, `data/fills/2026-12-23.jsonl`, `data/accounts/P2-02.json`, `P2-04.json`):
- The idea's seated bots were P2-02 (seated 2026-12-20 20:49Z, 0 fills, replaced by the PM 12-21 01:50Z) and its open-book mutant P2-04 (seated 12-21 01:50Z). P2-04's one entry was 12-23 07:35Z (long diesel / short WTI, z -2.06) and its one exit 12-23 14:12Z ("fit lost"), net -$29.69 after $10.72 fees: 5 fills, 1 round trip, 0 wins.
- It then made no entry and no fill for 5.4 days (from the 12-23 14:12Z exit; 5.7 days from the entry) and the Referee retired it by code on 2026-12-29 00:01Z, cause `idle`, detail "no fills for 5.4 days" (event `bot_retired`, ts 1798502477). That is the pre-declared idle-rule condition, met on the ledger.
- Read with care: the energy perps were shut 12-24 18:45Z to 12-27 23:00Z (76 h) and the idle rule does not count closed hours, so part of the silence is the holiday, and a fired "hurdle mis-set" is a reading of the declared rule, not a measurement that the hurdle is wrong. The other prongs are untouched: round trips 1 of 40 (net -$29.69), half-life not measured. Nothing in the ledger rescues the idea either: the desk has 0 bots, and CRACK-205, -207, -209, -230 are measured nulls or rejected on the cost wall.
- Bot status: P2-02 retired (PM, 12-21), P2-04 retired (idle, 12-29). No seated bot remains for this idea. Reopen only with a new pre-registration.
