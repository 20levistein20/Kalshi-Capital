# Committee memo: p1_bucket_tail_no (LONGSHOT-001 mechanism + LONGSHOT-003/STRUCTARB-001, "Exclusive-bucket tail NO")

Gate: SHIP, hash 1abd94ed1ce4cd52 (matches), clock slow. Smoke: 3-5 maker fills per world, −$1.46 to +$0.58, **0 settled**. Replay: 0 fills.

## Bull

Mutually exclusive events are often overround, and the favourite-longshot bias says the excess sits in the cheap legs. The bot rests maker NO bids on 3-15c legs. Its fair removes both the overround and an FLB shade (p1_bucket_tail_no.py:85), and it never scales up when S < 1.

It sizes on the event's exact worst case through `worst_loss` (:124-129). At most one leg can win, so NO on several tails cannot all lose. That lets one $75 subject cap carry several legs without double-counting.

Other safeguards:
- It fades on heavy YES flow or a 3c move.
- It holds only events settling within 6 h to 14 days.
- It never forces a basket, which leaves the STRUCTARB arb to P8.
- The fair is P(YES) and on the correct side.

What has to be true: 3-15c legs of short-dated awards/rankings events settle YES ≥20% less often than their price.

How fast the ledger shows it: events settle in up to 14 days, so the first settlements arrive in week 2. Proving the edge needs ≥300 fills over ≥40 events, so 21 days shows only fill rate and gross failure.

## Bear

- **Scope bug (must fix).** `eligible()` (:45-47) admits any mutually exclusive market whose category is not sports, politics or mentions. I checked live: KXBTC-26DEC0217 is `mutually_exclusive: true`, category Crypto, with near-spot $250 brackets at 2-6c YES. The KXETH, KXINX and NASDAQ range events have the same structure, and they are the most numerous mx events in the 6 h to 14 d window. So in practice this becomes a crypto/index bracket seller:
  - It posts slow (30-minute) post-only quotes in spot-driven markets, where fills arrive when spot moves into the bracket.
  - It sells the same NO on the same U:BTC@close subject that crypto_fav_taker buys.
  - It trades P3's mandate.
- **The docstring misdescribes the bot.** It promises "awards, rankings, counts, box-office" and never mentions crypto or index brackets.
- **What is left after the fix is weak.** Culture and entertainment awards, where BDW's slope is not significant (0.020).
- **The fair over-shades cheap legs.** Dividing by S (:68, :85) spreads the overround proportionally, but the FLB puts most of it in the sub-3c legs the bot does not trade. That inflates the shade on 3-15c legs; at S = 1.3 the fair is 0.62y.
- **Deep queues (3,000+ on KXBTC legs).** Fills come almost only from prints through our price, which is adverse selection by construction.

Committee view: DO NOT SEAT — the eligibility filter makes it a crypto/index bracket maker that collides with crypto_fav_taker and P3; add `"crypto", "finance"` to skip_cats (or skip `m.und`), re-gate, then reconsider at $5,000.
