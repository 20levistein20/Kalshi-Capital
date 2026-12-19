---
id: LONGSHOT-002
title: Maker-side NO on 4-20c single-name "mention" longshots (earnings-call words), exit before the call
family: longshot
mandate: P1
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Single-name markets show systematic YES optimism. "Will Snowflake say 'Databricks' on the call?" is a
typical example. Low-priced YES strikes in earnings-call mention series are overpriced. A resting NO bid at
80-96c, with no new quoting from the call date onward, collects that premium from fans and retail traders.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: retail takers who buy YES on words they expect to hear. Bartlett & O'Hara study 41.6M
  Kalshi trades and find:
  - Takers buy YES 60.2% of the time in single-name markets, but only 30.9% of those markets settle YES.
  - Single-name YES prices run about 4.5pp above realised settlement rates, and the gap is not confined
    to extreme prices.
  - Makers earn about 1.91c per contract in single-name markets vs 0.82c in broad-based ones. Makers are
    profitable in 66.5% of single-name markets.
  - Maker profits come from NO-settling markets (+$6.25M) while YES-settling ones lose (−$1.66M).
- Becker (secondary source) reports the largest maker-taker gaps in entertainment, media and world-affairs
  categories (4.79-7.32pp).
- Why they keep paying: fandom and salience. The word is top-of-mind, so its probability is overweighted.
  They also buy the cheap side for lottery payoff. Mention markets list dozens of strikes per call, and
  most of them are longshots.
- The informed flow arrives DURING the call (live listeners). Bartlett & O'Hara document a Netflix "Warner
  Bros" market where makers lost $85,407 during the call. We stop quoting before the call.

## Markets and data
- Kalshi series: KXEARNINGSMENTION<TICKER> (e.g. KXEARNINGSMENTIONSNOW, -CBRL, -CHWY, -LULU, -CCL, -MCD).
  None appear in the 7 Jul 2026 maker-fee table. Gate on `fee[2] == 0`.
- Observed 2026-12-01 ~22:42Z, KXEARNINGSMENTIONSNOW-26DEC02 (call Dec 2):
  - "Snowflake Intelligence" YES 4/7c, 24h vol 738.
  - "Competition" 9/13c, 24h vol 73.
  - "Databricks" 11/14c.
  - "Iceberg" 21/24c.
  - December calls listed: CBRL Dec 8, CHWY Dec 9, LULU Dec 10, CCL Dec 18.
  - MCD (Feb 2027) strikes show 10c-wide books and near-zero volume.
- Data: quotes, sizes, prints with taker side, rules text (the word and any "3+ times" qualifier), and the
  call date parsed from the event ticker (e.g. -26DEC02).
- Clock: slow (30 min) for entries; fast (2 min) for pulling quotes and fading on prints.
- Rules:
  1. Quote only when the call date ≤ now + 6 days.
  2. Cancel all resting bids at 00:00 ET on the call date. Most companies publish the earnings release
     shortly before or on that day, and it can leak the words.
  3. YES price band [0.04, 0.20].
  4. Exclude strikes with a "N+ times" qualifier from the first version. Their probability depends on call
     length, which we do not model.
  5. Hold to settlement.

## Expected edge net of fees and spread, and capacity
- Overpricing: B&O measured about 4.5pp. Planning value: 2pp absolute in the 4-20c band, less than half the
  measured gap.
- At y = 12c: gross 2.0c per NO contract, against 88c at risk.
- Adverse-selection haircut: −0.5c. We are off the book during the call, but pre-call informed traders
  exist (e.g. people who read the transcript of the last call).
- Maker fee: 0 (not in the maker table). If charged: 50 contracts at 88c cost ceil(0.0175·50·0.88·0.12) =
  ceil(9.2c) = 10c, which is 0.2c per contract.
- Spread: earned. Observed books are 1-4c wide in SNOW and up to 10c in MCD.
- Net ≈ +1.5c per contract on 88c ≈ +1.7% per fill.
- Holding period: the call happens within 6 days. Settlement may follow by up to about 14 days: SNOW shows
  expected_expiration 2026-12-16 for the Dec 2 call. That still fits the 21-day maturity window.
- Capacity: about 100-300 contracts per call in band; 4-6 calls per week in December, more in Jan-Feb
  earnings season. Roughly 400-1,500 contracts per week across the pod → $6-22 per week per bot.
  Small, but uncorrelated with weather or sports.
- Sizing:
  - Subject = one company's call. All its strikes move together with call length and topic.
  - Per call ≤ $150 worst-case per bot; per strike ≤ $50.
  - Worst case is not mutually exclusive here: several words can all be said. Sum the NO costs.

## Kill condition (pre-declared)
1. After ≥ 25 distinct calls AND ≥ 200 settled fills: kill if realised YES frequency ≥ mean fill YES price,
   i.e. z = (Σ y_i − Σ YES_i)/sqrt(Σ y_i(1−y_i)) < 0.
2. At any time: kill if cumulative net P&L < −$300.
3. By day 21: if fewer than 8 calls were tradable, PARK the idea (capacity failure). Do not count that as
   evidence either way.

## Risks and failure modes
- Engine gap: `normalise()` exposes `close`, which is about 3 months after the call (SNOW close
  2027-03-02). The raw `expected_expiration_time` is dropped. A maturity check on `close` will wrongly
  reject these markets, while a check on the ticker date alone could hold a position that settles late.
  Recommend that the adapter carry `expected_expiration_time`.
- Repeating "a ladder is one subject": treat each call as one subject; caps above.
- Leak risk: the press release or prepared remarks are published before the Q&A. Mitigated by the
  call-day cutoff.
- Resolution disputes: plural/possessive forms count, tense changes do not, and Kalshi staff decide from
  video or transcript. There is some rule risk on near-synonyms.
- Thin books: our own 50-lot can be most of the day's volume. Size per strike to ≤ 25% of trailing 24h
  volume.

## Sources (each opened by the author; the reviewer opens them again)
- [Bartlett & O'Hara, Adverse Selection in Prediction Markets: Evidence from Kalshi (NBER conf. paper, Jul 2026)](https://conference.nber.org/conf_papers/f243677.pdf)
  - Takers buy YES 60.2%, but 30.9% of markets settle YES.
  - YES prices about 4.5pp above realised.
  - Maker profit 1.91c vs 0.82c per contract.
  - Netflix in-call loss; VPIN predicts single-name maker losses. Fees are excluded from their P&L.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  - Category maker-taker gaps: entertainment/media/world 4.79-7.32pp, finance 0.17pp.
  - Secondary source; the original could not be opened.
- [BDW, UCD WP25/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
  - Takers' losses concentrate at ≤10c.
  - Entertainment slope 0.020 is not significant, so this idea leans on B&O, not BDW, for the category.
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - KXEARNINGSMENTION* is absent from the maker-fee series list.
- Kalshi public data via MCP: get_event_odds KXEARNINGSMENTIONSNOW-26DEC02 and KXEARNINGSMENTIONMCD-27FEB10;
  search_markets "earnings call December 2026 say". Fetched 2026-12-01T22:40-22:42Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://conference.nber.org/conf_papers/f243677.pdf — opened (version dated 2026-07-02). 41.6M trades; takers buy YES 60.2%, 30.9% settle YES; ~4.5pp YES premium; 1.91c vs 0.82c; 66.5%; +$6.25M / −$1.66M; Netflix −$85,407 in-call; fees excluded. All found.
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets — opened. Category gaps 4.79–7.32pp, finance 0.17pp. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Entertainment slope 0.020 not significant. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXEARNINGSMENTION* not listed. Found.
- Kalshi KXEARNINGSMENTIONSNOW-26DEC02 (public MCP) — event exists; close 2027-03-02; expected expiration 2026-12-16; plural/possessive rule. Found. Individual longshot quotes not re-pulled.
- fee arithmetic: correct (maker-if-charged 50@0.88 → 10c = 0.2c/contract).
