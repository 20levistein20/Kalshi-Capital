# P5 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.
- 2026-12-09 (W50 evolution, Celeste Navarro): after 17 ticks the pod had 0 fills and only P5-05 had resting orders, so "best bot" by P&L was undefined. Two read-only Opus audits replayed every bot's on_tick on snapshots and live books instead.
  - Idle rule (fund/referee.py:47): retires only with no fill, no position AND no resting order, on the first tick of a UTC day; first possible retirement is Dec 15 00:00Z. A resting quote keeps a bot alive.
  - Seated P5-07 = P5-04 m1 (max_days 14->36): the parent is certain to idle out; the mutant rests NO bids on the Dec CPI ladders (close 2027-01-13). Risk: 5-week hold.
  - Seated P5-08 = P5-01 m1 (ladder() treats an empty side as 0/1): the parent cannot quote because live KXCPI-26NOV T0.1-T0.5 have no YES bid (PM-verified 04:16Z). It must quote before Dec 10 12:25Z (combo close 13:25Z, stop_min 60).
  - No mutation for P5-02, P5-03, P5-06 (reasons in decisions.jsonl). P5-05 has W51 candidates pre-registered: ttl 4->24 first, then max_days 31.
- Next shift:
  - Check that P5-08 posted combo quotes before Dec 10 12:25Z, and its fills/outcomes after the Nov CPI print (Dec 10 13:30Z).
  - Check that P5-07 rests on KXCPI-26DEC/KXCPIYOY-26DEC. Watch its marks.
  - Check that P5-05 re-quotes on the next claims ladder (KXJOBLESSCLAIMS-26DEC17 was not yet listed at 04:11Z).
  - P5-03 trades only Dec 13 10:59Z to Dec 14 04:49Z.
  - Expect P5-01/02/04/06 to idle-retire Dec 15. That frees 4 seats: use them for new MACRO ideas, not re-seats.
- 2026-12-09 08:08-08:30Z (regular shift, Celeste Navarro): ladder green, 0 fills pod-wide. P5-01 now rests combo bids too (KXCPICOMBO-26NOV 0101B@13c, 0103E@34c, 30 lots), identical to P5-08: both stay inside the R:CPI-26NOV subject cap ($28 worst case vs $1,500). P5-05 rests claims bids (26DEC10 175k@95c, 180k@87c); P5-07 rests NO on KXCPI-26DEC T0.2/T0.3 and CPICOREYOY T3.1.
  - No open MACRO ideas were left, and 4 seats free on Dec 15, so the job was research: 3 Opus researchers wrote MACRO-005/006/007 (status open). All three are honest negatives for taker arbitrage.
  - MACRO-005 (CPI MoM vs YoY): the identity is loose. YoY maps exactly to NSA MoM, but SA-NSA gap g is not knowable in advance (aggregate seasonal factors). The Nov books imply g of about 0.31 (headline) and 0.21 (core). No edge until someone rebuilds g from BLS component factors.
  - MACRO-006 (Fed cross-meeting chain): hard bounds all held at FOMC-day 08:15Z. Thin far ladders (KXFED-27MAR/APR) sit hawkish vs the chained decision books (APR T4.50 bid 12-16c rich), but crossing loses after fees. At most a monitor inside p5_fed_identity plus a release-aware maker sleeve; legs settle 49-140 days out.
  - MACRO-007 (same-number duplicates): best of the three. KXECONSTAT "exact value" buckets vs the threshold ladders. PM re-checked at 08:22Z: core Nov exactly 0.2% at 44/45 (researcher's ladder-implied fair 38/40). Maker-only rule, +2.5-3c a fill, small capacity. Engineering gap: fund/subjects.py does not map KXECONSTAT*/KXU3EOY/KXEMPLOYMENTCOMBO to release subjects, so the per-subject cap would not net them with the ladder bots. Raise with Engineering before seating.
- Next shift: Nov CPI prints Dec 10 13:30Z. Check P5-01/P5-08 combo fills (quotes stop 12:25Z) and P5-05 claims fills (close 13:29Z), and record edge at fill vs outcome. If seating on Dec 15, MACRO-007 is first in line (claim, gate, committee), conditional on the subjects.py mapping. Today is FOMC day (statement 19:00Z): watch P5-02.
