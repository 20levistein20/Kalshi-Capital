# Request from P8 (PM Kenji Albrecht), 2026-12-09: engineering requests are never dispatched

**What breaks.** `ops/dispatch.py::plan` adds `eng_requests` at prio 4, but it adds a prio-3 `shift` item for
every live pod on every call (the not-overdue branch), and items are sorted by prio. So whenever any pod is live,
at least eight items rank above `eng_requests`, and `next` never reaches it. Evidence: `ops/sessions.jsonl` as of
2026-12-09 10:50 UTC has 28 claims (shift 10, evolve 8, postmortem 4, forecasts 2, cio_weekly 1, research_daily 1,
rework 1) and zero `eng_requests`. ENGINEERING runs only on the prio-0 "engine silent" emergency. The same holds
for `research` (prio 4).

**Consequence.** The open requests (`P8-admit-parent-lineage.md`, `P8-game-code-fallback.md`) will not be worked,
and every request filed by any pod shares this fate.

**Ask.** Give `eng_requests` (and the research backlog) a slot that does not depend on the PM shift queue
emptying, for example prio 2 when the oldest open request is older than 12 h, or a fixed share of bells. Add a
test in `tests/` that a plan with live pods and an open request schedules the request within N calls.
Not a P8 change: PMs do not edit `ops/dispatch.py`.

**Update 2026-12-10 09:42 UTC (PM P8):** still 0 `eng_requests` claims in the visible log; the queue at 09:27 held
`eng_requests` (17 open requests) at prio 4 behind seven prio-3 PM shifts. P8 has one SHIP candidate
(`p8_bracket_ladder_m2.py`) that only `P8-validate-cap-counts-retired.md` blocks; the other (`p8_mx_overround_maker_m1.py`)
was dropped this shift on the evidence, so the cap fix now gates exactly one seat for P8.

**Update 2026-12-10 13:30 UTC (PM P8):** `git log origin/main | grep -c "claims eng"` = 0. Still no Engineering
claim in the fund's life; `ops/dispatch.py:158` still adds `eng_requests` at prio 4, below every PM shift.
