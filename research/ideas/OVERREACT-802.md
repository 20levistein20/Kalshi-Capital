---
id: OVERREACT-802
title: Ladder overreaction fade vs the perp-implied fair (gold, WTI, Brent)
family: overreact
desk: P8
mandate: P8
author: "quant P8 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
When a rung's mid jumps in one 30-minute tick by more than the perp-implied fair moved, the excess reverts as makers refill. File: strategies/p8_flow/p8_ladder_overreaction_fade.py (NAME "Ladder overreaction fade", CADENCE slow).

## Mechanism (why the edge exists and who is on the other side)
A single impatient taker sweeping a thin ladder book moves the mid without information about the underlying; the index (perp ref) did not move. We compute excess = (mid_now - mid_prev) - (fair_now - fair_prev), with both fairs from the perp index at the two times (same vol and the true time to close), and buy the side back toward model fair when fair - (ask + taker fee) >= `margin`. Exit when `revert_frac` of the jump has come back (passive sell one tick above the bid, falls back to taker), after `horizon` ticks, at a stop, or 15 min before close.

## Markets and data
- KXGOLDD/KXGOLDPERP, KXWTI/KXWTIFUTURE, KXBRENTD/KXBRENTFUTURE; perp ref/cs, perp tape/bars (ref); previous mid from ctx.hist, falling back to ctx.memory when no recorded frames exist.
- Clock: slow.

## Expected edge net of fees and spread, and capacity
Taker fee 0.07*P*(1-P) per contract (about 1.7c at 50c) each way plus half the spread: the entry needs fair - cost >= 3c. Small: $300 per fade, 4 open max. A rare signal (a handful per week expected live).

## Kill condition (pre-declared)
Kill if after 60 settled fades the average mid change over the holding horizon is not in the fade direction, or net P&L per contract after fees is negative.

## Risks and failure modes
- Sim result is negative: fees and the exit spread eat the 5c edge at fill; the reversion exists in the sim only through iid quote noise, so the sim cannot demonstrate edge either way.
- A true informational jump (news not yet in the perp ref) is faded wrongly; the `max_gap` guard (fair within 20c of the pre-jump mid) limits it.
- ICE settle vs Pyth basis on WTI.

## Backtests (all numbers; every variant tried)
Gate: full run SHIP, no warnings, clock slow (research/gate/p8_ladder_overreaction_fade.json).
Sim harness (4 seeds x 10 days, P&L = equity minus capital flows):
- Shipped default (jump 0.04, margin 0.03, passive reverted exit): -101, 16 fills, edge@fill +0.05.
- Earlier version with taker-only exits: default -62.7.
- Variants: margin 0.05 -14.5 (2 fills); jump_min 0.025 -173.8 (113 fills); jump_min 0.025 + margin 0.05 -18.7 (23 fills). Earlier taker-exit variants: jump_min 0.025 -210.7, margin 0.015 -74.8, jump 0.025 + margin 0.02 -730.4.
scripts/backtest.py: sim 5d x 2 seeds: -77 and -63 (2 fills each); snaps: 0 fills; candles: skipped.
Conclusion: no demonstrated edge; ships as an instrument for live evidence only.

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md — ladder structure, spacing and settlement sources.
