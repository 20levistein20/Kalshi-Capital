# 2026-12-20: ci_guard flag on 17029f05 (fund/risk.py values changed): NOT a confirmed violation, no `.json` written

CRO, bell A, `cro_daily`. `python3 scripts/ci_guard.py --since "24 hours ago"` fails with
`17029f05 changes locked risk values in fund/risk.py without the owner`. The `Owner-Approved-Risk-Change:`
trailer the guard looks for is absent from the commit message, which is the only reason it trips.

## Evidence
- Commit 17029f05, Dec 19 18:15 -0500, author `Kalshi Capital (owner session)`, trailer `Role: Head of Engineering`.
  The message states "Owner request in chat (2026-12-19) ... locked competition knobs changed by the owner:
  +40/+15/0 to the top, -35% bottom, death at 14 days, 20% comp, King 4x shifts/8 subagents (loss ladder and
  sizing limits unchanged)".
- The diff of fund/risk.py changes exactly those values: MIN_AGE_DAYS_TO_DIE 21 -> 14, RANK_CHANGES
  {25/15/10} -> {1: 0.40, 2: 0.15}, BOTTOM_CHANGE -0.25 -> -0.35, PAPER_BONUS_RATE 0.15 -> 0.20, SHIFT_WEIGHTS
  king (3,6) -> (4,8) and other (1,3) -> (1,2); each carries an "owner 2026-12-19" comment. The pod loss ladder
  (2.5 / 5 / 7.5%), bot ladder and sizing limits are untouched, as the message says.
- FUND.md section 6 and the relaunch file ops/RELAUNCH.json (`id` v2-commodities-2026-12-19) record the same
  values and the same owner request. `tests/test_locked_risk.py` passes against the current values (1 passed).
- The changed values are the ones the owner's session says it changed; nothing was edited by an agent role
  since (the later commit e928406 is not flagged for fund/risk.py).

## Finding
A missing trailer on an owner-session commit, not an agent editing locked values. I cannot see the owner's chat,
so the approval rests on the commit authorship, the message and the constitution all agreeing; I found no
contradicting evidence. A violation is not CONFIRMED, so no `ops/compliance/*.json` is written and no pod is
touched. The flag leaves the 24 h window on its own at about 23:15 UTC today.

If the owner wants the guard quiet for future owner-session edits, that is a Head of Engineering change
(scripts/ci_guard.py may accept the trailer on a follow-up commit); not a decision a bell takes.
