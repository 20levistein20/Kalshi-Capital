# Data sources (keyless only; each probed from GitHub Actions before use)

| Source | Endpoint(s) | Used for | Terms |
|---|---|---|---|
| Kalshi public REST (event contracts) | `api.elections.kalshi.com/trade-api/v2` (fallback `external-api.kalshi.com`): `/series`, `/events`, `/markets`, `/markets/{t}/orderbook`, `/markets/trades` | every commodity ladder in `config universe.series_by_pod`, depth, the trade tape (maker fills), results | Kalshi public market data; no account; paced ≤ 12 req/s with backoff and Retry-After |
| Kalshi public REST (perps, "margin") | `external-api.kalshi.com/trade-api/v2/margin/markets`, `/margin/markets/{t}/orderbook`, `/margin/markets/{t}/candlesticks` | quotes, reference index, mark, books and hourly history of the commodity perps in `config perps.tickers` | Kalshi public market data; unauthenticated GETs only (docs/PERPS_SPEC.md) |
| Kalshi public REST (history of settled markets) | same hosts: `/markets?series_ticker=&status=settled` (result, `expiration_value`), `/markets/candlesticks?market_tickers=` or `/series/{s}/markets/{t}/candlesticks` (hourly bid/ask closes), `/historical/cutoff`, `/historical/markets`, `/historical/markets/{t}/candlesticks` for markets older than the venue's cutoff (documented without a security requirement) | `engine/history.py`: the settled daily and weekly ladders, settlement prints and hourly quotes of the 120 days before the engine's first frame, filed once under `data/meta/panel/history/` (at most 24 calls on a fast tick, none on slow ticks) | same public market data and terms as the row above; unauthenticated GETs only, never `/historical/orders` or `/historical/fills` (account data) |
| NWS api.weather.gov | `/points/{lat},{lon}` → `forecastHourly` (New York, Chicago) | P3 heating degree days | US government open data; descriptive User-Agent required |

Candidates under review (research/notes/energy-data-sources-2026-12-19.md): EIA open data files, CFTC COT,
Baker Hughes, NOAA CPC. A source goes into `config ext.feeds` only after its terms are checked and it is probed
from Actions. Not used: FRED (terms forbid scraping/AI use), CME (paid), AAA's page (no API, terms unknown:
P4 infers the published AAA level from settled Kalshi results instead).
The engine settles every event contract on Kalshi's own `result`; perps never settle (marks and funding only).
