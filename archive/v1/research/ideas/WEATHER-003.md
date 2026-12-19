---
id: WEATHER-003
title: Station-vs-city forecast gap — when the CLI-site gridpoint and the city-centre gridpoint disagree by ≥ 2°F, test which one the ladder follows
family: weather
mandate: P4
author: senior researcher (P4 seeding)
status: open
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Each KXHIGH market settles on one CLI site: Central Park (CLINYC), Chicago Midway (CLIMDW), LAX
airport (CLILAX), Denver (CLIDEN), Houston (CLIHOU), Dallas–Fort Worth (CLIDFW), and so on. Kalshi's
rules point traders at AccuWeather and Google Weather only as guides. Casual traders use the
"city" forecast from apps, which is generally for the city centre or a different airport. On days
when the NWS gridpoint forecast at the CLI site differs from the gridpoint at the city centre by
≥ 2°F (sea breeze at LAX, lake effect at Midway, airport-vs-downtown in Denver/Houston/Dallas), the
ladder may be priced off the wrong location. If the ladder's centre tracks the city-centre forecast
more than the station forecast on those days, buy the brackets the station forecast favours.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: retail traders using a "Los Angeles" or "Chicago" app forecast, not the
  settlement station. Kalshi's own rules warn that sources differ; its weather primer names the
  stations, which shows that station choice is a known trap.
- The bet is about which input the market uses, measured from Kalshi's own prices against two
  NWS numbers. It does not claim our forecast beats the market's.

## Markets and data
- KXHIGHNY, KXHIGHCHI, KXHIGHLAX, KXHIGHDEN, KXHIGHTHOU, KXHIGHTDAL, KXHIGHAUS, KXHIGHPHIL,
  KXHIGHMIA, KXHIGHTPHX (CLI site from each market's rules text in ctx).
- Two gridpoints per city via /points/{lat},{lon}: (1) the CLI station's coordinates (from
  /stations/{ICAO}); (2) the city-centre coordinates. Use each one's maxTemperature (07–19 LST)
  and the hourly temperature max over 00–24 LST (see WEATHER-002).
- Market centre: ladder mean from bracket mids (normalised to sum 1), computed at fixed lead times
  (D-1 18:00 LST, D0 08:00 LST).
- Clock: slow (30 min). Forecast grids update a few times a day; no need for speed.

## Expected edge net of fees and spread, and capacity
Statistic (shadow): on gap days (|station − city| ≥ 2°F), regress the market centre on the two
forecasts. Weight w on the city forecast. If w ≥ 0.4 with the settled max following the station
(w_settle ≤ 0.2), the market is biased by ≈ w·gap toward the city value.
Edge example (illustrative, not measured): gap 3°F, w = 0.5 → market centre 1.5°F off. With the
bracket width 2°F and a market σ near 1.2–1.5°F (implied by the NY Dec-2 ladder below), the
station-side neighbour bracket is underpriced by roughly 10–20c. Buy it at ask 0.25 with C = 100:
fee ceil(0.07·100·0.25·0.75) = ceil(1.3125) → $1.32 → 1.32c; spread paid ≈ 1–3c (the Dec-2 NY
centre brackets were 0.46/0.49 and 0.48/0.50). Net ≈ 10 − 1.3 − 2 ≈ +6.7c/contract IF w is
confirmed. If w ≈ 0, there is no trade.
Capacity: centre-bracket depth on the NY Dec-2 snapshot was 1–50 contracts at the touch with ~1–1.5k
24h volume; NY Dec-1 traded ~29k contracts on one bracket by evening. Sizing ≤ $50 per market and
≤ $150 per city-day ladder. Expect a few gap days per city per month (unmeasured).

## Kill condition (pre-declared)
- Shadow 45 days across all cities: shelve if fewer than 20 gap days, or if w's 90% interval
  includes 0.
- Live: kill after 40 traded city-days if realised edge at fill vs outcome < +3c/contract, or net
  P&L < 0 after 30 days.

## Risks and failure modes
- Lesson "model fair disagreed, model came to Kalshi's price": the market may already use the
  station (sharp traders certainly do); the shadow regression is the gate.
- NWS gridpoints are 2.5 km boxes. A station near a coast or lake can be poorly represented, so
  the station gridpoint may itself be biased. Track the station-gridpoint error vs settled values
  per city.
- Station identity: the ICAO for each CLI id is inferred (e.g. CLIHOU → KHOU Hobby). Verify on the
  CLI product header before the shadow starts.
- Lesson "a ladder is one SUBJECT": all six markets of a city-day are one bet.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi markets KXHIGH* 2026-12-01 (Kalshi MCP get_market for NY, CHI, LAX, MIA, DEN, AUS, PHIL, PHX, DAL, HOU)](https://kalshi.com/markets/kxhighlax/highest-temperature-in-los-angeles/kxhighlax-26dec01) — CLI ids CLINYC, CLIMDW, CLILAX, CLIMIA, CLIDEN, CLIAUS, CLIPHL, CLIPHX, CLIDFW, CLIHOU; rules say apps like AccuWeather/Google "may help guide" but TWC is final.
- [Kalshi KXHIGHNY-26DEC02 ladder (Kalshi MCP get_event_odds, 2026-12-01 22:30Z)](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec01) — <48 0.02/0.03; 48–49 0.48/0.50; 50–51 0.46/0.49; 52–53 0.03/0.04; 54–55 0.01/0.02; ≥56 0.00/0.01; implies σ ≈ 1.1–1.5°F around ~49.5°F.
- [Kalshi: Trading the weather](https://news.kalshi.com/p/trading-the-weather) — names Central Park, Midway, Miami Intl, Austin-Bergstrom as settlement stations; six brackets.
- [NWS API documentation](https://www.weather.gov/documentation/services-web-API) — /points returns forecast and forecastGridData URLs; cache /points, recheck occasionally.
- [weather-gov API: gridpoints](https://weather-gov.github.io/api/gridpoints) — raw maxTemperature layer; ISO-8601 validTime; 2.5 km grid noted in FAQ.
- [weather-gov API FAQ](https://weather-gov.github.io/api/general-faqs) — forecasts are on a 2.5 km grid; cache /points results.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker 0.07; KXHIGH maker multiplier 0 (not listed).

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXHIGHLAX-26DEC01, NY, CHI, PHX (public MCP) — CLI ids CLILAX/CLINYC/CLIMDW/CLIPHX; rules say AccuWeather/Google "may help guide" and TWC is final. Found. Other six cities not re-pulled.
- Kalshi KXHIGHNY-26DEC02 ladder (22:56Z) — <48 0.02/0.03; 48–49 0.47/0.48; 50–51 0.47/0.50; 52–53 0.03/0.04; 54–55 0.01/0.02; ≥56 —/0.01. Consistent with the 22:30Z snapshot.
- https://news.kalshi.com/p/trading-the-weather — opened; Central Park, Midway, Miami Intl, Austin-Bergstrom; six brackets. Found (dated 2023).
- https://www.weather.gov/documentation/services-web-API — opened; cache /points but recheck. Found.
- https://weather-gov.github.io/api/gridpoints — opened; 2.5 km grid. Found.
- https://weather-gov.github.io/api/general-faqs — opened; 2.5 km grid; cache /points. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened. Found.
- fee arithmetic: correct (0.25, C=100 → $1.32).
