---
id: WEATHER-005
title: Precipitation observed-lock — buy YES on daily KXRAIN (and the next monthly rain strike) once the CLI station's METAR shows measurable rain; shadow-first, because the evidence says the lock is already crowded
family: weather
mandate: P4, P8
author: researcher (Head of Research shift 2026-12-09)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
Daily rain markets (series KXRAIN, one market per city, event `KXRAIN-<YYMONDD>`) resolve YES if the CLI station's
total precipitation for the day is "strictly greater than 0 inches". Trace (T) and missing values count as 0.
Measurable precipitation is reported as a 0.01-inch increment. It first shows up in the station's METAR
hourly group `Prrrr` (a trace is coded `P0000`, so the bot must ignore it). Once the sum of these groups since local
midnight is ≥ 0.01 in, the day's answer is fixed apart from settlement-source risk. The daily market does
not close early (Seattle KXRAIN-26DEC08-SEA was still `active`, YES bid 0.99, at 02:34Z on Dec 9). The
hypothesis: in some of the first fast ticks after the first measurable `Prrrr` group, the YES ask is still well
below 1. The ask was priced on the morning forecast, and makers who quote from a schedule have not pulled it.
Buy YES at that ask and hold to Kalshi's `result`.

The same observation also crosses monthly rain strikes (`KXRAIN<CITY>M`) intraday, hours before the next
NWS Daily Climate Report triggers Kalshi's early-YES close. Example: KXRAINLAXM-26DEC-2 settled `yes` with
close 2026-12-02T13:00:38Z, the morning after the Dec 1 deluge. That is a secondary instrument for the same
signal.

**Honest prior: probably no edge for this fund.** The one decided market I saw shows the lock is crowded:
KXRAIN-26DEC08-SEA had **147,517 contracts bid at 0.99 YES and no YES offered** (24h volume 40,518). Our
engine polls every 2 minutes, and station observations may reach api.weather.gov ~20 min late. We would be the slowest
participant in a race. The idea is filed as a cheap, falsifiable shadow test with a hard kill. If the
lag window does not exist at our latency, shelve it.

## Mechanism (why the edge exists and who is on the other side)
- **Counterparty, if one exists:** resting YES asks (i.e. NO bids) left from the day-ahead open. On dry-forecast
  cities they are large, round and identical in shape. At 02:29Z on Dec 9 the 1c YES offers were 23,522 (STL), 18,522 (SGF),
  30,522 (SAN), 43,522 (PVD), 28,547 (PIT), 35,062 (SFO) and 32,538 (TTN). The repeated "…522" sizes suggest one
  bulk longshot-selling program that posts at listing (event metadata time 10:00–10:10Z the day before).
  If that program reprices on a schedule rather than on observations, it is short a lottery ticket that a forecast
  bust plus our observation turns into a sure thing. Mid-priced markets (San Antonio 0.32/0.33 with 20–560-lot levels)
  are the other source: makers who re-quote off radar or forecast updates, not off the settlement gauge.
- **Why they might keep paying:** pulling a 20k–40k-lot ladder for dozens of cities on every METAR costs engineering
  effort. The book only needs to be wrong once per bust day.
- **Why they might not (the likely case):** the visible 147k-lot 0.99 bid on Seattle shows other people already
  run "decided-market" buying, probably faster than us. This is the same race as WEATHER-001 (KXHIGH running max),
  on a different series and data field.
- Not a forecast contest. The NO side ("it will stay dry for the rest of the day") is a nowcast bet against the market
  and is explicitly out of scope (LESSONS: the model usually came to Kalshi's price).

## Markets and data
- **Primary: KXRAIN daily.** One market per city, e.g. KXRAIN-26DEC09-WPB (station CLIDJT), -TPA (CLITPA), -SATX
  (CLISAT), -SEA (CLISEA), -SFO (CLISFO), -SAN (CLISAN), -STL (CLISTL), -SGF (CLISGF), -SDF (CLISDF), -PVD (CLIPVD),
  -PIT (CLIPIT), -TTN (CLITTN); the Dec 8 event also lists AUS, ABQ, ATL, BOS. The event is paginated and longer than
  shown. Rules: "total precipitation at CLI<xxx> … strictly greater than 0 inches"; "Trace amounts (T) and missing
  daily precipitation values are counted as 0 inches"; the source is The Weather Company (weather.com/kalshi). Close is local
  midnight (05:00Z ET cities, 06:00Z CT, 07:00Z MT, 08:00Z PT); expected expiration is the next day.
  `mutually_exclusive: false`. These are independent city-days, NOT a ladder (see Risks: P8-02).
- **Secondary: monthly rain** (`KXRAINLAXM`, `KXRAINMIAM`, `KXRAINPHXM`, `KXRAINCMHM`, `KXRAINPVDM`, `KXRAINTPAM`,
  `KXRAINLVM`, … 38 `KXRAIN*M` series are in the engine's series cache). Rules: the monthly total from "the first NWS
  Daily Climate Report containing all calendar days of the month"; "Eligible markets may resolve Yes early if the
  latest NWS Daily Climate Report shows that month-to-date rainfall meets the market's threshold". Strikes are
  "strictly greater than K". The signal is MTD (from the last CLI) + today's METAR sum > K. Requires an MTD baseline
  per station (LAX: 2.37 in through Dec 2, per LA Almanac).
- **Not covered, and why:** monthly snowfall (`KX<CITY>SNOWM`, TWC dashboard settlement, no early-close clause in the
  rules text) and resort snow totals. Snowfall is a manual snow-board measurement with no automated hourly lock.
  The books are thin and wide (Boston >2 in 0.40/0.47, Denver >2 in 0.79/0.93, best sizes 2–100 lots). Seasonal
  count series (KXPRECIPDAYSWEEKDAYS, KXSNOWDAYS) and holiday one-day markets (KXRAINCHRISTMAS, KXSNOWCHRISTMAS,
  KXSNOWNYE) could use the same lock later.
- **Fees:** the engine's series cache (`data/cache/kalshi_series.json`, read-only) lists all 182 Climate-and-Weather series whose
  ticker contains RAIN/SNOW/PRECIP as `fee_type: quadratic`, multiplier 1.0, so taker fees only and no maker fee. The adapter's `fee[2]` flag is 0
  for them.
- **Data (keyless):** api.weather.gov `/stations/{ICAO}/observations` → `precipitationLastHour`,
  `precipitationLast3Hours`, `precipitationLast6Hours`, `timestamp`, `rawMessage` (parse `Prrrr` from the remarks
  yourself; `P0000` = trace = not a lock). The station is the ICAO of the CLI site named in each market's rules. The mapping
  is unverified for several sites, e.g. **CLIDJT for West Palm Beach** is not the obvious "PBI", so map each one from the
  CLI product header before use. Kalshi: `ctx.book`, `ctx.trades` on the watched city markets.
- **Clock:** fast (2 min). The edge, if any, lives in the first minutes after an observation.

## Expected edge net of fees and spread, and capacity
Buy YES at ask A after the lock; payoff $1 if Kalshi agrees. Taker fee per 100 contracts `ceil(0.07·100·A·(1−A))`:

| Entry A | fee /100 | gross /contract | net /contract | break-even P(YES given lock) |
|---|---|---|---|---|
| 0.90 | ceil(0.63) = $0.63 | 10c | 9.37c | 0.9063 |
| 0.97 | ceil(0.2037) = $0.21 | 3c | 2.79c | 0.9721 |
| 0.99 | ceil(0.0693) = $0.07 | 1c | 0.93c | 0.9907 |
| 0.01 (bust day, stale 1c ask) | per 1,000: ceil(0.693) = $0.70 | 99c | ≈ 98.9c | 0.0101 |

- The money is in the rows at 0.90 and below. At 0.97 and above the hold is about one day for under 3c, against a tail risk of
  losing A on any METAR/TWC disagreement (QC deletion, a gauge glitch, a station-mapping error). The 0.99 row needs
  ≥ 99.07% source agreement, which has not been shown.
- Capacity (guess, to be measured): with ~30 cities a day and December rain on perhaps a quarter of city-days, there are
  about 5–10 lock events a day. Only events whose pre-lock YES ask was < 0.90 matter, and then only the depth still resting
  when we arrive. Observed levels are 1–600 lots on mid-priced cities (WPB ask 1.34 lots, SATX ask 228). The 20k–40k 1c
  walls would be large only on a true bust day, and those are rare. Sizing is capped by the fund's 0.5%-per-market
  worst case (at A = 0.90 that is $500 / $0.90 ≈ 555 contracts per market on a $100k pod).
- My estimate of realised edge at the fund's latency is ≈ 0, because competitors are already queued at 0.99.

## Kill condition (pre-declared)
Shadow only (log, no orders) for 21 days from seating, on every KXRAIN city with a verified ICAO mapping:
1. For each "lock event" (first non-trace `Prrrr` ≥ 1, i.e. ≥ 0.01 in, inside the city's LST day), record the best YES
   ask and its size at the first fast tick after the observation became visible in the API, and Kalshi's final `result`.
2. **Kill** if, after 21 days or 100 lock events (whichever comes first):
   - fewer than 10 events had a YES ask ≤ 0.90 with ≥ 25 contracts resting at our first tick, or
   - the METAR-lock → Kalshi `result = yes` agreement rate is below 99% (any mismatch at ≥ 0.97 entries is fatal), or
   - the mean simulated net per contract (ask paid, taker fee, settled on `result`) is below +2c.
3. If it survives the shadow, trade live at the 0.5% cap for a further 30 settled trades. Kill if net P&L < 0.

## Risks and failure modes
- **The race is already lost** (most likely outcome): the 147,517-lot 0.99 bid on KXRAIN-26DEC08-SEA shows faster
  buyers. This repeats LESSONS "the model usually came to Kalshi's price": public information is already priced.
- **Phantom penny asks** (weather skill pitfall 9: 1c asks are often spoofed; assuming fills over-credits P&L ~23×).
  Count only depth that persists across two snapshots and is confirmed by prints.
- **Settlement source:** TWC, not raw METAR. A gauge glitch can report 0.01 in and later be QC'd to T or M, and "missing"
  counts as 0, so a missing CLI day turns a real rain day into NO. METAR rounding and hourly sums can differ from the CLI daily
  total. Settle only on Kalshi's `result`. Never self-settle.
- **Day window:** the CLI day is local standard time. Rain at 00:30 local daylight time in spring/autumn may belong to the
  previous day (WEATHER-002 lesson). December is standard time, so the risk is low now.
- **Station mapping:** the lock is only as good as the ICAO ↔ CLI mapping (CLIDJT/West Palm Beach is the visible trap).
- **Engine bug found while researching (please route to P8 PM / Head of Engineering, not fixed here):**
  `fund/subjects.py::subject_key` falls back to `E:<event>` for weather. Every city in a `KXRAIN-<date>` event has the
  same strike (`greater`, floor 0), so all cities become ONE subject. P8-02 (monotone ladder ordering) treated
  two different cities as one ladder. The ledger (`data/fills/2026-12-09.jsonl`, ts 1796781370 ≈ 01:56Z Dec 9) shows it
  buying **KXRAIN-26DEC08-WPB YES at 0.05 and KXRAIN-26DEC08-AUS NO at 0.79**, each with fair 0.13 and edge 0.08. That pair is
  not an arb: it loses both legs if WPB stays dry and Austin gets rain. `worst_loss` presumably also treats the pair as
  covered. This exactly repeats LESSONS "the monotone arb that paired different players' strikes lost 4.3%". The same
  collision hits every multi-city event (KXRAINWKND, KXRAINCHRISTMAS, KXSNOWCHRISTMAS, KXSNOWNYE, the
  KXPRECIP*/KXSNOWDAYS seasonal events) and any bot that groups by `ctx.subject`. Any bot built from THIS idea must
  key subjects by `<event>|<city suffix>`.
- Holding period: daily rain settles the next day (expected expiration ~24 h after close), which fits the evaluation window.
  Monthly rain NO legs would wait until month end; this idea only buys YES.

## Live snapshot (Kalshi public connector, read 2026-12-09 02:29–02:34 UTC)
- KXRAIN-26DEC09 (02:29Z): WPB 0.14/0.17 (ask 1.34 lots, OI 1,182, 24h vol 2,671); TPA 0.03/0.04; SATX 0.32/0.33
  (book 02:34Z: YES bids 0.21–0.32, NO bids 0.58–0.67, levels 20–561 lots); SEA 0.98/0.99 (bid 1,151 lots); STL,
  SGF, SAN, PVD, SFO, PIT, SDF, TTN: no YES bid, YES ask 0.01 × 23,522 / 18,522 / 30,522 / 43,522 / 35,062 /
  28,547 / 3,427 / 32,538. STL book (02:34Z): NO bids 0.84–0.99, 23,522 at 0.99.
- KXRAIN-26DEC08-SEA (02:34Z): active, close 08:00Z Dec 9, YES bid 0.99 × 147,517, no YES ask, 24h vol 40,518.
- KXRAINLAXM-26DEC (02:29Z): >3 in 0.64/0.69; >4 0.36/0.43; >5 0.21/0.23; >6 0.10/0.11; >7 0.04/0.07; >8 0.01/0.06;
  >9 0.01/0.02; >10 no bid/0.02. KXRAINLAXM-26DEC-2: `finalized`, result yes, close 2026-12-02T13:00:38Z (early).
- KXCHISNOWM-26DEC (02:29Z, O'Hare, TWC): >2 in 0.57/0.58 with 18,308 × 17,274 at the touch (24h vol 5,571);
  >4 0.34/0.42; >6 0.17/0.20; >8 0.10/0.17; >10 0.02/0.14; >12 0.02/0.10. Context only: O'Hare had no snow at all through
  at least Dec 5. The 1885–2022 record has 22 of 138 Decembers at ≤ 2.0 in (≈ 16%), so the 57c on ">2 in" already
  prices most of the dry start. That is a forecast contest, not traded here.
- KXNYCSNOWM-26DEC: >2 0.36/0.42; KXMSPSNOWM-26DEC: >4 0.40/0.50; KXDENSNOWM-26DEC: >2 0.79/0.93;
  KXBOSSNOWM-26DEC: >2 0.40/0.47 (02:29–02:32Z).

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public API via the official connector (get_event_odds / get_market / get_market_orderbook, 2026-12-09
  02:29–02:34Z): KXRAIN-26DEC09, KXRAIN-26DEC08-SEA, KXRAINLAXM-26DEC and -2, KXCHISNOWM-26DEC(-2),
  KXNYCSNOWM-26DEC, KXMSPSNOWM-26DEC, KXDENSNOWM-26DEC, KXBOSSNOWM-26DEC. They give the rules text quoted above:
  "strictly greater than 0 inches", trace and missing = 0, TWC source, the monthly CLI rule and early-YES clause, and all quotes.
- [METAR decode key (NWS WR / MesoWest)](https://www.weather.gov/media/wrh/mesowest/metar_decode_key.pdf): hourly
  precipitation `Prrrr` is "in .01 inches since last METAR; a trace is P0000"; the 6-hour group `6RRRR` (trace 60000) is
  reported at 00/06/12/18Z, and the 3-hour amount at 03/09/15/21Z.
- [weather.gov Observation JSON structure (apis.io)](https://apis.io/json-structure/weather-gov/weather-gov-observation-structure/):
  the observation object has `precipitationLastHour`, `precipitationLast3Hours`, `precipitationLast6Hours`
  (QuantitativeValue), `timestamp` and `rawMessage`.
- [LA Almanac, LAX monthly rainfall 2026-27](https://www.laalmanac.com/weather/we09b.php): LAX December 2026
  2.37 in on Dec 1, trace on Dec 2, so 2.37 in month-to-date (latest entry Dec 2); December normal 2.23 in.
- [ECOticias, Dec 1 2026 LA rainfall records](https://www.ecoticias.com/en/los-angeles-daily-rainfall-records-december-1-storm-nws/54779/):
  the NWS preliminary daily record list gave LAX 1.94 in on Dec 1 (old record 0.5 in, 1952). This is lower than the
  Almanac's 2.37, probably an earlier cut-off. It shows why the MTD baseline must come from the CLI itself.
- [Chicago Sun-Times, 2026-12-05](https://chicago.suntimes.com/weather/2026/12/05/chicago-is-set-to-break-record-for-latest-first-snowfall):
  no snowflake officially recorded at O'Hare nearly a week into December; the latest-first-snow record was Dec 5, 1999;
  El Niño could mean ~50% less snowfall.
- [NBC Chicago, 2026-11-30](https://www.nbcchicago.com/news/local/chicago-likely-headed-toward-its-latest-first-snowfall-on-record/4022884/):
  no snow in the 10-day forecast; first 1-inch snowfall typically by Dec 7; Chicago averages ~38 in a year.
- [NWS Chicago, December snowfall rankings](https://www.weather.gov/lot/Chicago_Dec_Snow_Rankings): 1885–2022,
  22 of 138 Decembers at ≤ 2.0 in; normal 7.6 in.
- [NWS Chicago, December normals](https://www.weather.gov/lot/December_Normals_Chicago): December normal snowfall
  7.6 in, precipitation 2.11 in; daily snowfall normals of 0.2–0.3 in.
- Repo (read-only): `data/cache/kalshi_series.json` (all 182 Climate-and-Weather RAIN/SNOW/PRECIP series `quadratic`, no maker fee);
  `data/fills/2026-12-09.jsonl` (the P8-02 KXRAIN pair); `fund/subjects.py` (`E:<event>` fallback);
  `research/notes/data-sources-P3-P4.md` (observation latency of ~20 min, unverified there too).

## Review (source check, 2026-12-09)
**VERIFIED WITH CORRECTIONS. Status stays `open`; shadow-only. The reviewer and the author both expect the shadow test to kill it.**
- **Opened by the reviewer and confirmed:**
  - The NWS METAR decode key: Prrrr is in .01 in, and a trace is coded P0000. 6RRRR is a 6-hour amount at 00/06/12/18Z and a 3-hour amount at 03/09/15/21Z.
  - NWS LOT December rankings: 22 of 138 Decembers had 2.0 in or less, and the normal is 7.6 in.
  - NWS LOT December normals: snowfall 7.6 in, precipitation 2.11 in, daily snowfall 0.2–0.3 in.
  - LA Almanac: LAX had 2.37 in on Dec 1 and a trace on Dec 2, against a 2.23 in normal.
  - Ecoticias: LAX had 1.94 in on Dec 1, against the 1952 record of 0.5 in.
  - NBC Chicago (Nov 30): no snow in the 10-day forecast, the first inch usually by Dec 7, about 38 in a year.
- **Correction:** the LAX Dec-1 figure conflicts between sources (2.37 vs 1.94 preliminary). The author flags this. Neither number is load-bearing, because the monthly LAX >2 strike finalized YES either way.
- **Not re-opened this shift:** apis.io (the observation schema) and the Sun-Times Dec 5 article. Neither is load-bearing: the schema fields must be checked against api.weather.gov before any build.
- **Confirmed from the ledger:** the subject-key collision the author found. On 2026-12-09, P8-02 bought KXRAIN-26DEC08-WPB YES at 0.05 and KXRAIN-26DEC08-AUS NO at 0.79, both logged with fair 0.13. `fund/subjects.py::subject_key` falls back to `E:<event>` for multi-city events. This has been routed to P8 and Engineering (pods/P8/NOTES.md).
