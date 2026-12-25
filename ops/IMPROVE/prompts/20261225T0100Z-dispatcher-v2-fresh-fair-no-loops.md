# Dispatcher v2: fresh inputs, one fair queue, no loops (Fable improvement run, 2026-12-25 01:00Z)

## Goal and why
The fund's only engine of edge discovery is about 144 Sonnet bell slots a day. `ops/dispatch.py` decides what each one
does, and the audit shows it is spending most of them on nothing. Fix the dispatcher so every bell lands on the most
valuable job that is actually due. No model, feed or backtest improvement pays until this does.

Evidence (`ops/sessions.jsonl`, 2026-12-19 to 12-25 00:40Z, 346 `done` records):
- **quant:P8 was 91 of 129 quant shifts, and 66 of the last 109 sessions (61%)**. The same hourly id was done up to 5
  times (`quant:P8:2026122419`, `...420`); 66 sessions in the last 24 h closed "nothing built / no new input". Cause:
  `if kind == "quant" and nb < 3: hrs += min_h` makes any desk with fewer than 3 bots overdue for ever, and the King's
  4x weight then puts it first for ever. Meanwhile P1, P3, P5, P6, P7 got ONE quant shift each in 24 h, and the King's
  own trader waits 6 h behind its quant loop (`ops/requests/P8-dispatch-short-desk-loop.md`).
- **PM `shift` has run 0 times in six days.** Desk jobs are inserted before PM shifts at the same priority and are never
  not-overdue, so seat / allocate / retire never happens on schedule. 52 SHIP gate verdicts, 13 ideas "gated", 14 bots
  live, about $62k of $1M allocated; traders write "asked PM to retire P7-01", "PM asked to seat m5/m6" to nobody.
- **`eng_requests` has run 0 times**: 25 request files open, several of them measurement bugs that cost money (closed
  perp books read as live, funding 3x the real rule, snaps backtests that cannot fill NO-side takers).
- **`rework:P7` was done 91 times** for a gate record whose file had been dropped
  (`ops/requests/P7-rework-queue-dropped-files.md`).
- **Stale checkout**: bells start on a detached HEAD, the prompt's `git pull` fails, `next` plans on a stale
  `sessions.jsonl`: `research_daily` done 39 times in 6 days, `cro_daily` 33, `cio_weekly` 7
  (`ops/requests/CIO-dispatch-stale-checkout.md`, seven occurrences documented).
- `done` without `--id` marks the newest claim in the file, which after a rebase can be another bell's
  (`quant:P8:2026122206` carries research_daily notes; 5 ids have more `done` than `claimed`).
Roughly two thirds of all sessions so far were duplicates or empty repeats.

## Exact behaviour
1. **Fresh inputs.** `next` (and `status`) run `git fetch origin main` first. `next` then rebases a clean checkout onto
   `origin/main` (works on a detached HEAD), and if `ops/dispatch.py` itself changed, re-executes once so the newest
   dispatcher plans. Sessions are the union of the local file and `origin/main:ops/sessions.jsonl`. If the checkout
   cannot be rebased, plan from origin's sessions anyway and print a `STALE CHECKOUT` note. `--no-push` (tests, offline)
   skips all of it. A failed fetch degrades to the old behaviour with a note.
2. **A done id is never offered again**, and no desk job is re-offered within `MIN_GAP_H` (1 h) of that desk's last
   shift in the same role.
3. **One stride queue for TRADER, QUANT and PM** per desk, plus Engineering requests and the research backlog as
   streams: `urgency = hours since last / period x standing weight`; overdue (hours >= period) first, then by urgency.
   Periods: trader 3 h, quant 6 h (3 h while the desk has fewer than 3 bots: this replaces the additive boost and keeps
   "short desks build first"), PM 8 h (locked `PM_MIN_SHIFT_EVERY_HOURS`), engineering requests 6 h (2 h while 10+ are
   open) at weight 2, research backlog 12 h at weight 1. Locked `SHIFT_WEIGHTS` are used unchanged.
4. **Rework** counts only gate records whose strategy file still exists, and its id is keyed by the newest `checked`
   time, so one failed admission is one rework shift.
5. **Deferral.** `done --defer-hours H` records `defer_until`; that desk's same-role job is not offered before it,
   capped (quant 8 h, trader 6 h, PM 8 h) so nobody can park a desk. For "every open test is date-gated".
6. **`done` marks this checkout's own claim**: `next` remembers the claimed id in `.git/kc_dispatch_claim`; `done`
   without `--id` uses it and otherwise prefers the newest claim that has no `done` yet.

## Files and contracts
- `ops/dispatch.py` (Head of Engineering only, with tests): `plan()` stays a pure function and keeps its signature
  (new optional `rework_keys`); item fields and prio numbers unchanged (0 emergencies, 1 rituals, 2 overdue streams,
  3 not-yet-due streams); `tests/test_perps.py::test_dispatch_desk_jobs_quant_first_then_trader` and
  `scripts/drill.py` call `plan()` and must keep passing.
- `tests/test_dispatch.py`: regression tests for each item above, including a real two-clone git test of the stale
  detached checkout and a simulated day.
- `roles/QUANT.md`, `roles/TRADER.md`, `roles/PM.md`, `roles/ENGINEERING.md`, `roles/_COMMON.md`, `CLAUDE.md`:
  one line each where the behaviour changes what an agent types.
- Never: `fund/risk.py` locked values, `data/`, any scheduled task.

## Plan
1. Add `merge_sessions`, `sync_checkout`, `resolve_claim`, the claim file, `--defer-hours`.
2. Rewrite the desk-shift block of `plan()` as one stream list; add `done_ids`; rework keys; file-exists filter.
3. Tests; then replay the real context (`_context()` + real sessions) through a simulated 24 h of bells and read the
   distribution by kind and desk.
4. Delete the three request files this answers and reply in the desks' NOTES.md / ops/cio/NOTES.md.

## Edge cases
- No remote / fetch fails / rebase conflicts / dirty tree / no git identity: never crash, never lose a local claim.
- A desk with 0 bots has no trader job. A probation desk (weight 0.5) still gets every job once overdue.
- An engineering stream that has never run is overdue since the fund's birth: it goes first once, then rotates.
- `defer_until` far in the future is capped from the `done` time. Old records without the field are unaffected.
- Emergencies and rituals keep their own once-only guards; `done_ids` only adds to them.

## Acceptance checks
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- On today's real context the head of the queue is no longer `quant:P8`; in a simulated day (96 bells) every desk gets
  trader, quant and PM shifts, the King gets more than any other desk but under a third of all bells, no desk-role
  repeats inside an hour, and Engineering gets at least 4 shifts while 25 requests are open.
