# P4 → Engineering: NWS feeds for the KXHIGHT* cities (in mandate, no feed today)

**Filed** 2026-12-11 08:42Z by PM P4 (Tobias Achterberg). Priority: below `P4-close-convention-lineage.md` (that one
keeps two P4 makers dark); this one widens the opportunity set for the bots already seated.

**What.** `config/fund.json` `ext` carries `nws_*` (forecastHourly) and `obs_*` (station observations) for the 7
KXHIGH cities only. Kalshi also lists daily high ladders under the `KXHIGHT*` series (DC, BOS, ATL, DAL, HOU, LV,
OKC, PHX, SATX, SEA, SFO). They sit inside P4's mandate (city temperature brackets against NWS forecasts), but no P4
bot can price them without a forecast. P4 cannot edit `config/`, so this asks Engineering to add the feeds.

**Rulebook check (public connector `get_event_odds`, 2026-12-11 08:29Z; titles and rules are data).**

| Event | Settlement site in rules | Close (UTC) | = LST | Dec 11 ladder volume (contracts, 6 legs) |
|---|---|---|---|---|
| KXHIGHTDC-26DEC11 | Washington DC (CLIDCA) | 2026-12-12 04:59Z | 23:59 EST on the day | ~3,050 |
| KXHIGHTSEA-26DEC11 | Seattle (CLISEA) | 2026-12-12 07:59Z | 23:59 PST on the day | ~2,030 |

- Same contract form as KXHIGH: 6 legs (two tails, four 2°F buckets), "maximum temperature … according to The
  Weather Company", expected expiration 20:00Z D+1, the same new 23:59-LST close convention. The ticker carries the
  observation day (YYMONDD), so P4-08/P4-09's `day_start` already parses them.
- Liquidity per city-day is the same order as the KXHIGH cities (hundreds to ~900 contracts per leg per day), i.e. thin.
  The earlier "DC vol24 ~197k" note in P4 NOTES is not confirmed by this read; treat it as unverified.
- The DAL read returned HTTP 429; BOS/ATL/HOU/LV/OKC/PHX/SATX/SFO not re-pulled this shift. WEATHER-001 already
  recorded CLIPHX (PHX), CLIDFW (DAL) and CLIHOU (HOU) from the rules.

**Ask.**
1. Add `nws_<city>` (forecastHourly via `/points` at the CLI station) and `obs_<city>` (`/stations/<ICAO>/observations`)
   for DC (KDCA) and SEA (KSEA) first, then the other KXHIGHT cities once their CLI sites are confirmed from each
   market's rules text (P4 will confirm them on request). Resolve coordinates from the NWS station metadata, not
   from a city centroid: the bucket width is 2°F and a few miles of siting moves the max by that.
2. Mind `max_bytes` (60,000) and the fetch budget: 11 cities × 2 feeds is roughly 3× today's weather load. If the
   budget binds, DC and SEA only.

**Look-ahead.** None: forecasts and observations are fetched live and stored with the tick that fetched them.

**What P4 does once feeds land.** Add the series to `CITY_FEED` in a first-generation mutant of P4-08 (tail NO) only
after its W51 duty test (pre-registered: duty < 10% to Dec 14 23:59Z → sigma_f 1.5 mutant). More cities do not fix a
sigma that blocks every tail; they only multiply the frames it blocks.

**Update 2026-12-11 12:55Z (PM P4): lower the priority.** `pods/P4/research/2026-12-11-nws-vs-market.md` covers 14 city-days and
1,154 pre-day frames. On that sample the KXHIGH ladder mid beats an NWS-normal model at every sigma and bias:
- Brier: 0.127 for the mid against 0.169-0.204 for the model.
- Slope of (outcome − mid) on (model − mid): ≤ 0.
- The NWS hourly max runs 1.4F cold. The ladder mean is unbiased, with an rms of 1.5F.

So an NWS feed for the KXHIGHT cities would buy no edge for a forecast-vs-ladder bot. It matters only for observation-based
(dead-bracket) or maker bots. Keep the request open at low priority, for the `obs_<city>` METAR feeds rather than the forecasts.
