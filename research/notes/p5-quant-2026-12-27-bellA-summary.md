# P5 quant, 2026-12-27 bell A (09:08Z-): what was measured, what it says

Built nothing to seat: no path market has settled except KXWTIHIT (one outcome), and every open test waits on the 12-31 / 01-01 closes.

## 1. Pre-registered extrema scorer, dry run on today's ledger (plumbing check, not a score)
`p5-extrema-dryrun-2026-12-27.out.txt` (`score_extrema.py --dry-run`, output sent to a scratch folder, nothing in the protocol folder changed; 347 frames to 12-27 08:41Z, 24 events).
- All 96 real-close horizon slots read `future` (the first T-48h frame, for the 12-31 04:59Z closes, is 12-29 04:59Z): expected.
- Rehearsal with every close moved to 12-27 09:41Z: the code runs on all 24 events with a frame at each horizon. Headline rows (two-sided, seeded, not touched, fresh ref, model present) at T-24h: 10 rows over 6 events (Brent LOWM 1, copper HIGHM 2, gold HIGHM 2, gold LOWM 1, natgas LOWM 2, WTI HIGHM 2). The decision rule needs >= 6 events, so on today's books it sits exactly at the threshold.
- Silver HIGHM/LOWM: all 16 rows `stale_ref` (venue reference frozen since 12-24 18:45Z, a holiday/weekend closure of the underlying with the perp still `open`). Expect them to drop back in once the underlying reopens; if they are still stale at T-48h (12-29) the 12-31 sample loses two events.
- `touched` rows (perp record already through the barrier) are 3 of 8 WTI LOWM, 4 of 8 copper LOWM, 5 of 8 natgas HIGHM, 4 of 8 natgas LOWM: they measure the perp-vs-venue basis, not the model.

## 2. Do path-rung quotes lag the perp? (new; two independent designs)
Question fixed in each brief before any result. Files `p5-pathquote-leadlag-2026-12-27-{A,B}.{py,out.txt,md}`; I re-ran both, output byte-identical.
- A (regression of the next-interval rung move on the previous perp move, normalised by the reflection delta): 605 rows, 13 distinct rungs, 19 day x underlying clusters, 63% gold, 47% two-barrier rungs. Pooled beta +0.051 [-0.008, +0.104] (includes 0); first half +0.017 [-0.059, +0.087], second half +0.116 [+0.064, +0.165]; single-barrier rungs -0.022 [-0.104, +0.073]; two-barrier "A before B" rungs +0.094 [+0.039, +0.127] (post-hoc cut, formula written for the study). Contemporaneous gamma 0.665 (model delta overstates the book's reaction or the book moves in steps). Gross gain on |d x| >= 0.01 rows 0.25c per contract against a cost of 4.0 to 8.1c: net -3.7c / -7.8c; no cell clears it.
- B (event study around perp moves >= 0.4%): the spread cap (0.08) and the open-perp requirement left 10 rows (all WTI upper barriers, 7 independent clusters). The book absorbs about 0.26 to 0.43 of the model move by the next frame and then stays flat to two hours; no interval at k >= 1 excludes 0; gross -0.8c [-2.4, +0.6] against 7.9c.
- Reading: no lag edge. A's second-half beta is above 0 but the first half is not, the rule needed both, and the move is a fraction of a cent against a 4c+ cost. Neither study can say anything about copper, natgas, Brent or silver HIGHM/LOWM (too few two-sided rows with an open, fresh perp) nor about lags shorter than a 30-minute frame; `data/fine` only holds markets within 3 h of a close. Tried: 25 intervals (A), 89 cells (B).
- Re-run both after 30+ days of frames, or when the 12-26 recorder change (reserve_extra) has a week of open-market hours.
