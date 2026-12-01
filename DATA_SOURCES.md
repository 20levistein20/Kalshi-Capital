# Data sources (keyless only; each probed from GitHub Actions before use)

| Source | Endpoint(s) | Used for | Terms |
|---|---|---|---|
| Kalshi public REST | `api.elections.kalshi.com/trade-api/v2` (fallback `external-api.kalshi.com`): `/series`, `/events`, `/markets`, `/markets/{t}/orderbook`, `/markets/trades` | every market, depth, the trade tape (maker fills), results | Kalshi public market data; no account; paced ≤ 8 req/s with backoff and Retry-After |
| Coinbase Exchange | `api.exchange.coinbase.com/products/{BTC,ETH}-USD/ticker` | P3 spot | public market data, 10 req/s per IP |
| Deribit | `www.deribit.com/api/v2/public/get_index_price?index_name={btc,eth}dvol_usdc` | P3 implied vol (DVOL) | public API; unauthenticated limits per IP |
| NWS api.weather.gov | `/points/{lat},{lon}` → `forecastHourly`; `/stations/{ICAO}/observations` (KNYC, KMDW, KMIA, KAUS, KDEN, KLAX, KPHL) | P4 forecasts and running maxima | US government open data; descriptive User-Agent required |

Not used: FRED (terms forbid scraping/AI use), CME FedWatch (paid), AAA gas page (no API, terms unknown),
weather.com/kalshi (blocked). Details and verification: `research/notes/data-sources-*.md`.
KXHIGH settlement follows each market's rules (The Weather Company first, NWS CLI second per Kalshi's
Nov 2026 filing); the engine always settles on Kalshi's own `result`.
