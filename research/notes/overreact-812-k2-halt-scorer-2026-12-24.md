# OVERREACT-812 K2 halt-day scorer: pre-registration (2026-12-24, ~03:55Z, before any 12-24 halt)

Script: `research/notes/overreact-812-k2-halt-scorer-2026-12-24.py` (read-only, deterministic, `python3 -I`). Run it after 22:30Z on 12-24 once the engine has synced the afternoon frames (`bash scripts/sync_data.sh`). `--dry-run` runs the same code on 12-23 dailies (halt = close - 3 h): plumbing only, output in `.dry-run.out.txt`.

It implements K2 of `research/ideas/OVERREACT-812.md` unchanged. The gaps in K2's text are closed in the script docstring (G1-G8) before the data exists:
- **G3b**: if fit_event can only interpolate (no s0), near rungs are the 3 two-sided rungs closest to c0 (flagged `fallback-near`). If there is no 0.5 crossing, the event is excluded and listed.
- **G6**: `KXWTIW` closes 60 min after its 18:30Z halt, so its "first frame >= 60 min after halt" cell cannot exist. It is shown for information and does not count. R1 is SUPPORTED only if 3 of the 4 other events (copper, silver, natgas, Brent weeklies) reach D >= 0.8. A missing frame means UNTESTED, never a pass.
- **G7**: R1 KILLED needs D <= 0.5 at the first frame >= 120 min after the halt for both natgas and Brent weeklies. A missing frame there means "not tested".
- **WTIW** is a bracket ladder (`between` strikes). K2's "fit_event" does not apply, so c0 and s0 come from the mid-weighted bracket moments (G3).
- **G8** stale-quote definition and fee-adjusted gap are fixed in the docstring.

## Control reference (descriptive, cannot change a verdict)
On an ordinary day (12-23 dailies, a fake halt 3 h before close) D at +60 min was 0.33 copper, 0.50 silver, 0.58 natgas, 0.67 Brent. It is 0.0 to 0.25 at +18 min and reaches 1.0 only in the last frame before close. So D rises toward close on its own, and a D >= 0.8 at +60 min is not trivial, but a high D close to the ladder's close is not evidence of a carry-forward rule either. K2 as written has no time-to-close control: read D against the minutes left before close. Dry-run stale quotes: 5 observations, all asked at 0.96 (gap +3.7c/ct, sizes 50 to 729), none a seat reason.

## Check
An independent subagent reimplemented G1-G8 from the spec text without seeing the script. It matched on c0, s0, near-rung lists, D at every frame (12-23 dry run), the first-frame D cells and the 5 stale observations. KXWTI was excluded in both (all rungs one-sided at baseline).

## Status of the live run
At registration (12-24 02:58Z frame, 6 frames) no post-halt frame exists, so the verdict run prints UNTESTED cells and exclusions are not final: baselines are re-chosen at halt - 30 min, about 16:30Z for copper.
