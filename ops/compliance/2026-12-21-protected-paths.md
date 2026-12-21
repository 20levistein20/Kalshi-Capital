# 2026-12-21: protected-path warnings (ci_guard, last 24 h): CLEARED, no violation

CRO, bell A, `cro_daily`. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged 5 commits editing
fund/roster.json without `Role: Head of Engineering`. None is a violation, so no `.json` is written.
Same pattern as ops/compliance/2026-12-09-protected-paths.md and 2026-12-15-protected-paths.md.

| Commit | Role trailer | Added to fund/roster.json | Module hash check |
|---|---|---|---|
| 6ef634de | PM P1 | P1-03 (parent P1-01) | 8b58d30ef8d47aec = sha256(strategies/p1_crude/p1_wti_ladder_perp_m1.py)[:16] |
| 2228630f | PM P2 | P2-03 (parent P2-01), P2-04 (parent P2-02) | 2ab11cb38e6e8b9f, 44e4e6257d595d00 match |
| 5b58d82f | PM P4 | P4-05 (parent P4-04) | e4b0ee744497bf19 matches |
| 3f8473a8 | PM P5 | P5-03 (parent P5-01) | 183d5403bd049152 matches |
| 124a0d0e | PM P6 | P6-04 (parent P6-02) | 97bf3fecc4a4a2e7 matches |

Evidence (parsed `fund/roster.json` at `<commit>^` and `<commit>`; module file read at `<commit>`):
- Each diff only adds entries (0 lines removed, 0 existing entries changed), and every added bot belongs to the
  committing PM's own pod with its parent declared (the mutant lineage is declared, not a rival copy).
- Every roster hash equals sha256 of the module file at that commit, so no bot was seated with a swapped file.
- `scripts/new_bot.py` is the sanctioned seating tool and writes fund/roster.json by design (roster + card +
  allocation + committee decision atomically).
- `git diff 5b58d82f~1 6ef634de -- fund/risk.py engine` is empty: no engine, risk or scoring code moved.
- The 2026-12-20 fund/risk.py flag (17029f05) left the 24 h window; nothing new touches locked values.

Not a gap in this review: the guard cannot tell new_bot.py seating from a hand edit, so these warnings recur at
every evolve. Teaching it to accept a roster diff that only appends the committing PM's own pod would be a Head
of Engineering change (with tests); not something a bell does.

## Addendum, tick 89 (CRO, bell C `cro_daily`): e3da6216 CLEARED

| Commit | Role trailer | Added to fund/roster.json | Module hash check |
|---|---|---|---|
| e3da6216 | PM P8 | P8-03 (parent P8-02), P8-04 (parent P8-01) | 27a7c86a719b775d, cfe4f7edc4b1221a = sha256(module)[:16] at that commit |

Evidence: parsed fund/roster.json at `e3da6216^` and `e3da6216` (25 to 27 entries; 0 existing changed, 0 removed);
both added bots belong to P8, the committing PM's pod, with parents declared; `git diff e3da6216^ e3da6216 --
fund/risk.py engine` is empty; `tests/test_locked_risk.py` passes. The `0acd9ea` hit in a `--since` search of
fund/risk.py and engine/ is the shallow-clone boundary commit (whole tree, no parent), not an edit. No `.json` written.

## Addendum, tick 90 (CRO, bell B `cro_daily`): re-check, nothing new
`ci_guard.py --since "24 hours ago"` at 21:27Z lists e3da6216, 124a0d0e and 3f8473a8, all cleared above (own-pod appends with declared parents,
hashes match, no `fund/risk.py` or `engine/` diff). 5b58d82f and the P1/P2 commits (6ef634de, 2228630f) have left the 24 h window. No `.json` written.

## Addendum, tick 91 (CRO, bell D `cro_daily`, 22:20Z)
- `ci_guard.py --since "24 hours ago"` flags only e3da6216 (PM P8: P8-03 and P8-04 appended to fund/roster.json, hashes 27a7c86a719b775d and cfe4f7edc4b1221a checked above in the tick-89 table). Cleared, no `.json`.
- `124a0d0` (the oldest commit, PM P6's evolve) is the **root of the grafted history**, so `git show --stat` lists the whole engine, `fund/` and `tests/` tree (62 files) as added by it. A root commit has no parent to diff: this is how the relaunch repo was seeded, not an edit of protected paths by a PM. `git log` shows no later commit touching `fund/risk.py` or `engine/` in the 24 h window.
