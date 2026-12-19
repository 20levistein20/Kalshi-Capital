---
id: MAKER-001
title: Pre-game two-sided quoting in NBA/NHL/NCAAMB game-winner markets that carry no maker fee
family: maker
mandate: P2
author: Senior researcher (Research Bazaar seed)
status: killed
claimed_by: P2
created: 2026-12-01
---

## Hypothesis
Pre-game moneyline markets in several sports series have no maker fee. KXNBAGAME, KXNHLGAME and
KXNCAAMBGAME are absent from the 7 Jul 2026 maker-fee table, while KXNFLGAME, KXMLBGAME, KXNCAAFGAME and
KXWNBAGAME are listed. Retail takers pay a 1-3c spread in these markets.
- A post-only bid and ask at the touch, quoted only before the game, earns the half-spread.
- The two team markets in the same event are complements (YES_A + YES_B ≈ 1), which gives a fair-value
  anchor that does not need a model.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: recreational sports takers who want immediate exposure to a team. They pay the spread plus
  taker fees for immediacy.
- Becker (secondary source) reports a 2.23pp maker-taker gap in Sports, which is 72% of Kalshi volume and
  $6.1B of buy orders.
- Bartlett & O'Hara: effective half-spreads average about 3c across Kalshi. Makers earn 0.82-1.91c per
  contract before fees.
- Who hurts us: informed flow on injury and lineup news, plus sharps who reprice from sportsbook moves.
  This flow concentrates in the hours before tip and in play. We leave before tip, and we fade on prints.

## Markets and data
- Series: KXNBAGAME, KXNHLGAME, KXNCAAMBGAME. Hard runtime gate: `fee[2] == 0`, AND the series is absent
  from the fee-PDF maker list (see Risks).
- Observed 2026-12-01 ~22:40Z (MCP):
  - KXNBAGAME-26DEC02NYKMIL-NYK: YES 73/75, bid size 6, ask size 5,507; 24h vol 2,861; OI 3,654.
  - KXNCAAMBGAME-26DEC01BCUGA-UGA: about 60/61 with roughly 1k-21k contracts per level. Deep pro
    liquidity; join-behind fills there would be negligible.
  - KXNHLGAME events listed with close time about 2-3 days after the game. Close ≠ game start.
- Data: top-5 depth, prints with taker side, both team markets of the event, game date from the ticker.
  Optional keyless source: ESPN public scoreboard JSON for start times. If it is not used, apply the fixed
  cutoff below.
- Clock: fast (2 min). Quote management and fading need it.
- Quoting rules:
  1. Fair value: f = average of (microprice of A) and (1 − microprice of B).
  2. Quote YES bid at min(best bid, f − 1c) and YES ask at max(best ask, f + 1c). Only quote when the book
     spread is ≥ 2c, and only at a level whose displayed queue is ≤ 300 contracts. Never cross or lock.
  3. Size: 25 contracts per side per market.
  4. Inventory cap: |net| ≤ 100 contracts per GAME (A and B are one subject). Skew both quotes 1c against
     the inventory when |net| > 50.
  5. Fade on prints: when a print sweeps our level, re-quote that side 1c wider for 5 fast ticks (10 min).
     If the mid moves ≥ 3c within one fast tick, or two of our fills land on the same side within 10 min,
     pull both sides of that event for 30 min.
  6. Time cutoff: stop quoting at 12:00 ET on game day (v1, conservative), or 30 min before the scheduled
     start if ESPN start times are wired in. Flatten nothing; any residual inventory settles with the game,
     inside the 21-day window.

## Expected edge net of fees and spread, and capacity
- Gross half-spread captured when we sit at a 2c-wide touch: 1.0c per filled contract.
- Adverse selection: no sports-specific estimate was found. B&O's broad-based maker profit of 0.82c per
  contract (gross) is the closest anchor, and we are slower (2-min tick). Planning: −0.5c.
- Maker fee: 0 (series not charged). For reference, if KXNBAGAME were charged, 25 contracts at 74c would
  cost ceil(0.0175·25·0.74·0.26) = ceil(8.4c) = 9c, i.e. 0.36c per contract. That is most of the edge, so
  the fee gate is essential.
- Net planning edge ≈ +0.5c per contract.
- Capacity:
  - A typical NBA team market trades about 2,000-3,000 contracts per day. At a 5% share that is about 150
    contracts per market per day.
  - With about 2 markets per game, 6-10 NBA plus NHL plus a selected NCAAMB subset (only books with a
    displayed queue ≤ 300), that gives about 2,000-4,000 contracts per day per bot → $10-20 per day.
  - Inventory at risk ≤ 100 contracts per game × about 15 games ≈ ≤ $1,500.

## Kill condition (pre-declared)
Use markouts, not settlement P&L: lower variance and measurable within days.
- Kill if, after ≥ 2,000 filled contracts OR 14 days (whichever comes first), the mean signed 30-min
  markout (mid at fill + 30 min minus fill price, signed for our side) is < −0.25c per contract.
- Also kill if net P&L (settled + inventory marked at bid) < −$300 at any time.
- On day 21: kill if net P&L ≤ 0.

## Risks and failure modes
- Fee-flag risk:
  - The engine marks maker fees when `fee_type` contains "maker". The exact fee_type strings could not be
    verified from public docs.
  - OddsShopper (Aug 2026, based on the Feb 2026 PDF) counted 106 sports series with maker fees, including
    NBA and NHL. The 7 Jul 2026 PDF lists only KXNBA/KXNHL futures, not the game series.
  - Resolve this before go-live by logging GET /series fee_type for these three series. Quoting a
    maker-fee series at a 1c half-spread would lose about 0.4c per contract in fees alone.
- Queue model: we join behind displayed size. Deep books (NCAAMB favourites with 10k per level) give zero
  fills. The ≤300 queue filter handles this, at a cost in capacity.
- Repeats a fund lesson if the cutoff fails: in-play markets move faster than 2 min, and resting quotes
  become free options. A start-time check failure must default to "no quotes".
- Postponement: the market stays open if the game starts within 48h, otherwise it resolves to a fair price.
  Inventory could then settle at an arbitrary price.
- Competing pro makers may tighten spreads to 1c, which leaves no edge. If more than 70% of eligible books
  are 1c wide on a given day, do not quote that day.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule (effective 7 Jul 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf)
  - KXNFLGAME, KXMLBGAME, KXNCAAFGAME, KXWNBAGAME, KXUCLGAME and KXWCGAME carry maker multiplier 1.
  - KXNBAGAME, KXNHLGAME and KXNCAAMBGAME are not listed.
  - Maker fees are charged only when a resting order executes; cancels are free.
- [OddsShopper fee-schedule survey (Aug 2026)](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)
  - 129 maker-fee series, 106 of them sports. This conflicts with the July PDF for NBA/NHL; see Risks.
- [Bartlett & O'Hara (2026)](https://conference.nber.org/conf_papers/f243677.pdf)
  - Average effective half-spread about 3c.
  - Maker profit 0.82c (broad-based) to 1.91c (single-name) per contract, fees excluded.
- [Becker analysis, as republished by KuCoin/Odaily](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  - Sports maker-taker gap 2.23pp; sports 72% of volume. Secondary source.
- [Moshrefi (arXiv 2607.14430)](https://arxiv.org/pdf/2607.14430)
  - About 23M Kalshi NBA/MLB/NHL moneyline trades; calibration near 1 mid-life, distorted in the final
    minutes. Supports pre-game-only quoting.
- Kalshi public data via MCP: get_market and get_market_orderbook for KXNBAGAME-26DEC02NYKMIL-NYK and
  KXNCAAMBGAME-26DEC01BCUGA-UGA; search_markets for KXNHLGAME. Fetched 2026-12-01T22:40-22:41Z.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free. KXNFLGAME, KXMLBGAME, KXNCAAFGAME, KXWNBAGAME, KXUCLGAME, KXWCGAME listed; KXNBAGAME, KXNHLGAME, KXNCAAMBGAME not. Found.
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market — opened; Aug 12 2026, based on the Feb-5-2026 PDF; 129 maker-fee series, 106 sports, NBA/NHL game markets included. Found. The conflict with the July PDF is real and correctly flagged.
- https://conference.nber.org/conf_papers/f243677.pdf — opened (version dated 2026-07-02). Half-spread ~3c; 0.82–1.91c. Found.
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets — opened. Sports gap 2.23pp; 72% of volume; $6.1B of buy-order volume. Found.
- https://arxiv.org/pdf/2607.14430 — opened; ~23M moneyline trades; calibration near 1 mid-life, distorted in the 0–10 min bucket. Found.
- Kalshi KXNBAGAME-26DEC02NYKMIL-NYK (public get_market) — 73/75, ask size ~5.9k, 24h vol ~2.9k, OI ~3.7k; 48h postponement rule. Match. NCAAMB/NHL not re-pulled.
- fee arithmetic: correct (maker-if-charged 25@0.74 → 9c = 0.36c).

## Kill (P2, 2026-12-09 07:00Z)
- status: killed by P2 PM (Dev Ranganathan).
- Reason: Kalshi's GET /series (engine cache `data/cache/kalshi_series.json`, ts 2026-12-09 01:36Z) reports
  `fee_type: quadratic_with_maker_fees` for KXNCAAMBGAME, KXNBAGAME and KXNHLGAME (also KXNFLGAME). The July PDF's
  omission does not hold on the API; the OddsShopper survey was right. The maker fee (~0.44c/contract at 50c) eats the
  whole +0.5c planning edge, and the series are outside P2's no-maker-fee mandate.
- Built and gated anyway: `strategies/p2_maker/p2_cbb_pregame_maker.py` (SHIP, bench, not seated). Its runtime fee gate
  admits a series only when the engine's maker fee is zero, so it re-qualifies by itself if Kalshi changes the flag.
- Reusable finding: game-winner tip-off = close − 48 h = exp − 3 h (checked on 7 live KXNCAAMBGAME/KXNBAGAME markets,
  fetched 2026-12-09 06:50Z; close − exp = 45 h on every NCAAMB/NBA/NHL game market in 6 snaps). That is the reveal time
  any resting quote on these series must pull before (LESSONS: pull on reveal, not exp/close).
