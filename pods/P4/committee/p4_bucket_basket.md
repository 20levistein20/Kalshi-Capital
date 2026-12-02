# Committee memo: p4_bucket_basket (STRUCTARB-001 on KXHIGH, "P4 ladder bucket-sum basket")

Gate: SHIP, hash 58961a852e86ec06 (matches), clock fast. Smoke: 25-42 taker fills, fees $8-11, −$16 in every world. Churn: fast −$10.98 vs slow −$6.26. Replay: 0 fills.

## Bull
This is a real identity, implemented with care:
- **Exact fees.** Fees are computed per quantity, including cent ceilings (:300-301, :347, :355).
- **Exhaustiveness from strikes.** It is proven from the strike fields (:264-276), never from titles, and is correct for KXHIGH's ≤a / a-b / ≥b tiling.
- **Sizing.** Legs are sized to the per-leg gate checks and to free cash (:303-318).
- **Uncorrelated.** No forecast is used, so it is independent of the pod's weather views.

I re-ran the gate's seed-11 world. The completed KXHIGHNY baskets cost $148.71 and paid $149.00, and cost $108.58 and paid $109.00. The negative smoke P&L comes from open award baskets marked at the bid, not from losses.

What must be true: transient violations in the bucket sums exceed the fees. That is 3.5c or more for a 2-leg basket near 50c.

How fast the ledger shows it: every basket settles the next day. Any completed basket that settles below its cost is a kill.

## Bear
- **Live frequency ≈ 0.**
  - NY Dec-2 sits at Σ yes-bid 0.98 / Σ yes-ask 1.04, and CHI Dec-2 at Σ yes-bid 0.99.
  - The YES-basket requires every leg priced at 2c or more (:351), but outer tails sit at a 1c ask (NY T55, CHI T60). The YES leg is therefore off on typical ladders.
  - The NO-basket needs Σ yes-bid > 1 plus 3.5-7c of fees. STRUCTARB-001's own snapshot found no event clearing fees.
- **Tiny profits.** $0.3-0.4 per completed basket in the sim.
- **Duplicate of P8.** STRUCTARB-001's mandate is P8, and p8_mx_basket lists KXHIGH/KXLOW in focus_series and integer_series. P8's version also repairs trimmed baskets; this one does not, so a leg the pod gate trims (pod subject room shrinks as other P4 bots fill the same city-day) leaves directional risk.
- **Sim-only series in live parameters.** `"KXSIMAWARD"` (:291) is a sim stand-in, and most of the gate's fills came from it. Drop it from the live roster params.
- **Idle rule.** It will probably be retired for no fills within 5 days.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — correct identity and exact fees but near-zero live frequency; seat it as measurement only if P8 does not seat p8_mx_basket on KXHIGH, with `prefixes: ["KXHIGH"]` in the roster override.
