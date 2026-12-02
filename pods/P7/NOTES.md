# P7 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-02 — bench
- `p7_nom_win_coherence` stays on the bench (SHIP, not seated). Both blockers named by the committee are now fixed: the scan takes every open KXGG*/KXOSCAR* series (fair prefix budget), and the exit holds the NO-winner leg when the nominee settles NO. The committee timed seating for the Oscar nomination window (opens Jan 7); bring it back to committee then.
- 2026-12-02 (developer): built `strategies/p7_events/p7_rt_wing_maker.py` ("RT settlement-week wing maker",
  EVENTS-004 settlement window) for the sixth seat in place of the deferred p7_nom_win_coherence. Quotes post-only
  inside wide KXRT wing strikes (spread >= 6c) during a film's last 7 days (progress >= 0.5, the complement of
  p7_deadline_ladder_maker's <= 0.5), fair interpolated on log-odds between the nearest tight anchors (spread <= 5c)
  sharing the same rules wording; no tail extrapolation; pulls quotes 6 h before settlement. Live 04:47Z:
  KXRT-VIO wings 35 (0.72/0.82, vol24 632) and 40 (0.61/0.73, vol24 290) between anchors 30 (0.85/0.90) and
  45 (0.47/0.48). Gate SHIP (fast, hash f3a87be1e10f036d, 0 synthetic fills); needs only KXRT (already P7's).
  Not seated; PM to run committee.
