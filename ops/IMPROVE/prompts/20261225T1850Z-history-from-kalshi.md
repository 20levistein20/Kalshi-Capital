# History from Kalshi itself: eight weeks of settled ladders, prints and hourly quotes (Fable run 2026-12-25 18:50Z)

## Goal and why
The fund has recorded quotes since 2026-12-19 23:36Z: six days, 5 to 7 events per daily series. Every desk note of
the last 24 h ends the same way: "unproven, n = 3", "UNDERPOWERED", "nothing measured on 5+ event-days". In the last
6 h 34 bell jobs finished (10 PM, 10 trader, 9 quant, 4 engineering, the CRO's daily) and seated nothing; 5 bots are live, no fill since
12-25 02:16Z, AUM $1,000,287. The engine is clean (750 ticks in 24 h, 0 errors, panel built six days, outcomes
caught up). Nothing is broken; the binding constraint is the sample, which grows one day a day.

Kalshi's public API still serves settled markets (result, `expiration_value`) and hourly bid/ask candles per
market; P4 measured about 55 days of rungs still answering. That is about 8x the events per series the fund has,
today, and it rolls off a day a day. This is backlog item 1 ("the 10x lever").

The session shell cannot reach Kalshi, so nothing can be run against the venue from here. The spellings were read
from docs.kalshi.com during the run (see "What the docs say" below); the module still probes as it goes: it tries the known request variants in order, parses the known field spellings, records a cut
sample of every first response in `data/meta/panel/history/api_probe.json`, and HALTS candle filing (keeping
nothing wrong) the moment a non-empty response does not parse. The next run reads the probe and fixes the parser.

## Exact behaviour
`engine/history.py`, called by the runner once per LIVE FAST tick (never slow ticks, never replays/tests/drill),
wrapped so that an exception is a stats line, never a lost tick. Public GETs only, through the engine's `http`.

1. **Window.** `t1` = ts of the first recorded frame (history never overlaps what the engine recorded itself);
   `t0 = t1 - days*86400` (default 120).
2. **Discover** per configured series (the daily and weekly terminal ladders of the fund's underlyings), paged with
   a cursor kept in the state so it resumes across ticks, in two passes. Live pass, variants tried in order until
   one returns markets: `settled+min/max_settled_ts`, `settled` (no time filter), `min/max_close_ts`; the variant
   that works is remembered. Archive pass (`/historical/markets?series_ticker=`), only when the venue's cutoff
   (`GET /historical/cutoff`, asked once) is inside the window or unknown; its markets are flagged so their candles
   are asked of the archive route first. Each market with a final result and `t0 <= close < t1` is appended once to
   `history/markets.jsonl`: `{"id","m":{static normalised fields},"res","ts","v","vol"}` (`ts` = venue settle time
   via `outcomes.settle_time`). Markets with lifetime volume >= `min_volume` are queued for candles (the recorder's
   own rule: traded markets).
3. **Candles** newest close first (the surest to be served; an archived tail is found last). Batch endpoint `GET /markets/candlesticks?market_tickers=` first; on 400/404/405
   or an unusable body fall back for good to `GET /series/{s}/markets/{t}/candlesticks` (then
   `/historical/markets/{t}/candlesticks` on 404). `period_interval=60`, window `[max(open, close-span), close]`.
   Parsed candle -> `[ts, yb, ya, last, vol, oi]` from `yes_bid.close(_dollars)`, `yes_ask.close(_dollars)`,
   `price.close(_dollars)`, `volume(_fp)`, `open_interest(_fp)`; integer values without `_dollars` are legacy
   cents. Appended once per market to `history/candles/<close day>.jsonl` as `{"id","c":[...]}`.
4. **Halt rule.** A response with candles of which none parses sets `state.api.halt` and stops candle calls.
5. **Budget.** At most `calls_per_tick` (24) HTTP calls and `budget_ms` (15,000) a tick; nothing on a tick whose
   snapshot took longer than `max_snap_ms` (60,000); a 429 sets a 10-minute cool-down. A market the batch does not answer
   for is asked alone; 404 on both routes drops it (counted); `halt_errs` refused calls in a row halt.
6. **Readers in `engine/panel.py`**: `history_markets(data)`, `history_frames(data, start, end)` (hourly frames in
   ts order, `"src":"candles"`, sizes 0 so no backtest can fill on them, market records carry `"hist":1`),
   `prints(data)` (settle_values.json with the history prints under it), and `outcomes(data)` now includes the
   history results (lowest priority). `coverage()` reports the history counts.
7. **Scanner.** `scripts/calibration.py --history` adds the candle frames (labelled, counted separately, written to
   `research/calibration/history.{md,json}`); the default scan is unchanged.
8. **Status and roles.** `scripts/status.py` prints the panel and history coverage; `roles/_COMMON.md` tells agents
   how to read it and what a candle observation is (an hourly close, no size, no trades).

## Contracts to respect
- FUND.md §1: public reads only; `engine/http.py` FORBIDDEN stays; no `/historical/orders|fills`; no credentials.
- `data/` is written only by the engine: this run ships code and tests; the first files appear on the engine.
- `panel.frames()` and the default calibration scan return exactly what they did (asserted by the existing tests).
- Locked values in `fund/risk.py` untouched. Commit trailer `Role: Head of Engineering`.

## Plan
1. `engine/history.py` (state, discover, candles, probe, budget). 2. panel readers. 3. runner hook + config block.
4. calibration `--history`. 5. status line, roles note, DATA_SOURCES/store docs. 6. tests/test_history.py.
7. pytest, validate --strict, drill; a dry run on a copy of the real ledger with a fake API.

## Edge cases
Empty series (no markets in the window) vs wrong variant; cursor loops; a market listed twice; candles after the
close or before the window; one-sided candles; duplicate lines after a crash (readers keep the first); weekly and
daily markets overlapping in the merged frame stream; state lost (rebuilt from markets.jsonl and candle files).

## Acceptance
- New tests cover: variant fallback, paging resume, batch and single candle modes, three candle spellings, halt on
  an unknown shape, budget and 429 cool-down, slow tick does nothing, readers (frames in ts order, outcomes,
  prints), calibration with and without `--history`.
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- Next run verifies live: `stats.history` in health.json on a fast tick, `history/api_probe.json`, counts in
  `python3 scripts/status.py`.

## What the docs say (docs.kalshi.com, read 2026-12-25 during the run)
- `GET /markets`: `status` one of unopened/open/paused/closed/settled; settled-time filters go with `settled` or no
  status, close-time filters with `closed` or no status; limit max 1000. Markets settled before the historical
  cutoff are only under `GET /historical/markets` (`series_ticker`, `limit`, `cursor`; no time filters).
- `GET /markets/candlesticks`: `market_tickers` (max 100), `start_ts`, `end_ts`, `period_interval`; at most 10,000
  candles; `markets[].market_ticker`, `candlesticks[].end_period_ts`, `yes_bid|yes_ask|price.close_dollars`,
  `volume_fp`, `open_interest_fp`.
- `GET /series/{s}/markets/{t}/candlesticks`: same candle shape, 5,000 periods a call, seconds not milliseconds.
- `GET /historical/markets/{t}/candlesticks`: `yes_bid|yes_ask|price.close` (dollar strings), `volume`,
  `open_interest`. `GET /historical/cutoff`: ISO `market_settled_ts`. None declares a security requirement.
