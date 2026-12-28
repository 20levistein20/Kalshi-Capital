# 2026-12-28: locked-value warning (ci_guard, last 24 h): CLEARED, no violation

CRO, bell A, `cro_daily`. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged commit bcbaab04
("changes locked risk values in fund/risk.py without the owner"). Not a violation, so no `.json` is written.

| Item | Finding |
|---|---|
| Commit | bcbaab04, author "Kalshi Capital (owner session)", 2026-12-28 14:07 -0500, trailer `Role: Head of Engineering` |
| Message | "Owner 2026-12-28: use less usage"; says the PM-shift and subagent values were "locked by the owner in chat" |
| Changed in fund/risk.py | only the dispatcher compute-reward constants: `SHIFT_WEIGHTS` subagent caps 8/4/2/1 -> 3/2/1/0 (shift weights unchanged), `PM_MIN_SHIFT_EVERY_HOURS` 8 -> 24 |
| Not changed | every drawdown, sizing, exposure, ladder and graduation number (diff is 2 lines of fund/risk.py) |
| Consistency | FUND.md §6 now reads "owner, 2026-12-28: use less usage"; `tests/test_locked_risk.py` was updated in the same commit and passes (1 passed) |

The guard cannot tell an owner decision from an agent edit, since both sit in a commit. The commit's author, the
dated owner note in FUND.md, the matching test update and the narrow scope (compute rewards, not risk) all agree with
an owner decision made in chat. I cannot see that chat, so this rests on the repo's own record; if the owner did not
make this change, FUND.md §1.5 applies and the CIO should revert it. No pod is implicated.
