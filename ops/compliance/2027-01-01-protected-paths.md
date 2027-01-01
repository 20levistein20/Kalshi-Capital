# 2027-01-01: protected-path warning (ci_guard, last 24 h): CLEARED, no violation

CRO, bell C, 07:00 UTC. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged one commit; no `.json` is written.

| Commit | Path | Finding |
|---|---|---|
| dc5e7663 | fund/roster.json | PM P8 seats P8-08 (m6 of P8-07, MAKER-826) and files the P8-07 retire request (`ops/retire/P8-07.json`). The diff appends one P8 entry (14 added, 0 removed lines), parent `P8-07` declared, and changes no other bot. Roster hash 437be453640f00c0 = sha256(strategies/p8_flow/p8_fastclock_flat_maker_m6.py)[:16] on main; `research/gate/p8_fastclock_flat_maker_m6.json` is SHIP for the same hash (checked 06:13:47Z, two minutes before the seat timestamp 06:15:58Z). Cleared. |

`new_bot.py` is the sanctioned seating tool and writes `fund/roster.json`; `ci_guard` flags every seat because `fund/` is a protected prefix (see `2026-12-09-protected-paths.md`). The same commit touches nothing else under `engine/`, `fund/risk.py` or scoring code.
