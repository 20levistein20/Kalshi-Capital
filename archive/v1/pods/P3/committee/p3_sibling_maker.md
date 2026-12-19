# Committee memo: p3_sibling_maker (CRYPTOVOL-001, Bracket sibling maker)

Gate: SHIP, hash 102012e32a2027ca (matches), clock fast. Smoke 110/13/58 fills (107/13/52 maker), P&L -26.14 / -0.32 / -14.29, edge at fill +1.25c to +1.32c. Replay: 0 fills (the one crypto episode, KXBTCD-26JAN2017, has no brackets). Churn: fast +23.36 vs slow -8.80.

## Bull
The identity is exact. A KXBTC/KXETH bracket equals T(lo) minus T(hi) on the same 60-second BRTI average at the same close; the idea's reviewer re-checked the contract terms. The fair comes from Kalshi's own deep threshold ladder, not a model, so the bot does not repeat KA-008. These four series are maker-free (absent from config maker_series), so the 1c offset (:84) is pure spread.

Guards are sound:
- strikes are matched from floor/cap within 5% of the bracket width (:119-120);
- a stale sibling (spread over 3c or touch under 50) is skipped (:187-190);
- no quotes in the last 10 minutes (:82);
- no YES+NO boxes (:230);
- a 5-minute fade after a 3c sibling jump or a print through fair (:131-136);
- no adds into a subject that is 10c against it (:102, :138).

The 3-leg lock pays exactly 1 or 2, and every leg carries its own P(YES) (:196-197). This is the core of the pod's mandate. P2's twin (p2_bracket_anchor) was advised DO NOT SEAT, so P3 is its natural home.

What would have to be true: bracket takers are spot-blind, so the 5-minute sibling markout on our fills is +0.3c or better. Hourly events settle within the hour, so the idea's 400-fill kill point arrives in 1-2 weeks, and the sign of edge-at-fill against outcome shows within a week.

## Bear
1. Adverse selection already shows. All three smoke worlds lose despite +1.3c edge at fill. A 2-minute quote on a continuously repricing underlying fills mostly when prints sweep through it (engine/broker.py:309-320), which means after spot has moved. The 3c fade (:88, :131) only acts after the move, and half a bracket of spot moves a near-the-money bracket 10c or more.
2. `ctx.cancel_all()` at :96 re-posts every quote each tick. A quote that joins the bid goes back behind the displayed queue every 2 minutes (engine/broker.py:245-262). Only quotes that improve the bid keep priority, and those are the easiest to pick off.
3. Gross capture is 1c (:84) and min_edge is 0.6c (:85). That leaves no room for any adverse markout. The idea's +0.5c is "a target, not a measurement".
4. Correlation. It shares U:BTC@close with p3_tail_maker, p3_fav_maker, p3_monotone_arb, p8_bracket_ladder, p8_ladder_order and P1's crypto favourite bot. Its subj_frac of 0.25 (:87) plus 0.2 each for four P3 siblings exceeds the pod's $1,500 subject budget, so bots that order later get trimmed.
5. max_hours=48 (:83) quotes dozens of hourly events at once. Each is its own subject, but they all ride one spot path, and no cap covers the total.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — the identity is real and squarely in mandate, but smoke already shows maker adverse selection, so run it small until 400 fills give a markout (suggested: keep unchanged-price orders instead of cancel_all at :96).
