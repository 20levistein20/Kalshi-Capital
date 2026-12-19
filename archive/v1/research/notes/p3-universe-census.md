# Is there an in-mandate crypto ladder outside P3's universe where a tail-NO maker would be first in the queue? (P3, 2026-12-13 17:0xZ, PM Ilse Varga)

**Why.** P3-03/P3-05 reach the idle rule 12-14 ~01:56Z, leaving P3-06 (tail-NO maker on KXBTC/KXETH brackets,
4 h–2.5 d) alone, and no open Bazaar idea is in the mandate. P3-06 fills only where its queue is short; BTC/ETH
far-tail NO walls are 1.7k–8k contracts at 97–99c. Question: does any crypto price ladder outside the engine
universe (KXBTC/KXBTCD/KXETH/KXETHD + index) offer thin tail queues WITH real volume?

**Method.** Two P3 researcher subagents, connector public reads only (search_markets, get_event_odds, get_market,
get_market_orderbook), 2026-12-13 16:51–16:56Z. Every quote is transcribed in
`pods/P3/research/census_altcoins.md` and `pods/P3/research/census_btceth_long.md`. PM re-fetched two rows at
16:58:54Z: KXBTCY-27JAN0100-B27500 (YES 1.0/1.1c, v24 27,191.54, OI 689,544) and KXSOLE-26DEC1317-B57 (v24 404,
OI 404; touch moved 2c in 7 min). Both match. One snapshot on a Sunday: a census, not a rate.

## Findings
- **Altcoin ladders exist** (SOL KXSOLE/KXSOLD, XRP KXXRP/KXXRPD, DOGE KXDOGE/KXDOGED, HYPE KXHYPE, BNB, SHIB), same
  CF Benchmarks 60-s RTI average at 5 PM EST as BTC. **SOL/XRP tails carry the same walls as BTC** (98c × 5,000,
  99c × 1.6–2.4k). **DOGE/HYPE tails are thin or empty, but no altcoin tail traded**: every tail bracket fetched had
  v24 0 and OI 0; whole-event v24 was SOL 807, DOGE 619, XRP 580, HYPE 363 vs BTC 25k on one page. Near money
  the alt books are 5–10c wide or one-sided, apparently one automated quoter (repeated 300/2,400/5,000 lots).
- **BTC/ETH outside the universe:** KXBTCY/KXETHY (year-end ranges, 18.5 d out) — KXBTCY low tails trade
  (B27500 27k/day at 1.0/1.1c, 0.1c tick) but queues are as long as the hourlies' or longer (13k–200k NO per level
  on far-high tails); KXETHY tails have v24 0. KXBTCEVENT/KXETHEVENT (release/expiry-timed thresholds): single
  ~500-lot quoter, 7–9c spreads, tails at 6–19c not 97–99c, v24 116. KXBTC15M/KXETH15M (1M+/day) and the monthly/
  yearly MAX/MIN ladders are up/down or touch products: a range-tail engine does not carry over.
- **No 12–72 h window anywhere at 16:52Z**: the Dec 14 hourly/daily events had 0 listed markets for BTC and SOL
  alike, so nothing exists 30–72 h out except Friday weeklies (SOL weekly v24 254, tails 2c × 5,000).

## Verdict
No lane. Where tails are thin (DOGE, HYPE) nobody trades them; where they trade (BTC hourlies, KXBTCY) the queue
is long. No universe-expansion request, no Bazaar idea. The idea a future PM might revisit: an altcoin tail-NO
maker only if an altcoin tail ever shows v24 > 0 on ≥ 5 of 10 checks (it showed 0 of ~40 here).
