Previous view: SEAT AT REDUCED ALLOCATION ($5,000) — only after the line 145/110-116/138/85 fixes and a fresh gate run; if P4 seats p4_ladder_maker on the same ladders, keep only one of them.

# Committee memo: p2_wx_ladder (MAKER-002, "City-day ladder maker"), after fixes

Gate: SHIP, hash 682f9a68a5b4d458 (matches the fixed file), clock fast. Smoke: 1/7/2 fills, P&L −$0.20 / −$3.40 / −$7.80, edge at fill 1.0-1.5c. Replay: 0 fills.

## Bull
- **Every requested fix is in.**
  - Exact series and `m.cat == "weather"` (:146).
  - Full ladders: 6 buckets or more, and a ladder is dropped only if a bucket has neither side (:152).
  - One-sided tails enter the normalisation at (bid or 0, ask or 1) (:122-123) but are never quoted (:180).
  - Quoting stops at local midnight: obs_start_local_h is 0 (:92), with the cutoff at :166-169.
- **The fixes work live.** On the 23:08Z book it now quotes three ladders (AUS B79.5, DEN B56.5, PHIL B53.5, both sides, 20 lots); before the fixes it quoted DEN only.
- **A model-free fair.** The buckets are exhaustive and mutually exclusive, so normalised microprices are the fair; NWS is only a 25pp sanity bound.
- **Maker-free, settles the next day, and sized exactly** on the city-day (:193-229).
- **The engine now shares prints fund-wide**, so paper P&L is no longer double-counted against P4's twin.

What would have to be true: the 60-minute markout against the normalised mid stays above −0.25c. How fast: about 1,500 contracts in 1-2 weeks at 3-6 two-sided quotes a day.

## Bear
1. **Still a duplicate of p4_ladder_maker** (same idea, buckets and rules). With fund-wide queues the two bots now split one set of prints. The broker processes accounts by their oldest resting order (engine/runner.py:364-365), so whichever bot has the older order takes the fills. The fund gains nothing from running both.
2. **Requoting loses queue place.** An order is kept only if its limit is unchanged (:235). The 1c fades and skews repost the quote at the back of the queue.
3. **Negative smoke with positive edge at fill**, in all three worlds. Adverse selection is the expected failure, and markouts are not on the ledger.
4. **Concentration.** Same city-day subjects as P2's p2_wx_shoulder_no (one pod subject cap), P4's four weather bots and P1's p1_wx_tail_no.
5. **Inconsistent NWS bound.** It uses the raw hourly maximum (:105-113), while the shoulder bot adds +1°F; the pod's two weather bots disagree on the same forecast.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the fixes are in and verified on the live book; seat only one of this bot and P4's p4_ladder_maker.
