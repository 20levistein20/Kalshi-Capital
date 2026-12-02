# Committee memo: p8_sweep_maker (STRUCTARB-002 maker side, "Monotone sweep maker")

Gate: SHIP, hash 2fb4d0f3935d6399 (matches), clock fast. Smoke: 0/2/2 fills (1 maker each), P&L $0 / −$0.46 / −$0.66. Churn: 2 fills on both clocks. Replay: 0 fills.

## Bull
- **An exact identity.** If A's YES set sits inside B's, then P(A) ≤ P(B), and YES B + NO A pays at least $1 (:4-11). Nesting is read from strike type, floor and cap (:29-45), never from tickers.
- **The arithmetic is complete.**
  - The boundary price includes the maker fee and the hedge's taker fee at the real size (:191-195).
  - It improves only one tick, and only on inverted books (:196-198).
  - It hedges the next tick at no worse than break-even (:94-118).
  - Every leg carries an identity-consistent P(YES) (:120-125, :186-187).
- **Stays in its lane.** It skips underlyings (P3) and game subjects (P6) (:133, :139). The gate counts a completed set exactly, since a set is one series on one number line.
- **It survives the idle rule** because it always has resting quotes, unlike p8_ladder_order.
- **It trades live.** On the 23:08Z book it posts 12 bids across KXAAAGASW, the Carbon Arc ladders, KXPAYROLLS, KXRT-VIO, KXYTVIEWSD and KXFAOFPI.

What would have to be true: takers sweep one strike through a neighbour's standing quote, and the neighbour is still there next tick (at least 70% hedged). How fast: the thesis wants 5 sets in 30 days, and any fill shows within days.

## Bear
1. **Adverse fills.**
   - The boundary sits below the touch, so it fills only when a seller sweeps B through it.
   - In macro, RT and alt-data ladders a sweep is usually news, which moves A's quote too. The break-even hedge (:110-116) then misses, and the leg is held naked to settlement with no stop.
   - The hedge comes one 2-minute tick later, not "within seconds".
2. **It reaches into other pods' subjects.**
   - Live bids land on P1's alt-data rungs (KXESPNAPP-26DEC08-T81, KXNFLXAPP-26DEC08-T80 and KXPEACOCKAPP-26DEC08-T106, all NO), on P5's KXPAYROLLS and KXAAAGASW, and on P7's KXRT-VIO.
   - That is within the mandate, but with shared queues it competes with those bots and adds correlated exposure.
3. **The KXRT rules trap** (EVENTS-004 review).
   - KXRT-AVE 72/77/82/87 settle "on Dec 21"; the other strikes settle "the Monday after wide release". They are grouped as one ladder (:131-141).
   - Today these are the same day. If the release date moves, pairs across the two groups stop being an identity.
   - Fix: skip KXRT, or pair only rungs whose rules date wording matches.
4. **Payoff.** 20 lots: a completed set earns at least $0.20, while a naked 0.95 leg can lose $19. Both smoke fills lost.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the cleanest structural maker in the book and it stays alive; watch the two-tick hedge rate, and add the KXRT rules-date guard before KXRT-AVE settles on Dec 21.
