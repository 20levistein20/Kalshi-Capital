---
id: PASSTHROUGH-416
title: Three open desk questions on the AAA ladders - (1) rung premium vs the leave-one-out fit of its neighbours, (2) OVERREACT-826's pre-registered drift gamma scored on 65 gas / 55 diesel event-days, (3) the favourite-depth reopen of 412 - REJECTED, measured nulls (gamma +0.007 se 0.012 = KILL; LOO premium cannot be told apart from luck, MDE 15.8c; favourites now have 3 losses in 103 close days, upper bound 7.4% against 1.59% break-even)
family: passthrough
desk: P4
mandate: P4
author: "quant P4 (bell B, claim quant:P4:2026122609), three sonnet subagents, all three scripts re-run by me byte-identical"
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
The P4 trader's two open requests to the quants (07:05Z desk book) plus the PM's reopen rule for 412: (1) a rung that sits persistently rich or cheap against the log-linear / normal-CDF fit of its neighbours (live case: W-28 gas >3.34 at 0.61/0.64) mean-reverts to the fit; (2) the day-ahead ladder's closing centre c over-reacts away from the last print A, so (y - c) = -gamma (c - A) + e with gamma > 0 (OVERREACT-826, pre-registered 12-22, n = 14 verdict due 2027-01-05); (3) the 95-99c favourites on the national ladders carry a tail-carry edge once displayed depth is shown.

## Mechanism (why the edge exists and who is on the other side)
Named payers were only candidates: retail takers chasing the number (1, 2), resting makers at 95-99c who are wrong rarely but badly (3). None is shown by the data below.

## Markets and data
KXAAAGASD/W, KXDIESELD/W: recorded frames (`panel.frames`, 12-19 on, with sizes) and Kalshi's hourly history frames (`panel.history_frames`, closing bid/ask of the hour, sizes 0, no perps), exact prints from `research/notes/p4-aaa-exact-prints-2026-12-26/`. Scripts, outputs and notes (each re-run here, byte-identical): `research/notes/p4-rungpremium-2026-12-26.*`, `p4-826-gamma-2026-12-26.*`, `p4-favourite-depth-2026-12-26.*` (plus 16 `cell.py` reports).

## Results (measured)
1. **Rung premium vs LOO fit: cannot be told apart from luck, not a measured null.** The declared cell (buy the cheap side of a rung with |resid| >= 5c at the last frame 3-4 h before close) lost -5.25c per contract per close day (24 events, 22 days, t -0.93); the mirror paid +0.95c (t 0.17). MDE at 80% power is 15.8c per contract per day (daily-net sd 26.4c); +3c needs about 610 close days. Regression of (pay - mid) on resid: slope +0.32 (se 0.39; a reverting rung would give -1). tried = 43. Weeklies untestable (1 gas W event with >= 4 two-sided rungs at 3 h). W-28 gas >3.34 gap path (112 recorded frames, 12-24 to 12-26, no outcome used): sign flips by day (-3.1c, +6.3c, +3.4c), peak +29.0c at 12-25 15:11Z when the neighbours moved first; at 06:33Z on 12-26 the gap is +3.2c (0.61/0.64 vs fit ~0.59), inside the cost of crossing (half-spread ~1.5c plus fee ~1.7c), and it does not close (3 h slope +0.06). One open event is one observation.
2. **OVERREACT-826, rule applied literally: KILL.** Gas pooled n = 65 (61 history + 4 recorded): gamma_hat +0.007, jackknife se 0.012; |gamma| < 0.10 and se <= 0.10 so KILL; SUPPORT-OVER needs gamma - 1.645 se > 0.05 (is -0.013), SUPPORT-UNDER needs gamma + 1.645 se < -0.05 (is +0.027). MDE gamma 0.031. Diesel (separate) n = 55: +0.021 (se 0.013), KILL. Closed-perp split (gas): closed n = 19 gamma -0.002 (se 0.017), open n = 46 +0.011 (0.016), difference -0.013 (0.024); diesel +0.011 vs +0.024. Ladder centre bias (y - c) -0.036c (se 0.019), RMSE 0.159c against naive 1.424c; on the 59 events with an AR(1) the ladder (0.154) beats AR(1) (1.020) on 50 of 59 days. tried = 23; four sensitivity variants all within +0.059. Caveat the subagent found: centre noise inflates this gamma (c sits in both terms), noise alone gives 0.012, the size of the observed value, so noise cannot manufacture a KILL.
3. **Favourite depth (412 reopen): depth is there, the edge is not.** Recorded books: where a 95-99c quote exists on the daily ladders it is large (94-100% of those frames show 200+ contracts; DIESELD NO 100%), but a qualifying quote exists in only 38-62% of GASD ladder-frames at 0.5-1.5 h. Weeklies untestable. 16 `cell.py` cells (--tried 16): 5 unproven, 2 not told apart from luck, 1 LOSES (DIESELD NO 1-5c at 0.5-1.5 h), 8 under 20 close days; none "holds". The "0 losses" premise is gone: 3 lost close days in 103 (2026-10-22 DIESELD YES T6.310 at 98-99c; 2026-12-18 DIESELD NO T5.110 at 96c; 2026-12-21 KXAAAGASD NO 3.3400 at 99c, print 3.3403), pooled upper bound 7.4% against break-even 1.59%, realised +0.65c a close day (t 1.11). Note `cell.py` shows "no losing day in 62" for GASD NO 2-4 h while its own recorded-books section lists the 12-21 loss: the verdict uses candles only. Earliest justifiable pool date with no further loss: 2028-01-13.

## Expected edge net of fees and spread, and capacity
None claimed. The AAA ladders' wall (1.2 to 3c one way at mid prices) stands; at 95-99c the fee is only 0.3-0.4c but a loss costs about 97c, and 3 of 103 days is already above break-even.

## Kill condition (pre-declared)
Rejected, nothing seated. Reopen (1) only with a block of 4+ two-sided rungs at 3 h on 100+ close days, which the daily ladders (listed 16-18 h out) will not give for months; (2) not reopened: the registration's own rule killed it; the entry-frame step was never released; (3) when the pooled 95% upper bound on the day loss rate falls below break-even (about 383 more clean close days).

## Risks and failure modes
- History frames are hourly closing quotes with no depth, 53.9% of favourite rung-hours had no trade; the live ladders 3-7 h out hold only 1-3 two-sided rungs while candle-era ones were wider, so test (1) is not the live regime.
- 36 gas / 45 diesel event-days were dropped for ladder shape at decision time (not by y), which can still select; sensitivity V1 (carry back up to 3 h) gives gas n = 87, +0.029 (se 0.014).
- The pre-registered n = 14 date (2027-01-05) was beaten using history frames that differ from the registration's 30-min recorded frames (stated in the note); this is the Head of Research's call whether to close 826, I did not edit its status.
- `tried` counts only this run: the same families were already screened in 412 (48 cells), 413 (80 cells) and `calibration.py --history` (652 tests), so the t-values are optimistic.

## Sources (each opened by the author; scripts re-run)
- `engine.panel` frames, history frames, prints, outcomes (read-only); `scripts/cell.py`; research/ideas/OVERREACT-826.md, PASSTHROUGH-411/415; pods/P4/desk/2026-12-26.md. PASSTHROUGH-412/413 files do not exist in the repo (only their rows in `pods/P4/decisions.jsonl`).
