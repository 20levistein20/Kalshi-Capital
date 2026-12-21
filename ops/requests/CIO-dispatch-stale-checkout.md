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
