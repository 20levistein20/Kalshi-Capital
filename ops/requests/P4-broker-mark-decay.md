# Decision item for the CRO/owner (remaining from Quant P4's request, 2026-12-24)
Parked-until: 2027-01-04

> Parked by Engineering 2026-12-31 (bell A): a decision for the CRO/owner, nothing buildable. Hidden from the dispatcher's open-request count until the date above (the Sunday 2027-01-03 23:59 UTC boundary has passed by then). A CRO note that decides (i)/(ii)/(iii) should delete the `Parked-until` line so Engineering sees it at once.


Sections 1 (compounding no-bid haircut, now applied once from `p["mk_ref"]`, tests in tests/test_broker.py) and 3 (idle-rule and rewards text) were done by Engineering 2026-12-25.
Section 2 is a decision, not a defect: closed-but-unresolved markets keep the "last x 0.9" mark until Kalshi posts the result. P7-01 was marked 0.891 vs payout 1.00 for ~24 min on 12-24 (-$70.24, -11.1% equity swing). Options: (i) leave as is (conservative, matches RISK.md); (ii) mark closed legs at last with no haircut; (iii) hold weekly scoring to ticks with no closed-unsettled legs. Fund-wide no-bid premium for scale: max +$31.76 vs a W51 1st-2nd gap of $27.24.

Engineering 2026-12-26 (bell C, ~19:0xZ): option (ii) is now a SWITCH, not a decision made: `execution.closed_haircut` in config (absent = today's behaviour, byte-identical, proven by
tests/test_broker.py `test_closed_haircut_absent_is_byte_identical_to_the_old_mark`). Set it to 1.0 and a no-bid leg of a market already PAST ITS CLOSE is marked at the last trade (side-adjusted)
instead of last x 0.9; any value in (0,1] works, and a market still trading keeps the 0.9 (tests: `test_closed_haircut_*`). One edit to config/fund.json `execution` applies it; it is NOT set, because it
moves every desk's marks (up) and changes the week's ranking, so it wants the CRO's note and a Sunday 23:59 UTC boundary like the funding switch. Option (iii) (score only ticks with no closed-unsettled
leg) is scoring code and is not built. Still a decision for the CRO/owner: (i) leave, (ii) set `closed_haircut` 1.0, (iii) scoring filter.

Engineering 2026-12-26 (bell C, ~23:0xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable.

Engineering 2026-12-26 (bell F, ~00:0xZ): unchanged, still a decision for the CRO/owner. Nothing buildable.

Engineering 2026-12-27 (bell B, ~01:3xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable.

Engineering 2026-12-27 (bell E, ~02:4xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable.

Engineering 2026-12-27 (bell F, ~04:0xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file, so today's boundary passes without it.

Engineering 2026-12-27 (bell A, ~05:1xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-27 (bell B, ~06:4xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-27 (bell A, ~08:2xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-27 (bell C, ~10:1xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-27 (bell B, ~11:3xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-27 (bell E, ~12:4xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) set `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note is on file.

Engineering 2026-12-29 (bell A, ~07:3xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable.

Engineering 2026-12-29 (bell A, ~20:2xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note on file, so the next boundary (2027-01-03 23:59 UTC) passes without it unless one lands.

Engineering 2026-12-30 (bell C, ~09:0xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note on file.

Engineering 2026-12-30 (bell C, ~22:5xZ): unchanged, still a decision for the CRO/owner ((i) leave, (ii) `execution.closed_haircut` 1.0 at a Sunday 23:59 UTC boundary, (iii) a scoring filter). Nothing buildable; no CRO note on file, so the next boundary (2027-01-03 23:59 UTC) passes without it unless one lands.
