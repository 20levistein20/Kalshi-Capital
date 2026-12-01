# External keyless data sources — P3 Ranges and P4 Weather

Compiled 2026-12-01 by the P3/P4 seeding researcher. "Verified" means read in the provider's
documentation. None of these hosts could be called from the research shell: the agent proxy
returned 403 for api.exchange.coinbase.com and www.deribit.com, and weather.gov is off-limits by
instruction. Field names come from the docs, not from live responses. The engine owner should run
one live call per endpoint and diff the fields before relying on them.

## 1. api.weather.gov (P4)

Common to every call:
- Base: `https://api.weather.gov`. No key.
- Required header: `User-Agent` identifying the app plus contact, docs format
  `(myweatherapp.com, contact@myweatherapp.com)`. Use a fund-generic contact, not a personal one.
  Requests without it get 403 (FAQ).
- Optional header: `Accept: application/geo+json` (default). JSON-LD, DWML (forecasts only), OXML,
  CAP, and ATOM are also available.
- Rate limits: not published. The docs describe "reasonable rate limits"; over-limit requests error
  and can be retried, typically after ~5 s. Proxies hit limits more often. Unknown query
  parameters (cache-busters) return 400.
- Caching: responses carry Cache-Control / Last-Modified. Gridpoints honour `If-Modified-Since`
  → 304. Cache /points results, but recheck occasionally (office/grid can change).
- Terms: described as open data, free for any use; disclaimer at https://www.weather.gov/disclaimer
  (linked, not opened).
- Docs: https://www.weather.gov/documentation/services-web-API ,
  https://weather-gov.github.io/api/general-faqs , https://weather-gov.github.io/api/gridpoints

| Purpose | URL pattern | Fields to use | Cadence |
|---|---|---|---|
| Map station coords → grid | `/points/{lat},{lon}` | `properties.gridId`, `gridX`, `gridY`, `forecast`, `forecastHourly`, `forecastGridData`, `observationStations`, `timeZone` | once per station; refresh weekly |
| Station metadata / coords | `/stations/{ICAO}` | `geometry.coordinates`, `properties.timeZone`, `elevation` | once |
| Raw grid (fair inputs) | `/gridpoints/{wfo}/{x},{y}` | `properties.updateTime`; `maxTemperature.values[] {validTime "ISO/PTnH", value}` + `uom`; `temperature.values[]` (hourly, merged runs); `minTemperature` | fast tick with If-Modified-Since (WEATHER-004); otherwise slow |
| Hourly forecast | `/gridpoints/{wfo}/{x},{y}/forecast/hourly` | `periods[].startTime`, `temperature`, `temperatureUnit` | slow |
| 12-h forecast ("High") | `/gridpoints/{wfo}/{x},{y}/forecast` | daytime `periods[].temperature` (= NDFD MaxT, 7 AM–7 PM LST) | slow |
| Latest obs | `/stations/{ICAO}/observations/latest` (optional `require_qc`) | `properties.timestamp`, `temperature.value` (unitCode `wmoUnit:degC`, 0.1 °C) | fast tick, city-local 00–08 and 11–close LST |
| Obs history | `/stations/{ICAO}/observations?start=&end=&limit=` (limit 1–500) | same | archive to disk: only ~7 days are retained |
| CLI text (reference only) | `/products/types/CLI/locations/{LOC}` then `/products/{id}` | `productText` | morning after. Path NOT verified: the Microsoft connector lists a "text products by type and location" operation without the path. Confirm in `https://api.weather.gov/openapi.json` |

Notes:
- `maxTemperature` / the forecast "High" is the NDFD daytime maximum, 7 AM–7 PM LST
  (https://www.weather.gov/gis/NDFD_metadata.html). Kalshi settles on the CLI-site maximum for the
  midnight–midnight LST day (NWS directive 10-1004). Compute the settlement-window max from the
  hourly `temperature` layer plus observations (see WEATHER-002).
- Observation latency: a third-party summary says up to ~20 min behind upstream (unverified
  against NWS).
- Station mapping (CLI id from Kalshi rules text, 2026-12-01; ICAO is my inference, verify via
  `/stations/{ICAO}` and the CLI header): NY CLINYC→KNYC (Central Park); CHI CLIMDW→KMDW (Midway);
  MIA CLIMIA→KMIA; AUS CLIAUS→KAUS; LAX CLILAX→KLAX; DEN CLIDEN→KDEN; PHL CLIPHL→KPHL; PHX
  CLIPHX→KPHX; DAL CLIDFW→KDFW; HOU CLIHOU→KHOU (Hobby, assumed).

Settlement source (not fetchable): live KXHIGH rules (2026-12-01) settle on the CLI-site maximum
"according to The Weather Company" via weather.com/kalshi. Fetching that page was blocked in this
session (permission prompt unanswered), so its format is unverified. Kalshi's 2026-11-13 CFTC filing
for a sister weather product ranks TWC first and NWS second, date by date, and counts a TWC value only
once it is marked Final. The Kalshi help centre still says daily highs settle on the NWS CLI.
Engine rule: settle on Kalshi's `result`; never self-settle from NWS.

## 2. Coinbase Exchange public REST (P3 spot proxy)

- Base: `https://api.exchange.coinbase.com`. No key on these endpoints (OpenAPI `security: []`).
- Rate limit (public): 10 req/s per IP, burst 15 (lazy-fill token bucket); HTTP 429 beyond.
  https://docs.cdp.coinbase.com/exchange/rest-api/rate-limits.md
- Headers: no auth headers needed; send a descriptive `User-Agent`.
- Terms: Coinbase API/user terms were NOT opened in this session. Engine owner to review before
  production use.

| Purpose | URL | Fields | Cadence |
|---|---|---|---|
| Spot | `/products/BTC-USD/ticker`, `/products/ETH-USD/ticker` | `bid`, `ask`, `price`, `size`, `time`, `trade_id`, `volume` | every fast tick |
| Realised vol / BRTI proxy | `/products/{id}/candles?granularity=60&start=&end=` | array rows `[time, low, high, open, close, volume]`; granularity ∈ {60, 300, 900, 3600, 21600, 86400}; max 300 rows per request | every fast tick (last 60–300 min) |

Coinbase recommends the WebSocket feed over polling for real-time data. At a 2-min cadence REST is
fine.

## 3. Deribit public JSON-RPC over HTTP (P3 implied-vol context)

- Production base: `https://www.deribit.com/api/v2` (test: `https://test.deribit.com/api/v2`).
  Public methods need no auth (`security: []`). https://docs.deribit.com/index.md
- Rate limits: the default non-matching-engine budget is 500 credits/request, a 50,000 pool,
  10,000/s refill (~20 req/s, burst ~100) for authenticated sub-accounts. Unauthenticated calls are
  limited per IP with no published number. `public/ticker` and `public/get_order_book` have a
  separate 1 req/s pool, burst 5. Error 10028 = too_many_requests.
  https://docs.deribit.com/articles/rate-limits.md
- Usage policy: Deribit prefers authenticated requests even for public data. Unauthenticated
  heavy users are more likely to be IP-banned, and WebSocket is preferred over polling.
  https://docs.deribit.com/articles/api-usage-policy . Redistribution terms were not covered; not
  opened.

| Purpose | Method / URL | Fields | Cadence |
|---|---|---|---|
| DVOL (30-day implied vol index) | `/public/get_volatility_index_data?currency=BTC&start_timestamp=&end_timestamp=&resolution=60` (resolution ∈ 1, 60, 3600, 43200, 1D) | `result.data[] = [ts_ms, open, high, low, close]`, `result.continuation` | slow tick |
| Deribit index | `/public/get_index_price?index_name=btc_usd` (eth_usd) | `index_price`, `estimated_delivery_price` | slow tick (cross-check only; not BRTI) |
| Option chain marks | `/public/get_book_summary_by_currency?currency=BTC&kind=option` | `instrument_name`, `mark_iv`, `mark_price`, `underlying_price`, `bid_price`, `ask_price`, `open_interest` (8 h delayed), `interest_rate` | slow tick at most (one call returns the whole chain) |
| Historical vol | `/public/get_historical_volatility?currency=BTC` | `[{timestamp, value}]`; horizon and units not documented | daily |

Caveat for P3: DVOL is a 30-day measure and option expiries do not line up with Kalshi hourly
events. Use Deribit only as a regime filter or cross-check, not as the hourly fair
(see CRYPTOVOL-002 on why the chain-implied pricer lost).

## 4. Settlement indices that cannot be fetched keyless

- CF Benchmarks BRTI (settles KXBTC/KXBTCD; ETH analog for KXETH/KXETHD). BRTI is calculated every
  200 ms from consolidated constituent-exchange order books, with standard dissemination about once
  a second. The cfbenchmarks.com BRTI page could not be opened (permission prompt unanswered); I
  found no keyless real-time feed. Proxy with Coinbase. Measure the proxy basis from Kalshi settled
  brackets vs the Coinbase 1-minute mean of the final minute.
- S&P 500 / Nasdaq-100 level (KXINX, KXINXU, KXNASDAQ100, KXNASDAQ100U): no keyless feed verified.
  ctx.ext has none. CRYPTOVOL-004 is blocked on this. Settlement text says "end-of-day index value";
  the event lists S&P DJI as source, while Kalshi's S3 INX terms name Kalshi as Source Agency, and
  each market notes the Source Agency/Underlying were modified. Read the per-market rules.

## 5. Kalshi facts the engine should encode (from the public API on 2026-12-01)

- KXHIGH* events: 6 markets (2 tails + 4 two-degree brackets), mutually exclusive (MECNET).
  close_time 06:00Z (NY/PHL/MIA), 07:00Z (CHI/AUS/DAL/HOU/PHX), 08:00Z (DEN), 09:00Z (LAX);
  expected_expiration 20:00Z the next day.
- KXBTC: $100 brackets (~186 per hourly event incl. tails); KXBTCD: $100 thresholds; KXETH /
  KXETHD: $5. Close on the hour, expected expiration +5 min. Settlement = simple average of the 60 s
  of BRTI before the hour.
- KXINX: weekly (Friday 16:00 ET) 25-pt brackets (30 markets); KXINXU: daily 5-pt thresholds (not
  mutually exclusive, DIRECNET); KXNASDAQ100: 100-pt brackets; KXNASDAQ100U: 10-pt thresholds.
- Fees (schedule effective 2026-07-07): taker 0.07·C·P·(1−P); maker 0.0175·C·P·(1−P) × series
  multiplier, default 0. None of KXHIGH*, KXBTC, KXBTCD, KXETH, KXETHD, KXINX, KXINXU, KXNASDAQ100,
  KXNASDAQ100U appear in the maker-fee list (KXINXY, KXNASDAQ100Y, KXBTCMAX150 do). The schedule
  rounds fee + position cost to a centicent. The task's ceil-to-cent per order is conservative and
  matters for small orders (C=1 at 50c: $0.02 vs $0.0175).
