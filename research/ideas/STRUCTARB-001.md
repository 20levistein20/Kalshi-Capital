---
id: STRUCTARB-001
title: Mutually exclusive bucket sums — subset NO-basket on overround, exhaustive YES-basket on underround, fee-exact thresholds
family: structarb
mandate: P8
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
In an event with `mutually_exclusive = true` (`collateral_return_type = MECNET`; at most one
market resolves YES), two identities hold:

1. **NO-basket.** Buying NO on any subset S of the event's markets pays at least |S| - 1. The
   worst case is when the winner is in S. Lock in a profit when

       Σ_{i∈S} yes_bid_i − 1  >  Σ_{i∈S} fee_i

   where each leg is bought at NO ask = 1 - yes_bid_i. This needs neither exhaustiveness nor
   every leg to be quoted.

2. **YES-basket.** Buying YES on every market pays exactly 1, but **only if the event is
   exhaustive**. That means the rules guarantee one market resolves YES, through a catch-all or
   a stated default (for example, a cancelled FOMC meeting resolves "Fed maintains rate"). Lock
   in a profit when

       1 − Σ yes_ask_i  >  Σ fee_i

Fee drag has a closed form. On a NO leg at q = 1 - y the taker fee is 0.07·q(1-q) =
0.07·y(1-y). So the overround needed is about **0.07·(Σy − Σy²)**, plus rounding.
- Lopsided events need little: about 0.9c at 0.93/0.05/0.01.
- Diffuse events need more: 3.5c for 0.50/0.50, 5.6c for five legs at 0.20, and about 6.65c for
  20 legs at 0.05.

Violations should appear briefly when one leg reprices on news before its siblings are
requoted.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.**
  - Takers who hit one leg on news while the siblings' quotes are stale.
  - Presence-paid liquidity providers who quote each leg on its own at a fixed width
    (see NEWLIST-001).
  - Retail traders who treat a multi-winner event as exclusive, or the reverse.
- **Why the gap persists.** Kalshi lists each leg as its own order book, so there is no single
  book for the event. MECNET netting returns collateral within the event only for accounts
  that have netting enabled. Arbitrage capital is therefore not frictionless, and violations
  need someone to cross every leg.
- **The trap that defines the edge boundary.** Many "who will" events are NOT mutually
  exclusive. KXTIME-26 allows several YES winners, and its first 50 legs had YES bids summing
  to 2.93. Our guard is reading the `mutually_exclusive` flag together with the rules text.
  Traders who skip this lose money.

## Markets and data
- **Kalshi scope:** every event with `mutually_exclusive = true`. Live examples:
  KXFEDDECISION, KXWORDOFTHEYEAR, KXGAMEAWARDS, CONTROLH, KXPRESNOMD, KXGRAMAOTY. Also
  sports and weather bucket events where P8 holds a mandate.
- **Data:**
  - Engine frame per leg: yes bid and ask with sizes, the event ticker, the mutually exclusive
    flag, the rules excerpt, the fee tuple, and the tick (KXPRESNOMD trades in 0.1c ticks).
  - An exhaustiveness flag, set by parsing the rules and checking for a catch-all leg
    ("Other", "Tie", "None") or a default clause.
  - Required gap: `engine/adapters/kalshi.py::normalise` does not output `mutually_exclusive`
    or `collateral_return_type` today. They must be added from GET /events, cached daily.
- **Clock:** fast (2 min). Violations caused by stale sibling quotes after news are short-lived.

## Expected edge net of fees and spread, and capacity
**Fee arithmetic.** The brief's formula, ceil to the cent per leg order, is shown at C=100,
with the exact model fee in brackets. Kalshi's docs say direct members are charged at $0.0001
precision with a per-order rounding accumulator. The cent-ceil is therefore conservative.

| Basket | Gross (worst case) | Fees, all legs | Net |
|---|---|---|---|
| 2 legs, YES bids 0.52/0.50 (NO-basket) | +2.0c | 3.50c | **-1.50c** |
| 5 legs at 0.21 | +5.0c | 5.85c | -0.85c |
| 10 legs at 0.105 | +5.0c | 6.60c | -1.60c |
| 20 legs at 0.053 | +6.0c | 7.20c (exact 6.65c) | -1.20c |

At C=10 the drag rises because of cent ceilings: 7.00c for 10 legs and 8.00c for 20 legs.
Arbs below about 6-8c of overround in diffuse events are not tradeable for small baskets.

**Live snapshot, 2026-12-01, Kalshi MCP public reads (C=100):**

| Event | ME | Σ yes_bid | NO-basket net | Σ yes_ask | YES-basket net | Note |
|---|---|---|---|---|---|---|
| KXFEDDECISION-26DEC (22:39:00Z) | yes | 0.99 (3 legs bid) | -1.87c | 1.04 (5 legs) | -5.08c | exhaustive by rule; no arb |
| KXGAMEAWARDS-2026 (22:39:17Z) | yes | 0.98 | -2.67c | 1.05 (7 legs) | -6.03c | 5 legs sit at the 1c ask floor with no bid |
| CONTROLH-2028 (22:41:53Z) | yes | 0.97 | -5.29c | 1.00 | -2.34c | 2 legs |
| KXWORDOFTHEYEAR-26DEC (22:39:17Z) | yes | 0.40 | n/a | 0.72 (9 legs) | "+23.8c" **NOT an arb** | no catch-all leg; 28c is the price of "an unlisted word wins" |
| KXTIME-26 (22:39:03Z) | **no** | 2.93 (first 50 legs) | n/a | n/a | n/a | multi-winner rule; the identity does not apply |

None of the five cleared fees at snapshot time. This idea therefore relies on transient
violations, and the first job is to measure how often they occur.

**Expected net edge.** Unknown, to be measured. When a violation is captured, net equals
the overround minus fee drag, and the worst case is computed by the engine across all outcomes
of the event. Planning gate: trade only if worst-case net is at least 1c per set after fees at
the actual fill size.

**Capacity.** Depth on liquid mutually exclusive events is large: KXFEDDECISION H25 showed a
93,663-contract YES bid and H0 a 741,053-contract YES bid. Thin events have 1-215 contracts at
the touch. The size of a set is the minimum depth across legs at the needed price. Worst-case
loss on a true arb is no greater than 0, so the 0.5% cap binds only on leg risk.

## Kill condition (pre-declared)
- Kill if after 21 days of 2-minute scanning fewer than 5 violations clear the ≥1c-net gate at
  displayed size. The shadow log records every event-tick with Σ, drag and depth.
- Kill if after 30 executed sets the realised net per set is below +0.5c, or any set
  realised a loss larger than its computed worst case. That would mean a rules or
  exhaustiveness error, which is a hard stop.

## Risks and failure modes
- **Exhaustiveness and multi-winner errors.** KXTIME-style rules, KXWORDOFTHEYEAR's missing
  catch-all. These are the main risk. The YES-basket requires a written rules check per event.
- **Leg risk.** Paper fills against a 2-minute snapshot may overstate what is achievable. Fill
  all legs in one tick at displayed size, or not at all.
- **Partial-page data.** The MCP returned only the first 50 of more than 50 legs for KXPRESNOMD
  and KXTIME. Use the engine's full event pull; sums over partial pages are meaningless.
- **Lessons repeated.** LESSONS.md is absent. The generic lesson is that apparent arbs on
  non-mutually-exclusive or non-exhaustive events are directional bets in disguise.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi API, Get Event](https://docs.kalshi.com/api-reference/events/get-event).
  `mutually_exclusive` is true when `collateral_return_type` is MECNET (at most one market
  resolves YES). Netting applies within the event, and only for accounts with netting enabled.
- [Kalshi fee schedule (eff. July 7, 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?).
  Taker fee is round up(M·0.07·C·P·(1-P)). The maker fee uses 0.0175, with M defaulting to 0.
  There is no settlement fee.
- [Kalshi docs, Fee rounding](https://docs.kalshi.com/getting_started/fee_rounding). Rounding
  is per fill with a per-order accumulator and rebate. Direct members are charged at $0.0001
  precision, others at $0.01.
- [Bürgi, Deng & Whelan, UCD WP2025/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf).
  Both sides pay the fee. For 100 contracts at 5c the fee is 34c, about 7% of cost.
- Kalshi MCP public reads, 2026-12-01: the events and timestamps in the table above.
  KXFEDDECISION rules: a cancelled meeting resolves "Fed maintains rate" YES.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://docs.kalshi.com/api-reference/events/get-event — opened; mutually_exclusive true iff MECNET; netting within event and only if enabled for the account. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; no settlement fee. Found.
- https://docs.kalshi.com/getting_started/fee_rounding — opened; per-fill rounding, per-order accumulator and rebate; direct $0.0001, others $0.01. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. 100×5c fee 34c ≈7%. Found.
- Kalshi KXFEDDECISION-26DEC (public MCP) — bids 0.05+0.93+0.01 = 0.99; asks sum 1.04; cancelled meeting → maintains. Recomputed nets −1.87c and −5.08c match. KXGAMEAWARDS and KXWORDOFTHEYEAR legs checked (GTA 0.94/0.95; larping 0.23/0.31). KXTIME-26 not mutually exclusive. Found.
- fee arithmetic: table rows correct (3.50, 5.85, 6.60, 7.20c; C=10 7.00/8.00c). Correction: the bracketed "exact 6.65c" for 20 legs at 0.053 should be ≈7.03c; 6.65c is the closed form at y = 0.05.

## 2026-12-10 — maker side closed (PM P8)
The maker variant (P8-04, retired; its m1, dropped unseated) priced fair from Σ mid. On 31,269 event-snaps the YES bids
cleared 1 + taker fees once, and a one-leg-maker/taker-hedge lock worth ≥ 1c with ≥ 50 contracts of hedge depth never
appeared. Evidence and scripts: `pods/P8/committee/p8_mx_overround_maker_m1.md`. The taker NO-basket (P8-10) remains seated.
