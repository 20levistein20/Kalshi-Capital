---
id: WEATHER-004
title: NWS grid-update lag — react within one fast tick to a ≥ 2°F change in the station gridpoint max, hold to settlement (shadow-first, with a market-σ calibration gate)
family: weather
mandate: P4
author: senior researcher (P4 seeding)
status: killed
claimed_by: null
created: 2026-12-01
---

## Hypothesis
NWS forecast offices publish updated grids several times a day; the gridpoint endpoint exposes
the update time (Last-Modified / updateTime) and supports If-Modified-Since. When an update moves
the station's settlement-day max by ≥ 2°F, Kalshi ladders re-price with a lag. A third-party study
of NYC markets reports 73% of contracts moving > 1c within an hour of an NWS update, with a
10–30 minute lag window. Polling the grid every fast tick and buying the bracket the update favours
— held to settlement, so only one fee is paid — captures part of that move.

## Mechanism (why the edge exists and who is on the other side)
- Slow information diffusion: most participants check apps or the forecast page manually. The
  counterparty is resting quotes priced on the previous grid.
- Here the market comes TO the NWS number; we do not claim NWS is right, only that the ladder
  follows it with delay. This is a timing edge, not a fair-value contest.
- Calibration warning (from the 2026-12-01 snapshot): the NY Dec-2 ladder at D-1 evening implied
  σ ≈ 1.1–1.5°F, whereas a third-party NYC study reports day-1 GFS-MOS RMSE ≈ 3.3°F (MAE 2.4°F).
  A naive "NWS mean ± MOS σ" pricer would call every tail cheap and fight the market — exactly the
  lesson already paid for. This idea uses the market's own σ (fitted from the ladder) and moves only
  the centre by the forecast change.

## Markets and data
- All ten KXHIGH series (see WEATHER-001), settlement-day ladders from 10 AM D-1 until the
  local afternoon peak on D0.
- /gridpoints/{wfo}/{x},{y} for the CLI-site gridpoint with If-Modified-Since (a 304 is cheap);
  compute station max over the 00–24 LST window from the hourly `temperature` layer and
  maxTemperature (07–19 LST); Kalshi ladder quotes and prints.
- Fair after update: shift the ladder-implied distribution (centre μ_mkt, width σ_mkt fitted from
  mids before the update) by β·Δforecast, β estimated in the shadow (β = 1 means the market fully
  adopts NWS changes).
- Clock: fast (2 min) for the polling and the decision. Engine note: ctx.ext must refresh the
  weather.gov grid on the fast tick (conditional GET), not only on the slow tick.

## Expected edge net of fees and spread, and capacity
Example: σ_mkt = 1.5°F, centre 49.5; the update moves the station max +2°F, β = 0.7 → new centre
50.9. Bracket 50–51 (continuous 49.5–51.5): before = Φ(1.33) − Φ(0) = 0.408; after =
Φ(0.40) − Φ(−0.93) = 0.655 − 0.176 = 0.479. Bracket 52–53 (51.5–53.5): before = 0.087; after =
Φ(1.73) − Φ(0.40) = 0.958 − 0.655 = 0.303. Buy 52–53 at a stale ask of 0.10, C = 100: fee
ceil(0.07·100·0.10·0.90) = ceil(0.63) → $0.63 → 0.63c. Net ≈ 30 − 10 − 0.6 ≈ +19c/contract if
β = 0.7 holds and the quote is still stale. The third-party study puts typical post-update moves at
1–3c, which is below the ≈ 1.5–1.75c taker fee at mid prices. So the trade fires only on large
updates (|Δ| ≥ 2°F) and stale quotes ≥ fee + 3c through the shifted fair.
Capacity: touch sizes on centre brackets were tens of contracts (NY Dec-2: 1.26 at 0.50, 35 at
0.49), tails hundreds. Sizing ≤ $50 per market, ≤ $150 per city-day ladder. Expected frequency of
≥ 2°F updates: unmeasured.

## Kill condition (pre-declared)
- Shadow 30 days: log every grid update with |Δ station max| ≥ 2°F, the ladder centre at
  t+2, +10, +30, +60 min, and the settled bracket. Shelve if the median share of the eventual
  60-min ladder move completed by the first fast tick after Last-Modified is ≥ 70% (no lag left
  for us), or if β's 90% interval includes 0.
- Live: kill after 50 settled trades if realised edge at fill vs outcome < +2c/contract, or net
  P&L < 0 after 30 days.

## Risks and failure modes
- Lesson "model fair disagreed, model came to Kalshi's price": mitigated by keeping σ_mkt and β
  from data; never trade the level of NWS vs market, only the change.
- Forecast flip-flops: an update can be reversed in the next issuance; holding to settlement
  takes that risk. β < 1 partly prices it.
- The engine refresh cadence for weather.gov may be the binding latency; if ctx.ext refreshes
  only every 30 min, this idea is dead on arrival.
- The third-party study has internal inconsistencies (its bins sum to 9,536 events vs a stated
  1,506). Treat its numbers as priors only.
- Lesson "a ladder is one SUBJECT": the post-update trade is one bet per city-day.

## Sources (each opened by the author; the reviewer opens them again)
- [OddsReference: Kalshi weather model research](https://oddsreference.pages.dev/predictions/research/kalshi-weather-model) — NYC day-1 GFS MOS MAE 2.42°F / RMSE 3.27°F (n=6,854); day-2 RMSE 3.57°F; post-update: 73% of contracts move > 1c within an hour, lag 10–30 min, typical move 1–3c; tail selling ROI 0.62% taker / 6.22% maker. Third-party, internally inconsistent.
- [weather-gov API: gridpoints](https://weather-gov.github.io/api/gridpoints) — Last-Modified header, If-Modified-Since → 304, updateTime property; ISO-8601 validTime intervals.
- [NWS API documentation](https://www.weather.gov/documentation/services-web-API) — User-Agent required; unpublished rate limits; retry after ~5 s.
- [Kalshi KXHIGHNY-26DEC02 ladder (Kalshi MCP, 2026-12-01 22:30Z)](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec01) — quotes used for σ_mkt ≈ 1.1–1.5°F; touch sizes.
- [MDL AMS 2017 NBM verification](https://www.weather.gov/media/mdl/AMS2017-NBMVerification.pdf) — NBM v2 skill comparable to NDFD; verified at 1,319 METAR stations; no numeric MaxT MAE in the text.
- [Ruth et al. 2009 (MDL)](https://www.weather.gov/media/mdl/Ruth2009ThePerformance_rev.pdf) — day-2 MOS now about as accurate as day-1 MOS was 10–15 years earlier; numbers only in figures.
- [NBM user webinar 2026-04-15](https://www.weather.gov/media/wrn/calendar/NBMUserWebinar4-15-26.pdf) — NBM v5.0 (21 Apr 2026) derives deterministic values from the distribution; max-temp probabilities in parallel products.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker 0.07; maker 0 for KXHIGH.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://oddsreference.pages.dev/predictions/research/kalshi-weather-model — opened; MAE 2.42 / RMSE 3.27 (n 6,854); day-2 3.57; 73% move >1c in 1h; 10–30 min lag; 1–3c; ROI 0.62% / 6.22%; bins sum to 9,536 vs 1,506 stated. All found, including the inconsistency.
- https://weather-gov.github.io/api/gridpoints — opened; Last-Modified, 304, updateTime. Found.
- https://www.weather.gov/documentation/services-web-API — opened; User-Agent; rate limit not public; retry typically within 5 s. Found.
- Kalshi KXHIGHNY-26DEC02 (public MCP) — 50–51 bid size 6 / ask 75, 48–49 ask 16 at 22:56Z. Consistent with "tens of contracts".
- https://www.weather.gov/media/mdl/AMS2017-NBMVerification.pdf — opened; "comparable to NDFD"; 1,319 METAR stations; no numeric MaxT MAE. Found.
- https://www.weather.gov/media/mdl/Ruth2009ThePerformance_rev.pdf — opened; day-2 ≈ day-1 of 10–15 years ago; results mostly in figures. Found.
- https://www.weather.gov/media/wrn/calendar/NBMUserWebinar4-15-26.pdf — opened; v5.0 on 21 Apr 2026; deterministic from distribution; PROB MAX TEMP. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened. Found.
- fee arithmetic: correct (0.10, C=100 → $0.63). Normal-shift probabilities (0.408 → 0.479; 0.087 → 0.303) re-derived correctly.

## Killed by the P4 PM (2026-12-13 17:20Z): archive test, pre-declared β kill fires
- `pods/P4/research/w4_lag_replay.py`, `2026-12-13-w4-lag.md` (output in `w4_lag_replay.out.txt`), leak-free on the archived nws_/snaps.
- 9 updates with |Δ station-day max| ≥ 2°F (6 city-days, Dec 9-11). The ladder centre moved +0.01°F at the first visible frame and +0.07°F at +60 min (no-update noise p90 0.28°F).
  β (F_prev → +60 min) = +0.015, 90% cluster bootstrap [−0.001, +0.035]: includes 0, so the kill condition fires. Every window's upper end ≤ 0.083 vs the 0.7 the trade needs. |Δ| ≥ 1°F: β −0.001.
- The ladder did not lead NWS either (+0.05°F in the hour before). NWS updates moved toward the ladder about as often as away.
- Engine facts: nws_ is fetched on the slow tick only (median 30.6 min); updateTime → content held by the engine median 35 min. Snap frames are 30 min apart, so a 10-30 min lag cannot be timed; but there is no move to time.
- "Tradable" stale asks at β 0.7 (+0.07/ct on 21 settled) are an NWS-level bet, which the pod rule says is not edge; they fade to +0.008 on |Δ| ≥ 1°F. Reopen only if a ≥ 2°F update is followed within 60 min by a ladder move > 0.28°F (script re-runs on new frames).
