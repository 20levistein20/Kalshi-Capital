# P8: KXAAAGASMAXFL (Florida AAA "max by Dec 31") rule-out, 2026-12-24

**Verdict: NULL at taker prices.** The YES side is overpriced, but the only profitable taker trade is buying NO at 99c.
The book shows 1.15 lots there, and the net gain on those lots is $0.0006. The 4.90 rung has no YES bid, so NO can't be bought at all.
A maker NO bid at 97c would show +2.9c/contract on my model, but its fill is untestable from snaps (no trade prints).

Script: `research/notes/p8-maxfl-rule-out-2026-12-24.py` (`python3 -I`, stdlib only). Every figure below comes from it, from a file, or from a page named here.

## 1. Quotes (file: `data/snaps/2026-12-24/0633.json.gz`, the newest frame; the snap `ts` field was not printed)
| rung | yb | ya | nb | na | ybs | yas | vol24 | oi |
|---|---|---|---|---|---|---|---|---|
| 4.70 | 0.01 | 0.04 | 0.96 | 0.99 | 0.66 | 482 | 487 | 8917.77 |
| 4.90 | none | 0.03 | 0.97 | none | 0 | 916.58 | 162.42 | 7922.37 |

- Fee field is `['k', 1.0, 0]`.
- Only the 4.70 and 4.90 rungs appear in the snaps. Rungs 5.10, 5.30, 5.50, 5.70 and 5.90 exist (rules.json; the 5.90 rung was in snaps 12-22 07:30 to 12-23 07:04 at ya 0.01) but are absent from the latest frame.
- Quote history, 12-19 to 12-24 (snap frames, about every 30 min):
  - 4.70: ya 0.02 from 12-19 to 12-21 ~20:00Z, then 0.03/0.04/0.07 (0.07 on 12-22 00:52Z and 12-23 19:49-23:00Z, back to 0.04 by 12-23 23:23Z). A YES bid appears only intermittently (0.01).
  - 4.90: ya 0.02, then 0.03 from 12-22 03:56Z, 0.04-0.05 on 12-22 afternoon, 0.03 now.
  - YES ask drifted up from 2c to 4c while the underlying fell (see §3). That points to lottery-ticket buying, not information.
  - No trade-by-trade tape in snaps. `vol24` moves between 300 and 900.
- Live check, connector `get_market` and `get_market_orderbook` on KXAAAGASMAXFL-26DEC31-4.70, fetched_at 2026-12-24T06:51:42Z:
  - YES bid 0.01 x 1.15; YES ask 0.04 x 481.
  - NO bids: 0.96 x 481, 0.95 x 278, 0.94 x 347, ... The book is truncated at 10 levels.
  - 4.90 book: YES side empty; NO bids top at 0.97 x 916.58, then 0.96 x 750.

## 2. Rules (file: `data/meta/rules.json`, confirmed by connector `get_market`)
"If average regular gas prices for Florida are **strictly greater** than $4.70 by Dec 31, 2026 according to AAA, the market resolves to Yes."
- Close is 2026-12-31T14:55Z; expected expiration is 2027-01-01T15:15Z.
- It is **AAA Florida state average, regular grade**, and "by" means the yearly maximum. Any day through 12/31 counts; the rules text does not say which AAA page or which daily value.
- The yearly high so far is **$4.52** (AAA newsroom, 2026-11-15, see §3), which is below 4.70, so nothing is already resolved.
- Unknown from the rules text: which day's value counts at the 14:55Z close.

## 3. FL regular gas, AAA pages opened 2026-12-24
**I could not get a live 12-24 reading.**
- `https://gasprices.aaa.com/?state=FL`: the WebFetch permission request went unanswered ("PROVENANCE_REQUIRED"). I did not retry it, as the tool instructed.
- I then opened URLs that the WebSearch tool returned. WebFetch served stored copies, not live pages.

| source | as of | FL regular |
|---|---|---|
| https://gasprices.aaa.com/state-gas-price-averages/ (retrieved_at 2026-12-23 12:01 UTC, stored copy) | "Price as of 12/23/26" | **$3.2798** |
| https://gasprices.aaa.com/todays-state-averages/ (retrieved_at 2026-12-23 11:31 UTC, stored copy) | 12/23/26 | $3.2798 |
| https://newsroom.acg.aaa.com/florida-gas-prices-dip-after-brief-midweek-increase | 2026-12-06 | today 3.423, yesterday 3.433, week ago 3.334, month ago 3.835, year ago 2.939 |
| https://newsroom.acg.aaa.com/aaa-florida-gas-prices-drop-to-8-month-low | 2026-11-15 | today 3.615, yesterday 3.639, week ago 3.803, month ago 4.226, year ago 2.929, **2026 high $4.52** (text also mentions a "late-September peak of $4.42") |
| https://newsroom.acg.aaa.com/florida-gas-prices-rise-40-cents-set-new-4-year-high/ | 2026-05-03 | today 4.342, yesterday 4.340, week ago 3.948, month ago 4.222 ("surged 40 cents last week, $3.94 to $4.34") |
| https://newsroom.acg.aaa.com/gas-prices-ease-after-hitting-four-year-high/ | 2026-05-10 | today 4.427, yesterday 4.457, week ago 4.342, month ago 4.092, "peaking at $4.50 on Thursday" |

- The state-averages pages carry **no yesterday, week-ago, month-ago or YTD-high** columns. Today's history comes only from the newsroom releases above.
- Those releases are **not a daily series**, so I cannot compute realised daily volatility. The values are as extracted by the WebFetch summariser, not read in raw HTML.
- The 12-06 release is internally inconsistent: the text says "about a penny less than the previous Sunday" but the table gives week-ago 3.334 (+8.9c). The model does not depend on it.
- Trend: 4.226 (Oct 15) -> 3.835 (Nov 6) -> 3.615 (Nov 15) -> 3.423 (Dec 6) -> 3.2798 (Dec 23). It is falling.

## 4. Numbers
- **Gap**, 4.70 minus 3.2798 = **$1.4202** (43.3% of the current price). The 4.90 gap is $1.6202 (49.4%).
- **Largest documented moves**:
  - 1 week: +$0.394 (4/26 3.948 -> 5/3 4.342, table values).
  - 2 weeks: +$0.479 (3.948 on 4/26 -> 4.427 on 5/10).
  - The gap is 3.60x the largest 1-week rise and 2.96x the largest 2-week rise I could document.
  - I did not open EIA data. These maxima come from the handful of newsroom pages I opened, so they are not guaranteed to be the true maxima.
- **Model**, a driftless Gaussian walk with 8 days to go and reflection-principle touch probability:
  - P(touch 4.70) = 2(1 - Phi(gap / (sigma_week x sqrt(8/7)))).
  - I set sigma_week = 0.394, so the largest week I found counts as a 1-sigma week. That is very generous, and the actual trend is down.
  - The result is **P = 0.00075**.
  - Sensitivity: sigma_week 0.60 gives 0.0268. The 4c ask would only be fair at sigma_week = 0.647, 1.64x the largest week found.
  - The model has no jumps or fat tails. A hurricane or refinery shock is not covered, and I did not model it.
- **Edge per contract** at a taker fee of ceil(0.07 x C x P x (1-P)) to the cent on the whole order:
  - Buy NO at 0.99 (hit the YES bid): gross +$0.00925/contract. On the 1.15 displayed lots the fee is $0.01 total, so the net is **+$0.0006 total** (+0.056c/contract). One lot nets -$0.0007.
  - That ignores the ~1c per-contract opportunity cost of tying up 99c for 7 days, and the 1.15-lot capacity is the whole displayed book.
  - A hypothetical 100 lots at that price would net +$0.86, but the book does not show it.
  - Buy YES at 0.04: net **-4.9c per contract at 1 lot, -4.2c per contract at 100 lots** (-$20.18 on 481 lots).
  - 4.90 rung: there is no YES bid, so there is no taker NO. The model says YES at 3c is about 3c negative.
  - **Maker side** (fee 0 on this series): a NO bid at 0.97 (a YES offer at 3c) has a gross +$0.0293/contract if filled. Whether it fills is **untestable from snaps**, and a resting order is at best a favourite-longshot maker harvest. It is not a taker edge.
- **Displayed capacity**: the snap shows ybs 0.66 / yas 482 for 4.70 (YES bid / ask, lots); the live orderbook showed 1.15 / 481. The 4.90 rung has ybs 0 / yas 916.58.

## 5. Caveats and what is not known
- AAA numbers are from stored copies dated 12-23, not a live 12-24 reading. If AAA moved sharply on 12-24, I would not know.
- The unknown AAA day-value rule does not matter at a $1.42 gap.
- The sigma assumption comes from a few documented points. A proper test needs a daily AAA FL series, which I did not obtain.
- No fills, positions or account data were touched. The only Kalshi calls were `get_market` and `get_market_orderbook` on the 4.70 rung, and `get_market_orderbook` on the 4.90 rung.

## 6. Sources
Snapshots `data/snaps/2026-12-19` through `2026-12-24`; `data/meta/rules.json`; the connector reads above (2026-12-24T06:51Z); the AAA URLs in §3, retrieved on the WebFetch/WebSearch calls of this session (2026-12-24); the script's printed output from `python3 -I research/notes/p8-maxfl-rule-out-2026-12-24.py`.
