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
