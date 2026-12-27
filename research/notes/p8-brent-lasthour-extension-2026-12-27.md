# Brent last-hour NO cell on the longer history (P8 quant, 2026-12-27) - MAKER-820 lead, extended; no edge claimed

Question: MAKER-820 rests on a cell scored on 29 close days (+10.37c, t 2.95, 1 loss). The history panel now reaches back to
2026-08-21. Does the same cell hold when it is re-scored on every close day the panel has?

Command (one parameter set, `--tried 15`): `python3 scripts/cell.py --series KXBRENTD --placebo KXWTI --band 10-25 --side no --tried 15`
(output beside this note, `.cell.md`). Recomputed from scratch by a blind subagent that had not read cell.py or any note:
`p8-brent-lasthour-extension-blind-2026-12-27.py` (+ `.out.txt`). The two agree to the cent on every day.

| window (h before close) | close days | losing | net/day | t | halves | YES hit (rungs) |
|---|---|---|---|---|---|---|
| 0.5-1.5 (the cell) | 34 | 2 (-78.2c 09-08, -85.9c 11-05) | +7.98c | 2.01 | +8.24 / +7.73 | 2 of 35 vs 15.8c mid |
| 1.5-2.5 (one hour earlier) | 50 | 3 (09-28, 10-29, 11-05) | +8.22c | 2.44 | +10.71 / +5.73 | 3 of 51 vs 16.2c mid |
| mirror (YES 75-90c, 0.5-1.5) | 24 | 2 | +5.31c | 0.94 | +4.60 / +6.02 | - |
| KXWTI placebo | 31 | 4 | +1.55c | 0.26 | +7.64 / -4.16 | - |

## What changed against MAKER-820
- The sample grew 29 -> 34 days and the lead got weaker, not stronger: +10.37c/t 2.95/1 loss -> +7.98c/t 2.01/2 losses.
  The new loss is 2026-09-08 (-78.2c), a day the earlier window did not reach. The six days before 09-22 (08-26..09-21) net
  -1.3c a day (one YES hit in six; n = 6, no weight either way); the 28 days from 09-23 net +10.0c with the one 11-05 loss.
- Exact binomial, YES hits at most 2 of 34 if the true rate were the 15.8% the mid implies: P = 0.078; at the 13.9% break-even: 0.130.
  Clopper-Pearson one-sided 95% upper bound on the loss rate: 0.174, above break-even. So the loss rate is lower than the mid
  implies on this sample, but not distinguishable from break-even at 95%. At 1.5-2.5 h: 3 of 50, P = 0.034 at the mid's rate.
- The result is entirely the YES hit rate: non-YES days pay +7c to +23c, YES days -78c to -87c. One more YES hit in the
  34 days takes +7.98c to +5.3c (the blind subagent's arithmetic, checked by me).
- Rung incidence: only 34 of 64 Brent events (50 of 64 one hour earlier) have an in-band two-sided rung; the rest are one-sided
  or collapse to a straddling rung. MAKER-820 already noted 0 of 4 recorded closes had one.
- No recorded-book evidence exists for this cell yet: the recorded period (12-19 on) has no settled Brent close inside the window,
  and `data/fine` has no days (first Brent close with fine frames is 12-28 19:00-22:00Z).

## Verdict
Unchanged in kind, weaker in size: a lead on candle quotes (both halves positive, t 2.0 at the 1 h cell, 2.4 one hour earlier), not
a seat and not a measured maker edge. The one-hour-earlier cell is the larger sample (50 days) and carries the same sign, which
makes the 1 h point look less like a one-hour accident. It does not tell whether a post-only NO bid is filled, or by whom: a maker
is filled only when a seller of NO (a YES buyer) trades through, and that flow is the part that loses (-78 to -87c). Nothing here
changes MAKER-820's pre-declared kill (2 YES finishes in the first 8 filled events) or reopens the taker route (fee wall already in).

Looks taken: 14 earlier (MAKER-820) + the extended 0.5-1.5 h cell + the 1.5-2.5 h window = 16 (the 15 passed to cell.py did not count the second window).
