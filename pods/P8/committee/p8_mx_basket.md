# Committee memo: p8_mx_basket (STRUCTARB-001, ME bucket-sum basket)

Gate: SHIP, hash 4bea6537e04341b7 (matches), clock fast. Smoke 89/42/52 taker fills, fees $96 / $59 / $58, P&L -140.51 / -129.05 / -116.22. Replay: 0 fills. My rerun of seed 11: every fill was an N-basket on KXHIGHNY, 89 fills into 23 positions, $932 of $5,000 cash left (81% locked), open cost $4,013 marked at $3,928.

Live check (public get_event_odds, 03:38Z): KXFEDDECISION-26DEC has exactly 5 legs: H0, H25, H26, C25, C26. "Hike >25bps" and "Cut >25bps" are the catch-alls, and the rules say a cancelled meeting resolves "maintains". YES asks sum to 1.04, and the legs bid 3c or more sum to 0.98, so there is no basket either way. In the 03:13Z ledger snapshot no KXFEDDECISION leg carried the mx flag: the flag cache then held 134 events, which predates the 03:33Z all-events-sweep commit.

## Bull
Two exact identities:
- **NO-basket.** It needs neither exhaustiveness nor every leg (:4-6). The gate computes the worst case over "each leg wins, or none does".
- **YES-basket.** Only where exhaustiveness is proven. Either the YES intervals cover the line, read from strike fields with their open/closed ends (:63-84, integer check only for KXHIGH/KXLOW), or the pre-registered FED count applies. Word of the Year never qualifies because it has no catch-all.

A leg missing from the scan breaks coverage, so truncation errs on the safe side. Fees are exact at size (:233, :251). Sub-3c legs are excluded (:211). The horizon uses m.exp, 14 days at most (:26-28). A trimmed basket is repaired by selling excess legs, never by adding risk (:257-270). On NO legs `fair` is the leg's own stripped P(YES) (:236-237).

What would have to be true: overrounds clearing 1c net appear at displayed size at least 5 times in 21 days. Locked sets would then settle at +0.5c or better inside the 14-day horizon.

## Bear
1. **Paper re-take.** A basket already bought is planned again on every tick: :139 accepts `fixed["s"] == "N"`, and :141 does the same for "Y". The paper broker never depletes displayed size, so one stale cross is taken over and over until cash or risk caps bind (seed 11: 89 fills, 81% of cash). That capacity exists only in paper.
2. **The FED rule checks only the count.** :157 checks len(legs) == 5 and mx on the visible legs. If a sixth leg were hidden (the adapter drops markets with no quotes), the check would still pass and the YES basket would not be exhaustive.
3. **Cash lock-up.** A k-leg NO set ties up about k−1 dollars for about 1c. A 5-leg set costs about $4 to earn 1c over as long as 14 days, roughly 0.25%. max_cash_frac 0.3 (:111) applies per basket and repeats every tick.
4. **Mark-to-bid.** Legs are bought at the ask and marked at the bid, so every set opens in drawdown by its summed spreads. With fees, that explains the smoke losses.
5. **In-play sports.** KXNBAGAME and KXNHLGAME are in the focus list (:99). Two live-game books are quoted at slightly different moments, so crosses can be artefacts.
6. **The mx flag gates everything.** Without the flag there is no basket. Check that the flag cache covers KXFEDDECISION.
7. **Overlap.** p8_mx_overround_maker and P1's bucket_tail_no sell the same overround.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after two small must-fixes: skip an event whose recorded basket is still held (at :138, `if fixed and any(ctx.pos(t) > 0 for t in fixed["t"]): continue`) and require the FED legs' ticker suffixes to equal {H0, H25, H26, C25, C26} at :157.
