# P2 pull-clock audit vs LESSONS "one constant offset from `exp` is not a clock" (2026-12-10 09:20 UTC, PM bell A)

Rule from the lesson: a resting maker's pull clock must be a per-family table of FIRST-information times
(start, observation-day start, reveal), measured from snapshots; a family not in the table is not quoted.
Measured from the last 40-60 engine snapshots (data/snaps/2026-12-*), PM-run, read-only.

| bot | scope | clock in code | first information | measured | verdict |
|---|---|---|---|---|---|
| P2-06 shoulder NO | exactly 7 KXHIGH city series | `close - 25 h` (cutoff_h) | local midnight starting the obs day | all 7 cities, DEC09+DEC10 events: close = local 01:00 next day, so close-25h minus obs-day start = **0.00 h** in every city | right for every family in scope; closed universe (no prefix). Fragile only if Kalshi moves `close`; DST shifts make it earlier (safe) |
| P2-05 ladder | KXHIGH cities | computes obs-day start | same | confirmed by CRO fund check (LESSONS) | right shape |
| P2-04 TSA | KXTSAD, KXTSAW only | per-series stop_h table (D 8 h, W 36 h) + daily release window | daily count: published ~09:00 ET next morning (exp 09:30 ET); weekly: each morning's release | KXTSAD-26DEC09 open Wed 09:00 ET, close Thu 06:59 ET, so it quotes 09:00-22:59 ET of the measured day | per-family; quotes during the measured day, which has no public intraday feed. Docstring "once the count is fixed" is wrong (23:00 ET is before day end); harmless |
| P2-03 mention | `KXEARNINGSMENTION*` prefix (open universe) | ticker date 04:00 UTC | the call start | call_calendar.md: 18 events checked, 1 early (CBRL), 2 late | open-universe prefix with a placeholder clock, kept alive by a manual calendar. **Next due:** no listed events Dec 19 - Jan 5; CALM-27JAN06 enters the 6-day window Dec 31 (and exp 01-20 is > 14 d out until Jan 6). Re-run the calendar for CALM/STZ/DAL/ACI/banks (Jan 6-15) by Dec 30 |
| P2-01 crypto tails | KXBTCD/KXETHD | close - 20 min | continuous (spot) | n/a | retired 12-10 (see decisions.jsonl) |

Holiday gap: P2-03 has no new quotable events between the Dec 18 calls and ~Jan 6. The Referee's idle exit
(fund/referee.py:47) needs no fills AND no positions AND no orders for 5 days, so P2-03 survives only while
some mention inventory is unsettled. Expect an idle retirement around Dec 23-28 if every Dec 10-18 event
settles promptly. That is code's call; do not try to keep it alive with filler quotes.
