---
id: WEATHER-006
title: CLI-vs-hourly gap — after the peak, is the bracket above the max hourly METAR underpriced? (measured; recommend shelve or fold into WEATHER-001)
family: weather
mandate: P4
author: researcher (Head of Research shift 2026-12-09)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
KXHIGH* settles on the CLI-site daily maximum (Kalshi rules: "according to The Weather Company";
the third-party data below say this equals the NWS Daily Climate Report value). That maximum comes
from the ASOS's internal running max of short averages. The numbers most people watch during the day
are snapshots: hourly METARs (0.1 °C), 5-minute reports (whole °C converted to °F) and apps built on
them. So the settled max is ≥ the max of the hourly readings, and in a 117 station-day sample it was
1°F or more higher on 52% of days (statistics below).

Falsifiable form: **in the window after the diurnal peak and before the 6-hour max group in the
00Z synoptic METAR is published, on city-days where the max hourly METAR (rounded °F) is the TOP
integer of a 2°F bracket, the next bracket up settles YES about 51% of the time (measured,
n = 57). If that bracket's YES ask is ≤ 0.40 in that window, buying it is +EV after fees. If the ask
is already about 0.45–0.55, there is no edge.**

My evidence so far points to the second outcome. The ladder already forecasts the CLI value rather
than the hourly max. The night-before ladder centre has a mean error of −0.01°F against the CLI and
−0.58°F against the hourly max. On the two Phoenix gap days I checked, the bracket that settled
YES traded at 0.99 before close. The intraday window itself is untested, because no city was in its
window while I was working. My recommendation is to shelve this idea, or to run it only as a no-cost
shadow measurement that feeds WEATHER-001's empirical fair.

## Mechanism (why the edge exists and who is on the other side)
- Physical gap. NWS LOX: the ASOS reads every minute and keeps a running 5-minute average as the
  current temperature. It also keeps the running highest/lowest value for each hour, each 6 hours
  and each calendar day internally. The hourly report has 0.1 °C precision. The 5-minute report has
  whole-°C precision, is converted to °F, and can be 1–2°F off. A peak between reports is tracked
  internally but not reported. IEM describes the official daily max/min differently: as
  2-minute averages of 2–5 s samples, in whole °F. The two NWS-side descriptions disagree on the
  averaging length, but both say the official max is computed internally and is not the hourly
  snapshot.
- °C→°F aliasing in the 5-minute feed (my arithmetic). Whole-°C values map to 50, 52, 54, 55, 57°F
  (10, 11, 12, 13, 14 °C). Values such as 51°F and 53°F never appear, and each displayed °F stands
  for a ~1.8°F-wide interval. App users who read 5-minute "52°F" cannot tell 51 from 53.
- Where the gap stops being private. The 6-hour max (and the 24-hour max) derived from the
  one-minute observations goes into the CLI. A brief spike can reach the CLI through the 6-hour max
  even when no hourly METAR showed it (wethr.net). IEM's CLI audit lists METAR 6-hour max/min, DSM,
  CLI and CF6 as the products behind the daily high. So the gap is hidden only from the peak until
  the next 6-hour group or DSM.
- Hypothesised counterparty: casual traders and stale resting orders who treat "the high so far"
  on an app or on hourly METARs as final. These are buyers of the hourly-max bracket and sellers of
  the bracket above. Why they would keep paying: the gap is invisible in every free real-time feed
  (IEM: no near-real-time source gives whole °F with official averaging).
- Why the counterparty may not exist (the measured case): weather is a heavily botted Kalshi
  category. The ladder's centre already sits on the CLI, not the hourly max (statistics below). The
  informed side reads the T-group tenths, the 5-minute whole-°C bounds and the 6-hour groups.

## Markets and data
- Kalshi series (read 2026-12-09 via the public connector): KXHIGHNY, KXHIGHCHI, KXHIGHLAX,
  KXHIGHDEN, KXHIGHTPHX (all with CLI ids CLINYC/CLIMDW/CLILAX/CLIDEN/CLIPHX in the rules, settlement
  source "The Weather Company", weather.com/kalshi). Also MIA, AUS, PHIL, DAL, HOU (series per
  WEATHER-001, not re-read today). Low-side analogue: KXLOWTNYC, KXLOWTAUS (and other KXLOWT*). For
  lows, the CLI min ≤ the hourly min, so the sign is mirrored. I found no low-side gap data.
  Bracket convention on every ladder seen today: 2°F brackets with an odd floor (B49.5 = 49–50).
- Data the engine could use (keyless):
  - api.weather.gov `/stations/{ICAO}/observations`: hourly METAR temperature with 0.1 °C; read
    `unitCode` per REVIEW-2026-12-01.
  - The raw METAR text, to parse the 6-hour max group in the 00Z/06Z/12Z/18Z reports. This is the
    signal that closes the window. I did not verify in this session that the endpoint returns the raw
    text.
  - Kalshi ladder quotes.
  - For offline calibration: the third-party CSV at predictionmarketspicks.com/api/public/weather-truth
    (official high, routine-METAR max and night-before market point per station-day; it starts
    2026-11-25). The bot should build its own archive, because the third-party file is short and
    unaudited. IEM's CLI JSON and ASOS archives are the better long-run source, but neither could be
    fetched in this session (permission prompts unanswered).
- Signal: for each city-day after the local peak (two falling hourly obs past the hourly-forecast
  maximum), take H = max of rounded-°F hourly METARs since 00:00 LST. If H is the top (even) integer
  of a bracket, the target is YES on the next bracket up. If H is the bottom (odd) integer, the
  measured crossing rate is 3% (2/60), so there is no trade, or the target is NO on the bracket above.
  Stop when the 6-hour max group or DSM is out.
- Clock: fast (2 min), from the local peak to the 00Z METAR. That is 19:00 EST and 18:00 CST, but only
  17:00 MST and 16:00 PST, so for Denver, Phoenix and LA the window is short or empty. Slow otherwise.

## Expected edge net of fees and spread, and capacity
Measured fair (n = 57 city-days with H at a bracket top, all 9 cities pooled): P(bracket above settles
YES) ≈ P(gap ≥ 1) = 0.51. With H at a bracket bottom (n = 60): P(crossing) = 0.033.

- Taker YES at ask 0.40, C = 100: fee ceil(0.07·100·0.40·0.60) = ceil(1.68) → $1.68 → 1.68c.
  Net ≈ 51 − 40 − 1.68 ≈ **+9.3c/contract**, if quotes like that exist.
- Taker YES at ask 0.50: fee ceil(0.07·100·0.5·0.5) = ceil(1.75) → $1.75 → 1.75c.
  Net ≈ 51 − 50 − 1.75 ≈ **−0.75c**. No edge.
- Breakeven ask ≈ 0.49. With a 6c margin for the small-sample error (the 95% CI on 0.51 at n = 57
  is about ±0.13), the trigger is ask ≤ 0.40.
- Maker: post a YES bid at 0.42. KXHIGH* charges no maker fee according to the 2026-07-07 schedule as
  checked in research/REVIEW-2026-12-01.md. I could NOT re-open the fee PDF this session (fetch
  blocked). KXLOWT* is not named in that review, so its maker fee is unverified. A fill at 0.42 nets
  ≈ +9c gross, but a resting bid during the window is adversely selected by anyone holding the
  5-minute bounds or the 6-hour group.
- Per-station heterogeneity matters more than the pooled number. Phoenix has a mean gap of +1.15°F
  and +2°F on 4/13 days, so P(cross) at a bracket top is higher. NYC has a mean of +0.23 and LA
  +0.38, so it is lower. Estimate per station from the bot's own archive.
- Capacity: thin. KXHIGHTPHX-26DEC09 touch sizes at 02:39Z were 13–324 contracts. At most
  $50/market and $150/city-day ladder (the same subject as WEATHER-001/002). Expect ≲ $1–3 per
  qualifying city-day even if the edge exists. Qualifying events are H at a bracket top (≈ half of
  days), inside a non-empty window (eastern/central cities only), with a stale quote. That is
  plausibly a few per week across 10 cities.

## Kill condition (pre-declared)
- Shadow first, no orders. For 30 calendar days from seating, or 60 qualifying city-day events,
  whichever comes first, log the bracket-above YES bid/ask at each fast tick from the peak to the
  00Z METAR, plus H, the T-group tenths, and the settled result.
- **Shelve** if the median ask at window start is ≥ 0.45, or if fewer than 15 events show an ask
  ≤ 0.40, or if the realised crossing rate on logged events is < 0.40 (the fair would be wrong).
- Live (only if the shadow passes): kill after 40 settled trades if the realised edge at fill vs
  outcome is < +3c/contract, or if net P&L < 0 after 21 days.

## Risks and failure modes
- Lesson "When a model's fair value disagreed with Kalshi, the model usually came to Kalshi's price":
  this is the most likely outcome. The ladder already prices the CLI (night-before bias −0.01°F vs
  CLI and −0.58°F vs hourly). A 0.40 ask on the bracket above may mean the informed side knows from
  the T-group tenths or the 5-minute bounds that this day will not cross.
- Lesson "A ladder is one SUBJECT": the bracket-above YES and WEATHER-001's running-max-bracket YES /
  dead-bracket NO are one bet on one city-day. They must share the $150 cap.
- **Overlap boundary with WEATHER-001.** WEATHER-001 already (a) floors at the running max M_F with a
  1°F buffer (NO on brackets wholly below M_F − 1) and (b) prices YES on the running-max bracket with
  an empirical distribution of (final − M_F). That distribution IS this gap. WEATHER-006 adds only
  the bracket-above YES leg, conditioned on H's parity and the window before the 6-hour group. The
  practical recommendation is to fold the parity-conditioned gap table into WEATHER-001's fair and
  not seat a separate bot.
- Settlement source: live rules say The Weather Company; the help centre and third parties say NWS CLI.
  The two settled Phoenix markets I checked matched the CLI values in the third-party data. Never
  self-settle: use Kalshi `result`.
- Small, short, third-party sample. 117 station-days over 13 late-autumn days. The larger 8,937-day
  study is also third-party and was not independently reproduced. Its seasonal split (winter ≈ +0.6°F,
  summer ≈ +0.8°F) means the edge, if any, is larger in summer.
- The window closes early in the west (00Z = 16:00 PST): the widest-gap city (PHX) has the shortest
  window.

## Live snapshot (Kalshi public connector)
- 02:29Z 2026-12-09, Dec-8 ladders (evening local, before close):
  - KXHIGHNY-26DEC08: B49.5 0.99 bid / no ask; all other markets ask 0.01.
  - KXHIGHCHI-26DEC08: B45.5 0.99 bid.
  - KXHIGHLAX-26DEC08: B68.5 0.99 bid.
  - KXHIGHDEN-26DEC08: B38.5 0.99 bid.
  - All four ladders were fully decided 4–6 h before close, which fits with the 00Z 6-hour max
    already being public by then.
- 02:37Z, lows still live:
  - KXLOWTNYC-26DEC08: B39.5 0.92/0.97, B37.5 0.03/0.07, T40 (">40") 0.01/0.05.
  - KXLOWTAUS-26DEC08: B32.5 0.99 bid, others ask 0.01.
- 02:38Z, settled gap days (result / last trade):
  - KXHIGHTPHX-26DEC07: B69.5 yes / 0.99; B67.5 no / 0.01. CLI 70 vs hourly max 68.
  - KXHIGHTPHX-26DEC06: B65.5 yes / 0.99; B63.5 no / 0.01. CLI 66 vs hourly max 64. The hourly-max
    bracket carried more lifetime volume (7,438 vs 5,578).
  - Both times, the market reached the CLI bracket before close.
  - KXHIGHDEN-26DEC05-B35.5 and -B33.5 returned HTTP 404, so the Denver gap day is not checked.
- 02:39Z, KXHIGHTPHX-26DEC09 (D-1 evening): B69.5 0.65/0.67, B67.5 0.31/0.32, B65.5 0.03/0.04,
  B71.5 0.01/0.02, T72 —/0.01, T65 —/0.01.

## Historical gap statistics (how computed)
- Source: the CSV at https://predictionmarketspicks.com/api/public/weather-truth?format=csv (312 rows,
  24 cities × 13 days, 2026-11-25..2026-12-07). WebFetch cannot return the raw file, so its
  summarizer listed official_high_f / polymarket_intl_hourly_max_f / market_point_f triples per city.
  Two independent extractions (gap-only lists and triples) agree row for row. I computed the
  statistics with a local Python script over the 9 Kalshi cities that have data (NY, CHI, PHX, LA,
  DEN, MIA, AUS, PHL, DAL; the HOU official highs are blank). n = 117 station-days.
- Gap = CLI high − hourly max:
  - Overall: mean +0.58°F; 0 on 47.9%, +1 on 46.2%, +2 on 6.0%, never negative.
  - Mean by station: PHX +1.15, DEN +0.77, MIA +0.62, AUS +0.62, PHL +0.54, DAL +0.54, CHI +0.38,
    LA +0.38, NYC +0.23.
- Crossing into a different 2°F bracket: 26.5% of days.
  - H at a bracket top: P(cross) = 0.51 (n = 57).
  - H at a bracket bottom: 0.033 (n = 60).
- Night-before Kalshi ladder point vs outcomes:
  - Mean (CLI − market) = +0.06°F (median 0, MAE 1.00).
  - Mean (hourly − market) = −0.52°F (median −1, MAE 1.15).
  - Excluding one Denver outlier (market point 51 vs CLI 61): −0.01 vs −0.58.
  - So the ladder forecasts the CLI, not the hourly max.
- The CSV's "hourly max" is the highest routine METAR under Polymarket's rounding, not
  api.weather.gov's 0.1 °C value rounded by us. Small rounding differences are possible.

## Sources (each opened by the author; the reviewer opens them again)
- [NWS Los Angeles: ASOS temperature](https://www.weather.gov/lox/asostemperature) — the ASOS reads every minute and keeps a running 5-minute average; it keeps the running high/low per hour, 6 hours and calendar day internally; hourly reports have 0.1 °C precision; 5-minute reports have whole-°C precision, are converted to °F and can be 1–2°F off; a high between 5-minute obs is tracked internally but not reported; daily values come at ~1 am in LST.
- [IEM News #1469 "Wagering on ASOS Temperatures" (2024-12-04, updated 2024-12-17)](https://www.mesonet.agron.iastate.edu/onsite/news.phtml?id=1469) — official daily max/min are 2-minute averages of 2–5 s samples in whole °F; integer-°F sources are the METAR 6-hourly summary, the DSM and the CLI/CF6; whole-°C sources create F→C→F rounding errors; the author knows of no near-real-time source with whole °F and official averaging; IEM 1-minute data are delayed 12–36 h.
- [IEM CLI audit](https://mesonet.agron.iastate.edu/nws/cli-audit/) — the daily high/low draws on raw METARs, METAR 6-hour max/min, DSM, CLI and CF6; high-frequency MADIS data are excluded because they are whole °C and not standard-averaged; the NWS day is local standard (1 AM–1 AM during DST).
- [wethr.net: market resolution](https://wethr.net/market-resolution) — the CLI draws on all station products, including 6-hour and 24-hour highs/lows derived from one-minute observations; a brief spike caught only in the 6-hour max can appear in the CLI with no hourly METAR showing it; the CLI is occasionally 1°F or more above Weather Underground. (It says Kalshi settles on the CLI, which conflicts with the live rules' TWC wording.)
- [PredictionMarketsPicks: Kalshi vs Polymarket weather settlement (2026-11-10)](https://predictionmarketspicks.com/articles/kalshi-polymarket-weather-settlement-same-thermometer) — 8,937 station-days at 24 Kalshi stations, Nov 2025–Nov 2026: CLI − routine-METAR max averaged +0.72°F, equal on 39.7%, +1 on 49.9%, +2 on 8.9%, +3 or more on 1.3%, lower on 0.2%; Phoenix +1.04 (2°F+ on 23.9%), Midway +0.54, Central Park +0.58; Dec–Feb ≈ +0.6°F, Jun–Aug ≈ +0.8°F. Third-party, not reproduced.
- [PredictionMarketsPicks: weather settlement truth](https://predictionmarketspicks.com/data/weather-settlement-truth) and [its CSV](https://predictionmarketspicks.com/api/public/weather-truth?format=csv) — columns day, city, station, official_high_f, polymarket_intl_hourly_max_f, report_minus_hourly_f, market_point_f, …; 312 rows, 2026-11-25..2026-12-07; the official high is Kalshi's settlement value; the hourly max is the highest routine METAR. These rows are the input to my 117-row statistics.
- [Kalshi KXHIGHNY-26DEC08 (public connector, 02:29Z)](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec08) — rules: CLINYC max "according to The Weather Company"; preliminary TWC readings may differ by rounding/conversion from the final value; close 06:00Z, expected expiration 20:00Z; quotes above. The same connector reads cover KXHIGHCHI/LAX/DEN-26DEC08, KXLOWTNYC/KXLOWTAUS-26DEC08, KXHIGHTPHX-26DEC06/07 (settled) and -26DEC09.
- research/REVIEW-2026-12-01.md (repo) — the fee-schedule PDF effective 2026-07-07 does not list KXHIGH* for maker fees; taker 0.07. I could not re-open https://kalshi.com/docs/kalshi-fee-schedule.pdf this session (fetch blocked), so this rests on the review.

## Review (source check, 2026-12-09)
**VERIFIED WITH CORRECTIONS. Status stays `open`. Recommend folding the gap table into WEATHER-001's fair value rather than seating a separate bot.**
- **Opened by the reviewer and confirmed:**
  - NWS LOX ASOS page: readings every minute, a running 5-minute average, internal hourly, 6-hour and daily extremes, hourly reports in 0.1°C, 5-minute reports in whole °C, and between-report peaks tracked but not published.
  - IEM news 1469: official max/min are 2-minute averages of 2–5 s samples in whole °F, from the 6-hour METAR, DSM and CLI/CF6. 1-minute data lag 12–36 h.
  - IEM cli-audit: built from METAR, the 6-hour max, DSM, CLI and CF6. It excludes MADIS high-frequency data (whole °C, not standard-averaged).
  - wethr.net: 6-hour and 24-hour highs come from one-minute observations. The CLI is occasionally 1°F or more above Weather Underground.
  - predictionmarketspicks article: 8,937 station-days. Mean +0.72°F; equal 39.7%, +1 49.9%, +2 8.9%, +3 or more 1.3%, lower 0.2%. Phoenix +1.04, Midway +0.54, Central Park +0.58. Winter about +0.6, summer about +0.8.
- **Corrections:**
  - (1) wethr.net says Kalshi settles on the CLI. The live rules name The Weather Company. The author flagged this, and it is unresolved.
  - (2) The author's own statistics (n = 117, and the 51% next-bracket-up rate at n = 57) come from the predictionmarketspicks CSV/API pages, read through a WebFetch summarizer. The reviewer did not re-open those data pages this shift. Treat the n = 57 figure as **unconfirmed** until the shadow log reproduces it.
- The author's own evidence (the ladder centres on the CLI; Phoenix gap brackets at 0.99 before close) argues against an edge. The reviewer agrees.

## Forward evidence, Dec 9 (PM P4, 2026-12-10; not a reviewer pass)
- Decided Dec 9 bucket vs the station's highest hourly METAR: +1..2°F in AUS, CHI, LAX and MIA; 0..1 in PHL; -1..0 in NY and DEN.
  The settled value was above every hourly report in 4/7 cities.
- The window was not always closed. With the hourly max at the top integer of its bracket, the next-up bracket (the eventual
  winner) traded at AUS B65.5 0.18/0.26 (19:27Z), LAX B76.5 0.20/0.22 (21:59Z) and CHI B47.5 0.50/0.56 (20:58Z) before going to
  0.99. MIA was already 0.89+ by 16:24Z. In NY and DEN the next-up bracket led at 0.56-0.75 around 17:55Z and then died.
- **Caveat:** the hourly max used is the end-of-day value. The obs feed is not archived per snapshot, so these prints may
  precede the trigger, which would be look-ahead. Pre-registered test and kill rule: `pods/P4/research/2026-12-10-dec09-close.md` §4.
  Status left `open`, unclaimed until the obs archive exists.

## Leak-free replay, Dec 9-10 (PM P4, 2026-12-11 16:45Z; not a reviewer pass)
- The per-snapshot obs archive exists: each `data` commit carries `cache/ext.json` (latest 36 reports). `pods/P4/research/w6_replay.py`
  uses only the ext.json at or before each frame. Note: `pods/P4/research/2026-12-11-w6-leakfree.md`.
- 12 settled city-days triggered (H at a bracket top, >= 15 LST): next-up settled YES 9/12, but at the first knowable frame 7 of the 9
  winners were already bid 0.99 and both NY losers were 0.02-0.03. Tradeable first prints: AUS Dec 9 0.54 (won), PHIL Dec 10 0.56 (lost).
  0 winning prints at ask <= 0.40.
- The Dec 9 cheap prints above (AUS 19:27Z, LAX 21:59Z) came 1-2 h BEFORE the trigger was knowable: look-ahead, as feared.
- Verdict so far: the gap is real but the ladder prices it before the hourly METAR shows it. Not a P4 bot; shelve at 40 city-days
  if still 0 qualifying prints.
