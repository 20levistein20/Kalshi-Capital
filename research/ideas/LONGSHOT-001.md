---
id: LONGSHOT-001
title: Maker-side NO on 3-12c tail buckets of next-day city temperature ladders
family: longshot
mandate: P1
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
In the daily high/low temperature ladders (KXHIGH*, KXLOW*), the outer buckets quoted at 3-12c win less
often than their price implies. A resting NO bid at 88-97c on those tail buckets, posted the day
before the observation day and held to settlement (next day), collects the favourite-longshot premium
without paying the taker fee or the spread.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: takers who buy cheap YES on "it will be 61F+ in Chicago tomorrow". Bürgi, Deng & Whelan
  (BDW) find that buyers of contracts at 10c or less lose over 60% on average. Takers lose much more than
  makers (-31.46% vs -11.99% average return in WP25/19). Losses concentrate among takers buying at 10c and
  below. The Climate & Weather category has a significant price-slope (favourite-longshot) coefficient of
  0.031*** on 29,924 observations (BDW Table 8).
- Why they keep paying: probability misperception/overweighting of small probabilities (Snowberg & Wolfers;
  BDW's model uses slightly over-optimistic participants), plus a lottery-ticket preference. Our fill
  happens only when a taker lifts the YES ask that our NO bid creates, so we trade only against the
  population that loses most. Becker's Kalshi-wide analysis (secondary source) reports takers at 1c win
  0.43% vs 1% implied.
- Not a forecasting edge. Prediction Arena's LLM agents traded mostly weather on Kalshi (71-97% of settled
  positions) as forecasters and all lost 16.0-30.8%. We do not forecast; we sell the overpriced tail to
  people who forecast badly.

## Markets and data
- Kalshi series / market types: KXHIGH* (e.g. KXHIGHNY, KXHIGHCHI, KXHIGHMIA, KXHIGHLAX, KXHIGHTPHX) and
  KXLOW* if listed. Mutually exclusive city-day ladders, "T" (tail) and "B" (bucket) strikes. These series
  are NOT in the maker-fee table of the fee schedule effective 7 Jul 2026. Gate at runtime on
  `fee[2] == 0` and see Risks for a caveat about how the adapter sets that flag.
- Observed 2026-12-01 ~22:40Z (Kalshi MCP): KXHIGHNY-26DEC02-T48 YES 2/3c, 24h vol 281.
  -B52.5 YES 3/4c, 24h vol 627, NO-bid queue 64.8 at 96c. KXHIGHCHI-26DEC02-T53 YES 10/11c, 24h vol 785.
  -B57.5 YES 4/5c, 24h vol 77. Ladder tails sit at 1-11c and spreads are 1c.
- Data: yes/no bid/ask and sizes, top-5 depth, trade prints with taker side, strike type/floor/cap, close
  time, event, settled results. Optional keyless external source: api.weather.gov forecast high, used only
  as a "do not quote" filter. A tail within 2F of the NWS point forecast is not a longshot.
- Clock: fast (2 min) for queue management and fading on prints; entries are decided on the slow tick.
- Entry rules:
  1. Event observation date = tomorrow (local).
  2. Withdraw all resting bids at local 00:00 of the observation day; intraday observations make the flow
     informed.
  3. YES ask in [0.03, 0.12].
  4. Join the NO-bid queue at 1 − YES ask if displayed size ≤ 300. Otherwise improve by one tick only if
     the YES price after improving is still ≥ 3c.
  5. 1c tails are excluded: the 99c NO-bid queue is deep (e.g. 1,950 to 2,764 YES-ask size at 1c on
     T60/T55) and the edge left at 1c is less than 1c.
- Subject = city. All buckets of one city-day form ONE ladder, sized as one bet. Worst-case loss is
  computed over the ladder's mutually exclusive outcomes, so NO on both tails cannot lose twice. Cities in
  one weather region (NYC/PHL/BOS/DC; CHI/MSP/DEN etc.) share a cluster cap of 2× the subject cap.

## Expected edge net of fees and spread, and capacity
Let y = YES price at our fill and m = fractional overpricing, so true P(YES) = y(1−m).
Edge per NO contract = y·m.
- Anchors for m: Becker's all-trade calibration at 5c gives 4.18% wins, so m ≈ 0.16. BDW's illustration of
  a 5c contract winning 3% gives m = 0.40. BDW report losses of over 60% for buyers at 10c and under, and
  that figure includes fees. Planning value m = 0.25, applied to taker-initiated YES purchases only.
- At y = 6c: gross edge = 6 × 0.25 = 1.5c per contract.
- Adverse-selection haircut: −0.5c. Fills are conditional on someone wanting YES, and some of those buyers
  hold model updates.
- Maker fee: 0 (series not in the maker table). If a series did charge it, 50 contracts at 94c cost
  ceil(0.0175·50·0.94·0.06) = ceil(4.9c) = 5c, which is 0.10c per contract.
- Spread: earned, not paid. For comparison, a taker NO at the same level would pay ceil(0.07·50·0.06·0.94)
  = 20c per 50 contracts (0.40c per contract) plus the 1c spread. That alone wipes out the m = 0.16 case,
  so this idea is maker-only.
- Net ≈ +1.0c per contract on 94c at risk ≈ +1.06% per fill, over a holding period of about 1.5 days.
- Sizing per $10k bot:
  - Per market: worst case ≤ $50 → ≤ 53 NO contracts at 94c.
  - Per city (subject): ≤ $150.
  - About 20 cities quoted → ≤ ~$3,000 at risk at once.
- Capacity: observed taker YES flow at 3-12c tails is about 100-600 contracts per city-day. A realistic
  share is about 50-100 contracts per city-day, so 500-1,500 contracts per day across cities.
  At +1.0c that is $5-15 per day per bot, about 1.5-4.5% per month on $10k.
- Statistical power (this matters for the kill rule): per-contract SD at y = 6c is 23.7c.
  - Detecting +0.96c (m = 0.16) at 2 SE needs about 2,450 independent fills.
  - Detecting +2.4c (m = 0.40) needs about 390.
  - The fund's earlier "+0.8% over 112 fills" has a standard error of about 2.2% at y ≈ 5c, so it carries
    no information.

## Kill condition (pre-declared)
Calibration test on settled fills, clustered by city-day. Kill if ANY of these holds:
1. After ≥ 400 settled fills spanning ≥ 60 city-days, z < 0, where
   z = (Σ y_i − Σ YES_i) / sqrt(Σ y_i(1−y_i)). This means realised YES frequency is at or above the price
   we sold at.
2. At any time, cumulative net P&L < −$300 (−3% of bot capital).
3. On day 21, net P&L ≤ 0 AND z < +1.

## Risks and failure modes
- Repeating "stops keyed on one market's NO bid fired on book gaps": no stops at all. We hold to the
  next-day settlement, and the risk is capped at entry by size.
- Repeating "a ladder is one subject": handled by city-level caps and regional cluster caps.
- Regime/weather-event risk: a frontal passage can make a 5c tail hit in several neighbouring cities at
  once. The cluster cap bounds this.
- Selection-by-fill: if the YES buyers who lift us are the informed minority (model-run traders), m among
  OUR fills could be ≤ 0. The z-test above detects exactly this.
- Settlement-source quirks: The Weather Company preliminary vs final values, rounding. Tails adjacent to
  the forecast are excluded.
- Fee-flag risk: the engine sets maker01 when the series `fee_type` contains "maker". The actual
  fee_type strings were not verifiable from public docs (Allium only documents "quadratic"). Cross-check
  the 7 Jul 2026 PDF list before go-live.
- Horizon: Page & Clemen find that short-horizon markets are roughly calibrated and that the bias grows
  with time to expiry. Our 21-day constraint forces us into the weakest part of the bias, so expect m at
  the low end.

## Sources (each opened by the author; the reviewer opens them again)
- [Bürgi, Deng & Whelan, Makers and Takers, UCD WP25/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
  - Buyers at ≤10c lose over 60%.
  - Makers −11.99% vs takers −31.46% average return.
  - Climate & Weather slope 0.031***.
  - Illustration: a 5c contract winning 3% returns about −40% pre-fee.
- [BDW, 2026 version, GWU working paper 2026-001](https://www2.gwu.edu/~forcpgm/2026-001.pdf)
  - Same dataset (2021 to Apr 2025, 313,972 prices). Maker average −9.64% in this version.
  - Kalshi started charging maker fees after April 2025.
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - Taker fee: ceil(0.07·C·P·(1−P)). Maker fee: 0.0175 multiplier, default maker multiplier 0.
  - The list of maker-fee series does not include KXHIGH*.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  - 5c contracts win 4.18%.
  - At 1c, takers win 0.43% and makers 1.57%.
  - Secondary source; the original page (jbecker.dev) could not be opened.
- [Prediction Arena (arXiv 2604.07355) summary](https://www.emergentmind.com/papers/2604.07355) and [abstract](https://arxiv.org/abs/2604.07355)
  - Weather was 71-97% of settled positions.
  - All six live models lost on Kalshi (−16.0% to −30.8%).
- [Snowberg & Wolfers, NBER w15923](https://www.nber.org/papers/w15923)
  - The favourite-longshot bias is better explained by probability misperception than by risk-love.
- [Page & Clemen, EJ 2013](https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf)
  - Markets are roughly calibrated at short horizons.
  - The longshot bias strengthens with time to expiry.
- Kalshi public market data via the MCP connector (get_event_odds KXHIGHCHI-26DEC02, KXHIGHNY-26DEC02;
  get_market_orderbook KXHIGHNY-26DEC02-B52.5), fetched 2026-12-01T22:39Z. These are the spreads, sizes
  and volumes quoted above.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. >60% loss at ≤10c; makers −11.99% vs takers −31.46%; Climate & Weather slope 0.031*** (N 29,924); 5c contract winning 3% ≈ −40% pre-fee. Found.
- https://www2.gwu.edu/~forcpgm/2026-001.pdf — opened; 2021–Apr 2025, 313,972 prices (both sides); maker −9.64%; maker fees began after Apr 2025. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXHIGH* not listed. Found.
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets — opened. 5c wins 4.18%; at 1c takers 0.43%, makers 1.57%. Found.
- https://www.emergentmind.com/papers/2604.07355 and https://arxiv.org/abs/2604.07355 — opened; weather 71–97% of settled positions (body text / PDF, not the abstract); −16.0% to −30.8%. Found.
- https://www.nber.org/papers/w15923 — opened; misperception explains FLB. Found.
- https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf — opened; calibrated at short horizons, bias grows with time to expiry. Found.
- Kalshi KXHIGHNY-26DEC02 (public MCP 22:56Z) — T48 2/3c vol 281, B52.5 3/4c vol 653 (was 627) match; mutually exclusive, settles on TWC. KXHIGHCHI-26DEC02 checked via B53.5 only.
- fee arithmetic: correct (maker 50@0.94 → 5c; taker 50@NO 0.94 → 20c; SD 23.7c; ~2,450 and ~390 fills; SE ≈2.2%).
