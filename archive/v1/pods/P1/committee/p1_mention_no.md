# Committee memo: p1_mention_no (LONGSHOT-002, "Earnings-mention longshot NO")

Gate: SHIP, hash acf16350e3771a3d (matches), clock slow. Smoke: +$8.40, +$1.48 and **−$30.85** (13 fills, 8 settled), all on the generic KXSIMCULT/KXSIMTECH proxy, because the synthetic world has no mention series. Replay: 0 fills in all 4 episodes.

## Bull

The counterparty is real and well documented. Bartlett & O'Hara (41.6M Kalshi trades, review VERIFIED) find:
- takers buy YES 60.2% of the time, but only 30.9% of those markets settle YES;
- YES runs about 4.5pp above realised;
- makers earn 1.91c per contract, all of it on NO settlements.

The bot assumes 2pp, less than half of that (p1_mention_no.py:57, :121), and uses no maker fee: Kalshi checked "Mentions" for KXEARNINGSMENTIONSNOW-26DEC02 and the series is not in the maker table. It avoids the documented loss: it is off the book from 00:00 ET on the call date (:108-113), and the Netflix in-call loss is the case that rule exists for. It excludes "N+ times" strikes. I checked live: the qualifier sits in yes_sub_title ("Cortex AI Gateway (2+ times)"), the adapter appends it to the title, and the regex at :22 catches it. One call is one subject, matching `subject_key` (E:<event>). It holds only when `expected_expiration_time` falls within 14 days (SNOW: call Dec 2, settles Dec 16). It is uncorrelated with every other P1 bot: fav_maker excludes "mentions", and these events are not mutually exclusive, so the bucket bot skips them. The fair is P(YES) and on the correct side.

What has to be true: our fills realise YES ≥2pp below fill price even though informed pre-call readers of past transcripts are in the flow.

How fast the ledger shows it: slowly. About 5 December calls are visible (SNOW, CBRL, CHWY, LULU, CCL), so expect ~15-40 fills by day 21. That is enough to see the fill rate, not the edge.

## Bear

- **No selection at all.** `fair = max(y/2, y−0.02)` passes `min_edge` for every word in the 4-20c band (:121-125). It is a blanket short of every cheap word, so any edge is entirely the B&O average.
- **That average is not mention-specific.** B&O measure "single-name" markets, with fees excluded. BDW's entertainment slope is not significant. Low-priced words like "Claude" or "Databricks" on SNOW are exactly where people who read transcripts and partner news buy with information.
- **Capacity fails the idea's own rule.** The volume cap of 25% of 24h volume (:155) zeroes out thin words; SNOW "Databricks" traded 0 in 24h. Kill rule 3 PARKS the bot if fewer than 8 calls are tradable by day 21, and December will probably have fewer.
- **Long tail of settlements.** Settlement comes up to 14 days after the call, so positions accumulate against `max_positions` 60 during Jan-Feb earnings season.
- **Smoke volatility.** Seed 13 lost 3% of the bot in a world with a planted favourite-longshot bias: one word paying YES costs 80-96c per contract.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — sound counterparty evidence, no fee, and no correlation with the rest of the book, but capacity cannot use $10,000 and the 21-day window will most likely end in PARK rather than evidence.
