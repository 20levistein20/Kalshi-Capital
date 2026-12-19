---
id: LONGSHOT-003
title: Maker-side NO on 4-15c tails of US macro-release ladders (payrolls, CPI, U3, GDP), maker fee included
family: longshot
mandate: P1
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Strikes far from consensus on scheduled macro releases trade at 4-15c and settle YES less often than
implied. Examples: "payrolls above 200k" when consensus is near 60-90k, or an extreme CPI print. These
ladders close BEFORE the release: KXPAYROLLS closes 8:29 ET on release day. So the maker never faces the
release itself; adverse selection is limited to correlated pre-releases. This series family DOES charge
maker fees, and the arithmetic below shows that the edge survives them.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: takers buying "surprise" tails: hedgers of macro views and retail narrative traders.
- BDW find a significant favourite-longshot slope in Economics (0.034***, 24,405 observations, Table 8).
  Across all categories, takers at ≤10c lose heavily.
- Why it persists: macro tails are salient (headline risk). A tail YES is a cheap, capped-loss hedge for
  someone holding a correlated position elsewhere. A hedger keeps paying the premium because they value
  the payoff state, not because they misprice it.
- The market's own structure also helps: closing before the release removes the in-event sniping that
  hurts makers in single-name markets (Bartlett & O'Hara). Those authors find broad-based (macro) VPIN does
  NOT predict maker losses.

## Markets and data
- Series (maker-fee multiplier 1 per the 7 Jul 2026 table): KXPAYROLLS, KXU3, KXCPI, KXCPIYOY, KXGDP,
  KXFED, KXFEDDECISION.
- Possibly no maker fee, to be checked at runtime: KXADP, KXJOBREVISIONS.
- Exclude KXRATECUTCOUNT: it is long-dated and breaks the 21-day maturity rule.
- Observed 2026-12-01 ~22:43Z, KXPAYROLLS-26NOV (closes 2026-12-04 13:29Z):
  - T200000 YES 8/9c, sizes 419/500, 24h vol 3,001, open interest 5,091.
  - T175000 17/18c; T150000 22/25c.
  - Deep 98/99c books on the far-ITM strikes (−100k to −50k), about 20k contracts each. Those are 1c tails
    on the NO side, so they are excluded.
- Data: quotes, depth, prints, close time, strike floor/cap, rules text (the close-time sentence).
  External, keyless, optional: the BLS release calendar, used to confirm dates only.
- Clock: fast (2 min). Quotes must be pulled around correlated pre-releases, e.g. ADP (Wednesday 8:15 ET)
  and weekly jobless claims (Thursday 8:30 ET) for payrolls.
- Rules:
  1. YES band [0.04, 0.15].
  2. Post-only NO bid at 1 − YES ask.
  3. Cancel from 10 min before to 30 min after each listed correlated release.
  4. No new entries in the final 12 h before close.
  5. Hold to settlement, which comes a few hours after close.

## Expected edge net of fees and spread, and capacity
- Planning overpricing m = 0.20. This is lower than the weather assumption because macro takers include
  hedgers who are rationally paying.
- At y = 8c: gross = 8 × 0.20 = 1.6c per NO contract, on 92c at risk.
- Maker fee (charged): 50 contracts at 92c cost ceil(0.0175·50·0.92·0.08) = ceil(6.44c) = 7c, i.e. 0.14c
  per contract.
  - Do NOT trade 1-lots: ceil turns a 0.13c fee into 1c.
  - Minimum order is 25 contracts: ceil(3.22c) = 4c, i.e. 0.16c per contract.
- Adverse-selection haircut: −0.4c.
- Net ≈ 1.6 − 0.14 − 0.4 = +1.06c per contract on 92c ≈ +1.15% per fill.
- For contrast, a taker would pay ceil(0.07·50·0.08·0.92) = 26c (0.52c per contract) plus a 1c spread,
  leaving about +0.1c before the haircut. Not viable. Maker-only.
- Capacity:
  - About 3-6 distinct releases per month in scope; tail taker flow of a few hundred to about 3,000
    contracts per release.
  - Sizing: one release is one subject. Payrolls and U3 are the SAME subject (same Employment Situation
    report); CPI and CPI YoY are the same subject.
  - Per subject ≤ $150 worst case per bot, so about 160 contracts at 92c.
  - Expected about 500-900 contracts per month per bot → $5-10 per month. This is a diversifier, not a
    core sleeve.

## Kill condition (pre-declared)
1. After ≥ 150 settled fills across ≥ 10 distinct releases: kill if z = (Σ y_i − Σ YES_i)/sqrt(Σ y_i(1−y_i)) < 0.
2. At any time: kill if cumulative net P&L < −$300.
3. If after 21 days fewer than 4 releases were traded, park it (capacity failure), not proven or disproven.

## Risks and failure modes
- Lumpy outcomes: only a handful of subjects per month. One surprise (a 250k payrolls print) costs a whole
  subject cap. The power to confirm the edge inside 21 days is low; the kill rule targets clear failure only.
- Hedger flow is not "dumb money". m could be close to 0 if the YES buyers are pricing tail risk correctly.
  The z-test detects that.
- Maker-fee drift: Kalshi has changed fee tables before (maker fees began after April 2025). Re-read
  `fee` every day; if the multiplier rises above 1, recompute and stop below +0.5c net.
- Release postponement (e.g. a government shutdown delaying BLS) can push settlement outside the 21-day
  window. Check the rules text for the fallback.
- Does not repeat the price-pattern taker lesson: no directional signal from price action, maker only.

## Sources (each opened by the author; the reviewer opens them again)
- [BDW, UCD WP25/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
  - Economics slope 0.034***.
  - Losses concentrate among takers buying at ≤10c.
  - Fee example: a 5c contract pays about 7% of cost in fees.
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - KXCPI, KXCPIYOY, KXFED, KXFEDDECISION, KXGDP, KXPAYROLLS and KXU3 carry maker multiplier 1.
  - Maker fee: ceil(0.0175·C·P·(1−P)).
- [OddsShopper fee-schedule survey (Aug 2026)](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)
  - 10 Economics series carry maker fees.
  - 1-contract rounding distorts fees (1 contract at 5c pays a 1c fee).
- [Bartlett & O'Hara (2026)](https://conference.nber.org/conf_papers/f243677.pdf)
  - Broad-based markets: maker profit 0.82c per contract; VPIN does not predict maker losses there.
- Kalshi public data via MCP: get_event_odds KXPAYROLLS-26NOV and search_markets "jobs report payrolls
  November 2026" (KXADP-26NOV, KXJOBREVISIONS-26DEC04). Fetched 2026-12-01T22:43Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Economics slope 0.034*** (N 24,405); 100×5c fee 34c ≈7% of cost. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXCPI, KXCPIYOY, KXFED, KXFEDDECISION, KXGDP, KXPAYROLLS, KXU3 listed with maker multiplier 1; KXADP and KXJOBREVISIONS not listed. Found.
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market — opened; 10 Economics maker-fee series; 1-contract rounding example. Found. Note it is based on the Feb-2026 PDF.
- https://conference.nber.org/conf_papers/f243677.pdf — opened (version dated 2026-07-02). Broad-based 0.82c; VPIN not predictive in broad-based (t = 0.56). Found.
- Kalshi KXPAYROLLS-26NOV-T200000 (public get_market) — 8/9c, sizes 419/500, 24h vol 3,001, OI 5,091, close 13:29Z Dec 4, rule "closes at 8:29 AM ET". Exact match.
- fee arithmetic: correct (maker 50@0.92 → 7c; 1-lot → 1c; 25-lot → 4c; taker 50 → 26c).
