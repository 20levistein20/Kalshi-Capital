# Kalshi perps — what the paper engine assumes (verify monthly)

Status: written at the 2026-12-19 relaunch from Kalshi's docs and help pages and from live public quotes
(Kalshi connector). Items marked UNVERIFIED must be confirmed against live engine data (`data/health.json`
`stats.perps`, `data/meta/perp_tape.json`) by Engineering or the Fable improver.

## Endpoints (public GETs; base `https://external-api.kalshi.com/trade-api/v2`)
- `GET /margin/markets` — every perp (paged by `cursor`). `GET /margin/markets/{ticker}` — one perp.
- `GET /margin/markets/{ticker}/orderbook`, `GET /margin/markets/orderbooks` (several) — bid/ask levels.
- `GET /margin/trades` — public trades (cursor-paged; filter by ticker). Needed for perp maker fills.
- `GET /margin/markets/{ticker}/candlesticks` — OHLC history (`start_ts`, `end_ts`, `period_interval`).
- Docs: docs.kalshi.com/margin (perps = "margin" in the API); production REST "rolling out member by member".
- UNVERIFIED: that these GETs answer without authentication from GitHub Actions (the Kalshi connector reads
  them as public). If `health.stats.perps.err` shows 401/403, the perps desk sees no quotes and trades nothing.
- UNVERIFIED: exact JSON shapes of orderbook and candlesticks; `engine/adapters/perps.py` parses several shapes.

## Contract economics (observed live, 2026-12-19)
- Quote = dollars per contract; one contract = `contract_size` units of the underlying; underlying = price / cs.
  WTI 0.8116 (cs 0.01) = $81.16/bbl · Brent 0.8911 (0.01) · HH gas 0.3247 (0.1) = $3.247/MMBtu · diesel 3.3515
  (cs 1, $/gal) · RBOB (cs 1, $/gal) · gold 3.6596 (0.001) = $3,659.6/oz · silver (0.01) · copper 5.47 (cs 1).
- `reference_price` = the underlying index (energy: front-month futures index, e.g. WTI1M); `settlement_mark_price`
  = the exchange mark; `tick_size` 0.0001; `minimum_quantity` 0.01; "no ask" is reported as 922337203685477.58.
- Schedule: energy and most metal perps closed at weekends (last tick Fri ~22:00 UTC, reopen Sun 23:00 UTC)
  with a daily break; `schedule.is_open` says which. Gold and silver showed live books on Saturday.

## Funding
- Every 8 h at 12:00 AM, 8:00 AM and 4:00 PM US Eastern; positive rate: longs pay shorts; clamped to ±2% per
  interval; |rate| < 0.01% set to zero (help.kalshi.com "What are Perpetual Futures?", news.kalshi.com
  "funding rate"). The engine uses a published rate field when the API carries one, else the premium of mid
  over the reference index with the same deadband and cap. UNVERIFIED: the API field name for the rate.

## Fees
- Tiered by 30-day perps + prediction volume (CFTC filings by KalshiEX, 2026; help.kalshi.com "Fees"); base
  tier 0 taker 12 bps, maker 2 bps of notional; energy and FX perps carry fees since the October 2026 filing.
  The paper broker charges tier 0: taker 12 bps, maker 2 bps (`config perps.fees`).

## Engine integration
- Every fast tick: `GET /margin/markets` (one page) + orderbooks for the configured perps (`books_always`).
- Daily: hourly candlesticks for 30 days → `data/cache/perp_candles.json` (backtest `--mode candles`).
- Paper broker: taker only (maker needs the trade tape: ops/requests/ENG-perp-maker.md).
