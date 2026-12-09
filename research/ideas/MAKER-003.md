---
id: MAKER-003
title: NO-skewed two-sided quoting in single-name earnings-call mention markets, off the book from call day
family: maker
mandate: P2
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Single-name markets on Kalshi pay makers about 2.3× more per contract than broad-based ones: 1.91c vs
0.82c (Bartlett & O'Hara). The reason is that takers systematically overbuy YES. Earnings-call mention
series charge no maker fee and show 1-10c spreads.
- Quote both sides in the 15-85c band, skewed toward selling YES (being long NO).
- Leave the book before the call, which is when informed flow arrives.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: YES-biased retail takers. In single-name markets they buy YES 60.2% of the time, but only
  30.9% of those markets settle YES. Prices in the 40s settle YES only about 37% of the time. Makers win
  63.4% of single-name contracts, and are profitable in 66.5% of single-name markets.
- The adverse-selection risk is concentrated and identifiable:
  - Trailing VPIN predicts maker losses in single-name markets (t = −2.42). The top VPIN quintile loses
    money (−$12 per bucket, 51.7% loss rate).
  - Live-call trading is where makers get hurt (the Netflix "Warner Bros" example).
  - So: no quotes on call day, and a VPIN-style pull rule before it.
- The 2.3× ratio is gross of fees in B&O. It carries over net only on series with no maker fee, which is
  this one.

## Markets and data
- Series: KXEARNINGSMENTION* (gate `fee[2] == 0`; absent from the 7 Jul 2026 maker table).
- Observed 2026-12-01 ~22:42Z, KXEARNINGSMENTIONSNOW-26DEC02:
  - "Open Source" 53/54c; "OpenAI/ChatGPT" 63/64c; "Natoma" 39/44c; "Cortex Sense" 52/55c; "Europe"
    22/26c; "Iceberg" 21/24c.
  - Displayed sizes 1-468; 24h vol 10-317 per strike.
- Feb-2027 MCD strikes are 10c wide with near-zero volume. They fall outside the 21-day window until late
  January.
- Data: depth, prints with taker side (for flow imbalance), rules text (exact word, "N+ times" qualifiers),
  call date from the event ticker.
- Clock: fast (2 min).
- Quoting rules:
  1. Eligible: call date ≤ now + 6 days; strike YES mid in [0.15, 0.85]; book spread ≥ 3c.
  2. Fair value f = mid − 1c (the NO skew: B&O's mid-range YES optimism, scaled down from about 4.5pp to a
     1c lean).
  3. Quote YES bid = f − 1.5c and YES ask = f + 1c (rounded to tick, never crossing the book).
  4. Size 15 per side.
  5. Inventory:
     - One company call is ONE subject. Its strikes are correlated through call length and topic.
     - Net worst-case loss ≤ $150 per call per bot; ≤ $50 per strike.
     - Max long-YES inventory per strike is 30 contracts. Long-NO inventory may reach the strike cap,
       because the skew wants that side.
  6. Flow guard: over the last 20 prints of a strike, if |YES-taker count − NO-taker count| / 20 ≥ 0.7,
     pull that strike for 60 min.
  7. Fade: after any sweep of our level, that side is quoted 1c wider for 10 min.
  8. Cutoff: cancel everything at 00:00 ET on the call date. Hold residual inventory to settlement.

## Expected edge net of fees and spread, and capacity
- Gross per filled contract:
  - Half of our quoted width: about 1.25c on average, from asymmetric 1.5c and 1c offsets.
  - Plus the skew effect: when we are short YES at f + 1c on a strike whose true probability is about
    2pp below mid, that adds 2c per contract on the ask side. Planning: +0.5c averaged over both sides.
- Adverse selection: B&O's realised single-name maker profit is 1.91c per contract, NET of their adverse
  selection but including in-call trading, which we skip. Planning: total net edge 1.2c per contract,
  below B&O's 1.91c.
- Maker fee: 0. If charged, 15 contracts at 50c would cost ceil(0.0175·15·0.25) = ceil(6.6c) = 7c, i.e.
  0.47c per contract. Gate on the fee flag.
- Net planning edge ≈ +1.2c per contract.
- Capacity: about 5-10 eligible strikes per call, about 20-60 contracts per strike before the call →
  100-600 contracts per call. 4-6 calls per week in December; Jan-Feb earnings season is several times
  that. About 500-2,500 contracts per week per bot → $6-30 per week.
- Small, but the per-contract edge is the best supported in the set.

## Kill condition (pre-declared)
- Kill if, after ≥ 20 distinct calls AND ≥ 800 filled contracts, the mean signed markout at settlement
  (payout minus fill price, signed for our side) is < +0.25c per contract.
- Kill if net P&L < −$300 at any time.
- Park (do not count as evidence) if fewer than 8 calls were tradable within 21 days.

## Risks and failure modes
- Overlaps LONGSHOT-002 (P1), which trades the same events on the 4-20c tails. Fund-wide subject cap
  (≤ 3% AUM per call) must net both pods.
- Engine gap: `close` is about 3 months after the call, and `expected_expiration_time` is dropped by the
  adapter. Maturity logic must use the ticker date plus a 14-day settlement allowance until the adapter
  carries the field. (SNOW Dec 2 call: expected expiration Dec 16.)
- Leak and pre-announcement risk (press release, investor-day slides). Cutoff mitigates; VPIN guard is
  the backstop.
- Resolution-rule risk: plural/possessive forms count; tense inflections do not; Kalshi decides from video
  or transcript.
- Thin books mean our quotes can BE the market. Cap size at ≤ 25% of trailing 24h strike volume.

## Sources (each opened by the author; the reviewer opens them again)
- [Bartlett & O'Hara, Adverse Selection in Prediction Markets: Evidence from Kalshi (Jul 2026)](https://conference.nber.org/conf_papers/f243677.pdf)
  - Single-name vs broad maker profit: 1.91c vs 0.82c per contract; makers win 63.4% of contracts.
  - Takers buy YES 60.2% vs 30.9% YES settlement; prices in the 40s settle YES 37%.
  - VPIN t = −2.42; Netflix in-call loss; fees excluded.
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - Earnings-mention series are not in the maker-fee list.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  - NO outperforms YES at 69 of 99 price levels; dollar-weighted YES −1.02% vs NO +0.83%. Secondary source.
- Kalshi public data via MCP: get_event_odds KXEARNINGSMENTIONSNOW-26DEC02 and KXEARNINGSMENTIONMCD-27FEB10.
  Fetched 2026-12-01T22:40-22:42Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://conference.nber.org/conf_papers/f243677.pdf — opened (version dated 2026-07-02). 1.91c vs 0.82c; makers win 63.4%; 60.2% vs 30.9%; 40s settle YES ~37%; VPIN t = −2.42; top quintile −$12, 51.7%; Netflix; fees excluded. All found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. Earnings-mention series not listed. Found.
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets — opened. NO beats YES at 69 of 99 levels; −1.02% vs +0.83%. Found.
- Kalshi KXEARNINGSMENTIONSNOW-26DEC02 (public MCP) — "Open Source" 0.53/0.54; expected expiration Dec 16; close 2027-03-02. Match. Other strikes not re-pulled.
- fee arithmetic: correct (maker-if-charged 15@0.50 → 7c = 0.47c).
