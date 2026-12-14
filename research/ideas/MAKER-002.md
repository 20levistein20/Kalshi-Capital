---
id: MAKER-002
title: Ladder-consistent market making in central buckets of next-day temperature markets (no maker fee)
family: maker
mandate: P2
author: Senior researcher (Research Bazaar seed)
status: killed
claimed_by: null
created: 2026-12-01
---

## Hypothesis
The central buckets (20-70c) of the KXHIGH* city-day ladders have no maker fee, 1-2c spreads, and
hundreds to about 1,500 contracts per day of flow. The buckets of one ladder are mutually exclusive and
exhaustive, so the ladder's own prices pin a fair value: the normalised mids. Quoting each bucket around
that value, only before the observation day starts, earns the spread from forecast-driven takers.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: takers trading on their own forecasts: weather hobbyists, and increasingly LLM agents.
  In Prediction Arena, weather was 71-97% of settled Kalshi positions, and all six live models lost
  16.0-30.8%. They pay the spread and taker fees to express noisy views.
- TimeSeek (150 Kalshi markets) finds that LLM forecasters fall behind the market as close approaches,
  and fall far behind on high-consensus markets. Their trading is mostly noise against the market price,
  which is what a market maker wants on the other side.
- Who hurts us: traders who update on new model runs and NWS forecast changes before the book does.
  Defences: leave before the observation day, fade on prints, and pull quotes on ladder-wide moves.

## Markets and data
- Series: KXHIGH* (about 20 cities). Gate: `fee[2] == 0`; KXHIGH* is not in the 7 Jul 2026 maker table.
- Observed 2026-12-01 ~22:40Z, ladders for Dec 2:
  - KXHIGHCHI: 53-54F 41/42c (vol24 498), 55-56F 44/46c (vol24 616). Sum of YES bids across the six
    buckets ≈ 1.00; sum of YES asks ≈ 1.07.
  - KXHIGHNY: 48-49F 47/49c (vol24 1,533), 50-51F 47/49c (vol24 1,002).
  - Orderbook KXHIGHCHI-26DEC02-B53.5 shows 1-220 contracts per level.
- Data: all buckets of the event (normalised), depth, prints with taker side, strike floor/cap.
  Optional keyless source: api.weather.gov gridpoint forecast for a sanity bound only. Do not quote a
  bucket whose normalised mid is more than 25pp away from a simple normal(forecast, 3F) bucket
  probability; that signals a stale book or a data error.
- Clock: fast (2 min).
- Quoting rules:
  1. Fair value f_k = mid_k / Σ mid. Quote bid = min(best bid, f_k − 1c) and ask = max(best ask, f_k + 1c),
     only on buckets priced 20-70c with a book spread ≥ 2c.
  2. Size 20 per side.
  3. Inventory: the city-day is ONE subject. Cap the net worst-case ladder loss across outcomes at ≤ $150
     per bot. Skew quotes 1c against inventory when exposure to any one outcome exceeds 50% of the cap.
  4. Fade: after a sweep of our level, that side is quoted 1c wider for 10 min. If Σ|Δmid| across the
     ladder is ≥ 8c within one fast tick (a forecast update hit), pull the whole ladder for 30 min.
  5. Window: from listing (about 10:30 ET the prior day) until local 06:00 of the observation day. After
     that, actual observations make takers informed. Residual inventory settles the next day.

## Expected edge net of fees and spread, and capacity
- Gross: half of a 2c spread = 1.0c per filled contract.
- Adverse selection: no weather-specific estimate in what I opened. Planning: −0.6c, more conservative
  than in MAKER-001, because model-run updates are public and fast.
- Maker fee: 0. If a series were charged, 20 contracts at 45c would cost ceil(0.0175·20·0.45·0.55) =
  ceil(8.7c) = 9c, i.e. 0.45c per contract, which would kill the idea.
- Net planning edge ≈ +0.4c per contract.
- Capacity:
  - The central two or three buckets trade about 500-1,500 contracts per day per city. At a 5-10% share
    that is about 50-150 contracts per city-day.
  - About 20 cities → 1,000-3,000 contracts per day per bot → $4-12 per day.
  - Inventory at risk is bounded by $150 per city.
- Interaction: LONGSHOT-001 (P1) holds NO on the tails of the SAME ladders. Fund-wide per-subject cap
  ≤ 3% of AUM applies to the city across both pods; the risk desk must net them.

## Kill condition (pre-declared)
- Kill if, after ≥ 1,500 filled contracts OR 14 days (whichever comes first), the mean signed 60-min
  markout vs the normalised ladder mid is < −0.25c per contract.
- Kill if net P&L (settled + marked at bid) < −$300 at any time.
- Kill if net P&L ≤ 0 on day 21.

## Risks and failure modes
- Thin edge: a 2c spread at a 2-min reaction speed is a narrow margin; the kill markout exists to stop it
  early.
- Correlated adverse selection: one national model run moves many cities at once. The ladder-wide pull
  rule is per city; add a fund-level pull if ≥ 5 cities trigger within one tick.
- Book gaps: the tick-normalised mid can jump on a single 1-lot. Use the microprice, and ignore levels
  < 5 contracts when computing mids.
- Does not repeat the "stops on NO bid" lesson: there are no stops. Inventory is limited ex ante and held
  to the next-day settlement.
- Settlement-source quirks (The Weather Company preliminary vs final). A bucket edge sitting on a
  rounding boundary is a known hazard; there is no mitigation beyond size.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - KXHIGH* is absent from the maker-fee list (maker multiplier defaults to 0).
- [Prediction Arena (arXiv 2604.07355)](https://arxiv.org/abs/2604.07355) and [summary page](https://www.emergentmind.com/papers/2604.07355)
  - Weather 71-97% of settled positions; all Kalshi models lost 16.0-30.8% over 57 days.
- [TimeSeek (arXiv 2604.04220)](https://arxiv.org/html/2604.04220v1)
  - No model beats the market on pooled Brier skill.
  - All are behind by Close-1 (BSS < −0.7).
  - Behind on easy, high-consensus markets.
- [Bartlett & O'Hara (2026)](https://conference.nber.org/conf_papers/f243677.pdf)
  - Effective half-spread about 3c; broad-based maker profit 0.82c per contract before fees.
- Kalshi public data via MCP: get_event_odds KXHIGHCHI-26DEC02 and KXHIGHNY-26DEC02; get_market_orderbook
  KXHIGHCHI-26DEC02-B53.5. Fetched 2026-12-01T22:39Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXHIGH* not listed. Found.
- arXiv 2604.07355 (Prediction Arena) — opened abs and PDF. plus https://www.emergentmind.com/papers/2604.07355 — weather 71–97% of settled positions; −16.0% to −30.8%. Found.
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). No model beats the market pooled; all below −0.7 at Close-1; negative on easy markets. Found.
- https://conference.nber.org/conf_papers/f243677.pdf — opened (version dated 2026-07-02). Found.
- Kalshi KXHIGHNY-26DEC02 (public MCP 22:56Z) — 48–49 0.47/0.48 (vol 1,566), 50–51 0.47/0.50 (vol 1,018). Consistent with the 22:39Z snapshot. KXHIGHCHI-26DEC02-B53.5 now 0.36/0.37, 1–53 contracts at touch (moved since snapshot).
- fee arithmetic: correct (maker-if-charged 20@0.45 → 9c = 0.45c).

## Outcome (P2 PM, 2026-12-14 23:5x UTC)
P2-05 retired voluntarily on mechanism. The ladder-normalised microprice fair makes "edge at fill" the half-spread, not
an outside view; in 9 settled city-days it filled 0 matched YES/NO pairs, so it earned no spread and carried only a
directional residual (booked +$3.22 on 125 ct vs realised edge -$9.13; the open AUS 12-14 B54.5 NO lost at YES 99).
Same finding as the CRO's P4-07 post-mortem (LESSONS.md). A successor needs a fair Kalshi did not set (NWS/NBM) and a
per-market net-contract cap; the snap archive has no NWS history, so it must start as a forward shadow.
