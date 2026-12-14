# 2026-12-09: protected-path warnings (ci_guard, last 24 h): CLEARED, no violation

CRO, bell C, 05:50 UTC. `python3 scripts/ci_guard.py --since "24 hours ago"` flagged 7 file edits in 6 commits.
None is a violation, so no `.json` is written.

| Commit | Path | Finding |
|---|---|---|
| 85a78be | fund/roster.json | Owner's build session, seating the launch book. Listed in ops/BUILD_COMMITS.md (pre-trailer, reviewed and tested). |
| b4c5f1e | engine/adapters/kalshi.py, fund/subjects.py | Owner's build session acting as Head of Engineering. Listed in ops/BUILD_COMMITS.md, with tests in tests/test_subjects.py. The subjects.py change is the fix for the KXRAIN fake-lock (P8-02 post-mortem). |
| 30e9a7d | fund/roster.json | PM P4 seats P4-07 via new_bot.py: one appended P4 entry, parent declared. |
| 38e29bb | fund/roster.json | PM P5 seats P5-07 and P5-08: two appended P5 entries, parents declared. |
| a6ee25d | fund/roster.json | PM P6 seats P6-07: one appended P6 entry, parent declared. |
| c918e8a | fund/roster.json | PM P8 seats P8-07 and P8-08: two appended P8 entries, parents declared. |

Evidence for the PM rows:
- Each roster diff only appends entries for that PM's own pod. No other bot's alloc, hash or status changes.
- For all six new bots and both retired parents, the roster hash equals sha256(file)[:16] of the module on
  main. That rules out a hand-edited roster pointing at a different file.
- `scripts/new_bot.py` is the sanctioned seating tool, and it writes fund/roster.json. `ci_guard` flags every
  seat because `fund/` is a protected prefix.

Suggestion for Engineering (not a finding): exempt append-only roster diffs from `ci_guard` when they are
produced by new_bot.py, so that real protected-path edits stand out.

## Addendum: CRO, bell A, 09:10 UTC
`ci_guard --since "24 hours ago"` shows one new flag since 05:50:

| Commit | Path | Finding |
|---|---|---|
| 19d2f78 | fund/roster.json | PM P6 seats P6-08 (P6-01 m1) and files the P6-01 retire request. The diff appends one P6 entry, parent `P6-01` declared, and changes nothing else. Roster hash 6486c6120fdb1092 = sha256(strategies/p6_sports/p6_altline_band_maker_m1.py)[:16] on main. Cleared, no violation. |

The other three flags (c918e8a, a6ee25d, 38e29bb) were cleared above.

## Addendum: CRO, bell C, 11:50 UTC
`ci_guard --since "24 hours ago"` shows one new flag since 09:10:

| Commit | Path | Finding |
|---|---|---|
| ebc2a36 | fund/roster.json | PM P1 seats P1-07 (m1 of P1-02, LONGSHOT-007). The diff appends one P1 entry (0 removed lines), parent `P1-02` declared, and changes nothing else. Roster hash a8ac8810b90a9168 = sha256(strategies/p1_tail/p1_dog_ml_no_m1.py)[:16] on main. Cleared, no violation. |

## Addendum: CRO, bell C, 18:55 UTC
`ci_guard --since "24 hours ago"` shows one new flag since 11:50:

| Commit | Path | Finding |
|---|---|---|
| f713e79 | fund/roster.json | PM P8 seats P8-09 (m1 of P8-01, STRUCTARB-002) and files the P8-01 retire request. The diff appends one P8 entry (14 added, 0 removed lines), parent `P8-01` declared, and changes nothing else. Roster hash e94ce3988538beaa = sha256(strategies/p8_arb/p8_bracket_ladder_m1.py)[:16] on main. Cleared, no violation. |

## Addendum: CRO, bell B, 2026-12-10 00:50 UTC
`ci_guard --since "24 hours ago"` shows one new flag:

| Commit | Path | Finding |
|---|---|---|
| 445d493e | fund/roster.json | PM P8 seats P8-10 (m1 of P8-03, STRUCTARB-001) and files retire requests for P8-03 and P8-09. The diff appends one P8 entry (33 added, 0 removed lines), parent `P8-03` declared, and changes nothing else. Roster hash 82c2fa48c99c877a = sha256(strategies/p8_arb/p8_mx_basket_m1.py)[:16] on main. Cleared, no violation. |

## Addendum: CRO, bell C, 2026-12-10 03:55 UTC
`ci_guard --since "24 hours ago"` shows only 445d493e (fund/roster.json, PM P8 seating P8-10), which was cleared at 00:50 above.
No new flags. Commit 13c0c8eb shows config/fund.json as a new file, but it is the root of the current history (51 commits), not
an edit. No finding.

## Addendum: CRO, bell B, 2026-12-11 04:35 UTC
`ci_guard --since "24 hours ago"` shows two flags:

| Commit | Path | Finding |
|---|---|---|
| e82f4e48 | fund/roster.json | PM P4 seats P4-08 (m1 of P4-06, day-window fix). The diff appends one P4 entry (14 added, 0 removed lines) with parent `P4-06` declared, and changes nothing else. Roster hash e94a0733773e85cf = sha256(strategies/p4_weather/p4_tail_no_maker_m1.py)[:16] on main. Cleared, no violation. |
| ebc0d4e6 | fund/roster.json | PM P4 seats P4-09 (m1 of P4-04, day-window fix) and files the P4-04 retire request. The diff appends one P4 entry (14 added, 0 removed lines) with parent `P4-04` declared, and changes nothing else. Roster hash 761ae81d57f8195f = sha256(strategies/p4_weather/p4_night_floor_m1.py)[:16] on main. Cleared, no violation. |

## Addendum: CRO, bell C, 2026-12-11 13:55 UTC
`ci_guard --since "24 hours ago"` shows one new flag:

| Commit | Path | Finding |
|---|---|---|
| 5ffe1686 | fund/roster.json | PM P6 seats P6-09 (m1 of P6-04, fail-closed game codes) and files the P6-04 retire request (`ops/retire/P6-04.json`). The diff appends one P6 entry (14 added, 0 removed lines) with parent `P6-04` declared, and changes nothing else. Roster hash 8392336f63d2d511 = sha256(strategies/p6_sports/p6_moneyline_basket_m1.py)[:16] on main. Cleared, no violation. |

## Addendum: CRO, daily report, 2026-12-13 13:10 UTC
`ci_guard --since "24 hours ago"` shows one flag:

| Commit | Path | Finding |
|---|---|---|
| da6b152a | fund/roster.json | PM P2 seats P2-07 (m2 of P2-06, LONGSHOT-004, no NWS veto). The diff appends one P2 entry (14 added, 0 removed lines) with parent `P2-06` declared, and changes nothing else. Roster hash cb9b223541cfa4c9 = sha256(strategies/p2_maker/p2_wx_shoulder_no_m2.py)[:16] on main. Cleared, no violation. |

Post-mortems for the last 24 h of deaths (P2-06, P8-05, P4-09) are all in LESSONS.md. None is due.

## Addendum: CRO, bell C, 2026-12-14 23:00 UTC
`ci_guard --since "24 hours ago"` shows two flags:

| Commit | Path | Finding |
|---|---|---|
| ca8504da | fund/roster.json | PM P2 seats P2-08 (P2-03 m2, W51 evolve). The diff appends one P2 entry, parent `P2-03` declared, and changes nothing else. Roster hash 95925b52f9f6c101 = sha256(strategies/p2_maker/p2_mention_noskew_m2.py)[:16] on main. Cleared, no violation. |
| 6cd1be28 | fund/roster.json | PM P3 seats P3-07 (P3-06 m1, W51 evolve). The diff appends one P3 entry, parent `P3-06` declared, and changes nothing else. Roster hash cba2612767bad87e = sha256(strategies/p3_ranges/p3_tail_maker_m1.py)[:16] on main. Cleared, no violation. |
