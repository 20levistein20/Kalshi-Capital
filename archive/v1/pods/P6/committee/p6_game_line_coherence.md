# Committee memo: p6_game_line_coherence (SPORTS-002), 2026-12-01

Gate: SHIP, hash 7161663fd384f44d matches. Warning: never traded in three synthetic worlds. Replay: 0 fills.

## Bull

This is the only candidate (in P6 or P8) that trades identities *across* a game's events, moneyline vs spread, which is the gap the other bots leave open. The payoffs are right, ties included. Identity 1 (YES ML A + NO spread A_k) pays 1, 2 or 1, and a tie pays 1 through the NO leg. Identity 2 (NO + NO on disjoint outcomes) pays at least 1. The `fair` values are P(YES) for each market even on the NO legs (lines 136, 141-143).

It trades pre-game only, with a 15-minute buffer from `start_of` (lines 111-113) and `exp` within 14 days. A strike-read ladder is never mixed with a ticker-read one (lines 121-126), and ML-vs-ML pairs are left to the basket bot. Because ML and spread are different series, the gate counts both legs at full cost (fund/subjects.py:223-228), so a $150 game budget is real worst-case sizing well inside the $450 market cap and $1,350 subject cap.

What has to be true: lineup news reprices the deep moneyline (KXNBAGAME TOR@HOU had about 87k of volume) while thin alt-spread rungs (TOR9 lifetime volume 5.69) stay stale for a 2-minute tick, with displayed size.

How fast the ledger shows it: every basket settles the same night. The idea's bar is 15 baskets by 2027-01-31, and 5 idle days without a fill retire the bot, which is a cheap answer.

## Bear

**The structural gap works against it.** At the first rung, P(A by > 1.5) is below P(A wins) by P(A wins by exactly 1), about 3c in the NBA and more in the NFL. At the snapshot, TOR2 bid 0.30 sat against ML TOR ask 0.33. A trade needs the spread bid above the ML ask by fees plus 1c (about 4c), so roughly a 7c one-book dislocation on the deepest book in the game. Identity 2 needs ML A bid + spread B_k bid of about 1.04 or more. The gate never saw a trade.

**Rounding bug.** Net is computed at the displayed-size q (lines 148-153). q is then cut by room, cash and the market cap (line 186) without checking net again. Taker fees round up to the cent per order, so at q = 1-3 a 1c basket can execute at about zero.

**Fix:** after line 189, recompute `cost = sum(px + ctx.fee(m.id, px, q)/q)` over both legs at the final q, and `continue` if `1 - cost < p.min_net`.

**Other gaps:**
- No shadow log of near-misses, so the kill test ("fewer than 15 baskets") cannot be told apart from a scanning bug.
- Leg risk at 60 positions: the second leg can be rejected (engine/broker.py:201).
- NHL/MLB/NCAA spread series are outside P6's priority universe, so their thin rungs are filtered out (engine/adapters/kalshi.py:273).
- It shares the `G:<game>` subject with the sweep, basket and alt-line bots (pod cap $1,500, not binding).
- Likely retired as idle within 5 days.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the net-at-final-size fix it is a correct, low-cost scanner for a cross-event gap no other pod covers, but expect few or no trades.
