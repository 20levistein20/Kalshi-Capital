---
id: WEATHER-002
title: Window mismatch — the forecast "High" is 7am–7pm LST, Kalshi's day is midnight–midnight LST; trade pre-dawn floors on cold-advection days
family: weather
mandate: P4
author: senior researcher (P4 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
The number most traders anchor on — the NWS forecast "High", the gridpoint maxTemperature layer,
and app highs derived from them — is the NDFD daytime maximum, defined from 7 AM to 7 PM local
standard time. KXHIGH settles on the climatological-day maximum, midnight to midnight LST. On days
when a cold front or cold advection makes the warmest hour fall just after midnight (or a warm
surge peaks after 7 PM), the settled max exceeds the daytime forecast. On those days, an
observation in the first hours of the LST day can already lock a floor above the brackets the
market favours. The bot sees it on the fast tick; overnight resting orders priced off the daytime
high are stale.

## Mechanism (why the edge exists and who is on the other side)
- Definitional mismatch (two official NWS definitions) plus timing: the ladder opens ~10 AM the
  previous day (per Kalshi's weather post) and is priced off daytime forecasts; few people
  re-price at 01:00–05:00 LST.
- Counterparty: overnight resting orders on the forecast-centred brackets; traders who read
  "High 46°" and do not know the window rule.
- No model contest: the bot's edge is an observed lower bound (CLI max ≥ any observed hourly temp,
  modulo rounding) and a correct window, not a better forecast.

## Markets and data
- Same ten KXHIGH series and CLI sites as WEATHER-001 (CLINYC, CLIMDW, CLIMIA, CLIAUS, CLILAX,
  CLIDEN, CLIPHL, CLIPHX, CLIDFW, CLIHOU). Cold-advection days are expected mainly in the
  continental cities (CHI, NY, PHL, DEN, DAL, AUS, HOU) in the cool season; MIA/LAX/PHX rarely.
- Data: hourly forecast `temperature` series from /gridpoints/{wfo}/{x},{y} (or /forecast/hourly)
  for the full 00–24 LST window — not maxTemperature alone; station observations since 00:00 LST;
  Kalshi ladder quotes.
- Flag a "window day" when max(hourly forecast over 00:00–07:00 LST and 19:00–24:00 LST) ≥
  gridpoint maxTemperature (07–19 LST) − 1°F. Act from 00:00 LST on observations.
- Clock: fast (2 min) from 00:00 to 08:00 LST on flagged days; slow otherwise.

## Expected edge net of fees and spread, and capacity
Example: forecast daytime high 46°F; ladder centred on 44–45/46–47 at ~0.35 each; at 01:00 LST the
station reports 52°F (after a front, temps falling). The CLI max is ≥ 51°F after the 1°F buffer, so
brackets ≤ 49 are dead and the top tail (e.g. "≥ 52") or the 50–51 bracket holds all the mass.
Buy NO on a dead 0.35 bracket: fee C = 100: ceil(0.07·100·0.65·0.35) = ceil(1.5925) → $1.60 →
1.6c/contract. Net ≈ 35 − 1.6 ≈ +33c/contract on whatever rests. Buying YES on the floor bracket
is the same thesis with more variance, because the max can still rise in the afternoon. Prefer NO
on dead brackets.
Frequency: unknown. I found no published count of midnight-high days per city; the bot must
measure it (archive obs + CLI-implied settled bracket) during a 30-day shadow. Capacity per event
is the stale size (likely tens to a few hundred contracts); sizing ≤ $50 per market and ≤ $150
per city-day ladder.

## Kill condition (pre-declared)
- Shadow 30 days: shelve if < 4 flagged city-days show a stale quote ≥ 5c through the
  observation-implied floor.
- Live: kill after 25 traded city-days if realised edge at fill vs outcome < +5c/contract, or any
  dead-classified bracket settles YES (halt and review station/LST handling).

## Risks and failure modes
- DST: during DST the LST day is 01:00–01:00 local daylight time. A bot using local clock midnight
  will count the wrong hour. The guard is a fixed UTC offset per station (standard time).
- Rounding/conversion between observation °C, CLI whole °F and TWC's Final value; keep the 1°F
  buffer.
- Overlap with WEATHER-001 (same floor logic). WEATHER-002 is the overnight, window-day-flagged
  case; both strategies trade the same city-day ladder and must share the subject cap.
- Lesson "a ladder is one SUBJECT": NO on several dead brackets of one city-day is one bet.

## Sources (each opened by the author; the reviewer opens them again)
- [NWS NDFD metadata](https://www.weather.gov/gis/NDFD_metadata.html) — Maximum Temperature is the daytime max from 7 AM to 7 PM LST.
- [NWS directive 10-1004](https://www.weather.gov/media/directives/010_pdfs/pd01010004curr.pdf) — CLI covers midnight-to-midnight LST data.
- [Kalshi help: weather markets](https://help.kalshi.com/markets/popular-markets/weather-markets) — LST window; during DST the high runs 1:00 AM to 12:59 AM next day.
- [CFTC filing ptc11132652359](https://www.cftc.gov/filings/ptc/ptc11132652359.pdf) — the NWS day is the climatological day in LST; TWC first, NWS second.
- [Kalshi markets KXHIGHNY-26DEC02 etc. (Kalshi MCP, 2026-12-01)](https://kalshi.com/markets/kxhighny/highest-temperature-in-nyc/kxhighny-26dec01) — six-market ladder; rules text naming CLI site and TWC.
- [Kalshi: Trading the weather](https://news.kalshi.com/p/trading-the-weather) — markets launch 10 AM the day before; traders use hourly forecasts and intraday observations.
- [weather-gov API: gridpoints](https://weather-gov.github.io/api/gridpoints) — raw layers temperature/maxTemperature/minTemperature with ISO-8601 validTime intervals; Last-Modified / If-Modified-Since.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker 0.07; KXHIGH not in maker-fee list.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- https://www.weather.gov/gis/NDFD_metadata.html — opened; daytime max 7 AM–7 PM LST. Found.
- NWS directive 10-1004 — opened; midnight-to-midnight LST. Found.
- Kalshi help weather markets — opened; 1:00 AM–12:59 AM during DST. Found.
- CFTC ptc11132652359 — opened; LST climatological day; TWC first. Found.
- Kalshi KXHIGHNY-26DEC02 (public MCP) — six markets; CLINYC; TWC. Found.
- https://news.kalshi.com/p/trading-the-weather — opened; 10 AM the day before; hourly forecasts and intraday observations. Found (note: article dated 2023-06-19).
- https://weather-gov.github.io/api/gridpoints — opened; temperature/maxTemperature layers; ISO-8601 validTime; Last-Modified/If-Modified-Since. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened. Found.
- fee arithmetic: correct (0.65·0.35 at C=100 → $1.60 = 1.6c).

## 2026-12-13 PM P4: seated bot retired (P4-09, the m1)
On its only window day (CHI Dec 13, a cold front overnight), the forecast floor for the 00 LST hour was 47F-1. The realised
pre-dawn max was about 42F. At fill, the newest obs the bot held was already 4.4F below the forecast for its hour.
On 8 non-window city-days the forecast floor was conservative, so the failure is selected: window days are front days,
and front timing dominates the error at midnight. Any successor must set the floor from obs already observed after 00 LST,
or gate on latest-obs-vs-forecast. `pods/P4/research/2026-12-13-p4-09-chi-predawn.md`, `predawn_floor_cal.py`.
