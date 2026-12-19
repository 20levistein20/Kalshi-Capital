# Committee memo: p6_game_ladder_sweep (STRUCTARB-002 on spread/total ladders), 2026-12-01

Gate: SHIP, hash 2b0f765f566a61a7 matches. No warnings. Smoke: 2/0/2 fills (one pair each), P&L +0.70/0/-10.39 (marked to the bid). Replay: 0 fills.

## Bull

This is the cleanest arb code in the pod. Pairs come only from one event and one team (or one game's totals), keyed `(event, team)` at lines 26-28, and a strike-read ladder is never mixed with a ticker-read one (line 116). It walks displayed depth on both legs and stops when the marginal pair no longer clears 1c after taker fees (lines 133-149). It also checks net at the size actually taken (lines 150-154), so the rounding bug in the coherence and basket bots does not apply here.

It trades pre-game only with a 15-minute buffer, and `exp` must fall within 14 days. Rungs within 1c of a violation are watched (lines 180-181, 205-207), so the next tick has depth: the only P6 taker that measures something. With a published strike, the gate sees YES(loose) + NO(strict) as one number line, so the hedged pair's worst case is negative and nothing is rejected. `fair` is one P(YES) for both markets (line 199).

Hurdles: about 1.5-2.5c in the tails and about 4.5c mid-ladder.

What has to be true: a taker sweeps one alt rung (most totals rungs on TOR@HOU have zero lifetime volume), or the market maker shifts the main rungs before the tails, so that a stricter rung's bid passes a looser rung's ask for one tick, a few times a week across NBA and NFL.

How fast the ledger shows it: every pair settles that night. The kill bars are 5 violations in 21 days and +0.5c per pair after 30 pairs.

## Bear

**The market maker quotes the totals ladder as one smooth curve.** Live, 239 is 0.06/0.09 and 237 is 0.08/0.12, a -6c gap. A violation needs a 7-8c dislocation of one rung for a full tick. The smoke violations come from the simulator's ±1c noise (engine/sim.py:250), so they exist only in the synthetic world.

**Fee at the last price.** Line 152 charges the fee at the last level's price for all q. That understates the fee on legs above 50c by at most about 0.05c, which is negligible.

**Leg risk.** NO goes first. At 60 positions, the YES leg can be rejected (engine/broker.py:201).

**Universe.** NHL, MLB, NCAA and WNBA totals and spreads are outside P6's priority universe. Their thin rungs (vol24 < 25) are dropped (engine/adapters/kalshi.py:273), and MLB and WNBA are off-season.

**Overlap.**
- p8_ladder_order (`any_series`) trades the same monotone identity.
- The alt-line maker quotes the same rungs and shares the `G:<game>` subject. The pod cap ($1,500) is not binding.

**Idle.** It will likely be retired as idle within 5 days if no violation appears.

There is no must-fix bug.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — correct code with a locked payoff and no must-fix bug, but it cannot deploy more than about $150 per game and violations may be rare.
