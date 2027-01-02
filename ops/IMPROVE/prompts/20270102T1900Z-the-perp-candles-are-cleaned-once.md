# The perp candles are cleaned once, not on every tick of every replay

Role: Head of Engineering (engine change, with tests). Written 2027-01-02 19:00Z by the Fable improvement run.

## Goal, and why this one
A quant shift is 25 minutes. A fine replay (`scripts/backtest.py --mode fine`) is the tool every gate, every
forward-board row and every size question goes through, and it is slow for a reason that has nothing to do with the
strategy being replayed: on every tick `engine/runner.py` builds `perptape.PerpHistory`, whose `__init__` runs
`engine.adapters.perps.clean_candles` over the WHOLE hourly candle history of every perp. In a replay sandbox that
history is the seed (`panel.perp_candles`: about 15,000 rows on 12 tickers), identical on every tick.

Measured on this run (cProfile, `p8_daily_shoulder_pool.py --mode fine --days 2 --no-overrides`, 1,300 ticks,
273.6 s): `run_tick` 262.6 s, of which **`PerpHistory.__init__` 208.5 s (79%)**, all of it in `clean_candles`
(15,612 calls, 12 a tick). Next: `perptape.update` 30.3 s (reads and rewrites the tape and the bars every tick),
`json` decode 28 s in 29,289 `read_json` calls, `write_json` 23 s. The last run sampled the same thing with py-spy
(7 of 12 samples in `clean_candles`) and saw four concurrent replays on a 2-core session die at a 500 s timeout.
The forward board (19 files, `forward.py run`) has not run since 01-02 00:50Z; five files read "not run yet".

A bot that never reads an hourly candle pays the same. Nothing about any result depends on this work being repeated.

## Exact behaviour
1. `PerpHistory.candles` stays a read-only mapping `{ticker: cleaned rows}` whose values are EXACTLY
   `clean_candles(rows)[0]` of the rows it was given: same values, same types (lists of lists, floats bit for bit).
2. A ticker is cleaned on its first read (lazy), so a tick whose bots read no hourly series cleans nothing.
3. The clean is memoised per process by CONTENT, not by file time or object identity: key = `marshal.dumps(rows, 2)`
   (type-exact, no reference flags, so equal bytes means equal content and nothing else), value = the cleaned rows as
   marshal bytes; every hit is decoded into a fresh private copy. So no object is shared between ticks, between
   sandboxes, or with the caller's input, and a consumer that mutates what it got cannot poison a later tick. Bounded
   (LRU, 64 entries). Rows marshal cannot encode are cleaned directly, unmemoised.
4. The look-ahead cut is untouched: `_candle_rows` still cuts at `ts <= now` on every call. Tape and bars untouched.
5. The one observable difference, stated: a ticker whose entry is not a list of rows at all (for example a number)
   used to raise inside `PerpHistory.__init__`, that is in `run_tick` itself; it now raises in the bot that reads
   that ticker (a per-bot error). No such entry exists in the ledger.

## Files
- `engine/perptape.py`: `cleaned_candles(rows)` (the memo), `_CleanedCandles` (the lazy mapping), `PerpHistory.__init__`.
- `tests/test_perp_history_memo.py`: new.
- Not touched: `clean_candles` itself, `engine/runner.py` unless step 4 below says so, every strategy, `data/`,
  `fund/risk.py`, the roster.

## Plan
1. Before any edit: baseline replays from an untouched worktree of HEAD (`--json`): the pool file fine 2 days (reads
   hourly), `p5_reflect_extremum_m1.py` fine 2 days (perp-priced), `p3_hh_ladder_fair.py --mode all` (sim, snaps,
   candles through the same `run_tick`).
2. Implement 1-5 above.
3. Tests: (a) `.candles[t]`, `.get`, `in`, `len`, iteration and `.items()` equal the old eager dict on glitchy rows
   (a dropped close, a clamped wick, a row with no close, junk rows); (b) two histories built from equal content in
   different objects call `clean_candles` once; changed content, or the same numbers as ints instead of floats,
   calls it again; (c) a ticker never read is never cleaned; (d) mutating what one history returned does not change
   what the next one returns; (e) `series(res="hourly")` with `now` equals the pre-change function on a seeded
   history at several `now`s (no row after `now`); (f) the memo is bounded.
4. Profile again. If the candle-file read or `perptape.update` is now the largest single cost AND a fix is read-only
   and keeps every baseline identical, do it in the same commit with its own test; otherwise write the numbers into
   the backlog. Do not cache the tape or the bars across ticks in this run: they are live ledger state written every
   tick, and a stale read there is a ledger error, not a slow replay.
5. Re-run the three baselines on the changed code and diff the JSON with `ran` and wall-clock fields removed.

## Edge cases
- `candles` None, `{}`, `{"candles": None}`; a ticker with `[]`; rows holding None closes; tuple rows (marshal keeps
  list and tuple apart); NaN (equal bytes, so memoised; fine); a dict or object row (not marshal-able or passed
  through: cleaned directly).
- The live loop (`scripts/loop.py`) is one process for about 13 ticks: the memo persists across them. It is keyed by
  content, so the daily candle refresh simply makes new keys; 64 entries is five refreshes of 12 tickers.
- `forward.py run` replays many files in one process: same seed, same keys.

## Acceptance
- `python3 -m pytest -q tests` (709 + the new tests), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- The three baselines are identical after the change: every number, every fill, every event row.
- The 2-day fine replay of the pool file takes less than half its wall time before; record both numbers in the log.
- If any baseline differs by one cent or one fill: revert, ship nothing, log why.

## Outcome (added after the run)
Shipped as written; step 4's second fix was not attempted (the tape and bars are ledger state: backlog 1). The 79%
above is a profiler figure and overstates the share: with no profiler the same replay went from 118.5 s to 58.2 s
(0.49 of the time before). All three baselines identical. 716 tests pass.
