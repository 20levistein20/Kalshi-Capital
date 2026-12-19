---
id: LONGSHOT-004
title: Favourite leg - maker bids on 75-87c favourites, ≤7 days to settlement, only in categories with a significant FLB slope
family: longshot
mandate: P1
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
This is the "favourites only where evidence shows positive returns after fees" clause of the P1 mandate,
made concrete. BDW find statistically significant, small, positive post-fee returns on contracts above 70c.
They also find that makers buying at ≥50c earn 2.6% pre-commission and 1.9% including commission.
- We buy the favourite side (YES or NO, whichever is priced 75-87c) with post-only bids.
- We restrict to categories where BDW's price-slope coefficient is significant.
- We restrict to markets that settle within 7 days.
- LONGSHOT-001/002/003 already cover favourites at ≥88c via the NO side of tails. This idea fills the
  75-87c band.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: takers on the underdog side at 13-25c, the mirror image of the longshot bias. BDW's model
  says makers price in a required return, and slightly optimistic traders overpay for the cheaper outcome.
- Becker (secondary) finds makers out-earn takers at 80 of 99 price levels, with +2.66% for makers at 50c.
- Why it persists: favourites tie up more capital per unit of payoff. Page & Clemen show that capital
  lock-up and time preference keep traders out of favourites, which pulls prices toward 50%. Short-dated
  markets reduce that cost for us; the 21-day maturity rule fits.
- Category gate: per BDW Table 8, Financials 0.032***, Climate & Weather 0.031***, Crypto 0.058***,
  Economics 0.034*** and Other 0.053*** are significant. Politics (0.022) and Entertainment (0.020) are NOT
  significant, so they are excluded.

## Markets and data
- Eligible: cat ∈ {weather, finance, crypto, economics, other} by the engine's `_cat()`; close ≤ 7 days.
- Excluded:
  - In-play sports. Moshrefi finds Kalshi moneylines miscalibrated in the final minutes (Platt slopes
    1.62-4.56), but a 2-min tick cannot safely quote live games.
  - Politics, entertainment, mentions.
- Example observed 2026-12-01: KXNBAGAME-26DEC02NYKMIL-NYK YES 73/75. Sports is not a BDW category (their
  sample ends Apr 2025, before sports scaled), so sports is excluded from v1 by the gate.
- Data: quotes, depth, prints, category, fee settings, close.
- Clock: slow (30 min) for entries; fast (2 min) for cancel-on-move: cancel if the mid moves ≥ 4c against
  the favourite within a tick.
- Rules:
  1. Post-only bid on the favourite side at the current best bid (join), favourite price 0.75-0.87.
  2. One entry per market.
  3. No averaging down: no add if the price is 10c below entry, unless a refreshed fair value exists, and
     this idea has no fair-value model, so never.

## Expected edge net of fees and spread, and capacity
- BDW maker return for ≥50c: +1.9% including commission. Use that as the gross planning return.
- At P = 85c: 0.019 × 85 = 1.61c per contract.
- Maker fee:
  - Most crypto, weather and finance daily series: 0.
  - Where charged, 50 contracts at 85c cost ceil(0.0175·50·0.85·0.15) = ceil(11.2c) = 12c, i.e. 0.24c per
    contract.
- Adverse-selection haircut: −0.4c.
- Net ≈ 1.6 − 0.4 = +1.2c per contract (no maker fee) or +0.97c (with maker fee) on 85c ≈ +1.1-1.4% per fill.
- Variance: per-contract SD at 85c is 35.7c. Confirming +1.6c at 2 SE needs about 1,950 independent fills,
  so 21 days cannot prove the edge; the kill rule targets clear failure.
- Sizing:
  - Worst-case loss per market ≤ $50 → ≤ 58 contracts at 85c.
  - Subject caps apply across ideas. A city-day held here and in LONGSHOT-001 is ONE subject.
  - Crypto daily ladders all sit under the subject "BTC" (or ETH); fund-wide ≤ 3% of AUM per coin.
- Capacity: hundreds of eligible markets per day; realistic fills about 300-800 contracts per day per bot
  → $3-9 per day.

## Kill condition (pre-declared)
1. After ≥ 300 settled fills across ≥ 50 distinct subjects: kill if realised win rate < mean fill price,
   i.e. z = (Σ W_i − Σ p_i)/sqrt(Σ p_i(1−p_i)) < 0.
2. At any time: kill if cumulative net P&L < −$300.
3. On day 21: kill if net P&L ≤ 0 AND z < +1.

## Risks and failure modes
- Weakest-evidence idea of the set. BDW say makers' positive returns on high-priced contracts are not
  consistently significant day by day. Their sample predates maker fees and the 2024-25 volume surge.
  BDW also report some weakening of the bias in 2025 (slope 0.021*, vs 0.048*** in 2024).
- Crypto concentration: crypto has the largest slope, but all BTC strikes on all days form one subject.
  Capacity there is capped by the per-subject limit, not by the book.
- Big loss when wrong (85c). A single correlated event (a crypto crash, a cold snap) can hit many
  "different" markets, so enforce subject and cluster caps.
- Could drift into a momentum/drift taker if someone "improves" it with price triggers. Keep it maker-only
  with no price-pattern signals (fund lesson).

## Sources (each opened by the author; the reviewer opens them again)
- [BDW, UCD WP25/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
  - Small positive post-fee returns above 70c.
  - Makers at ≥50c: 2.6% pre and 1.9% including commission, SD 33%.
  - Table 8 category slopes; Table 9 year slopes (2025 weaker).
- [BDW, GWU 2026-001 version](https://www2.gwu.edu/~forcpgm/2026-001.pdf)
  - Confirms the >70c post-fee result and the ≥50c maker return.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  - Makers ahead at 80 of 99 price levels; makers +2.66% at 50c. Secondary source.
- [Page & Clemen, EJ 2013](https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf)
  - Time preference and capital lock-up deter favourite buyers and pull prices toward 50%.
- [Moshrefi, Prices, Probabilities, and Parlays (arXiv 2607.14430)](https://arxiv.org/pdf/2607.14430)
  - Kalshi NBA/MLB/NHL moneylines show Platt slope >1 in the last 5 minutes (1.62/2.05/4.56). This is
    in-play, which is why live games are excluded.
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - Maker fee formula and the maker-series list used for the arithmetic.
- Kalshi public data via MCP: get_market / get_market_orderbook KXNBAGAME-26DEC02NYKMIL-NYK, fetched
  2026-12-01T22:40Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Small positive post-fee returns above 70c; makers ≥50c 2.6% pre / 1.9% incl. commission, SD 33%; Table 8 and Table 9 (2024 0.048***, 2025 0.021*) as stated. Found.
- https://www2.gwu.edu/~forcpgm/2026-001.pdf — opened. Correction: confirms the >70c result, but gives a single 2.6% (after commission) for ≥50c makers; the 1.9% figure is not in this version.
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets — opened. 80 of 99 levels; +2.66% at 50c. Found.
- Page & Clemen PDF — opened; time preference pulls long-dated prices toward 0.50. Found.
- https://arxiv.org/pdf/2607.14430 — opened; Platt slopes 1.62/2.05/4.56 (NHL also printed 4.57). Correction: this is the 0–10 min bucket (midpoint 5), not strictly the last 5 minutes.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free.
- Kalshi KXNBAGAME-26DEC02NYKMIL-NYK (public get_market) — 73/75. Match.
- fee arithmetic: correct (maker 50@0.85 → 12c = 0.24c; 1.61 − 0.4 − 0.24 = 0.97c; SD 35.7c; ~1,950 fills).
