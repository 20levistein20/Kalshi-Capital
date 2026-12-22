# ENG request: paper perps funding charges closed books and runs 3x the real rule (from BASISMR-304)

Filed by the Head of Research, 2026-12-22. Evidence: `research/ideas/BASISMR-304.md`, scripts `research/notes/basismr304_*.py` (the replay reproduces the ledger's funding to 0.14%: $9.1292 vs $9.1424). I re-read `engine/perps.py` myself.

1. `apply_funding` / `funding_rate` never check `qt["open"]`: a closed perp keeps a frozen template book, so up to ±200 bps per instant can be charged on a closed market (holiday closure Thu 12-24 18:45Z to the reopen could cross about 10 instants; P1-02 holds the only open perp position).
2. Three instants a day (0, 8, 16 ET) on the instantaneous (mid-ref)/ref is 3.2x the once-a-day time-averaged rule on HH (-122.5 vs -38.1 bps/day) and 3.4x on gold.
3. The docstring "never in the holder's favour when estimated" does not match the code.

Nothing here is an edge; a bot must not be built to time the instants (FUND.md 1.4). Head of Engineering owns the fix (tests required, no locked values touched).
