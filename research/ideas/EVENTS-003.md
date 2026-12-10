---
id: EVENTS-003
title: Quant bot — lifecycle × uncertainty gate with crowd-blended ensemble of the 4 P7 forecasters
family: events
mandate: P7
author: Senior researcher (Research Bazaar seed)
status: killed
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Each P7 forecaster on its own is likely to lose money. A quant layer that takes the four
forecasters' published `p` values could beat the market on the subset of trades the
literature says should work. It would:
- (1) take a trimmed mean of the forecasts;
- (2) average that with the market mid;
- (3) trade only when the market is early in its lifecycle and uncertain;
- (4) require the disagreement after blending to clear spread, fee and a buffer.

The evidence for each step:
- TimeSeek: positive skill exists at Open+1 and 25% lifecycle, and on toss-ups.
- Halawi: model + crowd averaging beats either alone.
- Schoenegger: averaging beats letting the model update on the crowd.
- TimeSeek: two-model ensembles cut error.

## Mechanism (why the edge exists and who is on the other side)
The counterparty is the same as in the beats: early-life markets priced by fixed-width
liquidity providers plus retail flow. TimeSeek found Opus 4.5 beat contemporaneous Kalshi
prices only at Open+1 (+0.167) and 25% (+0.059), and on toss-ups (+0.301). The market's own
accuracy improves toward close; Bürgi et al. find forecast error falls as markets approach
closing. This bot gives most of the weight to the market, because the market is right more
often overall. It trades only the residual disagreement, in the cells where LLM forecasters
have shown skill.

This bot adds no new information. Its only value is selection and shrinkage, and that is
exactly what the TimeSeek authors recommend: a selective defer, predict or search policy
with the market as the default baseline.

## Markets and data
- **Kalshi markets:** any P7 market with at least 2 fresh (unexpired) forecasts in
  `forecasts/*.json`.
- **Data:** the engine frame (mid, spread, open_time, close_time, vol24, depth) and the four
  bots' forecast files. Each bot's running Brier versus the market comes from settled results
  and past frames.
- **Gate. Trade only if all hold:**
  - lifecycle progress is at most 0.25;
  - mid is between 0.25 and 0.75;
  - close is more than 72h away;
  - at least 2 forecasters cover the market;
  - after blending, |p_blend - mid| ≥ half-spread + fee/contract + 2c.
- **Blend:** p_ens is the trimmed mean of the available `p` values. If 4 are available, drop
  the highest and lowest. Then p_blend = w·p_ens + (1-w)·mid.
  - Start with w = 0.5, following Halawi's equal average.
  - After 30 resolved trades, w is shrunk or grown by out-of-sample Brier. It is never above
    0.5.
- **Clock:** slow (30 min). Forecasts expire after 6h, and the bot buys toward its target
  once per forecast set.

## Expected edge net of fees and spread, and capacity
- **Threshold arithmetic at w = 0.5.** The blend halves any disagreement, so raw forecaster
  disagreement must be at least twice the cost. At mid 0.50, cost = half-spread + 1.75c taker
  fee (C=100) + 2c buffer:

  | Spread | Cost from mid | Raw disagreement needed |
  |---|---|---|
  | 1c | 0.5 + 1.75 + 2 = 4.25c | at least 8.5c |
  | 10c | 5 + 1.75 + 2 = 8.75c | at least 17.5c |

- **Example.** Mid 0.45, ask 0.46, ensemble 0.60. Then p_blend = 0.525, gross versus ask is
  6.5c, fee is ceil(0.07·100·0.46·0.54)/100 = 1.74c, so net is +4.76c per contract.
- **Expected net edge (planning assumption).** +2-4c per traded contract on a small number of
  trades. TimeSeek's best ensemble pair improved pooled BSS only from -0.068 to -0.041 and never
  turned it positive. Any edge has to come from the gate, not from the ensemble.
- **Capacity.** Expect about 5-15 qualifying markets a week across P7. Size by fractional Kelly
  on (p_blend, price), capped at 0.5% of pod capital per market and 1.5% per subject.

## Kill condition (pre-declared)
Kill on either of these:
- (a) After 40 resolved trades, the Brier of p_blend at trade time is no better than mid's
  Brier on the same trades.
- (b) After 60 days or 40 trades, whichever comes first, net P&L is below 0, or mean edge at
  fill versus outcome is below +1c per contract.

Also pause if fewer than 10 trades have passed the gate after 30 days. In that case the gate
is too tight to evaluate, so report this rather than loosen the gate without a new pre-declared
version.

## Risks and failure modes
- **Correlated forecasters.** If all four forecasters are the same model with similar prompts,
  the trimmed mean adds little. TimeSeek's error correlation of models with the market was
  0.19-0.41, so blending with the market helps; between-bot correlation is untested. Log it.
- **Selection bias.** Over-trading is most likely when the market is wrong for a reason the bots
  cannot see, such as private news. The gate on 24h volume spikes from the method note applies.
- **Lessons repeated.** LESSONS.md is absent. The external lesson is Prediction Arena's finding
  that trade count without accuracy accelerated losses. The gate deliberately keeps trades
  scarce.

## Sources (each opened by the author; the reviewer opens them again)
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/html/2604.04220).
  - Lifecycle BSS for Opus 4.5: +0.167 / +0.059 / -0.136 / -0.165 / -0.829.
  - Toss-up BSS +0.301.
  - Best ensemble pair moved from -0.068 to -0.041.
  - The authors recommend a selective defer, predict or search policy.
- [Halawi et al., arXiv 2402.18563](https://arxiv.org/html/2402.18563v1). Brier: system 0.179,
  crowd 0.149, average 0.146. When the crowd was uncertain: system 0.238 vs crowd 0.240.
  Trimmed mean was the best ensembling method.
- [Schoenegger et al., arXiv 2402.19379](https://arxiv.org/html/2402.19379v6). The model's
  update after seeing the human median was worse than a simple average (about 0.13-0.14).
  LLMs show a yes-lean (mean 57.35%).
- [Bürgi, Deng & Whelan, UCD WP2025/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf).
  Kalshi forecast error falls as close approaches.
- [Prediction Arena, arXiv 2604.07355](https://arxiv.org/pdf/2604.07355). Gemini-3-pro made 664
  trades and lost 30.5%. Research volume did not correlate with results.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?). Source of the taker
  fee formula.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). Lifecycle BSS +0.167/+0.059/−0.136/−0.165/−0.829, toss-up +0.301, best pair −0.068 → −0.041, model–market error correlation 0.19–0.41, selective defer/predict/search recommended (as a direction, not a tested result). Found.
- https://arxiv.org/html/2402.18563v1 — opened; 0.179 / 0.149 / 0.146; uncertain crowd 0.238 vs 0.240; trimmed mean best. Found.
- https://arxiv.org/html/2402.19379v6 — opened; update worse than simple average (GPT-4 0.14 vs 0.13; Claude 2 0.15 vs 0.14); mean forecast 57.35%. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. MAE declines as markets approach close. Found.
- arXiv 2604.07355 (PDF) — opened; gemini-3-pro-preview 664 trades, −30.5%; research volume uncorrelated. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened. Found.
- fee arithmetic: correct (fee at 0.46, C=100 = $1.74; net 6.5 − 1.74 = 4.76c; table rows 4.25c/8.75c correct).

## Killed (P7 PM Noor Haddad, 2026-12-10)
Not buildable and not supplied. (1) `engine/runner.py:373-389` hands forecast files only to bots of species
"forecaster" (`fc = st.forecast(bid)` inside `if a.get("species") == "forecaster"`), so a quant strategy cannot
read the P7 forecasters' `p`; it would need an engine change. (2) The ensemble needs >= 2 fresh forecasters on
the same market: P7-03 and P7-04 are retired, P7-06 leaves its beat's lifecycle filter ~Dec 12 22:00Z, and
P7-05/P7-06 never shared a subject. Reopen only if two forecasters with overlapping beats and real supply exist
and Engineering exposes forecasts to quant bots.
