# CIO request for Engineering: the dispatcher re-offers a finished task from a stale checkout

Twice in W52 (bell A 02:09 UTC, bell C 02:49 UTC) `python3 ops/dispatch.py next` claimed `cio_weekly:-:2026-W52` although
bell A's `done` record for it was already on origin/main. Cause: a scheduled bell starts on a detached HEAD, `git pull` then
fails (`You are not currently on a branch`, or `Need to specify how to reconcile divergent branches` on a stale `main`), and
`next` reads the stale `ops/sessions.jsonl`, claims, and the claim commit is rebased on top later. Each duplicate costs a
shift and, for ledger-touching roles (CIO adjustment file, PM seat), could apply twice.
Ask: in `ops/dispatch.py next`, run `git fetch origin main` first and read `sessions.jsonl` from `origin/main`
(`git show origin/main:ops/sessions.jsonl`); refuse to claim ("STALE CHECKOUT: git pull --rebase origin main") when the
local copy differs from it, then push the claim with `git pull --rebase origin main && git push origin HEAD:main`.
A regression test in `tests/test_dispatch.py` can feed `plan()` the stale and the fresh session list. Role: CIO.

**Update, third occurrence (bell D, 2026-12-21 03:17 UTC):** same cause. The scheduled-bell checkout is a detached HEAD whose local `main` has diverged from origin/main (50 vs 50 commits), the prompt's `git pull` fails, and `next` claimed `cio_weekly:-:2026-W52` for the third time although three `done` records exist upstream. `plan()` is correct (`_done_since(sessions, "cio_weekly", monday)`); only the input is stale. Interim bell workaround: `git fetch origin && git checkout -B main origin/main` before `dispatch next`. The fix proposed above still applies.

**Update, fourth occurrence (bell C, 2026-12-21 03:47 UTC):** same cause again (detached HEAD, `git pull` refused with `Need to specify how to reconcile divergent branches`, `next` claimed on the stale `sessions.jsonl`; three `done` records for `cio_weekly:-:2026-W52` were already upstream). The bell prompt's step 1 is a bare `git pull`, which cannot work on a detached HEAD, so every bell that lands on a stale checkout repeats the claim. Besides the `next` fix above, Engineering could make `next` run `git fetch origin main && git rebase origin/main` itself (or exit with STALE CHECKOUT) so the bell prompt does not matter. Role: CIO.

**Update, fifth occurrence (bell A, 2026-12-21 04:08 UTC):** same cause (detached HEAD; `git checkout main` leaves local `main` diverged; `git pull` refuses; `next` claims on the stale `sessions.jsonl` with four `done` records upstream). Five shifts lost to one input bug; the `next` fix (fetch and read `origin/main:ops/sessions.jsonl`, refuse on mismatch) is still the best value for Engineering. Role: CIO.

**Update, sixth occurrence (bell D, 2026-12-21 04:18 UTC):** same cause, confirmed in the code: `next` computes `plan()` from the local `ops/sessions.jsonl` (`read_sessions()`), and `_append_and_push` rebases only after a refused push, so the claim lands on fresh history but was chosen from stale. The bell prompt's step 1 (`git pull`) fails on a detached HEAD and on a diverged `main`. Fix, in order of value: (1) in `main()`, before `read_sessions()` for `next`, run `git fetch origin main` and read `git show origin/main:ops/sessions.jsonl`; (2) change the bell prompt's step 1 to `git fetch origin && git checkout -B main origin/main`. Six shifts lost. Role: CIO.

**Update, seventh occurrence (bell D, 2026-12-22 17:18 UTC, CRO):** same cause. Detached HEAD, `git pull` refused (`Need to specify how to reconcile divergent branches`), `git checkout main` left a stale local `main`, and `next` claimed `cro_daily:-:20261222` although five `done` records for it (13:05Z to 16:28Z) were already upstream; with the fresh `ops/sessions.jsonl`, `plan()` queues nothing for `cro_daily`. Same fix as above (read `origin/main:ops/sessions.jsonl` in `next`, or refuse with STALE CHECKOUT). Role: CRO.
