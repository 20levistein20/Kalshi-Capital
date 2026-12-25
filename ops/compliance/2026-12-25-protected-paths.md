# 2026-12-25: protected-path warning (ci_guard, last 24 h): CLEARED, no violation

CRO, bell D, `cro_daily`. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged 1 commit editing
fund/roster.json without `Role: Head of Engineering`. Not a violation, so no `.json` is written.
Same pattern as 2026-12-09, 2026-12-15 and 2026-12-21.

| Commit | Role trailer | Added to fund/roster.json | Module hash check |
|---|---|---|---|
| 015775ef | PM P8 | P8-05 "P8 fast-clock flat maker probe" (idea MAKER-811, alloc 2500, Rookie slot 1250) | d4b1a94fb1a059f2 = sha256(strategies/p8_flow/p8_fastclock_flat_maker.py)[:16] |

Evidence: the diff is 13 insertions, 0 deletions (one new entry appended; no existing entry touched); the bot
belongs to the committing PM's own pod; the message says it was written by `scripts/new_bot.py`, the sanctioned
seating tool, and the ledger shows the matching `seat` event (P8-05, rookie, 1250) at 22:02Z. The hash in the
roster equals the module file's hash. The roster entry itself records "committee says expected null, no edge
claimed" and a pre-registered kill line, so nothing is hidden. The PM's own pod, no engine/risk/scoring code touched.
