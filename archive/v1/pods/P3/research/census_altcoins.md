# Census: altcoin range ladders vs BTC, tail-NO queue (P3 research)

**Question.** Do Kalshi crypto underlyings other than BTC/ETH have hourly/daily range or threshold ladders whose
far-tail books are thinner or wider than BTC's, so a post-only tail-NO maker (P3-06 style, Coinbase spot + realized
vol) would sit first in the queue?

**Method.** Kalshi connector public read tools only (`search_markets`, `get_event_odds`, `get_market`,
`get_market_orderbook`). Searches for SOL, XRP, DOGE, Litecoin, Cardano/BNB/Shiba, and "crypto price range today".
For the 5pm EST (22:00Z) daily event on 2026-12-13 (about 5.1 h to close at fetch time), I pulled the full ladder
from `get_event_odds`. I then pulled order books for the two brackets nearest the money, the three farthest
brackets on each side, and (added) two mid-distance tail brackets per coin with a YES ask of 2–7c. KXBTC for the same
close is the comparison.

**Time window of calls.** 2026-12-13 16:51:34Z to 16:54:17Z (all `fetched_at` values below fall in it).
`get_market_orderbook` responses carry **no `fetched_at`**. Each book is bracketed by the stamped calls made just
before and after it:
- Book group A (near-money and far tails, SOL/XRP/DOGE/BTC): after 16:52:40.35Z, before 16:53:23.54Z.
- Book group B (mid tails): 16:53:23.54Z to 16:53:43.85Z.
- Book group C (HYPE): 16:53:43.92Z to 16:54:17.04Z.

**Conventions.** In "yes bid/ask", the size after "x" is the size at the touch, from `get_event_odds`. A YES ask of
p is the NO bid at 1−p. "NO book" lists NO bids from the order book at 90c and above, best first, as price:size.
The tool shows at most 10 levels per side, sorted ascending, so the list ends at the best level. v24 is the 24 h
volume and OI is open interest, both in contracts. Book quotes and `get_event_odds` quotes were taken up to about
1.5 min apart, so touch sizes can differ slightly between them.

---

## 1. Series census (from `search_markets`, fetched 16:51:34Z–16:51:41Z, plus `get_event_odds` probes)

| Underlying | Range series | Threshold series | Events seen with listed markets | Events that exist with **0 open markets** at ~16:52Z |
|---|---|---|---|---|
| SOL | KXSOLE ($1 brackets daily; $1 weekly) | KXSOLD | 26DEC1312 (12pm EST today), 26DEC1317 (5pm today, "daily"), 26DEC1817 (Fri 5pm, "weekly") | 26DEC1313 (hourly), 26DEC1412 (hourly), 26DEC1417 (daily) |
| XRP | KXXRP ($0.02 brackets) | KXXRPD | 26DEC1312, 26DEC1317 (cadence "daily", competition_scope "Hourly"), 26DEC1817 | 26DEC1417 not fetched (HTTP 429) |
| DOGE | KXDOGE ($0.005 brackets) | KXDOGED | 26DEC1312, 26DEC1317, 26DEC1817 | not probed |
| HYPE | KXHYPE ($1 brackets) | not seen | 26DEC1312, 26DEC1317 | not probed |
| BNB | KXBNB ($5 brackets) | KXBNBD | 26DEC1312, 26DEC1817 (1317 not fetched, HTTP 429) | not probed |
| SHIB | KXSHIBA | KXSHIBAD | 26DEC1317 | not probed |
| ADA | none (only monthly min/max KXADAMINM / KXADAMAXM) | none | n/a | n/a |
| LTC | **none found** (the "Litecoin price" search returned only other coins' 15-min series and a yearly return market) | none | n/a | n/a |
| BTC (reference) | KXBTC | KXBTCD | 26DEC1312, 26DEC1317 (daily) | 26DEC1313 and 26DEC1318 (hourly), 26DEC1417 (daily) |

Other crypto series seen that are not ladders: 15-min single-strike up/down (KXSOL15M, KXXRP15M, KXDOGE15M,
KXBNB15M, KXHYPE15M, KXZEC15M, KXNEAR15M, plus BTC and ETH), monthly and yearly min/max, year-end ranges, and
KXCRYPTOLEAD15M.

**Open-event counts.** I could not count these exactly: search is capped at 3 pages and returns relevance-ordered
samples. At fetch time, each of SOL/XRP/DOGE showed exactly three events with listed markets: today 12pm (closing
in about 8 min), today 5pm, and Friday 5pm. The hourly events I probed exist but have **no markets listed**, for BTC
as well as SOL. The next daily event (Dec 14 5pm, about 29 h out) has no markets yet for BTC or SOL. The daily
markets' `metadata_updated_at` is 2026-12-12T21:00Z and the weekly SOL markets' is 2026-12-11T21:00Z. That suggests
daily ladders list about 25 h before close, but this is an inference from metadata, not observed. **No event in the
30–72 h window exists** for any series. The next one is the Friday weekly at about 125 h.

---

## 2. KXSOLE-26DEC1317: SOL range, close 2026-12-13T22:00Z
Event odds fetched 16:51:45.52Z. The ladder runs T19 ("≤$18.9999") to T91.9999 ("≥$92") in $1 brackets. Page 1
returned 50 markets with `more_available: true`; B20–B43 were not on page 1, and a page-2 cursor failed ("invalid
or expired"). B19 was fetched by `get_market` at 16:52:40.35Z. Spot reference: KXSOL15M target $57.3432 (search, 16:51:41Z).

| Market | Role | yes bid x size | yes ask x size | NO book ≥90c (best first) | v24 | OI |
|---|---|---|---|---|---|---|
| KXSOLE-26DEC1317-B57 ($57–57.9999) | near money | 0.48 x 311 | 0.55 x 300 | none ≥90c (best NO 0.46:300) | 404.00 | 404.00 |
| KXSOLE-26DEC1317-B58 ($58–58.9999) | near money | 0.15 x 300 | 0.20 x 13 | none ≥90c (best NO 0.80:313) | 401.20 | 401.20 |
| KXSOLE-26DEC1317-T19 (≤$18.9999) | far low tail | none | 0.01 x 1600 | 0.99:1600, 0.98:5000, 0.97:300 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-B19 | far low tail | none | 0.01 x 2400 (get_market) | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-B20 | far low tail | not on page 1 | not on page 1 | 0.99:2400, 0.98:5000 | n/a | n/a |
| KXSOLE-26DEC1317-B90 | far high tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-B91 | far high tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-T91.9999 (≥$92) | far high tail | none | 0.01 x 1600 | 0.99:1600, 0.98:5000, 0.97:300 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-B53 (mid tail, book group B) | mid low tail | none | 0.03 x 300 | 0.98:5000, 0.97:300 | 0.00 | 0.00 |
| KXSOLE-26DEC1317-B60 (mid tail, book group B) | mid high tail | none | 0.04 x 300 | 0.96:300, 0.93:5000, 0.92:320 | 0.00 | 0.00 |

Ladder pattern from event odds: B44/B45 and B70–B91 YES ask 0.01 x 2400; B48, B49, B51, B61–B64, B66, B67 and B69
0.02 x 5000; B46, B47, B50, B52–B54, B59, B60, B65 and B68 0.03–0.07 x 300. Event v24 (page 1) = **806.6**, all of
it in B55–B59.

## 3. KXXRP-26DEC1317: XRP range, close 22:00Z
Event odds fetched 16:52:07.11Z. 40 markets, complete (`more_available: false`): T0.32000 to T1.0799 in $0.02
brackets. Spot reference: KXXRP15M target $0.7812.

| Market | Role | yes bid x size | yes ask x size | NO book ≥90c | v24 | OI |
|---|---|---|---|---|---|---|
| KXXRP-26DEC1317-B0.7699500 ($0.76–0.7799) | near money | 0.29 x 1 | 0.39 x 4 | none ≥90c (best NO 0.59:303) | 243.80 | 240.80 |
| KXXRP-26DEC1317-B0.7899500 ($0.78–0.7999) | near money | 0.54 x 4 (get_market 16:53:43.85Z: 0.54 x 13) | 0.64 x 231 (get_market: 0.64 x 1) | none ≥90c (best NO 0.36:300) | 227.64 | 227.64 |
| KXXRP-26DEC1317-T0.32000 (≤$0.3199999) | far low tail | none | 0.01 x 1600 | 0.99:1600, 0.98:5000, 0.97:300 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B0.3299500 | far low tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B0.3499500 | far low tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B1.0499500 | far high tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B1.0699500 | far high tail | none | 0.01 x 2400 | 0.99:2400, 0.98:5000 | 0.00 | 0.00 |
| KXXRP-26DEC1317-T1.0799 (≥$1.07991) | far high tail | none | 0.01 x 555 | 0.99:555, 0.98:5000 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B0.7299500 (book group B) | mid low tail | none | 0.02 x 5000 | 0.98:5000, 0.97:300 | 0.00 | 0.00 |
| KXXRP-26DEC1317-B0.8299500 (book group B) | mid high tail | none | 0.02 x 5000 | 0.98:5000 (next level 0.41) | 0.00 | 0.00 |

Event v24 = **580.1**, all of it in B0.7499500–B0.8099500 (B0.7499500 v24 11.00; B0.8099500 v24 97.66).

## 4. KXDOGE-26DEC1317: DOGE range, close 22:00Z
Event odds fetched 16:52:07.20Z. 27 markets, complete: T0.0100000 to T0.1349999 in $0.005 brackets. Spot
reference: KXDOGE15M target $0.0478521.

| Market | Role | yes bid x size | yes ask x size | NO book ≥90c | v24 | OI |
|---|---|---|---|---|---|---|
| KXDOGE-26DEC1317-B0.047 ($0.045–0.0499999) | near money | 0.96 x 237 | **none (no NO bids at all)** | empty | 51.87 | 50.80 |
| KXDOGE-26DEC1317-B0.052 ($0.05–0.0549999) | near money | **none** | 0.04 x 238 (get_market 16:54:17.04Z: same) | 0.96:238 | 565.90 | 556.50 |
| KXDOGE-26DEC1317-T0.0100000 (≤$0.0099999) | far low tail | none | 0.01 x 1600 | 0.99:1600, 0.97:300 (no 0.98 level) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.012 | far low tail | none | 0.01 x 2400 | 0.99:2400 only (next level 0.70) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.017 | far low tail | none | 0.01 x 2400 | 0.99:2400 only (next level 0.70) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.127 | far high tail | none | 0.01 x 2400 | 0.99:2400 only (next level 0.70) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.132 | far high tail | none | 0.01 x 2400 | 0.99:2400 only (next level 0.70) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-T0.1349999 (≥$0.135) | far high tail | none | 0.01 x 1600 | 0.99:1600, 0.97:300 | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.042 (book group B) | mid low tail | none | 0.03 x 300 | 0.97:300 only (next level 0.70) | 0.00 | 0.00 |
| KXDOGE-26DEC1317-B0.057 (book group B) | mid high tail | none | 0.09 x 189 | 0.91:189, 0.90:85 | 0.00 | 0.00 |

Other mid brackets from event odds: B0.027, B0.037, B0.062 and B0.067 YES ask 0.09–0.10 x 240 (NO bid 90–91c);
B0.032 YES ask 0.31 x 240. Event v24 = **618.77** (B0.052 565.90 + B0.047 51.87 + B0.032 1.00).

## 5. KXHYPE-26DEC1317: HYPE range, close 22:00Z (event odds only, plus 2 books)
Event odds fetched 16:53:43.92Z. 40 markets, complete: T41.00 to T78.9999 in $1 brackets. Spot reference:
KXHYPE15M target $60.9721.

| Market | Role | yes bid x size | yes ask x size | NO book (best first) | v24 | OI |
|---|---|---|---|---|---|---|
| KXHYPE-26DEC1317-B60 | near money | 0.33 x 303 | 0.40 x 303 | not fetched | 0.00 | 0.00 |
| KXHYPE-26DEC1317-B61 | near money | 0.31 x 303 | 0.38 x 303 | not fetched | 179.85 | 179.85 |
| T41.00 / B41–B46 | far low tail | none | T 0.03 x 300; B 0.01 x 1200 | not fetched | 0.00 | 0.00 |
| B76–B78 / T78.9999 | far high tail | none | B 0.01 x 1200; T 0.03 x 300 | not fetched | 0.00 | 0.00 |
| KXHYPE-26DEC1317-B50 (book group C) | mid low tail | none | 0.58 x 57 | **best NO 0.42:57**, 0.41:177, 0.40:606 (nothing ≥0.43) | 0.00 | 0.00 |
| KXHYPE-26DEC1317-B70 (book group C) | mid high tail | none | 0.33 x 20 | **best NO 0.67:20**, 0.41:208 (nothing ≥0.68) | 0.00 | 0.00 |

From event odds: B47–B54 have a YES ask of 0.51–0.59 (best NO bid 41–49c), and B67–B75 have a YES ask of 0.33 x 20
(best NO bid 67c x 20). B55–B58 and B63–B66 have a YES ask of 0.03–0.07 x 300. Event v24 = **362.68**, in B61 and
B62 only.

## 6. KXBTC-26DEC1317: BTC range (comparison), close 22:00Z
Event odds fetched 16:51:45.56Z. Page 1 returned 50 markets with `more_available: true`. B37875 was fetched by
`get_market` at 16:52:40.35Z (YES ask 0.01 x 6700). B38125 is not on page 1, so its book is the only data.
Spot reference: KXBTC15M target $47,574.49.

| Market | Role | yes bid x size | yes ask x size | NO book ≥90c | v24 | OI |
|---|---|---|---|---|---|---|
| KXBTC-26DEC1317-B47375 ($47,250–47,499.99) | near money | 0.17 x 3013 | 0.18 x 4400 | none ≥90c (best NO 0.82:4400.10) | 4476.99 | 3694.78 |
| KXBTC-26DEC1317-B47625 ($47,500–47,749.99) | near money | 0.22 x 113 | 0.23 x 3000.10 | none ≥90c (best NO 0.77:0.10, 0.76:4503) | 1691.90 | 1339.93 |
| KXBTC-26DEC1317-T37750 (≤$37,749.99) | far low tail | none | 0.01 x 1700 | 0.99:1700, 0.98:5340, 0.97:100, 0.95:350, 0.90:370 | 0.00 | 0.00 |
| KXBTC-26DEC1317-B37875 | far low tail | none | 0.01 x 6700 | 0.99:6700, 0.98:5340, 0.95:350, 0.90:371 | 0.00 | 0.00 |
| KXBTC-26DEC1317-B38125 | far low tail | not on page 1 | not on page 1 | 0.99:6700, 0.98:5340, 0.95:350, 0.90:371 | n/a | n/a |
| KXBTC-26DEC1317-B56875 | far high tail | none | 0.01 x 6770 | 0.99:6770, 0.98:5340, 0.95:350, 0.90:370 | 0.00 | 0.00 |
| KXBTC-26DEC1317-B57125 | far high tail | none | 0.01 x 6770 | 0.99:6770, 0.98:5340, 0.95:350, 0.90:370 | 0.00 | 0.00 |
| KXBTC-26DEC1317-T57249.99 (≥$57,250) | far high tail | none | 0.01 x 3000 | 0.99:3000, 0.98:340, 0.97:100, 0.95:350, 0.94:5000 | 0.00 | 0.00 |
| KXBTC-26DEC1317-B46625 (book group B) | mid low tail | 0.02 x 3000 (book: 0.01:5500) | 0.03 x 3100 | 0.97:3100, 0.96:2040, 0.95:146, 0.94:5000 | 80.80 | 59.50 |
| KXBTC-26DEC1317-B48875 (book group B) | mid high tail | none | 0.01 x 3000 | 0.99:3000, 0.98:1400, 0.97:60, 0.96:100, 0.95:288, 0.94:5100, 0.90:101 | 438.11 | 402.71 |

Event v24 (page 1 only) = **24,999.01**. Tail brackets trade: B49875 v24 1399.81, B52625 952.00, B46125 243.15,
B45625 103.00.

---

## 7. Rules (read via `get_market` / `get_event_odds`)
- **SOL** (KXSOLE-26DEC1317-B19, get_market 16:52:40.35Z): "simple average of the sixty seconds of CF Benchmarks'
  SOLUSD_RTI before 5 PM EST". The secondary text says 60 RTI prices are collected in the last minute and averaged.
  Settlement source listed: CF Benchmarks.
- **XRP** (KXXRP-26DEC1317-B0.7899500, get_market 16:53:43.85Z): 60-second simple average of CF Benchmarks'
  Ripple-Dollar Real Time Index (XRPUSD_RTI) before 5 PM EST. The rules say: "If no data is available or incomplete
  at the expiration time, affected strikes resolve to No."
- **DOGE** (KXDOGE-26DEC1317-B0.052, get_market 16:54:17.04Z): "60 second average of CF Benchmarks' Dogecoin Real-Time
  Index (DOGEUSD_RTI) before 5 PM EST".
- **HYPE** (event odds 16:53:43.92Z): 60-second simple average of CF Benchmarks' HYPEUSD_RTI before 5 PM EST.
- **BTC** (reference): 60-second simple average of BRTI before 5 PM EST. Same convention.
- All of them: close_time 22:00Z, expected_expiration 22:05Z, collateral MECNET, mutually exclusive brackets.
  **None of the rule texts mention fees** (string search of the returned JSON for "fee": no hits).
- Not fetched: KXSOLD / KXXRPD / KXDOGED / KXBNBD / KXSHIBAD threshold books; any BNB or SHIB range book; KXETH.

## 8. What this shows
- Far tails on SOL and XRP are not thin. They carry the same kind of stacked 98–99c walls as BTC: 99c 1600–2400
  and 98c 5000, versus BTC's 99c 1700–6770 and 98c 5340. A new 99c or 98c NO bid would queue behind 1.6k–7k
  contracts on both.
- In the tail zone a P3-06 bid would target (YES ask 2–7c), SOL and XRP mostly show a 5000-lot NO wall at the
  98c touch (SOL B53, XRP B0.7299500, XRP B0.8299500) with 300 behind it at 97c. Only SOL B60 has a 300-lot touch
  (96c), with 5000 at 93c. BTC mid tails show 3,100 at 97c and 1,400–3,000 at 98–99c, so the queue length is
  similar.
- DOGE is the thinnest of the four checked: far tails have only 99c x 1600–2400 and nothing from 98c down to 70c;
  mid tails show 97c x 300 or 91c x 189. HYPE is emptier still: B47–B54 have a best NO bid of 41–49c and B67–B75
  of 67c x 20. A tail-NO bid at 95–98c there would be alone at the top of the book.
- Volume rules this out on its own: event 24h volume was SOL 806.6, DOGE 618.77, XRP 580.1 and HYPE 362.68 contracts,
  against BTC's 24,999 on one page. Every altcoin tail bracket fetched shows v24 = 0 and OI = 0, while BTC tails
  trade hundreds to about 1,400 contracts.
- The alt books near the money are wide or one-sided: SOL 7c and 5c, XRP 10c and 10c, HYPE 7c and 7c, DOGE B0.047
  with no ask and B0.052 with no bid. BTC is 1c and 1c. The thin alt tails look like a single programmatic ladder
  (repeating 300 / 2400 / 5000 lots, plus the same 0.27 x ~1522 and 0.40–0.41 NO levels on most brackets across
  coins), not competing makers.
- Listing timing is the same for alts and BTC. Hourly events and tomorrow's daily had no markets at 16:52Z, so
  nothing exists in the 30–72 h window. The only longer horizon is the Friday weekly (SOL weekly event v24 253.8,
  tails quoted at 2c x 5000).
- Answer: no series combines a thin tail queue with real volume. DOGE and HYPE have the thin queues but trade
  almost nothing in the tails. SOL and XRP queues are about as long as BTC's, with a few percent of its volume.
- Not fetched: SOL B20–B43 and BTC brackets below B45375 from event odds (page 2 cursor failed), BNB and SHIB range
  books, the threshold (…D) series books, and KXXRP-26DEC1417 / KXBNB-26DEC1317 (HTTP 429).
