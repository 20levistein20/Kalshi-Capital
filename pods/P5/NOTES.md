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
