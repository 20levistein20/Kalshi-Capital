# Perp candles kept for good, and perps in `backtest.py --mode history`

Written by the Fable improvement run of 2026-12-26 18:50Z. Role for every commit: Head of Engineering.

## Goal and why (audit evidence)

The fund's central thesis is relative value between a Kalshi ladder and the Kalshi perp of the same underlying. It
cannot be tested on Kalshi's own history today, and the data that would let it be tested is being deleted a day at a
time.

1. `scripts/backtest.py --mode history` replays 120 close days (2026-08-22 to 12-19, 27,713 settled rungs, 696,150
   hourly quotes) with NO perps. Every ladder bot that prices from a perp `ref` makes 0 fills there: P4-05, P4-06,
   P8-03, every `*_ladder_fair` and `*_ladder_perp` file. P7's quant on 12-26: "3 copper bots, 0 fills,
   perps-dependent, uninformative". Of 49 strategy files, the ones the desks seated at launch are almost all of this
   kind, and their only real-data test is 8 recorded days.
2. `engine/perptape.backfill` REPLACES `data/cache/perp_candles.json` once a day with the last `candle_days` (30)
   days. Measured now: the cache was written 12-26 01:25Z and every perp that existed then starts at exactly
   11-26 02:00Z (WTI 466 rows, Brent 464, HH 479, gold 714, silver 714, copper 479, platinum 512, palladium 512,
   aluminium 480; RBOB and diesel start 12-10 16:00Z, TTF 12-22). So the venue serves at least 30 days and probably
   more, the cache never grows, and the overlap of perp candles with the ladder history (which ends 12-19) is 23 days
   today and loses one day at every refresh. The next refresh is about 12-27 01:25Z.
3. Ledger since the last run (5.2 h): engine clean (tick 319, 0 errors), 30 bell jobs done (10 quant, 10 trader, 8 PM,
   2 engineering), nothing seated except P6-05 (an information seat), 10 quant shifts and every one "nothing seatable"
   or "date-gated". The desks are waiting for closes; a backtest on 100+ past closes is what they cannot run.

This run fixes both: (a) the engine files every hourly perp candle it ever fetches into a permanent archive and walks
backwards to 130 days in chunks of the request shape that already works; (b) history mode puts the perps of each hour
into the frame, so a perp-priced ladder bot trades on Kalshi's history through the real engine.

## Exact behaviour

### A. The archive (`engine/perptape.py`, engine-written, under `data/meta/panel/perp_candles/`)
- One file per ticker, `<TICKER>.json`: `{"ticker": T, "rows": [[ts, open, high, low, close, volume], ...]}` sorted by
  ts, ts unique. `_state.json`: `{"seeded": <cache ts archived last>, "deep": {T: {"done": bool, "why": str,
  "tries": int, "lo": ts}}, "last": {...stats of the last call...}}`.
- `archive_candles(data, candles)`: union by ts per ticker; a fetched row replaces an archived row of the same ts;
  rows that are not `[number ts, .., number close > 0]` are dropped; a ticker file is rewritten only when it changed.
- `deep_backfill(data, cfg, now, http, calls)`: at most `calls` GETs. For each candle ticker not `done`: `lo` = its
  earliest archived ts (skip a ticker with no archived row); floor = now - days * 86400; if lo <= floor + 3600: done
  ("reached"). Else one `fetch_candles(cfg, T, max(floor, lo - chunk_days * 86400), lo - 1, 60, http)`; keep rows with
  start <= ts < lo; none kept: done ("empty": the venue has nothing older, e.g. a perp listed later); else archive
  them. An exception: tries += 1, the error kept (120 chars); tries >= 5: done ("error"). Never raises.
- `backfill()`: after a daily refresh write, archive the new candles; on every other call (slow ticks) archive the
  cache once per cache stamp (so the first slow tick after deploy saves 11-26 before the 01:25Z refresh drops it), then
  run the deep step. All of it inside one try/except: the cache, its return value and every existing test of
  `backfill` are unchanged. Disabled by `perps.candle_archive.enabled: false`.
- Config `perps.candle_archive`: `{"enabled": true, "days": 130, "chunk_days": 30, "calls": 2, "_doc": ...}`.
  130 days covers the ladder history's first day (08-22). 12 tickers x at most 4 chunks at 2 calls per slow tick is
  about a day of slow ticks. The deep GET is the daily GET with an older window: no new endpoint, no new spelling.
- Reader `engine.panel.perp_candles(data)`: `{ticker: rows}`, archive and cache merged (cache wins on equal ts).
  `panel.perp_candle_coverage(data)` for `status.py`, which prints one line (tickers, first and last day, deep state).

### B. Perps in history mode (`scripts/backtest.py`)
- `history_replay(..., cfg=None, perps=True)`: with cfg and perps, each frame carries `perps`: for every TRADED perp
  (`perps.tickers`, never `candles_only`) that has a candle ENDING at the frame's ts, the same quote candles mode
  builds: close -+ half the ledger's median open-book spread (5 bps full when the ledger has none), depth 500,
  `ref` = the ledger bars' real index as of the step where there is one, else the close; `open` 1. No candle at that
  hour: no quote for that perp (it was closed; a bot reading `ctx.perp()` gets None and must not trade on it).
- An hour with perp candles and no ladder quote is still replayed as a perps-only frame (from the first perp candle
  on) so the engine's 30-min bar history has no holes; an hour with neither is not a frame.
- The sandbox is seeded with the candle history (`panel.perp_candles`, all of it): `ctx.perp_hist(res="hourly")`
  works as live. Nothing later than `now` is ever served: `PerpHistory` cuts at the frame's own time (existing
  contract, re-tested here with a bot that records the newest candle it can see).
- `--no-perps` reproduces the old mode. A bot that reads no perp must give the SAME fills and P&L either way.
- Report: one extra line (perps on N of M frames, first to last, which tickers, ref real or close, the spread
  assumption source), `info["perps"]` in the JSON, and the "0 fills" hint now says how many frames had perps.
- Candles mode reads `panel.perp_candles` too, so `--mode candles --days 90` works once the archive holds 90 days.
  Its default window (30 days) and warm-up are unchanged while the archive equals the cache.

## Contracts to respect
- Nothing in `fund/risk.py`. No seated strategy file edited. `data/` written only by engine code at run time, never by
  this session. No new endpoint, no account or order path. The cache file and `ctx.perp_hist` behave as before.
- Look-ahead: a perp quote at frame ts T is the candle whose period END is T; the ladder quote of that frame is the
  closing quote of the same hour. Same instant. The candle file in the sandbox is cut by `PerpHistory(now=)`.
- State the assumptions in every report: assumed ladder depth (20), perp quote = hourly close -+ assumed spread,
  ref = close where the ledger has no index (basis 0), taker fills only.

## Plan
1. `engine/perptape.py`: `archive_candles`, `deep_backfill`, the hooks in `backfill`; config block.
2. `engine/panel.py`: `perp_candles`, `perp_candle_coverage`; `scripts/status.py`: one line.
3. `scripts/backtest.py`: `_candle_quote` shared by candles and history, `hist_perps`, `history_replay` with perps,
   seed, `--no-perps`, report lines, candles mode source.
4. Tests: `tests/test_perp_candle_archive.py`, additions to `tests/test_backtest_history.py`.
5. Run every perp-priced ladder file on the history, write `research/notes/perps-in-history-2026-12-26.md`, tell the
   desks in their NOTES.md, update roles/_COMMON.md.
6. pytest, validate --strict, drill; LOG.md; commit; push.

## Edge cases
- Archive file unreadable or absent: treated as empty, rewritten from what is known.
- The venue returns rows outside the asked window, duplicate ts, a forming candle: filtered by the window, unioned.
- The venue answers an old window with an error for every ticker: 5 tries each on different slow ticks, then done.
- A perp listed after the floor (RBOB, diesel, TTF): the first empty chunk marks it done.
- A history replay limited by `--series` to a ladder whose hours have no perp candle (weekends): frames with no perps.
- A history that ends before the first perp candle: 0 frames with perps, said in the report.

## Acceptance checks
- New tests pass; the whole suite, `validate.py --strict` and `drill.py` green.
- `p3_natgas_shoulder_sell_m1.py --mode history --series KXNATGASD`: identical fills and P&L with and without perps.
- At least one perp-priced ladder file that made 0 fills in history mode now trades, and its verdict line is printed.
- After deploy: `data/meta/panel/perp_candles/` exists on the data branch within one slow tick (30 min), holds 11-26
  rows, and `_state.json` shows the deep step moving `lo` back or marking tickers done.
