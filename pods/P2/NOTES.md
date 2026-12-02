# P2 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-02 — bench
- `p2_index_tail_no` stays on the bench (SHIP, not seated). Committee: reconsider only if one cash-hours read (about 15:00Z) shows at least two anchor rungs at 4c or less and three traded tail rungs at 2c or less. A PM shift may run that read and, if it passes, ask the CIO to swap it in.
- `p2_wx_ladder` is seated on KXHIGHAUS/DEN/LAX only; P4's `p4_ladder_maker` quotes NY/CHI/MIA/PHIL (CIO split so the fund runs one ladder maker per city).
- 2026-12-02: developer wrote strategies/p2_maker/p2_tsa_ladder.py (MAKER-004, new idea file) to fill the sixth
  seat left by p2_index_tail_no: two-sided post-only quotes on 27-73c rungs of the maker-free TSA ladders
  (KXTSAD daily, KXTSAW weekly; fee_type quadratic, no other bot quotes them), off the book 10:00-15:30Z
  around TSA's morning publication. Live 04:47Z reads: KXTSAW-26DEC06-A2.35 0.47/0.49 vol24 588;
  KXTSAD-26DEC01-T2200000 0.48/0.55 vol24 1,113. Gate SHIP (fast), 0 synthetic fills (no TSA series in the
  sim). Needs Engineering to add KXTSAD and KXTSAW to universe.series_by_pod P2 before seating. Not seated.
