---
id: WEATHER-001
title: In-day running-max floor and late-afternoon cap — trade KXHIGH brackets the station observations have already decided
family: weather
mandate: P4
author: senior researcher (P4 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
The daily maximum can only go up during the climatological day. Once the settlement station has
reported a temperature M, every bracket whose upper edge is below M (minus a conversion buffer) is
dead. After the forecast diurnal peak has passed and temperatures are falling, the probability of
a further rise of ≥ 2°F is small. Kalshi KXHIGH ladders keep stale resting orders on dead or
nearly dead brackets for part of the afternoon. Buy NO on dead brackets and YES on the
running-max bracket when quotes lag the observations by more than fee + buffer.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: resting orders placed off the morning forecast and not cancelled; "it might still
  warm up" buyers of higher brackets late in the day. The ladder is six markets (two tails + four
  2°F brackets), so a single observed value kills one or two of them outright.
- Information is public and keyless (api.weather.gov station observations), but it arrives
  hourly, possibly ~20 min late, and needs the right station (the CLI site, e.g. Central Park not
  LaGuardia; Chicago Midway not O'Hare) and the right day window (local STANDARD time).
- In-play example: at 22:43Z on 2026-12-01 (15:43 MST), Phoenix KXHIGHTPHX-26DEC01-B81.5 was
  0.85/0.96 while other cities' decided brackets were already 0.99/0.01. Uncertainty resolves
  city by city as each reaches its peak.

## Markets and data
- Series (confirmed on 2026-12-01 via Kalshi public API) and CLI site named in the rules:
  KXHIGHNY (CLINYC), KXHIGHCHI (CLIMDW), KXHIGHMIA (CLIMIA), KXHIGHAUS (CLIAUS), KXHIGHLAX (CLILAX),
  KXHIGHDEN (CLIDEN), KXHIGHPHIL (CLIPHL), KXHIGHTPHX (CLIPHX), KXHIGHTDAL (CLIDFW),
  KXHIGHTHOU (CLIHOU). Observation station = ICAO of the CLI site (KNYC, KMDW, KMIA, KAUS, KLAX,
  KDEN, KPHL, KPHX, KDFW, KHOU). The ICAO mapping is my inference and must be checked against
  /stations/{id} and the CLI product header before use (CLIHOU is assumed to be Hobby, not IAH).
- Settlement (rules as of 2026-12-01): maximum temperature at the CLI station "according to The
  Weather Company" (weather.com/kalshi), whole °F. Kalshi's Nov-13-2026 filing for a sister product
  ranks TWC first and NWS second, date by date; a TWC value counts only once marked Final; the NWS
  day is the climatological day in local standard time. Material errors can delay expiry; no data
  means settlement at Kalshi's last fair price. The help-centre article still says daily highs
  settle on the NWS CLI, so the live rules text and the help centre disagree; always parse rules
  text from ctx. Settle on Kalshi's result.
- Day window: midnight–midnight LST (CLI). During DST that is 01:00–01:00 local daylight time.
  close_time observed: 06:00Z NY/PHL/MIA, 07:00Z CHI/AUS/DAL/HOU/PHX, 08:00Z DEN, 09:00Z LAX;
  expected_expiration 20:00Z the next day.
- Data: /stations/{ICAO}/observations (temperature in °C, 0.1 resolution; the bot keeps its own
  archive because only ~7 days are retained), /gridpoints/{wfo}/{x},{y}/forecast/hourly for the
  remaining hours; Kalshi yes/no bid/ask for all six markets.
- Clock: fast (2 min) from local 11:00 LST to close; slow otherwise.

## Expected edge net of fees and spread, and capacity
Dead-bracket NO: running max M_F = max over obs of round(°C·9/5+32). Treat a bracket as dead only if
its upper edge ≤ M_F − 2 (a 1°F buffer beyond rounding, because 0.1°C ≈ 0.18°F and TWC may convert
differently). Example: YES bid still 0.03 → buy NO at 0.97. Taker fee C = 100:
ceil(0.07·100·0.97·0.03) = ceil(0.2037) → $0.21 → 0.21c/contract. Net ≈ 3 − 0.21 = +2.79c per
contract if dead. Breakeven error rate: 2.79/97 ≈ 2.9% — the buffer must keep realised "dead"
failures far below that.
Running-max bracket YES late: after the hourly forecast peak plus two consecutive falling obs, buy
YES on the bracket containing M_F when ask ≤ fair − fee − 2c, with fair from the empirical
distribution of (final CLI max − M_F at that LST hour), estimated from the bot's archive (the YES
leg stays off until ≥ 30 city-days per city are archived; the dead-bracket NO leg needs no fit). Example: ask 0.85, fair 0.93: fee ceil(0.07·100·0.85·0.15) =
ceil(0.8925) → $0.90 → net ≈ 8 − 0.9 ≈ +7c/contract. This fair is empirical, not a model.
Capacity: per city-day, a few hundred contracts at most rest on stale levels. Sizing: worst case
≤ $50 per market (≈ 51 NO contracts at 0.97), ≤ $150 per city-day ladder (one subject). Ten cities
→ ≤ $1,500 at risk/day; expected ≈ $0.5–3 per city-day if stale orders are present.

## Kill condition (pre-declared)
- Any settled YES on a bracket the bot classified "dead" → halt and review buffer/station mapping.
- After 60 settled city-days with ≥ 1 trade: kill if realised edge at fill vs outcome < +1.5c per
  contract or net P&L < 0; also kill if, over 30 days, fewer than 15 city-days offer a qualifying
  quote (nothing to trade).

## Risks and failure modes
- Wrong station or wrong day window (LST vs local daylight time) is the main failure mode.
- TWC "Final" value vs NWS CLI vs hourly METAR: CLI max can exceed every hourly METAR value
  (between-hour peaks), which only helps the floor logic but makes the cap logic risky; the cap
  side uses only the empirical distribution, never "no further rise".
- Observations arrive late (third-party doc: up to ~20 min); the market may already have moved.
- Lesson "price-pattern takers were removed": the trigger is station data, not Kalshi prices.
- Lesson "books held to settlement must settle inside the evaluation window": expiry is ~20:00Z
  the next day; can be delayed by TWC/NWS errors per rules.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi KXHIGHNY-26DEC01 / -26DEC02, KXHIGHCHI-26DEC01 and 8 other cities' markets (Kalshi MCP get_market / get_event_odds, 2026-12-01 22:30–22:44Z)](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec01) — rules: CLI-site max "according to The Weather Company"; six-market ladder; close times; expected expiry 20:00Z next day; Phoenix B81.5 0.85/0.96 at 15:43 MST.
- [CFTC filing ptc11132652359 (Kalshi, 2026-11-13)](https://www.cftc.gov/filings/ptc/ptc11132652359.pdf) — TWC first, NWS second, date by date; TWC value counts once Final; NWS climatological day in LST; whole degrees.
- [CFTC filing rules09022622971 (weather template)](https://www.cftc.gov/filings/orgrules/rules09022622971.pdf) — Source Agencies TWC then NWS; first non-preliminary report governs; material errors can delay expiry.
- [Kalshi help: weather markets](https://help.kalshi.com/markets/popular-markets/weather-markets) — daily highs on final NWS CLI; LST window (1:00 AM–12:59 AM during DST); delays if CLI conflicts with METAR 6h/24h maxima.
- [Kalshi help article 13823837](https://help.kalshi.com/en/articles/13823837-weather-markets) — same text; TWC is for hourly markets there, conflicting with live rules.
- [NWS directive 10-1004 (climate services)](https://www.weather.gov/media/directives/010_pdfs/pd01010004curr.pdf) — CLI daily data are midnight-to-midnight LST; first issuance 12:30–5:00 a.m.; data preliminary until NCEI QC; WFOs correct errors.
- [NWS API documentation](https://www.weather.gov/documentation/services-web-API) — /stations/{id}/observations retained 7 days; User-Agent required.
- [NOAA API research notes (jablum/weather-mcp)](https://raw.githubusercontent.com/jablum/weather-mcp/HEAD/docs/NOAA_API_RESEARCH.md) — observations may be up to 20 min delayed; values carry unitCode wmoUnit:degC. Third-party.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — KXHIGH not in maker-fee list; taker 0.07.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- Kalshi KXHIGHNY-26DEC02, KXHIGHCHI-26DEC02, KXHIGHLAX-26DEC01, KXHIGHTPHX-26DEC01 (public MCP) — rules name CLINYC / CLIMDW / CLILAX / CLIPHX "according to The Weather Company"; six-market ladders; close 06:00Z NY, 07:00Z CHI/PHX, 09:00Z LAX; expected expiration 20:00Z next day; PHX B81.5 0.84/0.95 at 22:56Z (≈0.85/0.96 at 22:43Z). Found. Other six cities not re-pulled.
- https://www.cftc.gov/filings/ptc/ptc11132652359.pdf — opened; Nov 13 2026; TWC then NWS, date by date; Final; LST climatological day; whole degrees. Found.
- https://www.cftc.gov/filings/orgrules/rules09022622971.pdf — opened; TWC then NWS; first non-preliminary governs; material-error delay; last fair price. Found (filing date not stated in the document).
- https://help.kalshi.com/markets/popular-markets/weather-markets and https://help.kalshi.com/en/articles/13823837-weather-markets — opened; daily highs on the final NWS climate report; LST window; METAR-conflict delays; TWC only for hourly markets. Found. The conflict with the live rules is real.
- https://www.weather.gov/media/directives/010_pdfs/pd01010004curr.pdf — opened; midnight-to-midnight LST; first issuance 12:30–5:00 a.m.; preliminary until NCEI QC; WFOs correct. Found.
- https://www.weather.gov/documentation/services-web-API — opened; 7-day observation retention; User-Agent required. Found.
- https://raw.githubusercontent.com/jablum/weather-mcp/HEAD/docs/NOAA_API_RESEARCH.md — opened; up to 20 min delay found. Minor correction: temperature unitCode may be wmoUnit:degC OR degF, so the bot must read unitCode.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; KXHIGH not listed. Found.
- fee arithmetic: correct (0.97 NO → 0.21c; 0.85 YES → 0.90c; ≈51 contracts).
