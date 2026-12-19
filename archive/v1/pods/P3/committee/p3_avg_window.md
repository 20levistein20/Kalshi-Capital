Previous view: DO NOT SEAT — as a 300-event shadow, the 5-day idle rule would retire it before its live phase; the committee asked for a rework into a small post-only maker probe at the averaging-adjusted fair.

# Committee memo: p3_avg_window (CRYPTOVOL-002, "Settlement-average maker probe"), reworked

Gate: SHIP, hash e882a5c159905b0b (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded". A harness on the 23:08Z book, with the clock set to τ = 300/200/130 s before the 00:00Z close, posts 4 bids (e.g. KXBTCD-26DEC0119-T59399.99 YES 10 @ 0.83, fair 0.852). At τ = 100 s it posts none.

## Bull
- **The rework follows the last memo.** It is a maker probe that measures while it trades, keeps resting quotes, and survives the idle rule.
- **Contract arithmetic, not a forecast.** The 60-second average gives Var = σ²(τ − 40), re-derived in the CRYPTOVOL-002 review. The fair rescales Kalshi's own mid, Φ(k·z_mid) (:152-153), so the lesson about fighting the ladder does not apply.
- **Cheap.**
  - Maker fee 0 on KXBTCD/KXETHD.
  - 10 lots, capped at 0.2 × the pod's market limit (:141), so about $9 per quote whatever the allocation.
  - `fair` is P(YES) (:172).
  - The diagnostic fit of c on Kalshi results (:29-57, :191-210) is a free by-product.

What would have to be true: in the last 2-6 minutes the hourly ladder sits closer to 50c than Φ(kz), so fills earn 1-4c. How fast: about 96 event-windows a day across BTC and ETH, so 150 fills in 1-3 weeks if it fills at all.

## Bear
1. **Must-fix: quotes rest through the averaging minute.** The fast tick is 120 s and tau_lo is 120 (:75), but a quote is cancelled only at the next tick (:111-112, :184-185). A bid posted at τ in [120, 240) stays live until τ in [0, 120), right through the 60-second averaging window. By then most of the settlement value is fixed, and anyone watching BRTI knows the answer. The docstring's "withdrawn below τ = 120 s" is not what happens. Fix: tau_lo 240 at :75, which leaves one posting tick per event, live from τ 360 down to 120.
2. **Queue.** Touch sizes at near-money strikes are 444-4,713 contracts (snapshot), and a print counts 50%. A join fills only after about 1-9k contracts print at that price in two minutes, which means a sweep through our level. Spreads are 1c, so the improve-by-one branch rarely fires.
3. **No spot guard.** Unlike p2_crypto_tail_no it never reads coinbase_btc, so a move between the fetch and a print goes unseen.
4. **c cannot separate the two effects.** A c above 1 fits both averaging and the favourite-longshot bias (:17-19). If market makers already price the average, this is a buy-the-favourite-at-the-touch bot.
5. **Shared queue.** When the favoured side is 75-87c it bids the same tokens as P3's p3_fav_maker.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — after the :75 fix (tau_lo 240) and a fresh gate run; small, fast and self-measuring, and the allocation does not change its size.
