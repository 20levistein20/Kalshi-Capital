# The hold-out vault: the months before 2026-08-22 are read once, by registration, not by default

Fable improvement run, 2026-12-31 00:50Z. Role: Head of Engineering. Kind: honesty of measurement / speed of proving
an edge (the last five runs were data and replay tools; this one protects what they bought).

## Goal and why (audit evidence)

The fund's one scarce asset for PROVING an edge is arriving right now and nothing protects it.

- The 18:40Z run moved the history window from 120 days to a year. At tick 518 (00:37Z) the listing is done: 63,650
  settled markets on 1,901 events (was 31,055 on 936), and the candles are filling newest first: `todo` 24,191 at 24
  calls a fast tick, about 34 h to go. Candle days already reach 2026-08-04 (18 days before the old edge).
- On the settled list, the months nobody has looked at are as large as the months everybody has: KXNATGASD 7,012
  rungs before 2026-08-22 against 5,680 after (back to 03-29), KXGOLDD 3,423 / 2,700, KXSILVERD 3,463 / 2,688,
  KXCOPPERD 3,820 / 3,178, KXWTI 2,601 / 2,615, KXBRENTD 2,253 / 1,470, KXAAAGASD 2,643 / 2,138, the weeklies about
  1.3x. Every in-sample lead of this fund (natgas shoulder t 4.98 on 49 close days after 7 looks, WEEKFAV 13 days
  after 60 cells looked at, the pooled deep favourite t 1.48) was found on the months after 08-22.
- `roles/_COMMON.md` calls the earlier months "a HOLD-OUT nobody has looked at" and asks for the cell to be written
  down first. That is one sentence of prose. In code, EVERY reader returns the whole window by default:
  `panel.history_frames`, `history_markets`, `outcomes`, `prints`, so `cell.py`, `calibration.py --history` and
  `backtest.py --mode history` pool the new months into the old ones the moment the candles land. The backlog's own
  item 1 ("regenerate `calibration.py --history` ... put it in the research daily job") would scan 800+ cells across
  the hold-out in one command and leave nothing unseen. Eight desks with one to three subagents each would do the
  same by accident within a day: a quant who re-runs his cell "to see the new line" has spent the hold-out for it, and
  the first-half / second-half split does not undo that.
- A second cost of the same default: the in-sample window is MOVING (it grows backward for 34 more hours), so any
  number a desk quotes today is not reproducible tomorrow.

What this buys: a result on the hold-out is the first evidence in this fund that is out of sample by construction,
with the number of looks known. That is the difference between "t 4.98 after 7 looks, a lead" and a seat with size.

## Exact behaviour

1. **A boundary in config**: `history.holdout_before: "2026-08-22"` (UTC day; a market whose `close` is before it is
   hold-out), `history.holdout_looks_per_pod: 4`, `history.holdout_looks_fund: 8` (Head of Research / CIO / this
   loop, pod "FUND").
2. **Readers exclude the hold-out by default** (`engine/panel.py`): `history_markets`, `history_days`,
   `history_frames`, `outcomes`, `prints` take `holdout=None|"exclude"|"only"|"all"`; `None` means the process-wide
   mode, `"exclude"` unless `panel.set_holdout(mode=...)` was called. With no boundary configured the argument does
   nothing. So every existing tool and every research script keeps the window it was written on (close >= 08-22), and
   it stops moving. The ENGINE (`engine/history.py`, `panel.coverage`) always reads `"all"`: filing is unchanged, byte
   for byte.
3. **`scripts/holdout.py`**, the only door:
   - `status`: boundary, how much hold-out is filed per series (settled rungs, close days with candles, first day),
     whether the backfill is complete (`data/health.json` `stats.history`: `todo` 0, every series done, no `halt`),
     the registrations on file with their state, looks used per desk and fund-wide, and the t bar the next look faces.
   - `check <ID>`: validates `research/holdout/prereg/<ID>.json`, runs the SAME frozen spec in sample (hold-out
     excluded) and prints the in-sample verdict line to paste into the registration. Never touches the hold-out.
   - `run <ID>`: refuses unless (a) the registration is valid, tracked by git and identical to HEAD (frozen in a
     commit before the look), (b) the ID has no look on file, (c) the desk has looks left, (d) the backfill is
     complete (`--partial` overrides, is written into the look and still spends it). Then runs the spec on the hold-out ONLY, writes
     `research/holdout/results/<ID>.md` and appends one line to `research/holdout/LOOKS.jsonl` (id, pod, tool, spec
     hash, git sha, UTC time, n close days, mean, t, losing days, the bar, the verdict). The verdict is fixed in code.
   - Tools a registration may name: `cell` (series, band, side, h, max_spread: exactly `cell.py`'s cell) and
     `backtest` (a strategy file through `backtest.py`'s history replay: file, series, hist_depth, params; the file's
     sha256 is frozen in the registration). `calibration.py --history` is NOT a tool here: the scanner stays in sample
     for good; it proposes, the vault confirms.
4. **The verdict on a look** (unit: the close day): `TOO FEW DAYS` under 20; `REJECTED` if the mean is <= 0;
   `CONFIRMED` only if mean > 0, at least one losing day, and t >= ONE bar, the same for every look: the one-sided
   Bonferroni value for alpha 0.05 over every look the fund can ever make (8 desks x 4 + 8 = 40: t 3.02); else `NOT
   CONFIRMED`. (First draft: a bar that rose with the number of looks made so far, 1.64 at the first. Rejected while
   building: the error rates of a rising bar sum without bound and it pays to look first. A bar set by the budget is
   valid whatever the order.) A CONFIRMED look is evidence on quotes and outcomes; size is still shown only by a seat
   on recorded books.
5. **`validate.py --strict`** fails on: a look with no registration, no result file, or whose spec hash differs from
   the registration (edited after its look); two looks on one ID; a desk over its budget; a file under `research/`,
   `pods/` or `strategies/` that asks a reader for the hold-out (`holdout="only"`, `holdout="all"`, `set_holdout(`)
   or opens `data/meta/panel/history/` files itself. The eleven study scripts that already open those files are
   grandfathered by name in `research/holdout/legacy_direct_readers.txt` (not cleared: the file says to move them to
   `engine.panel` before a re-run).
6. **Four registrations filed by this run** (pod FUND), each with its in-sample line reproduced by `check`: the
   natgas last-hour shoulder cell (HO-FUND-001), the weekly favourites cell on nine weeklies (002), the pooled deep
   favourite on the nine dailies (003), and the seated P3-03 file as a bot (004). EIA crude, the fourth cell the
   backlog froze on 12-30, has no hold-out rung (first event 09-02): not registered. Nothing is RUN: the backfill is
   not complete.
7. **Roles**: `_COMMON.md` gets one paragraph (what the vault is, the three commands, the budget, what a quant does
   with the 34 hours: register, do not peek); the old sentence (2) is replaced by a pointer.

## Files

- `engine/panel.py` (readers, `set_holdout`, `holdout_before`), `engine/history.py` (`holdout="all"` at its one read).
- `scripts/holdout.py` (new), `scripts/validate.py` (checks), `scripts/status.py` (one line).
- `config/fund.json` (`history.holdout_before`, budgets, `_doc`).
- `tests/test_holdout.py` (new), `tests/conftest.py` only if existing fixtures sit before the boundary.
- `research/holdout/prereg/*.json`, `research/holdout/LOOKS.jsonl` (empty), `research/holdout/README.md`.
- `roles/_COMMON.md`, `ops/IMPROVE/LOG.md`.

Contracts: never write `data/`; no strategy file touched; no locked value; the engine's filing path unchanged
(`history_markets(holdout="all")` at `engine/history.py`); `panel.frames` (recorded frames) untouched.

## Plan

1. `panel`: boundary loader (config, cached, overridable), mode, partition test on `m.close` (fallback settle `ts`);
   thread through the five readers; candle day files skipped by day name (a file is one UTC close day).
2. `engine/history.py`: `seen = set(panel.history_markets(data, holdout="all"))`. Grep for every other engine caller.
3. `scripts/holdout.py`: spec validation and hashing, git checks, health check, `cell` and `backtest` runners under
   `panel.set_holdout(mode="only")` restored in `finally`, verdict, results file, look line.
4. Tests, then the full suite; fix fixtures that sit before the boundary by pinning the boundary off in conftest and
   on in the new tests.
5. Register the four cells with `check`; confirm `cell.py` on the real ledger prints the same in-sample line as
   before the window grew (natgas: 49 close days) and that `only` sees the 18 early days.
6. Roles, config doc, log, commit with the trailer.

## Edge cases

- No boundary in config, or a data dir with no history: every mode behaves as today.
- A market with no `close`: use the settle `ts`; neither: in sample (never silently hold-out).
- The engine must see all markets or it would re-file the hold-out every tick: covered by a test that runs
  `history.step`'s read path with the default mode set.
- `outcomes()` and `prints()` layer the engine's own results on top: those are after 12-19 and are never hold-out.
- A registration edited after commit, or committed in the same working tree but not yet committed: refused.
- A look is one per ID, for good; a re-run prints the filed result and counts nothing.
- A strategy file changed after registration (sha differs): refused.
- `--partial` looks are marked and still spend the budget (a peek on a moving window is a look).
- Bonferroni counts looks fund-wide, so a desk that spends looks on variants raises everyone's bar: the per-desk
  budget caps that at 40 looks.
- Leak already there: 18 early candle days were readable for 6 h; three quant shifts ran in that time. The log says so.

## Acceptance checks

- `python3 -m pytest -q tests` (all, plus the new file), `python3 scripts/validate.py --strict`, `python3 scripts/drill.py`.
- On the real ledger: `panel.history_days(data)` first day >= 2026-08-22 by default, 18 days in `"only"`,
  138 in `"all"`; `len(history_markets)` 31-32k by default; `cell.py --series KXNATGASD --band 10-25 --side no --h
  0.5-1.5` prints 49 close days again (P3's line of 12-29), not a pooled larger number.
- `holdout.py status` lists the four registrations as REGISTERED, 0 looks, backfill incomplete; `holdout.py run`
  on one refuses with the backfill message; with an uncommitted registration it refuses on git.
- `engine/history.py` filing on a fixture is unchanged (existing tests pass untouched).
