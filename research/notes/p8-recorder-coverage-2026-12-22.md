# P8 recorder coverage: the forward archive misses most silver and natgas ladder rungs (2026-12-22, Quant P8, bell C)

Script `p8-recorder-coverage-2026-12-22.py`, output `.out.txt` (run it again, it is deterministic on the ledger).
Method: for each of the 108 episode frames on the `data` branch (12-20 to 12-22 06:29Z) take the full-universe snapshot of the same tick (`data/snaps`, nearest within 12 min) and count, for 14 commodity ladder series, the live rungs (active, two-sided, mid 3c to 97c) that the episode recorded (`data/episodes/*/steps.jsonl.gz`, `recorder.max_markets` = 160, ranked by `vol24`).

## Result
| series | live rungs/frame | recorded | share | frames with 0 rungs |
|---|---|---|---|---|
| KXWTI (daily) | 8.1 | 3.5 | 43% | 27% |
| KXBRENTD | 9.8 | 6.4 | 65% | 0% |
| KXGOLDD | 14.0 | 6.7 | 48% | 19% |
| KXSILVERD | 9.8 | 2.1 | **22%** | 34% |
| KXNATGASD | 16.5 | 1.1 | **6.6%** | **81%** |
| KXNATGASW | 4.1 | 0.8 | 20% | 59% |
| KXCOPPERD | 6.0 | 2.4 | 39% | 38% |
| KXAAAGASD / KXDIESELD | 2.6 / 1.9 | 2.5 / 1.9 | 96% / 97% | 2% / 0% |

- The 14 series have 111.6 live rungs per frame; the episode holds 69.1 of them. `KXHORMUZ*` (not a P8 market) takes 43.1 of the 160 slots per frame (`KXHORMUZWEEKLY` alone 22.9); the 160 are chosen by `vol24`, so thin natgas, silver and copper rungs lose to it.
- Coverage rises toward the close for the liquid series (WTI, Brent, gold, copper: 100% in the last 4 h) but not for silver (6% at 120-240 min) or natgas (25% at 120-240 min, 13% at 240-480 min, 5% earlier).
- Body rungs (mid 15-85c) are no better than wings: natgas daily body 8%, silver 29%.

## What it means for the desk
- Every ladder-fit, settlement-bracket and pre-registered test on silver and natgas (LADDERFAIR-603, -304, the 12-22 `p8-prereg-settle` run, OVERREACT-813/814 forward archives) can only use the rungs that were recorded; "ladder-fit centre inside the bracket" for natgas rests on an average 1.1 recorded rungs per frame (fits from the engine's snapshot, `data/snaps`, are fuller but are not the archive that the kills read).
- OVERREACT-814 (EIA Wednesday 12-23, frames near :07/:37, F0 about 15:07Z) needs every two-sided KXWTI, KXBRENTD, KXBRENTW rung. Coverage of the WTI daily rungs is 49% at 8-24 h to close and 90% at 4-8 h (this audit did not cut by clock time); the print comes about 7 h before the close, so expect gaps.
- It does not show an edge or a bug in any bot; it is a measurement of the archive.

## Caveats
Denominator is the engine's own 680-market snapshot, not the whole exchange. One audit run by me, not independently re-implemented (no subagent used: nothing independent to fan out). Three days, 108 frames.

## Request
`ops/requests/P8-recorder-ladder-slots.md` (Engineering): reserve recorder slots for commodity ladder rungs (ATM +-N, all two-sided) before ranking the rest by `vol24`, or raise `max_markets`; log the count dropped per series. P8 changed no config.
