---
id: PASSTHROUGH-401
title: AAA regular gasoline daily/weekly ladders from lagged RBOB plus measured retail margin
family: passthrough
desk: P4
mandate: P4
author: "quant P4 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
AAA national regular follows wholesale RBOB with a lag of days, faster up than down. The KXAAAGASD/W ladders are priced by participants watching the posted pump price, so the part of the move that wholesale has already made but the pump has not is not in the rungs.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: retail traders anchored on the headline AAA number, who price tomorrow or next week as roughly today. Pump pricing is a partial adjustment toward lagged wholesale plus a distribution margin (rockets and feathers), so after a large RBOB move the expected next prints are predictable. Honest limit: the market sees the live AAA number and we only see the last settled print (inferred), so the edge is on the lag/drift component and mostly at the weekly horizon, not on the daily level.

## Markets and data
- KXAAAGASD and KXAAAGASW rungs (exact series match); KXRBOBFUTURE perp bars (30-min, $/gal).
- AAA level inferred from ctx.settled: highest settled rung that paid 1 and lowest that paid 0 on the latest settled date bracket the print; level, bracket width and margin observation stored in ctx.memory (up to 45 dates).
- Clock: slow. Settlement offset learned from open markets' close vs the date in the ticker.

## Model
Retail margin = median of (inferred AAA - RBOB lag_days earlier) over the last 20 prints, shrunk to a 0.95 prior. Walk AAA day by day from the last print to the market's close toward (RBOB at t - lag_days) + margin with k_up 0.10 / k_down 0.05 per day. Spread: bracket width, margin error, per-day model error scaled by sqrt(days) from one-step hindcasts of the same model on past prints, RBOB-uncertainty over the unknown window. Hindcast rmse > kill_rmse (0.04) or fewer than min_err hindcasts = do nothing. The ladder's own mids are used only as a sanity anchor: trade only if the model centre sits between min_shift (0.02) and max_gap (0.04) from the ladder's half-way strike, in the trade's direction.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07*C*P*(1-P)): ~1.75c at 50c, so edge_min 0.08 over price+fee. Rungs restricted to ask in [0.20, 0.80]. Notional $400/trade, 15% book cap, max 2 rungs per event. Capacity: the most liquid books (vol24 ~130-170k contracts) so size is limited by the risk gate, not liquidity.

## Kill condition (pre-declared)
Kill if after 40 settled trades realised edge at fill vs outcome is below +1c/contract, or net P&L < 0 after 21 days; also if one-step hindcast rmse stays above 0.04 $/gal (the bot switches itself off).

## Backtests and variants (all recorded)
- Gate: SHIP (full run, research/gate/p4_aaa_gas_passthrough.json). Sim backtests are plumbing only (the sim's ladder market knows the true AAA).
- Development history in the sim (14 days, seed 31, fills / pnl on a $5000 rookie account): early version without calibration or the shift filter lost the whole account (model sd wider than the sim's market, buying tails). Variants of the final model: V0 default (min_shift 0.02, max_gap 0.04, edge_min 0.08): +5552 (51 fills); V1 edge_min 0.12, max_gap 0.012 (pre-shift version): -5000 (74 fills); V2 edge_min 0.06, max_gap 0.03, lag_days 8 (pre-shift version): -5000 (99 fills). With 3 seeds, defaults: +5552 / 0 fills (idle retire, -5000) / -1964: the sim is not evidence.
- snaps mode: 318 steps, 0 fills (the ledger holds no AAA history long enough to warm the model). candles mode: skipped (no cached perp candles).

## Risks and failure modes
Stale anchor (market sees today's AAA, we see the last settled print); lag/speed parameters are priors, only the margin and error scale are estimated; a regime change in margins (taxes, seasonal blend switch) breaks the margin median; perp closed at weekends means RBOB is stale but the lagged part of the target is already known.

## Sources
- research/notes/commodity-universe-2026-12-19.md: AAA ladders, strike spacing $0.005 daily and $0.02 weekly, settlement source AAA national average, retail about RBOB plus 0.9.

## Mutant m1 (2026-12-20, Quant P4)
The parent bot never called ctx.watch, so ctx.settled (filled only for held, resting or watched markets) stayed empty and the model could not warm up. m1 watches the bracketing rungs of the nearest D/W events until they settle. One change; gate SHIP (--parent). Backtests are identical to the parent in all modes (snaps 0 fills: no AAA results in the ledger). Seated as a replacement (P4-03 gas, P4-04 diesel). Variants tried: none.

## Mutant m2 (2026-12-21, PM P4, weekly evolve W52)
One change in the EVOLVE-BLOCK of P4-03 (m1): the walk starts from the level the nearest-closing open KXAAAGASD ladder
prices (its own 0.5 crossing; `ladder_anchor`), width one daily strike step (0.005), instead of the last settled print,
which is a day or more stale while the daily ladder tracks the live AAA page to ~0.5c (CROSSTENOR-403). The anchor event
itself then shows zero shift and is never traded; only pass-through drift to a later settlement is. Settled prints still
supply the margin and the hindcast gate (min_err 2), so m2 cannot trade before ~3 prints exist, like m1.
- Gate: REWORK only on lineage similarity to the grandparent (0.912 vs p4_aaa_gas_passthrough.py; 0.969 vs m1); no
  other problem. Not seated; Engineering request ops/requests/P4-gate-mutant-lineage.md. No cosmetic edits to dodge it.
- Backtest snaps: 52 steps, 0 fills (no settled history). Variants tried: none.
- Eligibility, ignoring the hindcast gate (research/notes/p4-ladder-anchor-eligibility-2026-12-21.md, 52 frames
  12-19 23:36Z to 12-21 01:50Z): 0 event pairs with 2c <= |shift| <= 4c. Only D-20, D-21, W-21 and M-31 were listed;
  W-21 closes with D-21, so nothing weekly lies beyond the anchor yet. Observed margin (anchor - RBOB 5 d earlier)
  ~1.00 vs the 0.95 prior: drift is margin-dominated (5-day drift -1.8c / +2.9c / +7.0c at margin 0.80 / 0.95 / 1.05),
  so the learned margin from settled prints, not the prior, must decide any trade.
