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
  over the reference index with the same deadband and cap. UNVERIFIED: the API field name for the rate. An estimated rate is zero while the book is closed.

## Fees
- Tiered by 30-day perps + prediction volume (CFTC filings by KalshiEX, 2026; help.kalshi.com "Fees"); base
  tier 0 taker 12 bps, maker 5 bps of notional (fee schedule PDF, effective 2026-07-07); energy and FX perps carry fees since the October 2026 filing.
  The paper broker charges tier 0: taker 12 bps, maker 5 bps (`config perps.fees`).

## Engine integration
- Every fast tick: `GET /margin/markets` (one page) + orderbooks for the configured perps (`books_always`).
- Daily: hourly candlesticks for 30 days → `data/cache/perp_candles.json` (backtest `--mode candles`).
- Paper broker: taker only (maker needs the trade tape: ops/requests/ENG-perp-maker.md).

## History and quote fields exposed to strategies (2026-12-25)
- Quote (`engine/adapters/perps.py` `normalise`, kept in `data/snaps` by `runner._compact`): `next_close` =
  `schedule.next_close_ts` (null when none; it also reports the 22:00Z daily pause on ordinary days), `next_open` =
  `schedule.next_open_ts`, `ref_ts` = `reference_price.ts_ms / 1000` (checked on the public market read 2026-12-25: a
  closed HH perp carried the reference stamp of its 2026-12-24 18:44:59Z close, so it is the last real index quote
  time; the book itself has no timestamp, and `settlement_mark_price.ts_ms` keeps advancing while closed so it is NOT
  used), `halt_sources` = the market's top-level `halt_sources` list (also read from `schedule` if it ever moves there;
  carried only when non-empty; its element shape is UNVERIFIED because it was empty when read). Snapshots written
  before 2026-12-25 lack all four: they read `None`.
- Bars (`meta/perp_bars.json`, format unchanged: `[ts, mid, ref, spread, open]`): `PerpHistory.series(res='bars')`
  adds the fields `open` and `stale` and the argument `open_only=True`. `stale` is derived at read time (an open bar
  whose mid, ref and spread equal the previous stored bar's); it is not stored, so existing rows and new rows behave
  alike and no migration or write-path change is needed. `bar_flags(rows)` in `engine/perptape.py` is the one definition.
- Candles (`cache/perp_candles.json`, `[ts, o, h, l, c, vol]`): ts is the period END (the close matches the engine's
  bar labelled ts - 30 min to ~2-4 bp, against 10-20 bp for the other offsets); there is no candle while a perp is
  closed (gaps of 2 h to 50 h in the cache). `res='hourly'` accepts `field` mid (close) / high / low / open.
- No look-ahead: the runner builds `PerpHistory(..., now=frame time)`, which hides every tape row, bar or candle
  stamped after the frame. `scripts/backtest.py` seeds its sandbox with no candle cache, so `hourly` there holds only
  the bars the replay itself wrote (ops/requests/P6-backtest-candle-cache.md); if it is seeded later the cut applies.
- Vol: `engine.sdk.realized_vol_bars`, `gap_returns` and `ctx.perp_realized_vol` skip closed and stale bars and price
  the reopen gap as one return over its elapsed time (or exclude it). Fit models on `open_only=True` series: a closed
  block is a flat line at another level and shows as a fake level shift at every close and reopen.
