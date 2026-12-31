# Evidence becomes work: a look that can be made, and a verdict that came in, are jobs the dispatcher hands out

Fable improvement run 2026-12-31 18:42Z. Role: Head of Engineering. Kind: dispatcher incentives (last touched 12-25;
the eleven runs since were data and measurement).

## Goal and why (audit evidence)

The fund built two instruments that turn a file into out-of-sample evidence (the hold-out vault, 12-31 01:10Z; the
forward board, 12-31 07:40Z) and nothing that makes anyone act on what they print.

- Seven hold-out looks are registered (HO-FUND-001 to 004, HO-P1-001, HO-P4-001, HO-P6-001) and none is made. They
  become runnable the hour the backfill ends (`data/health.json` `stats.history.todo` 12,791 at 18:40Z, was 16,511 at
  12:39Z: about 690 an hour, so about 2027-01-01 13Z). No job says "run it": the loop's own backlog had "this run makes
  the four looks", which is a Fable run up to six hours late and never the desk's own three.
- A verdict has no owner. HO-FUND-004's registration says "CONFIRMED: the PM may raise the allocation to what the
  displayed size supports"; HO-FUND-002's says "CONFIRMED: a capped Rookie seat is justified for the desk that holds
  the series". Nothing tells P3's PM, or the eight weekly desks, that the result is in. A PM shift comes every 24 h
  (`PM_MIN_SHIFT_EVERY_HOURS`), a weekly ladder closes once a week: a CONFIRMED weekly cell read a day late costs a
  week. The same for the board: `LOSING FORWARD` says "close it and write the null" to nobody.
- The bells are scarce and are spent on waiting. One session an hour (owner, 12-28). Since the last run (13:15Z to
  18:40Z) 7 jobs were done, none failed: three trader shifts ended "no control change", quants P6, P4 and P3 ended
  "nothing built" / "no bot" / "nothing seated", and only P7's quant produced a finding (the power note: a 2c
  favourite cell cannot pass t 3.02 in under 229 close days, so 2 of the 8 board rows can only ever be killed).
  5 of 80 seats are filled, 0.07% of AUM is at work.
- Score at this run: engine correctness 8, data coverage 9, realism of fills/fees/funding 8, live models 3, research
  velocity 6, honesty of measurement 9, competitiveness of the desks 3, on track to a real edge 4.

Expected contribution: every piece of out-of-sample evidence the fund will ever get (seven looks tomorrow, eight board
rows from tonight's 22:00Z closes on) reaches the role that can act on it at the next bell, ahead of any routine
shift, instead of at that desk's next 8 to 24 h shift or never.

## Exact behaviour

New in `ops/dispatch.py`, all pure functions except the file reader:

1. `read_evidence(root, data)` reads, tolerating a missing or broken file: `research/holdout/prereg/*.json`,
   `research/holdout/LOOKS.jsonl`, `research/forward/board.json`, `config/fund.json` `universe.series_by_pod`, and the
   backfill state from `data/health.json` (`stats.history`: complete = `todo` 0, `series_done == series`, no `halt`:
   the rule of `scripts/holdout.py::backfill`). Returns `{"complete", "regs", "looks", "board", "series_by_pod"}`.
   It imports nothing from `scripts/` and never opens the history files.
2. `evidence_jobs(now, ev, live)` returns job dicts `{kind, role, pod, key, why}`:
   - **`look`**: the backfill is complete and a registration has no line in LOOKS.jsonl. ONE job per owner, not one
     per ID: a desk's own IDs go to that desk's QUANT (`look:P4:<IDs>`), the FUND's to RESEARCH (`look:-:<IDs>`).
     The key is the SET of unmade IDs joined with `+` (first draft: the UTC day; changed while building, because a
     desk may decide not to spend a look that cannot pass, a look is for good, and a daily key would then cost that
     desk a bell a day for ever). A partly worked set or a new registration is a new key. The `why` names the IDs
     and the rule: `holdout.py status` first; `check <ID>` and the power question (the look needs about N x (3.02 /
     t)^2 hold-out close days and a losing day: Quant P7's note of 12-31, and HO-P6-001 was registered on an
     in-sample t of 1.46); `run <ID>` once each, commit the result with its look, never `--partial`.
   - **`verdict`** (role PM): once per (ID, verdict class).
     From a look that is not partial: `CONFIRMED` and `REJECTED` only (NOT CONFIRMED and TOO FEW DAYS are leads and
     nulls: no job). From an OPEN board row: `CONFIRMED FORWARD`, `LOSING FORWARD`, `REJECTED FORWARD`.
     Owner: the registration's pod when it is a desk; for pod FUND every live desk whose `series_by_pod` list holds
     one of the registration's series (exact match); if no desk does, the CIO (`pod` None).
     Key `<ID>:<class>` so a board row that changes class is offered again and one that does not is not.
     The `why` carries the verdict's first sentence and what the class means (seat or size to the displayed book per
     the registration's own kill line / retire or close and write the null).
3. `plan(..., evidence=None)` adds them at prio 1, after the CRO and CIO rituals and before the research daily job
   and the weekly evolution; a job for a pod that is not live is dropped; the existing `add` rules apply (an active
   claim or a done id is never offered again).
4. `desk_evidence_lines(pod, ev)`: at most 8 lines a desk job prints after TASK: the desk's registered looks with
   their state, its board rows (verdict to the first colon and the units), and "board: k of 6 open".
5. `_context()` passes `evidence=evidence_jobs(...)`; `main` prints the desk lines for PM, QUANT and TRADER jobs.

## Files and contracts

- `ops/dispatch.py` (the only code file), `tests/test_dispatch.py` (new tests), `roles/QUANT.md`, `roles/PM.md`,
  `roles/RESEARCH.md` (one paragraph each: what the job is and what done means), the dispatcher's docstring.
- No change to `scripts/holdout.py` or `scripts/forward.py`, to their verdict rules, bars or budgets, to any strategy,
  to `data/`, to `fund/risk.py`. `plan` stays a pure function; old callers that pass no `evidence` see no change.
- The dispatcher must never fail because an evidence file is malformed: every reader returns empty on error.

## Plan

1. `read_evidence`, `evidence_jobs`, `desk_evidence_lines`; `plan` takes `evidence`; `_context` and `main` wired.
2. Tests: no look job before the backfill ends; one job per owner after, naming only the unlooked IDs; offered once
   per set of unmade IDs; CONFIRMED FUND look goes to every desk that holds a series and to the CIO when none does; REJECTED
   desk look goes to its PM; NOT CONFIRMED, TOO FEW DAYS and partial looks make no job; board classes; closed rows;
   a done verdict id is never offered again; prio 1 ahead of streams; dead pod dropped; broken files tolerated.
3. Role paragraphs. Run on the real repo: `python3 ops/dispatch.py status --no-push` must show no new job today (the
   backfill is not complete, no board row is decisive) and must show the look jobs on a copy of health with `todo` 0.
4. `pytest`, `validate.py --strict`, `drill.py`; log; push.

## Edge cases

- A registration that is not valid JSON, has no `id` or `pod`: skipped.
- A desk registration whose pod is not live (dead desk): no job (the look is not the new PM's).
- A look whose verdict text is unknown: no job.
- A series owned by three desks (KXAAAGASD: P2, P4, P8): three jobs; that is what a fund-wide result means.
- LOOKS.jsonl with two lines for one ID (validate fails on it): the first counts.
- `board.json` missing (first day) or a row without `state`: nothing.

## Acceptance

- New tests pass; the 624 existing ones pass; `validate.py --strict` and `drill.py` green.
- On the real tree today: queue unchanged by this commit (checked by diffing `status --no-push` ids with and without
  `evidence`), and with a health copy at `todo` 0: `look:-:HO-FUND-001+...+004` for RESEARCH and `look:P1:...`, `look:P4:...`,
  `look:P6:...` for the quants, all ahead of every stream item.
