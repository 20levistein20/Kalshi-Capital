# 2026-12-15: protected-path warnings (ci_guard, last 24 h): CLEARED, no violation

CRO, bell B, 00:45 UTC. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged 2 commits editing
fund/roster.json without `Role: Head of Engineering`. Neither is a violation, so no `.json` is written.
Same pattern as ops/compliance/2026-12-09-protected-paths.md.

| Commit | Path | Finding |
|---|---|---|
| 6cd1be28 | fund/roster.json | PM P3 (W51 evolve) seats P3-07 via new_bot.py: one appended P3 entry, parent P3-06 declared. |
| ca8504da | fund/roster.json | PM P2 (W51 evolve) seats P2-08 via new_bot.py: one appended P2 entry, parent P2-03 declared. |

Evidence (parsed both rosters at `<commit>^` and `<commit>`):
- Each diff adds exactly one bot, of the committing PM's own pod; 0 existing entries changed, 0 removed.
- The roster hash equals sha256(module file at that commit)[:16]: P3-07 cba2612767bad87e
  (strategies/p3_ranges/p3_tail_maker_m1.py), P2-08 95925b52f9f6c101 (strategies/p2_maker/p2_mention_noskew_m2.py).
- `scripts/new_bot.py` is the sanctioned seating tool and writes fund/roster.json by design.
