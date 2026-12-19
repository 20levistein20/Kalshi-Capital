# Committee memo: p2_mention_noskew_m1 (MAKER-003 m1 of P2-03, one change: max_strikes 10 -> 14)

Gate: SHIP, hash 350fde4a6db2ce73, clock fast, no problems or warnings. Smoke matches the parent's exactly: 187/208/312 maker fills,
P&L +40.59/+34.51/+120.77, edge@fill 2.05-2.12c, churn fast +249.52 vs slow -60.01. Replay: 0 fills in all 7 episodes. **The gate
does not test the change.** No synthetic snap has more than 10 eligible strikes. Code diff vs the parent: the docstring, NAME, and line 72
`max_strikes` 14. Size, caps, the flow guard and place() are unchanged.

## Facts checked by the committee (read-only; scripts in the committee scratchpad)
The scripts reuse the plumbing of `pods/P2/research/p2_03_coverage.py` and P2-03's own `eligible()`, with roster params (max_settle_days 20).
Each snap sees only its own state.
- **Supply since 12-11 15:00Z (28 snaps).** vol24 per snap, summed over strikes, by rank:
  - Ranks 1-10: 1,869 (median per strike 136, mean size 14.8).
  - Ranks 11-14: 179 (median 46, size 10.7, spread 5.5c, mid 0.55).
  - Ranks 15+: 129 (median 10).
  - So m1 adds about **+9.6% print supply**. Rank 11-14 strike-snaps by call are KMX 50, NKE 45, BB 8, CCL 6, ACN 3. **85% fall on two calls that P2-03 already quotes.**
- **Settled calls (149 snaps; CHWY, MTN, CIEN, COST; sized strike-snaps; NO-side mid minus result):**
  - Ranks 1-10: n 475, YES rate 0.25, event-clustered +5.1c ± 14.9c.
  - Ranks 11-14: n 56 on 14 strikes, YES rate 0.32. Raw +14.7c, size-weighted +5.1c, event-clustered **-3.2c ± 17.4c** (CIEN -44.9c, COST +27.9c).
  - The two groups are statistically indistinguishable. The point estimate for 11-14 is worse.
- **Engine.**
  - Limits are max_orders_per_tick 25, max_resting_orders 30 and max_watch_per_bot 20. m1 needs 14 x 2 = 28 resting orders and watches 14 strikes.
  - Starting from flat, 3 orders spill to the next tick. This comes from the PM's replay, which the committee did not rerun; it is consistent with the code.
  - Fill priority is set per account, by the account's oldest order (`engine/runner.py:364`, `engine/broker.py:356`). `ops/requests/CRO-maker-priority.md` is still open.
- **Pod caps** (`fund/sizing.py`): subject ≈ min(1.5% x $100k, 0.30 x room $4,993) ≈ $1,498, market $500. Two bots, each at its own $75/call cap, do not bind these.
- **P2-03 now:**
  - P&L +$14.00, 63 fills, 16 settled.
  - Open NO: 113 contracts (TARF 45, ORAC 20, MAXC 16, BUYB 15, SABR 13, HOLL 4).
  - Kill tally: 4/20 calls, 279/800 contracts, +6.63c/ct.

## Bull
The cut is the binding constraint. Liquidity is not.
- On 25 of 25 snaps, 27-30 strikes are eligible and top-10 keeps 10. Of the 373 strike-snaps that the cut drops, 277 would still be sized.
- Ranks 11-14 are real two-sided books (median vol24 46, spread 5.5c, mid 0.55, size ~11). They add about 10% to the quotable print supply on the last mention supply before January.

The edge should hold on these strikes:
- The B&O mechanism (YES-optimistic retail takers, makers earning ~1.9c/ct) has no reason to weaken on a less-watched strike. Fewer professional quoters means less competition at our level.
- The settled history does not contradict it. Raw NO-side mid minus result is +14.7c on ranks 11-14 against +18.4c on the top 10, with YES settling 32% of the time at a median mid of 0.55.

Risk barely moves, by construction:
- One call is one subject. The caps stay at $75 per call and $25 per strike.
- The worst one-sided cost per call rises to 29.9 (CCL), against a cap of 75. Reserved cash rises from 145.5 to 197.9 of $5,000.
- 14 was chosen from the engine's own budget. 28 resting orders fit under the cap of 30, so no alphabetical cut. At 25 strikes that cut would drop NKE, a top-volume strike.

The change is one integer. Gate, smoke and churn are identical to the parent's, so nothing else moved.

The design is also clean. The comparison of ranks 11-14 against ranks 1-10 runs inside one bot, quoted by the same code at the same time on the same calls. That is the cleanest test of whether the edge extends down the volume ranks, and the extra contracts bring the 800-contract count closer.

## Bear
1. **Alongside P2-03 it is a duplicate.**
   - On ranks 1-10, m1 quotes P2-03's exact levels, and those carry ~91% of its supply.
   - Each print is allocated once, by account priority keyed on the account's oldest order anywhere. So m1 either takes P2-03's fills or gets the leftovers, and P2-03's kill tally is contaminated either way.
   - LESSONS P5-01 says a mutant on its parent's levels "is not a live experiment". The pod pre-registered replacement-only for such mutants (decisions.jsonl:28, :31).
   - Two bots also double the NO stack on KMX and NKE exactly when flow is heavy and one-sided.
2. **It adds no call.** 85% of the added strike-snaps are on KMX and NKE. The kill rule needs calls (4/20), and January will deliver the 800 contracts anyway. Extra strikes on one call are more of one bet (CHWY went 4/4 YES).
3. **The guard is weakest on the added strikes.** `flow_guard` divides by a fixed flow_n 20, so it needs 14 or more one-sided prints. At a median vol24 of 46 it seldom arms, and strikes near the boundary lose their tape when they drop out of the live set. The settled evidence on 11-14 is -3.2c ± 17.4c clustered, with YES at 0.32 against 0.25.
4. **21 days cannot detect a difference.** Supply is the 5 calls on Dec 17-18, then nothing settles before January. At ~10% of supply, ranks 11-14 would get roughly 20-40 contracts. The coverage note's own revert test needs 200. With 5 correlated calls, the clustered SE is 7c or more, well above the 3c gap that matters.
5. **Replacing P2-03 now has a cost.** It would liquidate 113 NO contracts at the bid with taker fees and restart a 63-fill record, all for about 10% more contracts on calls P2-03 already quotes.

## Recommendation
**REJECT** as an alongside seat, because it duplicates P2-03 on ~91% of its supply and cannot be tested in 21 days. Re-file it in January as a **replacement** of P2-03 (params {"max_settle_days": 20}), but only if both conditions hold:
- the Dec 17-18 inventory has settled;
- a fresh coverage census on January calls shows the top-10 cut dropping whole calls, so that a wider book adds calls (information).

## Pre-registered retire rule (if seated anyway, either way; first hit)
Fills are ranked at fill time from the last snap before the fill.

| # | Rule | Action |
|---|------|--------|
| R0 | m1 is seated alongside P2-03 | Score only m1 fills on strikes where P2-03 had no resting order. Retire m1 at the 12-19 04:00Z cutoff of the CCL call. |
| R1 | 60 or more filled contracts on strikes outside the vol24 top-10, and their size-weighted +60 min mid markout is -1.0c/ct or worse, or 2.0c/ct or more below the bot's own top-10 fills over the same window | Retire. Reseat parent hash a0f84fe221006f07 at max_strikes 10. |
| R2 | 200 or more settled contracts on rank-11+ strikes, and settlement markout is below 0, or 3c/ct or more below rank 1-10 | Retire and revert to max_strikes 10. |
| R3 | Any "too many resting orders" reject (the 28-order budget was the reason for choosing 14) | Retire. |
| R4 | Net P&L reaches -$150 (half the parent's -$300, matching the rookie allocation), or MAKER-003's own kill fires on the combined P2-03+m1 tally (20 calls and 800 contracts, mean settlement markout below +0.25c) | Retire. |
