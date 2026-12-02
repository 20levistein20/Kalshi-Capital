Previous view: DO NOT SEAT — a ≤0.5c-edge taker its own idea rules out, repeating KA-008, overlapping P3 and bucket_tail_no.

# Committee memo (re-review): p1_crypto_fav_taker (LONGSHOT-004 crypto leg, now "Crypto favourite maker (model veto)")

Gate: SHIP, hash 9044d678f0b13317 (matches), clock fast.
- Smoke: 10-19 maker fills per world, +$6.04 to +$34.28. 2-4 rejects each, last one "no averaging down on U:ETH@…".
- Churn: fast +$41.96 vs slow −$43.76, on 10-12 fills.
- Replay: KXBTCD-26JAN2017 gives 0 fills, because replay has no spot feed.

What the rework fixed:
- Maker-only (:161).
- Exact series whitelist KXBTCD/KXETHD (:38, :107), so no MAXMON/MINMON and no range brackets.
- No vol inflation (:64).
- Spot no older than 300 s (:43, :56).
- The model can only veto (:126).
- The fair is P(YES) (:161).
- bucket_tail_no no longer sells U:BTC brackets.

## Bull
- **Strongest FLB evidence of any category.** BDW's crypto slope is 0.058***, the largest they report.
- **Maker economics.** As a maker it earns the spread instead of paying it.
- **Edge at L = 0.80.** fair 0.8152, ≈ +1.1c after the 0.4c haircut. Stepping one tick inside (:117) means we are first in line.
- **Short and fail-closed.** Horizon is 2-30 h (:44, :110), it does nothing without a feed, and it takes one entry per market.

What must be true: 75-87c BTC/ETH threshold favourites win at least ~1.5% more often than their bid.

How fast the ledger shows it: fills come quickly and settle the same day. But the SD is ~40c per contract, so ~3,500-5,000 fills are needed to see the edge.

## Bear
- **Duplicate of P3's bot, in P3's mandate.** P3's p3_fav_maker is the same LONGSHOT-004 favourite leg:
  - the same KXBTCD/KXETHD series;
  - the same 75-87c band;
  - the same spot+DVOL veto.

  P3's charter names "KXBTC/KXBTCD/KXETH…" as its mandate. Both bots hold the same U:BTC@close subject, and the paper broker fills both on the same prints (engine/broker.py:322-367). The fund would double one coin bet and count its capacity twice.
- **Adverse selection.** The Coinbase feed refreshes every 120 s and the bot acts every 2 min. Prints fill us (engine/runner.py:366) before the 3c cancel (:99), so fills cluster exactly when BTC crosses toward the strike.
- **The veto adds noise.** pm ≈ market, so the `pm < limit` veto (:99, :126) flips on noise. Each flip cancels the order and closes the market for good (:101).
- **Sized per strike, not per ladder.** It posts several strikes of one U:<coin>@close subject, and the gate rejects the later ones after a 10c move (smoke last_reject). The lesson says to size the ladder.
- **Variance.** A ±$40 churn swing on ~10 fills shows how noisy the result is.

Committee view: DO NOT SEAT — the rework is correct, but this is now P3's own p3_fav_maker on P3's named KXBTCD/KXETHD mandate; the fund should run it once, in P3; if P3 declines p3_fav_maker, reconsider here at $5,000.
