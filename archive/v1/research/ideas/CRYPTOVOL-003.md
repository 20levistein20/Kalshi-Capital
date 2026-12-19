---
id: CRYPTOVOL-003
title: Stale thin-bracket quotes after a Coinbase spot jump — taker pickoff, priced off the KXBTCD sibling (shadow-first)
family: cryptovol
mandate: P3
author: senior researcher (P3/P4 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
When BTC/ETH spot moves sharply between two fast ticks, the deep KXBTCD/KXETHD threshold ladder
re-prices quickly but some resting orders on the thin KXBTC/KXETH brackets do not. A bracket whose
best quote (price AND size) is unchanged from the previous frame while the sibling-implied fair
has moved by more than fee + 3c is a stale order we can lift.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: resting limit orders on low-volume brackets from participants who are not
  re-quoting continuously (manual traders, set-and-forget ladders). Bracket touch sizes in the
  22:30Z 2026-12-01 snapshot were often tiny (B60350 ask size 1.0; B60250 yes-bid 1.0), consistent
  with sparse attention on brackets compared with thresholds.
- We are slow (2-minute tick). We will lose every race against a fast market maker, so the idea is
  only viable on orders no fast maker is defending. The sibling ladder is the fair, so this is
  not a "model vs Kalshi" bet. The shadow phase checks whether such orders exist at our latency.
- Distinct from removed price-pattern takers: the trigger is external spot (Coinbase) plus a
  frame-to-frame unchanged-quote test, not a pattern in Kalshi prices.

## Markets and data
- KXBTC / KXETH brackets within ±5 brackets of spot; fair from KXBTCD / KXETHD of the same event
  (bracket fair = mid(T_k) − mid(T_k+w)), adjusted for the averaging window (CRYPTOVOL-002) only
  when τ < 6 min.
- Trigger: |Coinbase mid now − mid at previous fast tick| ≥ max($150, 2.5·σ_2min) for BTC
  (σ_2min from the last 60 one-minute Coinbase candles); ETH analog. Staleness: bracket best
  bid/ask price and size identical to the previous frame (bot's own past frames).
- Clock: fast (2 min). Nothing to do on the slow tick.

## Expected edge net of fees and spread, and capacity
Rule: lift only if (fair − ask) ≥ taker_fee_per_contract + 3c for YES (mirror for NO).
Example: bracket ask 0.16 left from before a +$150 move; sibling-implied fair now 0.30.
Fee for C = 20 at P = 0.16: ceil(0.07·20·0.16·0.84) = ceil(0.188) → $0.19 → ~0.95c/contract
(the small-order ceil rounding matters; with the July 2026 centicent rounding it is 0.94c).
Edge = 30 − 16 − 0.95 ≈ +13c/contract on 20 contracts ≈ $2.6. By construction every trade
clears ≥ 3c net vs the sibling mid at the time of the trade; realised edge depends on whether the
sibling mid was itself right (it should be, being the deep book).
Capacity: limited to the stale size (often 1–50 contracts) and to frequency, which is unknown and
probably low. Sizing caps (≤ $50 per market, ≤ $150 per hourly-event subject across KXBTC+KXBTCD)
are not binding. Budget: assume ≤ $10/day until the shadow shows otherwise.

## Kill condition (pre-declared)
- Shadow 7 days: count qualifying events (trigger + unchanged stale quote + ≥ 3c net). Shelve if
  < 10 events/week across BTC+ETH, or if in ≥ 50% of events the stale quote is gone by the next
  fast tick (i.e. we could not have filled realistically).
- Live: kill after 50 fills if mean (sibling mid at fill+10 min − fill price) < +1c/contract, or
  net P&L < 0 after 21 days.

## Risks and failure modes
- Sim-vs-real: the paper engine may fill us at a quote that, live, a faster bot would have taken
  first. Treat paper P&L as an upper bound; require the "still there next tick" statistic.
- The sibling may be the stale one (both books lag together); require the sibling spread ≤ 2c.
- Thin capacity means it cannot carry a pod alone; it is a bolt-on to CRYPTOVOL-001.
- Lesson "a ladder is one SUBJECT": a pickoff on several brackets of one event after one jump is
  one bet on spot direction; size as one subject.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi KXBTC-26DEC0118 brackets (Kalshi MCP get_market / get_event_odds, 2026-12-01 22:30Z)](https://kalshi.com/markets/kxbtc/bitcoin-range/kxbtc-26dec0118) — near-spot bracket touch sizes 1–264 contracts; far brackets YES ask 0.01 with 3.9k–29k size; ~186 strikes at $100.
- [Kalshi KXBTCD-26DEC0118 (same tools)](https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/kxbtcd-26dec0118) — deep threshold books (~900–1,800 per level).
- [Coinbase Exchange: Get product ticker](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-ticker.md) — keyless; bid/ask/price/time; Coinbase recommends WebSocket over polling.
- [Coinbase Exchange: Get product candles](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles.md) — granularity 60 s…1 day; max 300 candles per request; keyless.
- [Coinbase Exchange REST rate limits](https://docs.cdp.coinbase.com/exchange/rest-api/rate-limits.md) — public endpoints 10 req/s per IP, burst 15, HTTP 429 beyond.
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker formula; centicent rounding.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXBTC/KXBTCD-26DEC0118 (public MCP) — checked: rules and threshold depth (~10.9k at T60199.99 ask) consistent; 22:30Z bracket touch sizes not re-observable near close.
- https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-ticker.md — opened; keyless (security: []), bid/ask/price/time, recommends WebSocket. Found.
- https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles.md — opened; 60 s to 1 day granularity, 300 candles max, keyless. Found.
- https://docs.cdp.coinbase.com/exchange/rest-api/rate-limits.md — opened; 10 req/s per IP, burst 15, HTTP 429. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf — opened; effective 2026-07-07; taker round-up(M·0.07·C·P·(1−P)), maker round-up(M·0.0175·…) with M defaulting to 0 unless the series is in the Non-Standard Fees table; rounding is to the centicent; no settlement fee; cancels free.
- fee arithmetic: correct (0.07·20·0.16·0.84 = $0.188 → $0.19 = 0.95c/contract; centicent $0.1882 = 0.94c).
