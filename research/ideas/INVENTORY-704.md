---
id: INVENTORY-704
title: SPR level ladder from persistent contracted exchange draws (pre-registered 12-23 test)
family: NEW:inventory
desk: P7
mandate: P7
author: "quant P7"
status: rejected
claimed_by: null
created: 2026-12-21
---

## Hypothesis
KXSPRLVL (SPR level, week ending Dec 18, EIA first print) is priced from a stale last draw. DOE exchange deliveries are contracted, so the weekly change is more predictable than a random walk, but the ladder tails are 1-2c-wide stale quotes.

## Mechanism (why the edge exists and who is on the other side)
Nobody models SPR deliveries; quotes on 258-262 are 90-contract resting orders on a thin ladder (vol24 3-692). Counterparty: retail anchoring to the last draw (-4.0). If true draws are smoother/rougher than that, either wing is mispriced. Unproven: n = 2 draws observed (3.4, 4.0).

## Markets and data
- KXSPRLVL-26DEC23 rungs 258-269; EIA WPSR Table 1 SPR row (public, weekly Wed 10:30 ET). Bot would infer last week's level from settled rungs via ctx.watch.
- Clock: slow.

## Expected edge net of fees and spread, and capacity
Taker fee 0.07*p*(1-p): 1.7c at 0.5, 0.7c at 0.1. Quotes are 1c wide; capacity about 90 contracts per rung. Pre-registered forecast (12-21): draw 3.7 +- 0.8 => P(>259) 0.67 vs last print 0.99; P(>260) 0.21 vs 0.03. sd unmeasured: no trade until >= 8 weekly draws are in hand.

## Kill condition (pre-declared)
Rejected if the 12-23 SPR print is in (259, 260] and the next two weekly levels also sit within 0.3 of last-draw persistence; or if draws are not persistent (changes of draw > 1.0M in 3 of 6 weeks).

## Risks and failure modes
Weekly SPR change can reverse without notice (a halted exchange, hurricane exchange, refill); n is tiny; the 12-23 print is one subject (n_eff = 1).

## Results (as shipped)
Not built. Research only: research/notes/p7-spr-eia-ladders-2026-12-21.md.

## Sources (each opened by the author; the reviewer opens them again)
- engine.online SPR record-low (267.1, -3.4 from 270.5); roic.ai SPR 12-14-2026 (263.1; EIA projects just over 240M in H1 2027).
