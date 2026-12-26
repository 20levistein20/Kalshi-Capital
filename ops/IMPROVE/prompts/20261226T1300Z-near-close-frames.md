# Near-close frames: keep the two-minute quotes of every ladder in its last hours (2026-12-26 13:00Z, Fable)

## Goal and why (audit evidence)
The fund's only lead lives in ONE quote: NO on KXNATGASD rungs with a YES mid of 10-25c at the last hourly candle
before the close (+10.31c, t 3.98, 2 losing days of 41 on the grown history; +1.95c two hours out). P3-03 was seated
on it at 07:15Z and trades it first on 12-28 from about 20:45Z. Three facts from the desk's own notes say the fund
cannot check or time this lead on its own books:
- Recorded frames come every 30.6 minutes (slow ticks). "None lies in 0.9-1.1 h, so the cell's 1.0 h quote cannot be
  replayed on recorded books" (pods/P3/NOTES.md, quant, 12-26). The bot enters at h 1.14 or h 0.73, whichever slow tick
  falls in its window.
- "On 8 band rungs at ~1.2 h, 7 of 8 had left the band by ~0.75 h and the NO ask plus fee was 9.6c dearer": the price
  moves by the size of the whole edge inside one recorded step, and nobody can see where.
- Displayed size is bimodal (500 or under 10): depth changes inside the hour too.
Meanwhile the engine ALREADY fetches top of book with size for the whole universe (1,417 markets) on every fast tick,
every 120 s (`kalshi.fetch_light`), uses it for marks and maker fills, and throws it away: only one tick in fifteen is
written to `data/snaps`. Backlog item 2 (one-minute candles from Kalshi for the last two hours) needs new venue calls
this session cannot test (the allowlist blocks the API) and gives closes without size. Keeping what the engine already
holds costs no venue call, gives real quotes with displayed size every two minutes, and starts with the very first
event P3-03 trades. Every desk with a daily or weekly ladder (P1 Brent/WTI, P4, P6, P7, P8) gets the same thing.

## Exact behaviour
1. New module `engine/fine.py`. On every LIVE tick (fast and slow) whose snapshot is ok, `fine.step` writes one frame
   `data/fine/<UTC day>/<HHMMSS>.json.gz` = `{"ts", "ok": true, "fine": 1, "markets": [...], "perps": {...}}` holding
   every market that is active, not stale, quoted on at least one side and closes within `fine.hours` (default 3.0)
   after now; rows carry the same fields as a `snaps` frame except `title`; nearest close first, at most
   `fine.max_rows` (600). The perps of the tick go in with the snaps fields (the ladder next to its reference at the
   same instant). No row, no file. A tick closer than `fine.min_gap_s` (60) to the previous fine frame writes nothing.
2. On slow ticks `fine.step` also files every finished raw day into `data/meta/panel/fine/<day>.jsonl.gz` with the
   panel's own lossless encoding, reads it back, keeps it only if it decodes to the same frames, and deletes a raw fine
   day only when it is older than `fine.raw_keep_days` (2) AND its filed day exists. A fault keeps the raw files.
3. Nothing in `fine.step` may cost a tick: the runner wraps it; stats go to `health.json` (`stats.fine`).
4. Readers: `fine.frames(data, start, end)` (time order, raw where it exists, filed otherwise, each frame flagged
   `fine: 1`); `panel.frames(data, start, end, fine=True)` merges them with the full frames in time order (full frame
   first on a tie). The default of `panel.frames` is unchanged, so no existing study or backtest changes.
5. `scripts/cell.py`: the recorded section reads the merged stream, and a new table "Entry time on recorded books"
   scores the cell at 120, 90, 75, 60, 45, 30, 20 and 10 minutes before the close (window +-5 minutes): close days,
   net a day, losing days, rungs in the band, median and 10th percentile displayed size.
6. `scripts/status.py` prints one line of fine coverage. roles/_COMMON.md tells every role it exists and what it is not.

## Files and contracts
- `engine/fine.py` (new), `engine/runner.py` (one wrapped call), `engine/panel.py` (`frames(..., fine=False)`),
  `config/fund.json` (`fine` block with `_doc`), `scripts/cell.py`, `scripts/status.py`, `tests/test_fine.py`,
  `roles/_COMMON.md`, `DATA_SOURCES.md` if it lists ledger streams. Commit trailer `Role: Head of Engineering`.
- No new network call. No change to snaps, the panel's quotes, the recorder's episodes, fills, marks, risk or any
  locked value. Never write `data/` from the session: only the engine does, once it pulls main.
- FUND.md section 1 in full.

## Plan
1. fine.py: conf, select, write, file_days, prune, step, frames. 2. Hook in run_tick after the recorder, before health.
3. panel.frames(fine=True) with heapq.merge. 4. cell.py table. 5. status line, docs. 6. Tests. 7. Full suite, validate,
drill. 8. After push: wait for the engine to pull main, sync, and read `stats.fine` and the first files.

## Edge cases
- A market with `close` missing, in the past, or beyond the horizon: not recorded. Status other than active: not recorded.
- Hourly series (KXPLATINUMH, KXPALLADIUMH) are always inside the horizon: bounded by `max_rows`.
- A day with raw frames that fails to decode back: filed file removed, raw kept, reported in `failed`.
- Replay, sim and tests (`snapshot=` passed): no fine frame is written (live ledger only), like the tape archive.
- Tie between a slow frame and the fine frame of the same tick: both are yielded, full first; `collect` keeps one.
- Size: about 30 rungs a ladder, 90 frames a ladder-close, a dozen ladders a day: a few MB of raw files a day, pruned
  after two days; the filed day is run-length encoded.

## Acceptance
- `python3 -m pytest -q tests` (new tests: selection, cap, no-file-when-empty, min gap, filing round trip, prune only
  after filing, failure keeps raw, merged reader order, default reader unchanged, runner calls it on live ticks only and
  survives its failure, cell entry-time table on synthetic fine frames).
- `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- Live: after the engine picks the commit up, `health.json` carries `stats.fine` with no `err`, and `data/fine/` holds
  frames two minutes apart for whatever closes within three hours.
