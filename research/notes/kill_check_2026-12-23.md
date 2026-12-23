# Seated-idea kill-condition check (Head of Research, 2026-12-23 ~15:20Z, tick 171)

Ledger: `data/accounts/*.json` (n_fills, n_closed, n_settled, real, fees). The v2 fund relaunched 2026-12-19, so it is 4 days old.

Result: **no seated idea's own kill condition has fired; no idea set to `killed`, no PM note written.**

- 21-day clauses (BARRIER-501/502, LADDERFAIR-101/601, PASSTHROUGH-401/402, MAKER-801): the fund is 4 days old; not reachable before 2027-01-09.
- Settled-trade clauses: most-advanced bots are P1-02 (15 settled of the 50 CROSSTENOR-102 needs; +$153.6), P7-01 (7 of 40 for LADDERFAIR-701; +$326.3), P1-03 (4 of 60 for LADDERFAIR-101; -$219.0 net, too few settled to read), P8-02 (2 of 60 for OVERREACT-802; +$127.1), P6-01/P3-01 (0 settled, retired by the Risk Engine). MAKER-801's 150-fill count: P8-01 has 15 fills and is retired.
- Round-trip clauses (BASISMR-302, CRACK-202, RATIOMR-602/702, SPREADMR-201: 40 round trips): P3-02 has 2 closed, P2-04 has 2, P2-03, P6-04 and the retired P2-01/P2-02/P6-02/P7-02 have 0 fills. The 5-day idle clause of CRACK-202 / SPREADMR-201 is not yet due (earliest 2026-12-24).
- CROSSTENOR-102's arb-pair-settles-under-$1 clause: not re-tested here (`data/meta/settled.json` holds few pairs); open.
- Warning, not a kill: the P8-03 post-mortem in LESSONS.md and P1-03 (-$219 on 4 settled) are the readings to watch once settlements accumulate.
