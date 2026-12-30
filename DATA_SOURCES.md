# Data sources (keyless only; each probed from GitHub Actions before use)

| Source | Endpoint(s) | Used for | Terms |
|---|---|---|---|
| Kalshi public REST (event contracts) | `api.elections.kalshi.com/trade-api/v2` (fallback `external-api.kalshi.com`): `/series`, `/events`, `/markets`, `/markets/{t}/orderbook`, `/markets/trades` | every commodity ladder in `config universe.series_by_pod`, depth, the trade tape (maker fills), results | Kalshi public market data; no account; paced ≤ 12 req/s with backoff and Retry-After |
| Kalshi public REST (perps, "margin") | `external-api.kalshi.com/trade-api/v2/margin/markets`, `/margin/markets/{t}/orderbook`, `/margin/markets/{t}/candlesticks` | quotes, reference index, mark, books and hourly history of the commodity perps in `config perps.tickers` | Kalshi public market data; unauthenticated GETs only (docs/PERPS_SPEC.md) |
| Kalshi public REST (history of settled markets) | same hosts: `/markets?series_ticker=&status=settled` (result, `expiration_value`), `/markets/candlesticks?market_tickers=` or `/series/{s}/markets/{t}/candlesticks` (hourly bid/ask closes), `/historical/cutoff`, `/historical/markets`, `/historical/markets/{t}/candlesticks` for markets older than the venue's cutoff (documented without a security requirement) | `engine/history.py`: the settled daily and weekly ladders, settlement prints and hourly quotes of the 365 days (120 until 2026-12-30) before the engine's first frame, filed once under `data/meta/panel/history/` (at most 24 calls on a fast tick, none on slow ticks) | same public market data and terms as the row above; unauthenticated GETs only, never `/historical/orders` or `/historical/fills` (account data) |
| NWS api.weather.gov | `/points/{lat},{lon}` → `forecastHourly` (New York, Chicago) | P3 heating degree days | US government open data; descriptive User-Agent required |
| ERCOT real-time settlement point prices | `www.ercot.com/content/cdr/html/real_time_spp` (live, one operating day) and `.../html/<YYYYMMDD>_real_time_spp.html` (one finished day, 96 rows): public HTML tables, 15-minute SPP per trading hub (`HB_*`), CPT clock | `engine/powerspp.py` files every hub interval for good to `data/meta/power_spp.json`, so the monthly power ladders (KXERCOT*M) can be priced from their month-to-date (ops/requests/P7-power-mtd-capture.md) | ERCOT public market information, no login, no key; descriptive User-Agent; at most one live GET every 30 min plus four dated GETs a slow tick while back-filling, then none. Layout read through WebFetch 2026-12-27, NOT probed from Actions: check `stats.powerspp` in health.json |

Candidates under review (research/notes/energy-data-sources-2026-12-19.md): EIA open data files, CFTC COT,
Baker Hughes, NOAA CPC. A source goes into `config ext.feeds` only after its terms are checked and it is probed
from Actions. Not used: FRED (terms forbid scraping/AI use), CME (paid), AAA's page (no API, terms unknown:
P4 infers the published AAA level from settled Kalshi results instead).
Not used either: the IMF PortWatch daily chokepoint series (the number the KXHORMUZ* ladders settle on). Its ArcGIS item
names `https://www.imf.org/external/terms.htm` as the licence; the IMF's Copyright and Usage page (read 2026-12-30) says
"The IMF prohibits bulk download of information by automated technology without explicit permission" and asks for
permission for commercial reuse. No engine fetch and no script may pull it; the weekly totals and peaks come from Kalshi's own
settlement prints (`history.series`, 2026-12-30). Only the owner can ask the IMF (copyright@imf.org).
The engine settles every event contract on Kalshi's own `result`; perps never settle (marks and funding only).
