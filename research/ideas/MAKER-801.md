---
id: MAKER-801
title: Perp-anchored maker on the gold and WTI daily ladders
family: maker
desk: P8
mandate: P8
author: "quant P8 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
Gold (KXGOLDD) and WTI (KXWTI) daily rungs can be priced from the perp index level and realised vol. Post-only bids on both YES and NO, set inside that fair by more than fee + adverse selection + the expected staleness of a 30-minute quote, earn the spread from impatient takers. File: strategies/p8_flow/p8_perp_ladder_maker.py (NAME "Perp-anchored ladder maker", CADENCE slow).

## Mechanism (why the edge exists and who is on the other side)
Takers who sweep the ladder at prices set by sentiment or a stale book pay the gap between their price and P(index > K). The index (q.ref / cs) is the quantity gold (Pyth) settles on; WTI settles on the ICE front-month settle, so the perp ref is a close proxy but not the same. The quote is only cancelled every slow tick (30 min), so a fill is conditional on the market having moved through us. The model therefore widens the edge by `stale_k` x the rung's expected one-tick fair move (pdf(z)*sqrt(1800s/time-to-close)), which restricts quoting to tails and longer-dated rungs. Inventory control: per-rung skew, a ladder net-delta cap, per-rung and per-ladder dollar caps. Takes profit when the bid rises above fair; stops quoting 45 min before the close; holds inventory to settlement otherwise.

## Markets and data
- KXGOLDD vs KXGOLDPERP; KXWTI vs KXWTIFUTURE (compare m.series exactly, parse strike from m.strike).
- ctx.perp(...).ref/cs for the index, perp bars (ref) for realised vol, blended with a prior (weight `vol_w`=0.5, clamped to 0.5x-2x prior), ctx.trades and ctx.book on watched rungs for flow and queue ahead, ctx.memory for adverse-selection EMA (one-tick markout of fills).
- Clock: slow (the tick the quotes are refreshed on).

## Expected edge net of fees and spread, and capacity
Maker fee = ceil(0.0175*C*P*(1-P)) only on series with fee[2]==1; the bot charges it in the hurdle via ctx.cost_per(maker=True). Typical quoted edge is 3c plus the staleness term (tails 4-6c, ATM large so it mostly steps back there). Capacity: $300 per quote, 4 rungs x 2 sides x 2 ladders, $900 per rung and $2,400 per ladder cap. A few hundred dollars a day of edge at best; the real value is capacity for the desk at near-zero fee.

## Kill condition (pre-declared)
Kill if after 150 maker fills the average one-tick markout (fair at next tick minus our price) is below the fee, or net P&L per filled contract is negative after 21 days.

## Risks and failure modes
- Adverse selection from a 30-minute stale quote: the first version (inside 3c, no staleness term) lost money in the sim even though edge@fill was +5c; adding the staleness term fixed it.
- WTI basis between the perp index (1M continuous) and the ICE settle of the Feb contract; the max_gap guard skips rungs where fair is 12c from the mid.
- Directional inventory is not hedged in the perp (limit: delta_cap $40 per 1%). Perps close at weekends; the bot does nothing then.
- Sim quote noise is iid, so sim results prove plumbing only (LESSONS: phantom edge).

## Backtests (all numbers; every variant tried)
Gate: full run SHIP, no warnings, clock slow (research/gate/p8_perp_ladder_maker.json).
Sim harness (4 seeds x 10 days, P&L = equity minus capital flows, sim only):
- v0 first version (no staleness term, inside 0.03): -324. Variants of that version: inside 0.05 -839, inside 0.02 -372, delta_cap 20 -674 (before staleness fix).
- v1 with stale_k 0.8 (shipped default): +482, 60 fills, edge@fill +0.09.
- v1 variants: stale_k 0.5 +1,024; stale_k 1.2 +519; vol_w 0.0 (prior vol only) -121 (4 fills only). The default was fixed before looking at these and not tuned to the best.
scripts/backtest.py: sim 5d x 2 seeds: -55 and +92 (2 and 4 fills; the tool's curve baseline artifact aside); snaps: 0 fills (no commodity markets in the ledger yet); candles: skipped (no cached perp candles).

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md — settlement sources, strike spacing and liquidity of KXGOLDD/KXWTI.
- engine/fees.py in this repo — maker fee formula and the series maker flag.
