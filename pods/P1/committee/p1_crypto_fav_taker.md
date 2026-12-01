# Committee memo: p1_crypto_fav_taker (LONGSHOT-004 crypto leg, "Crypto favourite taker (model-gated)")

Gate: SHIP, hash cb4bbf2cef37e90d (matches), clock slow. Smoke: 2-3 taker fills per world, +$1.98 to +$4.85, fees $0.22-$0.36. Replay: **0 fills on KXBTCD-26JAN2017**, the one real crypto episode, because the replay world has no spot/DVOL feed.

## Bull

Crypto has BDW's largest favourite-longshot slope (0.058***). The far strikes of daily BTC/ETH ladders attract lottery buyers, so their expensive side should be slightly cheap. The taker fee is smallest at the favourite end: about 0.4c at 94c. The bot also requires a Coinbase + DVOL lognormal, with vol inflated 30%, to clear cost by 3c (p1_crypto_fav_taker.py:86). That acts as a veto on stale favourites.

Other safeguards:
- It skips the last 2 h before close, which is P3's settlement-average territory.
- It takes one entry per market.
- It settles within 30 h.
- The fair is converted to P(YES) correctly for NO buys (:113).

What has to be true: 93-94c favourites on far strikes win more than 94.5% of the time.

How fast the ledger shows it: never, in practice. At ≤0.5c edge and 24c SD per contract, 2 SE needs about 9,000 fills.

## Bear

- **The idea it cites says maker-only.** LONGSHOT-004's risks warn against drifting into a taker. LESSONS (KA-008) says the model usually moves to Kalshi's price, and a 3c model-over-market gate trades exactly when the two disagree.
- **The live spot can be stale.** It is accepted up to 30 minutes old (`feed_max_age_s` 1800, :35), and in 2-30 h BTC markets Kalshi's quote is the fresher price.
- **The 85-94c band is really 93-94c.** The FLB gate `mid × 1.015 − cost ≥ 0.004` (:88-91) passes only at a 93-94c ask with a 1c spread. Nothing passes at 85-92c, or at any spread of 2c or more. The best case is +0.5c on 94c at risk, and the fee on a 3-5 lot rounds up (`cost_per` assumes 100 lots, :85).
- **The vol inflation backfires on brackets.** On KXBTC "between" brackets near spot, inflating vol raises P(NO), so the veto becomes a green light.
- **The prefix match is too broad.** `"KXBTC"` and `"KXETH"` (:32, :64) match every BTC/ETH series, including the one-touch KXBTCMAXMON and KXBTCMINMON (live, with `und` = BTC per the adapter). If those carry a numeric strike, a terminal lognormal prices a path-dependent market.
- **Overlap.** It buys the same NO on the same U:BTC@close brackets that bucket_tail_no sells. It also trades P3's mandate.
- **Edge exists only in the synthetic world.** That world uses the same lognormal with a known vol and a planted favourite underpricing (engine/sim.py:250).

Committee view: DO NOT SEAT — a taker with ≤0.5c of theoretical edge that its own idea rules out, which repeats KA-008, overlaps P3 and bucket_tail_no on the same subjects, and can never produce evidence.
