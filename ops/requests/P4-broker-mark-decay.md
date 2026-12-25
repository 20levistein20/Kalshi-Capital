# Decision item for the CRO/owner (remaining from Quant P4's request, 2026-12-24)

Sections 1 (compounding no-bid haircut, now applied once from `p["mk_ref"]`, tests in tests/test_broker.py) and 3 (idle-rule and rewards text) were done by Engineering 2026-12-25.
Section 2 is a decision, not a defect: closed-but-unresolved markets keep the "last x 0.9" mark until Kalshi posts the result. P7-01 was marked 0.891 vs payout 1.00 for ~24 min on 12-24 (-$70.24, -11.1% equity swing). Options: (i) leave as is (conservative, matches RISK.md); (ii) mark closed legs at last with no haircut; (iii) hold weekly scoring to ticks with no closed-unsettled legs. Fund-wide no-bid premium for scale: max +$31.76 vs a W51 1st-2nd gap of $27.24.
