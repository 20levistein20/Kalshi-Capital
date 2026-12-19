# Committee memo: p6_moneyline_basket (STRUCTARB-001 applied to moneylines), 2026-12-01

Gate: SHIP, hash a0cbcb80e9b751c6 matches. No warnings. Smoke: 17/19/17 fills, P&L -24.64/-23.55/-20.84 (mark-to-bid, nothing settled). Replay: 0 fills.

## Bull

The logic is careful. The NO-basket pays at least n-1 in any mutually exclusive event. A YES-basket is allowed only where the legs are exhaustive by construction (lines 98-104): two-leg games in tie-free sports, or three legs including TIE/DRAW. NFL is never YES-basketed. Soccer series are outside P6's priority universe, so thin draw legs may be filtered out. `exhaustive()` then sees fewer than 3 legs and safely blocks the YES-basket.

The NO-basket `fair` values are P(YES), adjusted down by the overround (lines 118-120). For mutually exclusive events, the gate's worst case is exact (n-1 payout, fund/subjects.py:218-222), so sizing is not over-penalised. Every game settles within hours of `exp`, inside the 14-day limit.

What has to be true: one side gets lifted on news while the other leg's quote is stale, pushing the YES bids to about 1.04 or more (NBA at 0.67/0.32: 3.07c in fees + 1c), with size.

How fast the ledger shows it: sets settle the same night, and the kill is 5 sets in 21 days. Idle retirement would come sooner.

## Bear

**Defect: line 50 lists `KXSIMAWARD`.** That is the gate's synthetic award series (engine/sim.py:119), not a live Kalshi series (a public search returns nothing). Every smoke and churn fill came from it. That is the only reason the gate did not warn "never traded", so the SHIP evidence says nothing about sports. It is also a non-sports bucket event, which belongs to P8's mandate.

**Fix:** remove `"KXSIMAWARD"` from `PARAMS["series"]` (line 50) and re-run `scripts/admit.py`. Expect the never-traded warning.

**Rounding bug.** Net is computed at the displayed-size q (lines 114-116, 127-130). q is then cut at lines 165-166 without checking net again. With up to 6 legs, cent-ceil fees at q = 1-3 can push a 1c set below zero. **Fix:** recompute net at the final q after line 166 and skip if it is below `min_net`.

**The mechanism is weakest on these books.** The NBA moneyline is the deepest book on a game (TOR@HOU bids 0.32 + 0.67 = 0.99, asks 1.01), and the trade needs about 1.04.

**Overlap.** p8_mx_basket already runs the same identity on KXNBAGAME, KXNHLGAME and KXNCAAFGAME. Paper fills do not share displayed size, so the fund would count the same depth twice.

**Leg risk.** Up to 6 sequential legs, and the 60-position cap (engine/broker.py:201) can strand a partial set.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — only after `KXSIMAWARD` is removed, the net check is added and the gate is re-run; it duplicates P8's basket, so rank it last if a launch slot is contested.
