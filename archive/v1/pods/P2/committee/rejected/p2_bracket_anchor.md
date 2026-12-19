# Committee memo: p2_bracket_anchor (CRYPTOVOL-001, Bracket sibling-anchor maker)

Gate: SHIP, hash b95a51f41fde37a3 (matches), clock fast. Smoke 53/15/41 fills, P&L -10.00 / -2.26 / -23.46, sub-2c share up to 13.3%, averaging-down rejects on U:BTC. Replay: 0 fills. Churn: fast -19.29 vs slow -2.41.

## Bull
The identity is exact: a bracket equals T(low) minus T(high) at the same close, read from strike fields (lines 136-153) with tight strike-matching tolerance. The fair comes from Kalshi's deeper book, not a model. KXBTC, KXBTCD, KXETH and KXETHD are maker-free on live GET /series. Hourly events settle within the hour, so this is the fastest feedback loop in the pod. The risk gate sees one subject, U:<und>@<close>, and the lock legs are correct: YES bracket + YES high + NO low pays exactly 1, the mirror pays 2, and `fair` is P(YES) on each leg (lines 242-252). One tick on the 23:08Z snapshot gave 6 sensible two-sided quotes near spot.

What would have to be true: bracket takers would have to be retail who do not watch spot, so the 5-minute sibling markout stays at +0.3c or better. With hourly events, 400 fills would arrive inside a week.

## Bear
1. Adverse selection is built into a 2-minute quote on a continuously repriced underlying. The jump guard (lines 73 and 129-132) fires only on a move greater than 3 x DVOL x sqrt(dt): about 0.29% over 2 minutes, roughly $175 on BTC near 60k. That is wider than one $100 bracket. A move of half a bracket shifts a near-the-money bracket's fair by 10c or more while our quote rests. The sib_move guard (line 160) acts only after the move. The paper broker fills us whenever prints trade through our stale level (engine/broker.py:309-320), and the result shows in the synthetic world itself: positive edge at fill, but negative P&L in 3 of 3 smoke worlds and in the fast churn run. It is the only candidate that loses in its own simulator.
2. Mandate and duplication. CRYPTOVOL-001's mandate is P3, and P2's charter seeds only MAKER-* and NEWLIST-001. p3_sibling_maker implements the same idea, and p8_bracket_ladder runs the same lock. All three share subject U:BTC@close and fill paper orders from the same prints.
3. Repeated paper locks. Paper taker fills do not remove displayed liquidity, so a persistent cross is re-taken every tick up to the per-market cap (lines 155-156; no held-position check). The P&L is phantom.
4. max_hours=30 (line 70) quotes about 30 hourly events at once, each its own subject. Exposure stays small per subject but is correlated across all of them through one spot path.

Committee view: DO NOT SEAT — the idea is P3's (p3_sibling_maker already runs it), and the 2-minute quotes behind a 0.29% jump guard lose in all three synthetic worlds, which is adverse selection the guard cannot stop.
