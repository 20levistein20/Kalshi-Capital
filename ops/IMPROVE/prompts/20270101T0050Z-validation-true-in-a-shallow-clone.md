# Validation that is true in a shallow clone: CI green again, and two ledgers git now guards

Fable improvement run, 2027-01-01 00:50Z. Kind: fix what is broken (a measurement-integrity check that was wrong,
and CI red on every push). Commits carry `Role: Head of Engineering`.

## Goal and why (audit evidence)
- **CI has failed on every push since 2026-12-31 23:49Z** (7 of 7 runs at 00:43Z; the 293 before were green). The
  failing step is `python3 scripts/validate.py --strict`: seven lines
  `research/forward/reg/FW-*.json: registered is 7.0 h before the commit that added it`.
- The registrations are fine. `scripts/forward.py::_git_added` asks `git log --diff-filter=A` for the commit that
  added the file. CI (`fetch-depth: 50`) and every bell session work in a shallow clone of 50 commits; at its edge
  git shows a parentless commit that "adds" every file it holds. The seven seeds were filed 2026-12-31 07:40Z; once
  50 commits lay on top, the edge (`53710f94`, 13:52Z) became their "adding" commit, 7.0 h after `registered`
  (06:53Z), past the 6 h slack. The docstring already said "None if git cannot say (shallow clone)"; the code never
  looked. FW-P7-002 and FW-P1-002 would have followed, and every future registration 50 commits after its filing.
- What it costs: a red CI hides the checks that matter (locked risk values, protected paths, the vault's bypass
  scan) behind a failure everyone learns to ignore, and every bell's "leave the repo valid" fails on files it did
  not touch. The Head of Research saw it at 00:2xZ and could only write "errors ... are not from this shift's files".
- Reading the check also showed what it never covered. (1) The hold-out vault's promise, "one look per ID, 4 a desk,
  for good", rests on `research/holdout/LOOKS.jsonl`, and nothing fails if a look's line and result file are
  deleted: the budget comes back. (2) A forward registration's settings (`series`, `clock`, `prints`, `perp_lag`)
  are not in its REGISTER line, so they can be edited after the first rows are read. (3) Editing a `reg/` file and
  its REGISTER line together (a backdate) passes once the adding commit is behind the clone's edge.

## Exact behaviour
New `scripts/gitfacts.py`: what git can truthfully say about a file in THIS clone. Every answer is a fact inside
the history the clone holds, or None ("git cannot say": no git, untracked, or behind the shallow edge).
- `edge(root)`: the shallow-boundary shas (`git rev-parse --git-path shallow`); empty for a full clone.
- `added(root, rel)`: commit time of the oldest `--diff-filter=A` commit, None if that commit is in `edge`.
- `oldest(root, rel)`: (short sha, text) of the file in the oldest held commit that touched it.
- `append_only(root, rel)`: None, or why the working file is not that oldest version plus lines at the end
  (blank lines and trailing space ignored; names the first line gone or changed; "the file is gone").
- `unchanged(root, rel)`: None, or why the working file is not byte-for-byte that oldest version.
Used by:
- `forward.repo_checks`: `_git_added` delegates to `gitfacts.added` (the backdate check is skipped behind the edge
  and unchanged where git can see the commit); `REGISTER.jsonl` must be append-only; every `reg/<ID>.json` must be
  unchanged since first committed.
- `holdout.repo_checks`: `LOOKS.jsonl` must be append-only.
Why a 50-commit window is enough: CI runs on every push, when the pushed commits are the newest in its window, so a
bad change fails at the push that makes it. Nothing is claimed about history behind the edge.

## Files and contracts
- New: `scripts/gitfacts.py`, `tests/test_gitfacts.py`. Changed: `scripts/forward.py`, `scripts/holdout.py`,
  `research/forward/README.md`, `research/holdout/README.md`, `roles/ENGINEERING.md`.
- Not touched: `scripts/validate.py`, `.github/`, engine/, fund/, strategies/, data/, locked values, the vault's and
  the board's rules, bars and budgets. `fetch-depth` stays 50 (depth 0 would fetch the `data` branch's history).
- Legitimate flows stay valid: `forward.py register` and `close` append to the register; `holdout.py run` appends
  to LOOKS; a rebase that lands another bell's line first still leaves an append-only history.

## Edge cases
No git binary or not a repository: all None, checks pass as before. File never committed: None (the existing
"no line in REGISTER.jsonl" and `frozen` checks cover an uncommitted file). Shallow clone that holds the adding
commit and its parent: the backdate is still caught. An edit that is committed: still fails (the oldest held
version is the reference). A deleted ledger: fails. Timeout of a git call: None.

## Acceptance checks
1. `python3 scripts/validate.py --strict` prints `valid` on this checkout (shallow, 50 commits), was 7 errors.
2. Tests on real git repositories, a full one and a `--depth` clone of it: the regression (old registration,
   shallow clone: valid), a real backdate still fails in a full clone and in a shallow clone that holds the
   commit, a settings edit fails with sha and instant intact, a register rewrite fails, a removed look fails.
3. Mutation: with the edge test removed from `added`, the regression tests fail.
4. On the real tree, by hand and reverted: change line 1 of REGISTER.jsonl and `prints` in FW-P4-001.json; both fail.
5. `python3 -m pytest -q tests`, `validate.py --strict`, `scripts/drill.py` green; CI green on the pushed commit.
