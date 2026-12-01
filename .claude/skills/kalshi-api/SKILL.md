---
name: kalshi-api
description: Kalshi market-data mechanics for Kalshi Capital (paper only) — public read endpoints, the YES/NO bid-ladder convention, fixed-point fields, trade prints, fees. Shared layer for all Kalshi skills.
---

> Kalshi Capital note: this is a **read-only** adaptation of `agiprolabs/claude-trading-skills` `kalshi-api`
> (MIT, commit 981e1d7). The upstream sections on RSA-PSS request signing, the order schema, order
> lifecycle and the signed WebSocket were removed: the fund never signs requests, never holds keys and
> never places orders (FUND.md rule 1). Agents read markets through the official read-only Kalshi
> connector (public tools only) or the synced `data` branch.

# Kalshi market data

CFTC-regulated US event exchange. Binary contracts pay $1.00 if YES, $0.00 if NO.

## Public reads (no account, no key)

Base `https://api.elections.kalshi.com/trade-api/v2` (fallback `https://external-api.kalshi.com/trade-api/v2`).
Session shells cannot reach it (the proxy blocks it); only the engine on GitHub Actions does.

| Purpose | Endpoint | Notes |
|---|---|---|
| Series + fees | `GET /series` | `fee_type` (quadratic, quadratic_with_maker_fees, ...), `fee_multiplier` |
| Events | `GET /events` | `mutually_exclusive`, `?series_ticker=&status=open&with_nested_markets=` |
| Markets | `GET /markets` | `?series_ticker=&status=open&min_close_ts=&max_close_ts=&tickers=a,b&limit=1000&cursor=` |
| Orderbook | `GET /markets/{ticker}/orderbook` | `orderbook_fp.yes_dollars` / `no_dollars`: `[["0.1500","100.00"], ...]` |
| Trades | `GET /markets/trades` | `trade_id, ticker, count_fp, yes_price_dollars, no_price_dollars, taker_outcome_side, taker_book_side, created_time` (`taker_side` deprecated) |
| Candlesticks | `GET /series/{series}/markets/{ticker}/candlesticks` | `period_interval` minutes: 1, 60, 1440 |

Market fields are fixed-point strings: `yes_bid_dollars`, `yes_ask_dollars`, `yes_bid_size_fp`, `volume_fp`,
`volume_24h_fp`, `open_interest_fp`, `last_price_dollars`, plus `strike_type`, `floor_strike`, `cap_strike`,
`open_time`, `close_time`, `status`, `result`, `settlement_value_dollars`, `rules_primary`.
**Read `strike_type`; never infer a strike from the title.** Settlement uses Kalshi's `result`.

## YES/NO order-book convention

`yes` and `no` are both resting BID ladders; there is no separate ask book:

```
no_ask  = 1 − best_yes_bid    # cost to buy NO now (lift YES bids)
yes_ask = 1 − best_no_bid     # cost to buy YES now (lift NO bids)
```

Getting this backwards silently inverts every signal. The fund's engine normalises it for you
(`m.ya`, `m.na`, `ctx.book(id)`).

## Fees (schedule effective 7 July 2026)

Taker `ceil_to_cent(M × 0.07 × C × P × (1−P))`; maker `ceil_to_cent(M × 0.0175 × C × P × (1−P))` only on
series whose `fee_type` includes maker fees. 100 contracts at $0.50: $1.75 taker, $0.44 maker.

## References
- `references/endpoints-and-marketdata.md` — market metadata fields, candlesticks, listing cadence (read-only parts)
