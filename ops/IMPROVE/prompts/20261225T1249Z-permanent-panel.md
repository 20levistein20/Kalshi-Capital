# Implementation prompt: the permanent panel (quotes and outcomes that never roll off)

Written by the Fable improvement run of 2026-12-25 12:49Z. Role for every commit: `Role: Head of Engineering`.

## Goal and why (audit evidence)
- The fund has no proven edge and almost no capital at work (5 live bots, no fill since a retirement flatten at 12-25 02:16Z, AUM $1,000,240).
  The desks are honest and keep reaching the same verdict: "unproven, n = 3 closes" (P6 12-24, bar 10), "2 episodes"
  (P3), "3 independent bets" (P7-01, P8's crown), "one Thursday so far" (P2). The binding constraint on finding and
  proving an edge is the number of independent settled events, not ideas (about 200 idea files, 75 backtests).
- The sample cannot grow as built. `engine/store.prune_snapshots` deletes raw frames after
  `tick.snapshot_retention_days` = 7 and `settled.json` drops results after 30 days. Frames start 12-19 23:36Z, so the
  first whole day (12-20, 48 frames) is deleted at 12-28 00:00Z and one more every day after. The calibration scan
  (2,916 observations, 320 events, 261 frames today) would stay at about one week for ever; P6's own power note asks
  for 286 to 795 event clusters. Backlog item 3 of the previous run, now with a date on it.
- Raw frames cost 1.4 to 1.9 MB a day gzipped, mostly static fields repeated 48 times a day, so "keep everything raw"
  is 600 MB a year in every bell's checkout. A lossless run-length day file is about 0.3 MB.

## Exact behaviour
1. New `engine/panel.py`, no network. Under `data/meta/panel/`:
   - `quotes/<UTC day>.jsonl.gz`: one finished day of frames. Header line `{"v","day","ts":[],"ok":[],"n","p","hasp"}`,
     then one line per market (`"k":"m"`) and per perp (`"k":"p"`): `{"id","g":{group: [[i0,i1,values],...]}}`, a run
     of frame indexes over which the group's values did not change. Groups: quote, activity, and "r" = every other
     field as a dict. It must decode to exactly the frames read (order of markets inside a frame is free).
   - `outcomes/<YYYY-MM>.jsonl`: `{"id","res","ts"}` appended once per UTC day for results not yet filed;
     `state.json` holds the ids filed and still in `settled.json`.
2. `panel.step(cfg, data, settled, now)` on every live slow tick, before the prune: file every raw day older than today
   that has no day file (oldest first, `panel.max_days_per_tick`), read the file back, and delete it again if it does
   not equal the frames read. Stats to `health.json` `stats.panel`: built, failed, days, missing, outcomes.
3. The runner prunes raw frames only when `panel.safe_to_prune` (every day the rule would delete has a day file). A
   failed or broken panel sets `prune_held` and keeps the raw frames. Replays, sims, tests and the drill (snapshot
   passed in) behave exactly as before and never write a panel.
4. Readers: `panel.frames(data, start, end, with_source)` yields raw frames while the day directory exists and the
   decoded panel day after; `panel.outcomes(data)` is the panel's results with `settled.json` on top;
   `panel.coverage(data)`.
5. `scripts/calibration.py` and `scripts/backtest.py` (`ledger_snaps`) read through those two functions, so their
   samples keep growing. The calibration header says how many frames came from the panel.
6. `config/fund.json`: `panel` section; `tick.snapshot_retention_days` 7 -> 14 (raw frames are what the recorder and
   the frame cache read; two weeks is 20 MB).

## Contracts to respect
- Only the engine writes `data/`. Never edit `data/` from a session: develop on a copy in the scratchpad.
- A fault in the panel may never cost a tick and may never lose data (hold the prune instead).
- No look-ahead is introduced: a frame holds nothing later than its `ts`; an outcome keeps its venue settle time and
  the callers keep revealing it only after that time.
- Locked values in `fund/risk.py` untouched. No strategy file touched.

## Plan
1. Write `engine/panel.py` (encode, decode, build_day with read-back check, step, readers).
2. Build it from a copy of the real ledger; measure size and time; confirm all days round-trip.
3. Hook the runner (live slow tick only), switch the two readers, config, `engine/store.py` layout line.
4. Tests in `tests/test_panel.py`; roles/_COMMON.md tells every agent to read history through the panel.

## Edge cases
One-sided quotes (fields missing), a market that appears late or leaves, a static field that changes during the day
(close moved), frames without `perps`, frames with `ok` false, an unreadable raw file, a duplicate id in a frame,
today's unfinished day (never filed), results that leave `settled.json` (must stay in the panel, never be appended
twice), a day directory that is empty, the panel disabled.

## Acceptance checks
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` all green.
- On a copy of the real ledger: all six finished days built and read back equal; after deleting four raw days and
  emptying `settled.json`, `calibration.build_observations` returns the identical 2,916 observations and
  `backtest.ledger_snaps` the same 261 frames.
- Day files about 0.3 MB; the step takes about 2 s for the six-day bootstrap and about 1 ms on a tick with nothing to do.
- After the engine picks the commit up: `health.json` `stats.panel` shows `missing` 0 and no `prune_held`; from
  12-28 the calibration header shows frames "from the permanent panel" and a frame count that no longer falls.
