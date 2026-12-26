# Backtest a bot on Kalshi's own four months of ladders (`backtest.py --mode history`)

Role: Head of Engineering (Fable improvement run, 2026-12-26 00:55Z). Backlog item 3 of ops/IMPROVE/LOG.md.

## Goal and why

Let any ladder bot run through the REAL engine (runner, broker, fees, risk ladder) over the 120 days of settled
ladders, settlement results and hourly closing quotes that `engine/history.py` has filed from Kalshi, and report
what it would have made per independent event. Today a bot can only be replayed on the fund's own recording.

Evidence from the audit (tick 284, 2026-12-26 00:37Z):
- The history is in: 27,713 settled markets on 787 events, 511,029 hourly candles on 10,486 rungs (68 close days,
  10-13 to 12-19; 9,200 older rungs still queued at 24 a tick, about 32 h). No halt, no errors.
- `scripts/calibration.py --history` now sees 27,734 observations on 773 events (was 2,957 on 327) and prints the
  fund's first cells that pass Bonferroni WITH losing events: buy NO on KXNATGASD rungs whose YES mid is 10-25c in
  the last 2 h (31 events, +12.73c net, t 11.1) and 2-6 h (32 events, +9.29c, t 5.1). My own read of the candles:
  54 such quotes, all exactly one hour before the close, every one traded in that hour, mean YES bid 14.2c, mean
  spread 3.8c, YES hit 1 of 54.
- P3's quant built and gated a bot for it in one shift (`strategies/p3_natgas/p3_natgas_shoulder_sell.py`, SHIP).
  Its backtest: "snaps 13 buys, all 4 events won: no evidence. Candles mode: 0 buys (its frames carry no event
  markets)". So the only real-engine evidence the PM can see is 4 events, while 31 to 60 sit on disk. Not seated.
- The same wall on every desk: 9 quant shifts in 6 h, 0 seats, 5 live bots, no fill since 12-25 02:16Z.
  `panel.history_frames` deliberately carries size 0 ("so no backtest can fill on them"), which was right while
  nothing labelled such a fill; it now blocks the one step between a lead and a seat.

## Exact behaviour

`python3 scripts/backtest.py <file> --mode history [--days N] [--hist-depth D] [--series KXNATGASD,KXGOLDD]`

- Frames: `engine.panel.history_frames(data)` (hourly, in time order), streamed, not held in memory (the candle
  store will pass a million rows). `--days N` keeps the last N days of the history; default all of it.
  `--series` keeps only those series (prefix match on the series name), to make a run fast.
- Size: every quoted side of a candle record is given an ASSUMED displayed size `--hist-depth` (default 20
  contracts, so the broker's 50% fill fraction lets a taker have 10 per rung and tick): `ybs`/`nas` when `yb` is
  quoted, `yas`/`nbs` when `ya` is. A crossed or locked record (`yb >= ya`) gets no size and is counted.
  `panel.history_frames` itself is unchanged (sizes 0): only the backtester adds the assumption, and says so.
- Results: `panel.outcomes(data)`. A frame's `resolved` holds only markets whose venue settle time is at or before
  the frame's `ts`, each revealed once (the runner keeps them), and only markets that appeared in a replayed frame.
  One closing frame with no markets, after the last quote, reveals what is still unsettled.
- No perps, no trade prints, no depth ladder, no ext feeds: a bot that prices from a perp `ref` will not trade,
  resting (maker) orders never fill. The report says both.
- `_run` accepts any iterable of snapshots (list or generator) and no longer indexes it.
- Report (in the result JSON under `modes.history` and printed):
  - the usual all / in / out block (time split by `--split`);
  - `events`: per event (nested rungs of one close are ONE bet) net P&L from the sandbox fills (buys, sells,
    settlements, fees); summary n, won, lost, mean, worst, best, t of the event mean, the share of profit in the
    best event, and the same clustered by UTC close day (dailies and weeklies of one day are not independent);
    per-series lines;
  - `untraded_fills`: how many taker fills landed on a quote of an hour in which that rung did not trade (a
    stale-quote flag), of how many;
  - assumption lines: "hourly closing quotes; assumed depth D a side; taker only; no perps".
- `--mode all` is unchanged (sim, snaps, candles): history is opt-in because it takes a minute or two; when the
  history exists `all` prints one line saying how to run it.
- `research/backtests/<stem>.json` keeps the other modes' last results when a single mode is run (today a
  `--mode snaps` run erases the candles result): merge into the existing file's `modes` when the file is for the
  same strategy file, replace otherwise.

## Files

- `scripts/backtest.py`: `history_replay`, `history_events`, `_run` (iterable, `keep_fills`), `report_lines`,
  `main`. Nothing in engine/, fund/ or data/. No locked value.
- `tests/test_backtest_history.py` (new).
- `roles/_COMMON.md`, `roles/QUANT.md`, `roles/PM.md`: one or two lines each: how to run it, what it proves
  (quotes-only, assumed size) and what it does not.
- `ops/IMPROVE/LOG.md`.

## Plan

1. Refactor `_run` to consume an iterable; add `keep_fills`.
2. `history_replay(data, days, depth, series)` -> (generator, info dict filled as it runs).
3. `history_events(fills, markets, untraded lookup)` -> the per-event table.
4. Wire `main`, `report_lines`, the merge of the result file.
5. Tests, then run P3's gated bot on the real history as the acceptance run and put the numbers in the log.

## Edge cases

- No history on disk: `{"skipped": "no Kalshi history yet"}`.
- A held rung with no candle in a later hour keeps its last mark; it still settles from `resolved`.
- A market whose result is missing never settles: counted in `info["unresolved_seen"]`.
- Weekly referee rules run inside the sandbox as in candles mode; the idle rule is off as in every replay.
- Look-ahead: nothing in a frame is later than its ts (panel's contract, tested there); the test here asserts no
  frame before a market's settle time carries its result.

## Acceptance

- `python3 -m pytest -q tests` (all pass, new tests included), `python3 scripts/validate.py --strict`,
  `python3 scripts/drill.py`.
- `python3 scripts/backtest.py strategies/p3_natgas/p3_natgas_shoulder_sell.py --mode history` trades on more
  than 20 events, prints the event table, and its P&L ties to the fills.
- `--mode snaps` on the same file gives the same numbers as before the change (258.15, 13 fills).
