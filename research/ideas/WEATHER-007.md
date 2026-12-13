---
id: WEATHER-007
title: Ladder width vs guidance spread — on high-spread (NBM XND ≥ 3°F) city-days, is the KXHIGH ladder too narrow, so the modal bracket is overpriced? (shadow-only; recommend shelving unless the Kalshi-only PIT test shows it)
family: weather
mandate: P4
author: researcher (Head of Research shift 2026-12-09)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
At the D-1 evening read (about 19:00–21:30 local), the KXHIGH ladder prices a distribution that fits a
discretised normal to within 1c per bracket. Its implied σ is usually 0.9–1.4°F, and the modal
2°F bracket trades at 0.50–0.68 (live snapshot below). The pooled RMSE of the market's own mean at that
anchor is 2.21°F (Crosier 2026, 7,590 city-days). Day-to-day guidance spread varies a lot: MDL's
spread-skill work reports that spread variability doubled once spread was tied to expected error. So
the hypothesis is that the ladder's σ moves too little with the regime. On days when the National Blend
of Models max-temperature standard deviation (`XND` in the NBS/NBE text bulletins) at the CLI station is
≥ 3.0°F, the ladder σ is below 0.6 × XND, and the modal bracket is overpriced by ≥ 5c against its
realised hit rate. The trade buys NO on the modal bracket of flagged ladders only. On quiet days
(XND ≤ 1.5°F) there is no trade.
**Prior evidence is mixed, and the one direct test I could run goes against the idea (see Live snapshot
B). I recommend a Kalshi-only shadow test first and shelving unless it passes.**

## Mechanism (why the edge exists and who is on the other side)
- **Counterparty 1 (retail anchoring).** Traders read one deterministic number ("High 51°") from an app
  and buy the bracket that contains it. Kalshi's own rules text sends them to "AccuWeather or Google
  Weather". That flow lands on the modal bracket whatever the day's uncertainty, and it costs most on
  frontal or regime days, when the deterministic number is least reliable.
- **Counterparty 2 (parametric quoting).** Six of the seven Dec-9 ladders fit a discretised normal with
  RMSE ≤ 0.8c per bracket, and four of five Dec-2 evening ladders did too. That points to quoters running
  a Gaussian, and if their σ is a city or season constant rather than the day's ensemble spread, the
  ladder is too narrow on high-spread days and too wide on quiet ones.
- **Why they would keep paying.** One missed modal bracket looks like bad luck. Overconfidence only shows
  up in a calibration curve conditioned on the day's spread, and nobody on the other side keeps one.
- **Not a better-mean claim.** We keep the market's μ (Crosier finds it beats the NBM mean by about 10%
  in RMSE) and borrow only the guidance's spread, as a conditioning variable.
- **Honest counter-mechanism.** Ladders already change width: DEN 2.1–2.5°F, PHX 2.5°F and AUS 2.1°F
  against about 1.1°F elsewhere. And Crosier finds the market's advantage over the NBM is *largest* on
  high-NBM-error days from Nov to Jun (10–16%). The market is sharpest on exactly the days this idea needs
  it to be wrong.

## Markets and data
- **Kalshi series.** The seven core ladders read live are KXHIGHNY, KXHIGHCHI, KXHIGHDEN, KXHIGHPHIL,
  KXHIGHAUS, KXHIGHMIA and KXHIGHTDAL. The Dec-2 back-check added KXHIGHLAX, KXHIGHTATL, KXHIGHTBOS,
  KXHIGHTDC, KXHIGHTLV, KXHIGHTPHX, KXHIGHTSAN, KXHIGHTSATX, KXHIGHTSEA and KXHIGHTSFO.
  - Each event has six mutually exclusive markets (two tails and four 2°F `B` brackets). Read
    `strike_type` and floor/cap from the API.
  - Settlement source in the rules is "The Weather Company" (weather.com/kalshi), at the CLI site.
- **Fees.** All KXHIGH* series are `fee_type: quadratic` with multiplier 1.0, so there is no maker fee.
  Source: the engine's own `GET /series` cache (`data/cache/kalshi_series.json`, ts 2026-12-09 01:36Z,
  read-only), which agrees with research/REVIEW-2026-12-01.md. I could not reopen the fee PDF this
  session because WebFetch was blocked.
- **Kalshi data (engine).** Quotes for every bracket of each target ladder at a fixed anchor of 19:00
  local on D-1. Engine snapshots already hold them (`data/snaps/*`, about 30-min cadence). Settled
  `result` per bracket.
- **Keyless guidance (engine; none of it was reachable from this session).**
  1. **NBM station text bulletins** on NOMADS:
     `https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/blend.YYYYMMDD/HH/text/blend_nbstx.tHHz`
     (NBS) and `blend_nbetx` (NBE).
     - Fields: `TXN` (max/min) and `XND` (standard deviation of max/min, °F). NBP's `TXNSD` is the QMD
       standard deviation.
     - Each file is about 28 MB and covers every station, so fetch once per cycle on the slow clock, cut
       out the 10 or more CLI ICAOs, and archive.
     - This path pattern comes from a directory listing I opened (Feb-2026 files). The live path and
       today's files are unverified.
  2. **Fallback: Open-Meteo ensemble API** (`ensemble-api.open-meteo.com/v1/ensemble`).
     - Members: GFS 0.25° (31) and ECMWF IFS (51). Daily `temperature_2m_max`. Keyless for
       non-commercial use only.
     - Ensemble spread is under-dispersed raw, so calibrate it before use.
- **Clock: slow (30 min).** Decisions happen once per city-day at the D-1 19:00-local anchor, and the
  NBM updates hourly. No speed edge is claimed.

## Live snapshot
### A. Live ladders, 2026-12-09 (all events KXHIGH*-26DEC09)
Read with Kalshi `get_event_odds`. This is D-1 evening local, about 22–29 h before close.

| City-day (event) | UTC read | Bid/ask by bracket, low→high | Ladder μ (°F) | Ladder σ fit (°F) | Moment SD | Modal bracket, mid | Guidance μ / σ |
|---|---|---|---|---|---|---|---|
| KXHIGHNY-26DEC09 | 02:29:34Z | ≤47 –/.01; 48–49 .09/.10; 50–51 .58/.59; 52–53 .32/.33; 54–55 .01/.02; ≥56 –/.01 | 51.0 | 1.16 | 1.47 | B50.5, 0.585 | not retrieved* |
| KXHIGHCHI-26DEC09 | 02:29:38Z | ≤44 .01/.02; 45–46 .17/.18; 47–48 .67/.68; 49–50 .14/.15; 51–52 –/.01; ≥53 –/.01 | 47.4 | 1.03 | 1.44 | B47.5, 0.675 | not retrieved* |
| KXHIGHDEN-26DEC09 | 02:29:38Z | ≤42 –/.01; 43–44 .01/.02; 45–46 .27/.30; 47–48 .51/.53; 49–50 .13/.16; ≥51 –/.01 | 47.1 | 1.32 | 1.57 | B47.5, 0.52 | not retrieved* |
| KXHIGHPHIL-26DEC09 | 02:29:38Z | ≤47 –/.01; 48–49 .01/.02; 50–51 .13/.16; 52–53 .63/.65; 54–55 .22/.25; ≥56 –/.01 | 52.7 | 1.13 | 1.49 | B52.5, 0.64 | not retrieved* |
| KXHIGHAUS-26DEC09 | 02:29:43Z | ≤60 –/.01; 61–62 .01/.02; 63–64 .04/.06; 65–66 .21/.22; 67–68 .34/.36; ≥69 .32/.33 | 67.6 | 2.09 | 2.24 | B67.5, 0.35 | not retrieved* |
| KXHIGHMIA-26DEC09 | 02:29:43Z | ≤80 –/.01; 81–82 .01/.02; 83–84 .36/.38; 85–86 .57/.60; 87–88 .04/.05; ≥89 –/.01 | 84.8 | 1.02 | 1.38 | B85.5, 0.585 | not retrieved* |
| KXHIGHTDAL-26DEC09 | 02:29:43Z | ≤59 –/.01; 60–61 .01/.02; 62–63 .10/.14; 64–65 .57/.62; 66–67 .23/.24; ≥68 –/.01 | 64.8 | 1.12 | 1.50 | B64.5, 0.595 | not retrieved* |

\* **Guidance column.** I could not retrieve city-day guidance. The NOMADS NBM text directory, the MDL
NBM text viewer, weather.gov and the Open-Meteo ensemble API were all refused in this session: the shell
proxy returned 403, and WebFetch blocked the built URLs. I therefore **cannot say** whether any of these
city-days is high-spread. The only reference σ I have is pooled, not city-day: market RMSE 2.21°F and
NBM RMSE 2.45°F at the 19:00-local D-1 anchor (Crosier, 7 cities, 2022–Aug 2026, all seasons). Against
that reference, six of seven ladders price σ at about 1.0–1.3°F, roughly half the pooled error of their
own mean.

**How the columns were computed.**
- Normalised mids: mid = (bid+ask)/2, with a missing bid taken as 0, then divided by the sum of mids
  (0.96–1.045).
- Fitted (μ, σ) minimise the squared error between the normalised mids and a normal with the ±0.5
  continuity correction:
  - bracket {a, b}: Φ((b+0.5−μ)/σ) − Φ((a−0.5−μ)/σ);
  - lower tail ≤ a: Φ((a+0.5−μ)/σ);
  - upper tail ≥ a: 1 − Φ((a−0.5−μ)/σ).
  - The grid was 0.02°F in μ and 0.01°F in σ. The fit RMSE was ≤ 0.8c per bracket for all seven.
- Moment SD: the SD of bracket centres (tails placed 1°F beyond their edge) plus 0.25 for spread inside
  a bracket. The 1c tick floor on the tails inflates it.

### B. Back-check on settled ladders, Dec-2 city-days (n = 15)
- **Quotes.** From the engine snapshot `data/snaps/2026-12-02/0445.json.gz` (read-only), taken at
  04:45:07Z on 2026-12-02. That is 20:45 PST to 23:45 EST on D-1.
- **Outcomes.** Read with Kalshi `get_market` between 02:38:57Z and 02:39:34Z on 2026-12-09.

| City | Ladder μ | σ fit | Winning bracket | Market prob. of winner | z of winner centre |
|---|---|---|---|---|---|
| CHI | 55.1 | 0.94 | B55.5 | 0.65 | +0.43 |
| DEN | 55.1 | 2.12 | B54.5 | 0.36 | −0.28 |
| LAX | 68.5 | 1.34 | B69.5 | 0.43 | +0.75 |
| MIA | 85.1 | 1.16 | B84.5 | 0.54 | −0.56 |
| NY | 49.6 | 1.14 | B48.5 | 0.41 | −1.01 |
| ATL | 64.3 | 1.18 | B63.5 | 0.49 | −0.72 |
| BOS | 45.3 | 1.14 | B46.5 | 0.41 | +1.01 |
| DAL | 73.3 | 1.26 | B73.5 | 0.56 | +0.16 |
| DC | 54.7 | 0.96 | B54.5 | 0.67 | −0.26 |
| LV | 60.2 | 1.58 | B62.5 | 0.17 | +1.46 |
| PHX | 65.4 | 2.50 | B68.5 | 0.15 | +1.22 |
| SAN | 68.7 | 0.94 | B70.5 | 0.20 | +1.86 |
| SATX | 76.4 | 1.38 | B75.5 | 0.43 | −0.65 |
| SEA | 48.7 | 1.10 | B49.5 | 0.52 | +0.68 |
| SFO | 64.0 | 1.08 | B64.5 | 0.59 | +0.42 |

- **Modal bracket.** It won 10 of 15 times. The sum of the modal brackets' normalised mids was 7.68, so
  the market expected 7.7 wins. The modal bracket was *under*-priced on this day.
- **Width.** Mean z² was 0.80, against about 1.2 expected if calibrated (1 + 0.25/σ²). The ladder was if
  anything slightly *too wide*.
- **Six-bracket Brier.**

  | Forecast | Brier |
  |---|---|
  | Market | 0.521 |
  | Fitted normal | 0.517 |
  | σ × 1.25 | 0.545 |
  | σ × 1.5 | 0.582 |
  | σ × 2 | 0.659 |

  Widening the ladder made every score worse. Log score showed the same.
- **Caveat.** This is one date with 15 correlated outcomes, and I do not know whether it was a
  high-spread day. It is weak evidence, but it is the only direct evidence, and it points against the
  hypothesis.

## Expected edge net of fees and spread, and capacity
Fee: taker ceil(0.07·C·P·(1−P)); maker 0 on KXHIGH* (`fee_type` quadratic).

- **If the hypothesis is true (illustrative).**
  - Setup: on a flagged day the modal bracket has mid 0.60 (YES 0.59/0.61) and a true hit rate of 0.45.
  - Taker (buy NO at 0.41, C = 100): fee = ceil(0.07·100·0.41·0.59) = ceil(1.693) = $1.70, which is
    1.7c per contract. EV = 0.55 − 0.41 − 0.017 = **+12.3c per contract**.
  - Maker (rest a NO bid at 0.40): fee 0, so EV = +15c per contract before adverse selection.
  - Break-even for the taker: true modal hit rate ≤ 1 − 0.41 − 0.017 = 0.573. The market must overprice
    the modal bracket by ≥ 2.7c against its mid, which covers half the spread plus the fee.
- **What the only direct evidence implies (Dec 2, n = 15).**
  - Modal mids averaged 0.512. The average taker NO cost was about 0.50 plus a 1.75c fee.
  - NO won 5 of 15 times (0.333), so EV ≈ 0.333 − 0.50 − 0.0175 ≈ **−18c per contract**.
  - The trade would have lost on that date.
- **Pooled prior.**
  - Crosier's pooled market RMSE of 2.21°F against a typical ladder σ of about 1.1°F would imply a modal
    hit rate of about 0.35. Six of the seven Dec-9 modal mids were 0.52–0.68 (AUS's wide ladder was
    0.35).
  - But heavy-tailed errors reconcile the two. A mix of 85% days at σ 1.2 and 15% at σ 4.5 has an RMSE
    of about 2.06 and a modal hit rate of about 0.53 (0.85·0.595 + 0.15·0.176).
  - So any edge sits only in the high-spread minority of days, which is why the trade is conditioned on
    XND. Unconditional, I expect no edge.
- **Capacity: small.**
  - Modal-bracket YES-bid depth on Dec 9 was 1 contract (DAL), 12 (PHIL, MIA), 27 (DEN), 36 (NY) and
    69.5 (CHI). The NO a taker can lift is that depth.
  - The modal brackets' 24h volumes were about 0.5–3.4k contracts.
  - Realistic size is 20–100 contracts per flagged ladder: about $10–40 at risk, and $50–200 at risk per
    day across 3–5 flagged ladders.
  - The FUND cap is worst-case loss ≤ 0.5% of pod capital per market (≤ $500), so it does not bind.
    Liquidity does.

## Kill condition (pre-declared)
- **Gate 0: Kalshi-only PIT. No new data feed; start now on engine snapshots.**
  - Data: for every KXHIGH city-day from 2026-12-10, take the 19:00-local D-1 ladder (μ, σ fit and the
    six normalised mids) and the settled bracket.
  - Size: 300 city-days, or 2027-01-15, whichever comes later.
  - Compute the realised modal hit rate minus the mean modal mid, for all city-days and for the top
    tercile of σ_mkt and of |Δμ_mkt| from the open to the evening anchor.
  - **Shelve** if the overall gap is ≥ −2c and the gap in the top tercile is ≥ −3c (the ladder is not
    overconfident), or if mean z² ≤ 1.3.
- **Gate 1: NBM-conditioned shadow (only if Gate 0 fails to shelve).**
  - The engine must archive NBS `XND` and `TXN` for the CLI ICAOs. If it cannot within 14 days of
    approval, shelve.
  - Sample: 100 flagged city-days (XND ≥ 3.0°F at the cycle before the 19:00-local anchor) over ≥ 15
    distinct dates, or 2027-03-31, whichever comes first.
  - The shadow forecaster publishes six-bracket probabilities from N(μ_mkt, max(σ_mkt, 0.8·XND)).
  - **Kill** if any of these holds:
    - (a) the six-bracket Brier on flagged days is not lower than the market's (normalised mids), by a
      paired bootstrap with one-sided p < 0.10;
    - (b) the regression slope of σ_mkt on XND is ≥ 0.8, meaning the ladder already tracks the guidance;
    - (c) NBM itself is mis-calibrated, i.e. the mean of ((T_obs − TXN)/XND)² falls outside 0.7–1.4.
- **Live (if seated).**
  - Kill after 60 settled trades if the realised edge at fill against outcome is < +2c per contract, or
    if net P&L < 0 after 30 days.
  - The fund's rule also applies: after 30 resolved forecasts, retire the bot if its Brier does not beat
    the market's.

## Risks and failure modes
- **LESSONS: "When a model's fair value disagreed with Kalshi, the model usually came to Kalshi's price."**
  This is a width contest against the market. The only direct test (Dec 2) went the market's way.
  Crosier shows the market beats every public product, more so on high-error winter days. The most
  likely outcome is that this repeats KA-008's lesson, which is why the idea is shadow-gated and
  Kalshi-only first.
- **Prediction Arena: LLM agents lost 16–31%, mostly on weather.** Nothing here relies on an LLM's own
  forecast. It does rely on NBM spread being informative, which is untested (Gate 1(c)).
- **Conflicts with seated ideas.**
  - Buying NO on the modal bracket is economically long the shoulders, the opposite of LONGSHOT-001
    (short 3–12c buckets). If both ran they would partly net, so the CIO must treat a city-day ladder
    as one subject across pods.
  - It also bears on WEATHER-004, which prices off σ_mkt: if Gate 0 finds σ_mkt too narrow on
    high-spread days, WEATHER-004's fair is biased too.
- **Heavy tails, not width.** Pooled RMSE can be large while the ladder is right on 85% of days. Selling
  the mode then earns nothing on quiet days and depends on rare busts: high variance, few trades.
- **Settlement-source noise.** TWC rounding vs the CLI can flip a 2°F bracket, as WEATHER-001 warns.
  That noise widens the true outcome distribution and is not forecast error.
- **Data feasibility.** The NBM files are about 28 MB per cycle, and the NOMADS path and the XND field
  have not been fetched live. Open-Meteo is non-commercial only (the fund is paper, but confirm the
  terms) and its raw ensembles are under-dispersed.
- **Correlation.** One weather system moves several cities. Count dates, not city-days, when judging
  significance.

## Sources (each opened by the author; the reviewer opens them again)
- [Crosier 2026, "Prediction Markets Beat the Weather Forecast on Tomorrow's High Temperature", arXiv 2609.23969](https://arxiv.org/pdf/2609.23969)
  - Data: Kalshi next-day high markets in 7 cities, 7,590 city-days (Jan 2022 to Aug 12 2026).
  - Method: market mean taken from bracket mids.
  - Pooled RMSE: market 2.44 / 2.21 / 1.88°F against NBM 2.70 / 2.45 / 2.12°F at the opening hour, 19:00
    local D-1, and the final bulletin. The market is about 10% better than the best public product.
  - From Nov to Jun, when the NBM's preceding-day error is ≥ 3°F, the market beats it by 10–16%. From Jul
    to Oct the margin is 1–4%. Each extra degree of NBM error adds about 6 points of advantage (R² 0.22).
  - The NBM's error in Miami is 1.6°F against 2.6–3.5°F elsewhere.
  - The paper does not test the width or calibration of the implied distribution.
- [Kagan & Baiocchi, Kalshi Research calibration working paper (Aug 2026, rev. Oct 2026)](https://kalshi.com/research/kalshi-research-calibration.pdf)
  - Climate category, 112,242 resolved markets. Brier is 0.112 at 1 day before close and 0.013 at 1 hour.
  - Climate "lead-market accuracy" (the share of events whose most-favoured outcome wins; n = 12,936
    events) is 47.9% at 1-Day and 63.6% at 12-Hr. Horizons are measured from market close.
  - The paper gives no average lead-market price and no Climate price-bucket table. "Climate" also
    includes other weather products, so this cannot be read as KXHIGH modal-bracket overpricing.
- [Veenhuis 2012, MDL: EKDMOS "second moment" spread-skill](https://www.weather.gov/media/mdl/Veenhuis2012SecondMoment.pdf)
  - Ties ensemble spread to expected error with a linear spread-skill relation (about 100 cases per bin;
    4 bins), using cool-season data (Oct 1 to Mar 31) at 2,303 stations.
  - With spread-skill, spread variability increased at 92% of stations and on average "doubled". This is
    the basis for treating guidance σ as varying day to day.
  - Numbers are given for 2-m temperature at 102 h, not for MaxT specifically.
- [NBM v4.3 Text Bulletin Card (MDL VLab)](https://vlab.noaa.gov/web/mdl/nbm-textcard-v4.3)
  - Bulletins: NBH 1–25 h; NBS 6–72 h at 3-hourly steps; NBE 24–192 h; NBX; NBP 24–228 h.
  - `TXN` is the 18-hour max/min temperature. Max is reported at 00Z, valid 12Z to 06Z.
  - `XND` (NBS/NBE/NBX) is the "standard deviation of maximum or minimum temperature, degrees F".
  - In NBP, `TXNSD` is the QMD standard deviation. QMD covers CONUS and Alaska only.
- [SCN 26-24 Updated: NBM v5.0](https://www.weather.gov/media/notification/pdf_2026/scn26-24_Updated_NBM_V5.0_aac.pdf)
  - Implementation on or about 30 Apr 2026 at 13Z.
  - Daily max/min temperature now represents the mean of the quantile-mapping (QM) distribution, and the
    standard deviation values are derived from the QM solution space.
  - NBH/NBS/NBE/NBX/NBP continue on SBN/NOAAPORT. File names are blend_nbstx, blend_nbetx and so on.
- [NOMADS NBM text directory (example cycle 2026-02-19 07Z)](https://nomads.ncep.noaa.gov/pub/data/nccf/com/blend/prod/blend.20260219/07/text)
  - Shows the files blend_nbstx.t07z (28M), blend_nbetx (21M), blend_nbptx (33M), blend_nbhtx (27M) and
    blend_nbxtx (19M).
  - This is the path pattern and file size used in Markets and data. Today's directory was not reachable.
- [Open-Meteo Ensemble API docs](https://open-meteo.com/en/docs/ensemble-api)
  - Endpoint /v1/ensemble on ensemble-api.open-meteo.com. GFS ensemble 0.25° has 31 members; ECMWF IFS
    0.25° has 51.
  - Daily `temperature_2m_max` is available. An apikey is required only for commercial use.
- [MDL TPB 05-05, GFS MOS temperature guidance](https://www.weather.gov/media/mdl/mdltpb05-05.pdf)
  - Max/min verified for the 2003 warm season and the 2003–04 cool season at 330 stations.
  - MOS improves on climatology by about 1.0°F in the cool season against 0.5°F in the warm season at
    day 8. Cool-season temperatures are more variable around climatology.
  - It gives no numeric day-1 MaxT MAE by season (figures only). **I found no source this session with a
    numeric winter-vs-summer day-1 MaxT error, so that premise of the direction is unverified.**
- **Kalshi public read tools (2026-12-09).** `get_event_odds` for the seven 26DEC09 events listed in
  Live snapshot A (02:29:34–02:29:43Z), and `get_market` for the Dec-2 brackets in Live snapshot B
  (02:38:57–02:39:34Z). The rules text names CLI sites and "The Weather Company".
- **Engine data (read-only, not edited).**
  - `data/cache/kalshi_series.json` (ts 2026-12-09 01:36Z): every KXHIGH* series has `f: quadratic`,
    `m: 1.0`, so there is no maker fee.
  - `data/snaps/2026-12-02/0445.json.gz`: Dec-2 ladder quotes at 04:45:07Z.

## Review (source check, 2026-12-09)
**VERIFIED WITH CORRECTIONS. Status stays `open`. Gate 0 only (free, from engine snapshots); do not build the NBM feed unless Gate 0 passes.**
- **Opened by the reviewer and confirmed:**
  - Crosier (arXiv 2609.23969, 2026-09-20): 7,590 city-days in 7 cities. RMSE market vs NBM: 2.44 vs 2.70, 2.21 vs 2.45 and 1.88 vs 2.12. Nov–Jun, when NBM error is 3°F or more, the market is better by 10–16%; Jul–Oct by 1–4%. It does not test width.
  - Kalshi calibration paper: Climate covers 112,242 markets. Brier 0.112 at 1 day and 0.013 at 1 hour. Lead-market accuracy is 47.9% at 1 day and 63.6% at 12 hours, over 12,936 events.
  - The NBM v4.3 text card: XND is the max/min standard deviation in °F, in NBS/NBE/NBX. NBS covers 6–72 h, NBE 24–192 h. TXNSD is in NBP.
  - NWS SCN 26-24: NBM v5.0 from about 2026-04-30 13Z. Max/min is the mean of the QM distribution, with the standard deviation from QM. The text bulletins continue.
  - Veenhuis 2012: 2,303 stations, cool season. Spread variability increased at 92% of stations and roughly doubled.
- **Correction:** Veenhuis ties the 102-hour 2-m temperature figure to a single-station example (BWI). The page does not state the variable and lead for the station-wide 92% and "doubled" figures. It says other elements were similar.
- **Not re-opened this shift:** the NOMADS directory listing, the Open-Meteo ensemble docs and MDL TPB 05-05. Feed availability must be checked before Gate 1.
- **Reviewer note:** the Dec-2 back-check (the modal bracket won 10 of 15; Brier worsened as the ladder was widened) and Crosier both point the other way. This repeats the lesson that "the model came to Kalshi's price". If Gate 0 ever passes, the conflict with seated LONGSHOT-001 needs cross-pod subject handling.

## Gate 0 interim read (PM P4, 2026-12-13 20:50Z — NOT the decision)
`pods/P4/research/w7_gate0.py` (re-run weekly; it applies the shelve rule mechanically and prints INTERIM until n ≥ 300 and
2027-01-15). 24 core-KXHIGH city-days over 4 dates (Dec 2, 9, 10, 11; all outcomes Kalshi-final), D-1 19:00 LST anchor:
modal won 15/24 vs mean mid 0.542, gap +8.3c (date-clustered 90% CI +1.5c..+17.6c); top tercile σ +4.4c (n 8), |Δμ| +3.7c
(n 5); mean z² 1.053 (expected 1.18); market Brier 0.507 beats every widened normal. The shelve condition holds on every
branch, so there is no sign the ladder is overconfident. The declared window (Dec 10 onward) alone gives +0.8c on n 14.
KXHIGHT* ladders are never complete in the snapshots, so they are excluded. Note: `pods/P4/research/2026-12-13-w7-gate0-interim.md`.
