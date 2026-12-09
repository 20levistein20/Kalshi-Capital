---
id: CRYPTOVOL-002
title: Settlement-average variance compression in the last 2–6 minutes of hourly BTC/ETH ladders (shadow-first)
family: cryptovol
mandate: P3
author: senior researcher (P3/P4 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Hourly KXBTCD/KXBTC (and ETH) settle on the simple average of 60 one-second BRTI values before the
hour, not on the last print. With τ seconds to close (τ ≥ 60) and Brownian spot, the settlement
value S has Var(S − spot_now) = σ²(τ − 40 s), not σ²τ. The ratio of standard deviations is
√((τ−40)/τ): 0.82 at τ=120 s, 0.88 at 180 s, 0.93 at 300 s, 0.97 at 600 s. If the quoting side
prices the last minutes with point-in-time variance, near-the-money threshold probabilities sit
too close to 50c and the bracket containing spot is too cheap in exactly the window the 2-minute
fast tick can reach (τ ≈ 2–6 min). The idea is to MEASURE this from Kalshi's own ladder before
trading, because the fund's chain-implied pricer showed the market is usually right.

## Mechanism (why the edge exists and who is on the other side)
- Structural: the averaging rule is in the contract terms but is easy to ignore. Retail and
  slower bots read "BTC at 6 pm" as a spot print. A third-party study of 4,600 Kalshi 15-minute
  BTC windows found close finishes flip about 22% of the time and argued that traders misread the
  60-print average (example: 45 of 60 prints locked before a late rally).
- Market makers facing pickoff risk near expiry may widen in the last minutes, which would push
  the bias the other way (ladder too wide). Either sign is tradeable once measured; the shadow
  phase decides the sign.
- Why the fund's chain-implied pricer lost 2.5% (hypotheses consistent with the lesson, not
  verified against the fund's logs): Deribit options expire at fixed times and DVOL is a 30-day
  index, so neither matches a 1-hour horizon; implied vol carries a variance risk premium over
  realised vol, which overstates width at short horizons; Deribit's index ≠ BRTI; the averaging
  rule was not modelled; and at mid prices the taker fee (1.75c at 50c) exceeds typical
  disagreements. This idea instead extracts σ from Kalshi's own ladder and tests only the
  near-expiry shape, where the contract mechanics, not a better vol forecast, create the gap.

## Markets and data
- KXBTCD / KXETHD hourly thresholds (fair is read from the probit-spacing of 3–5 strikes around
  spot) and KXBTC / KXETH brackets of the same event.
- Ladder-implied σ example from the 22:30Z snapshot (τ ≈ 29.5 min): P(≥60,200)=0.525,
  P(≥60,300)=0.225 → Δz = 0.818 per $100 → σ_eff ≈ $122, i.e. ≈ 2.9 $/√s, ≈ 27% annualised.
  P(≥60,100) predicted by that fit = 0.81 vs quoted 0.80/0.81, so the ladder is close to Gaussian
  near the money.
- External: Coinbase BTC-USD / ETH-USD ticker and 1-minute candles (ctx.ext) as the BRTI proxy;
  Deribit DVOL only as a regime filter (skip when DVOL 1h change is extreme).
- Settled results: infer the settlement value from which $100 bracket settled YES (±$50).
- Clock: fast (2 min); act only for τ ∈ [120 s, 360 s].

## Expected edge net of fees and spread, and capacity
Worked example, τ = 180 s, σ = 2.93 $/√s (the snapshot's ladder σ), threshold $40 above spot:
naive sd = 2.93·√180 = $39.3 → P(yes) = 1 − Φ(1.018) = 0.154. Averaging-adjusted sd =
2.93·√140 = $34.7 → P(yes) = 1 − Φ(1.153) = 0.124. Gap ≈ 3.0c.
Taker fee at P ≈ 0.15, C = 100: ceil(0.07·100·0.15·0.85) = ceil(0.8925) → $0.90 → 0.90c/contract.
Half-spread crossing ≈ 0.5c (1c touch spread on KXBTCD near the money in the snapshot).
Net if the market prices naively: 3.0 − 0.9 − 0.5 ≈ +1.6c/contract. If the market already prices
the average: gap 0 → net −1.4c. Hence the shadow phase.
Maker route (fee 0 on these series): post at the adjusted fair ±1c; fills only on sweeping
prints, so expected fill rate is low in the last minutes.
Capacity: ATM threshold depth ~900–1,800 per level in the snapshot; sizing binds first: worst case
≤ $50 per market and ≤ $150 per hourly-event subject (both series together). At P = 0.15 a NO
buy at 0.85 risks 0.85 → ≤ 58 contracts per market. At +1.6c that is ≈ $0.9 per trade, 1–2 trades
per hour-event, ≈ $20–40/day across BTC+ETH if the bias exists.

## Kill condition (pre-declared)
- Shadow (no orders) for 300 hourly events (≈ 12.5 days, BTC+ETH counted separately). Statistic:
  R = mean[(S − F_mkt)²] / σ_mkt², where F_mkt and σ_mkt are the ladder-implied centre and width at
  the τ ∈ [120, 360] s tick and S is the settled value. Under naive pricing R ≈ (τ−40)/τ ≈ 0.78–0.89.
  Go live only if R's 95% bootstrap interval excludes 1 in either direction; otherwise kill.
- Live: kill after 150 settled trades if realised edge at fill vs outcome < +0.8c/contract, or
  net P&L < 0 after 21 days.

## Risks and failure modes
- Repeats lesson "model fair disagreed, model came to Kalshi's price" if traded without the shadow
  gate. The gate is mandatory.
- BRTI ≠ Coinbase: BRTI is a depth-weighted mid of a consolidated multi-exchange book, published
  about once a second (calculated every 200 ms). A Coinbase–BRTI basis of tens of dollars is
  comparable to the gap being traded. Measure basis from settled values vs the Coinbase 1-minute
  mean over the same minute before going live.
- Latency: a 2-minute tick means τ at decision is random in [~0, 120] s around the intended
  point; the order must be priced with τ measured at send time.
- Jumps / fat tails: Gaussian σ understates jump risk; cap entries to |z| ≤ 1.5.
- Lesson "books held to settlement must settle inside the evaluation window": hourly, fine.
- PredictionMarketBench's only profitable baseline (Bollinger mean reversion) earned ~96% of its
  P&L in one KXBTCD episode; do not read that as evidence that BTC ladders are generally beatable.
- TimeSeek finds forecasters are least competitive near resolution and on strong-consensus
  markets. Near expiry, this idea must not forecast spot; it only tests a contract-mechanics
  variance claim against Kalshi's own ladder. Prediction Arena's live cohort lost 16–31% on
  Kalshi in 57 days (vs about −1% on Polymarket), which argues for the shadow gate.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi BTC contract terms](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/BTC.pdf) — underlying = simple BRTI average for the 60 s before the time; Source Agency CF Benchmarks.
- [Kalshi help: crypto markets](https://help.kalshi.com/markets/popular-markets/crypto-markets) — most price markets use the 60 s average; CF index values may be revised after expiry.
- [CME CF Real Time Indices methodology](https://docs.cfbenchmarks.com/CME%20CF%20Real%20Time%20Indices%20Methodology.pdf) — BRTI calculated every 200 ms from consolidated order books (depth-weighted mid curve), disseminated ~1/s; 10 s stale-exchange cutoff.
- [CME: BRR and BRTI infographic](https://www.cmegroup.com/education/bitcoin/infographic-cme-cf-brr-and-brti.html) — BRTI published once per second, 24/7.
- [OddsShopper: Are Kalshi's 15-minute Bitcoin markets rigged?](https://www.oddsshopper.com/articles/prediction-markets/are-kalshi-15-minute-bitcoin-markets-rigged) — 4,600 windows; ~22% flips when the finish is within $50; ~1.5% when $50+; the average makes late moves need ~4× size. Third-party, 15-minute series, not hourly.
- [Kalshi KXBTCD-26DEC0118 ladder (Kalshi MCP get_market, 2026-12-01 22:30Z)](https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/kxbtcd-26dec0118) — quotes used for the σ ≈ $122 / 27% fit.
- [PredictionMarketBench (arXiv 2602.00133)](https://arxiv.org/html/2602.00133v1) — Bollinger: +$64.10 of +$66.68 total from the KXBTCD episode; LLM agent −6.48% on the same episode; 4 episodes only.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker 0.07; maker multiplier 0 unless the series is listed.
- [Polymarket vs option-implied binaries (arXiv 2606.19517)](https://arxiv.org/html/2606.19517) — Polymarket BTC thresholds sat ~6–11 pts above option-implied values, largest at low implied probability and growing with time to expiry; delta-hedged net alpha marginal (p≈0.053). Polymarket, not Kalshi; long horizons, not hourly.
- [TimeSeek (arXiv 2604.04220)](https://arxiv.org/abs/2604.04220) — 10 models × 150 Kalshi markets × 5 checkpoints; least competitive near resolution and with strong consensus; ensembles do not beat the market.
- [Prediction Arena (arXiv 2604.07355)](https://arxiv.org/abs/2604.07355) — $10k live agents, 57 days; Kalshi returns −16.0% to −30.8% vs −1.1% average on Polymarket.
- [Joshi & Zhou, settlement-window divergence (FinTech 2026, 5(3), 67)](https://www.mdpi.com/2674-1032/5/3/67) — Coinbase–Binance basis shifts ~14–20 bp in BTC prediction-market settlement windows (12 monthly events, suggestive); a reminder that the constituent-venue proxy can move at settlement.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- BTC.pdf and https://help.kalshi.com/markets/popular-markets/crypto-markets — opened; 60 s simple average; help page warns CF values may be revised after expiry. Claims found.
- https://docs.cfbenchmarks.com/CME%20CF%20Real%20Time%20Indices%20Methodology.pdf — opened; 200 ms calculation, ~1/s dissemination, order-book mid curve, 10 s stale cutoff. Claims found.
- https://www.cmegroup.com/education/bitcoin/infographic-cme-cf-brr-and-brti.html — opened; once per second, 24/7. Found.
- https://www.oddsshopper.com/articles/prediction-markets/are-kalshi-15-minute-bitcoin-markets-rigged — opened; 4,600 windows, 416/1,914 (22%) close finishes flipped, 41/2,686 (1.5%) otherwise, ~4x claim found. Discrepancy: the "45 of 60 prints" case is a hypothetical illustration, not a documented window.
- Kalshi KXBTCD-26DEC0118 ladder (public MCP) — rules checked; 22:30Z quotes not re-observable near close. σ arithmetic re-derived: Δz 0.818, σ ≈ $122, ≈2.9 $/√s, ≈27% annualised — correct.
- https://arxiv.org/html/2602.00133v1 — opened; 4 episodes, Bollinger $64.10 of $66.68 from KXBTCD, LLM −6.48%. Found.
- https://arxiv.org/html/2606.19517 — opened; supported, but "6–11 pts" mixes benchmarks (≈6 pts vs Binance options, ≈11 vs Deribit); p = 0.053 found.
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). Least competitive near Close-1 and on easy/consensus markets; no ensemble beats the market. Found.
- arXiv 2604.07355 (Prediction Arena) — opened abs and PDF. $10k, 57 days, Kalshi −16.0% to −30.8%, Polymarket −1.1%. Found.
- https://www.mdpi.com/2674-1032/5/3/67 — opened. Correction: headline effect is ~6.7 bp per 1-SD strike proximity; 14–20 bp applies only at high incentive (≥2.1 SD). 12 monthly events confirmed.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free.
- fee arithmetic: correct (C=100 at 0.15 → $0.90 → 0.90c; 1.75c at 0.50). Variance-compression ratios (0.82/0.88/0.93/0.97) and the 0.154 vs 0.124 probabilities re-derived correctly.
