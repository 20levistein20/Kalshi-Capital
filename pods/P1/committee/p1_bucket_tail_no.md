Previous view: DO NOT SEAT — eligibility admitted crypto/index brackets; add crypto/finance to skip_cats (or skip m.und), re-gate, reconsider at $5,000.

# Committee memo (re-review): p1_bucket_tail_no ("Exclusive-bucket tail NO")

Gate: SHIP, hash 413a8930f7dbe9f4 (matches), clock slow. Smoke: 3-5 maker fills per world, −$1.46 to +$0.58, **0 settled** (the sim's award events outlive the 80-h run). Replay: 0 fills.

The must-fix is done:
- `eligible()` now rejects anything with `m.und` or category crypto/finance (:50).
- KXBTC, KXETH, KXSOL, KXXRP, KXDOGE, KXINX and KXNASDAQ are skipped by prefix (:35-36).
- The docstring says so (:14-17).

## Bull
- **Mechanism.** Exclusive events are overround, and the favourite-longshot bias puts the excess in the cheap legs. We rest maker NO on 3-15c legs and never force a basket.
- **Exact sizing.** Each event is sized by its exact worst case (:125-134). At most one leg wins, so several NO legs share one cap instead of stacking.
- **Fades and horizon.** It backs off a subject after heavy YES flow or a 3c move (:64-67). Its horizon is 6 h-14 d, using `m.exp` (:78-81).
- **Correct fair.** The fair is P(YES) (:90, :137).
- **What is left after the fix:** non-macro economics, awards, rankings, tech and transport counts, and world events: unrelated subjects, as the mandate asks.

What must be true: 3-15c legs settle YES at least ~20% less often than their price, net of a 0.5c haircut.

How fast the ledger shows it: settlements arrive in weeks 1-2. The kill test needs ≥300 fills over ≥40 events, so 21 days shows only fill rate and gross failure.

## Bear
- **Weak evidence where it can still trade.** BDW's culture slope (0.020) is not significant. Economics is significant, but the gas brackets are P5's named mandate, and "weather" is not in `skip_cats` (:37), so non-KXHIGH weather buckets are in scope.
- **Over-shaded fair.** fair = y·0.8/S (:90): at S = 1.3 that is 0.615y. On a 3c leg the edge is 1.15c − 0.5c = 0.65c and passes. With fair = 0.8y it would be 0.1c and fail. The marginal 3-5c legs get in on an overround allocation that the FLB says sits mostly in sub-3c legs.
- **Slow clock.** Resting orders fill every 2 min (engine/runner.py:366) but are reviewed only every 30 min. `ctx.trades` (:64) covers only the prints since the previous tick, so `fade_n` = 600 rarely fires.
- **Queue position.** When the queue is deep (more than 300 contracts), it improves one tick (:85-86), so fills come from through-prints.
- **Overlap.** P7 (K-slot culture de-vig) and P8 (bucket sums) trade the same events.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the scope bug is fixed and losses are capped by the exact event worst case; add "weather" to skip_cats (:37) and KXAAAGAS to skip_prefixes (:35), and judge it on settled z by week 3.
