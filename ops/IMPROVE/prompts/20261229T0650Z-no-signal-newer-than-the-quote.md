# The perp index must never be newer than the quote a bot is filled at

Fable improvement run 2026-12-29 06:50Z. Kind: fix a measurement bug (the paper broker pays for a clock artefact).

## Goal and why
Every live tick fetches the event-contract quotes FIRST (scan, then depth, then prints) and the perps LAST
(`engine/fetch.py::live_snapshot`), then stamps the frame with the time the tick STARTED (`engine/runner.py`, `now`).
A bot that prices a ladder or a 15-minute market from a perp `ref` therefore sees an index that is newer than the quote
the paper broker fills it at, and is paid for the difference. No live order could pair those two numbers.

Audit evidence (this run, reproduced from the ledger; first reported by Quant P6 in `ops/requests/P6-ref-ts-after-frame-ts.md`):
- 1,161 recorded frames since 12-27, 10,278 open perp rows: `ref_ts - frame ts` p10 +17.8 s, median +26.1 s, p90 +68.2 s;
  later than the frame in 99.5% of rows.
- `ref_ts` minus the start of the tick's last fetch phase (from `ticks.jsonl` `ph`): p10 -0.8 s, median -0.4 s, p90 -0.1 s.
  The index is live to the second at the moment the perps are fetched, and that moment is after every event quote.
- Median fetch time: slow ticks 69.9 s (95 ticks), fast ticks 29.5 s (1,405 ticks). So the quote a bot takes is up to
  about a minute older than the index it prices it with.
- 291 of the ledger's 292 event-contract taker fills (29,556 of 29,666 contracts) were made by bots whose source reads
  the perps.
- What it is worth near a close (P6, 216 settled 15-minute platinum and palladium events): a perp-ref model takes
  +14.5c a contract (t 3.69) at 3 to 6 minutes left with the same frame's `ref`, and -11.4c (t -3.17) with the previous
  frame's. A fast bot seated on the first number would have booked an artefact as P&L on the fund's most liquid markets
  (about 190 closes a day), and backlog item 1 cannot be judged until the clocks are right.

## Exact behaviour
1. **Live fetch order** (`engine/fetch.py::live_snapshot`): the perps (one paged markets GET and the books) are fetched
   before anything else in the tick: before the caches, the scan, the depth and the prints. Then every perp field of a
   tick (`ref`, `bid`, `ask`, `lv`) is older than every event-contract quote of the same tick, and a ladder bot's fill
   quote has had time to see the index the bot priced from. The perp trade prints (maker fills on perps) stay where
   they are, at the end: prints want to be late, quotes that are signals want to be early.
2. **The tick's clocks are recorded**: `stats["at"]` = seconds from the start of the fetch at which each stage ENDED,
   `{"perps": .., "scan": .., "depth": .., "trades": .., "end": ..}`; the tick row in `ticks.jsonl` carries it as `at`.
   `phase_ms` keeps five numbers that add up to the fetch time: phase 0 is now "perps and caches", phase 4 "external
   feeds and perp prints".
3. **Replays of the frames already recorded** (`scripts/backtest.py --mode fine`): those frames keep their look-ahead
   for ever, so the tool must say so and offer the honest bound.
   - Each replayed frame with open perps is classed "perp ahead" when the median of `ref_ts - ts` over its open perps
     with a `ref_ts` is more than 5 s. The report prints how many frames are, and the median lead.
   - `--perp-lag N` (default 0): each replayed tick gets the perps of the tick N ticks earlier in the recorded stream
     (every recorded tick counts, also one skipped by `--series`); the first N ticks have no perps. The report prints
     the median age of the served index against the frame time.
   - Verdict: when the strategy's source reads the perps, lag is 0, more than half of the perp frames are "perp ahead"
     and the result is positive, the verdict line ends with `[UPPER BOUND: ...]` and names `--perp-lag 1`. With lag,
     the report says "LOWER BOUND". A result counts only when both agree.
4. Text that says otherwise is corrected: `engine/panel.py` ("nothing in a frame is later than its ts"), the fine-mode
   "NOT THERE" line, `roles/_COMMON.md` (one paragraph for every agent), and the P6 request is answered.

## Files and contracts
- `engine/fetch.py` (order, `at`, comments), `engine/runner.py` (`at` on the tick row), `engine/panel.py` (docstring
  only), `scripts/backtest.py` (fine mode only: `fine_replay`, `run_fine`, `fine_lines`, the CLI flag).
- Tests: `tests/test_fetch_order.py` (new), `tests/test_backtest_fine.py` (new cases).
- Not touched: `data/`, `fund/risk.py`, any strategy file, the broker, the recorder's and the panel's encodings (no new
  key in a frame: `ref_ts` already carries the perp clock and `ts` the tick start).
- Contracts: a failure of the perps fetch never costs the event-contract tick (kept: same try/except); `phase_ms` and
  `phase_req` stay five non-negative integers whose sum does not exceed `ms`; `books_always: false` still picks the
  books from held, resting and watched ids; snaps, history, candles and sim modes produce byte-identical output; fine
  mode with `--perp-lag 0` produces the same fills as before.

## Plan
1. Move the perps block to the top of `live_snapshot` (compute `order` first); mark `m_perps`; build `stats["at"]`.
2. `runner.py`: `row["at"]` next to `ph`.
3. `fine_replay(..., perp_lag=0)`: record each tick's perps once in `out()` before the series skip, serve the lagged
   one, count ahead frames and leads; `run_fine` passes it; `fine_lines` and the verdict suffix; `--perp-lag`.
4. Tests, then the whole suite, validate, drill.
5. Run fine mode on a perp-priced file with lag 0 and 1 and file the first output.

## Edge cases
- A tick with no perps configured, or a perps fetch that raises: `at["perps"]` is still there (time spent), no perps.
- A perp that is closed has an old `ref_ts`: only open perps with a `ref_ts` enter the "perp ahead" median.
- A full frame merged with the fine frame of the same tick is one tick for the lag, not two.
- After the fix `ref_ts - ts` is about +1 s (the perps are the first request): under the 5 s line, so new frames are
  not flagged and the report shows the share falling as days are added.
- A bot that trades a PERP on a signal read from ladder quotes now has the reverse order (quotes up to a minute newer
  than the perp book). No live bot does; the role text says so.
- `ctx.now` is still the tick start: a bot thinks a market has 30 to 70 s longer to live than it has at the fill. Not
  changed here (it moves the slow-tick schedule); logged for the backlog.

## Acceptance
- New test: with a fake `http` and stubbed adapters, the first calls of `live_snapshot` are the perps' and the scan
  comes after; `at` has the five keys in non-decreasing order; a perps fetch that raises still returns an ok snapshot.
- New tests: `--perp-lag 1` serves the previous tick's perps and none on the first; ahead frames are counted on old
  frames and not on perps-first frames; the verdict suffix appears only for a perp-reading file with lag 0.
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- Fine mode on the recorded days prints the perp-clock line with a median lead near +26 s.
