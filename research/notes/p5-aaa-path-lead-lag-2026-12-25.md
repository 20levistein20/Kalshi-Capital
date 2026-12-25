# Does the AAA path book lead or lag the terminal ladder? (P5 lead-lag, 2026-12-25)

Read-only research subagent for desk P5. Paper only. Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ was edited and no Kalshi tool was called. Every number below is in `research/notes/p5-aaa-path-lead-lag-2026-12-25.out.txt`, produced by `research/notes/p5-aaa-path-lead-lag-2026-12-25.py` (run from the repo root, about 20 s). Its definitions are in the script header.

## Verdict
**Cannot distinguish zero.** The data show no lead in either direction that survives the noise, and none that clears the fee wall.
- Sample: 261 frames, 12-19 23:36Z to 12-25 12:38Z, 30.6 min apart. Of the 6 path events listed, only 3 (spec A) or 4 (spec B) ever had a usable two-sided path rung next to a priceable ladder. They sit on 2 underlyings, one window end (2026-12-31), and nothing has settled. That is about 2 independent price paths, not 3 or 4.
- Spec A (the audit's leave-one-out interpolation, 513 rung-frames, 3 events). Event-frame aggregated, no FE, h=4: ladder moves toward the path (dL~gap) +0.009 (cluster se 0.004, p 0.17, G=3); path moves toward the ladder (dP~gap) -0.023 (se 0.010, p 0.15). The same signs hold at h=1, 2 and 8, but no cell has p < 0.05 once the G=3 t-distribution is used. With 2 to 3 clusters the SEs are not trustworthy.
- Spec B (the ladder rung exactly at the path strike, no interpolation, 766 rung-frames, 4 events). dP~gap is negative: -0.037, -0.073, -0.161, -0.106 at h=1, 2, 4, 8 (p 0.07, 0.06, 0.02, 0.39 with G=4). dL~gap is positive and insignificant at every h: +0.035, +0.042, +0.043, +0.225 (p 0.15 to 0.32). Read literally, that says the path converges toward the ladder, i.e. the ladder leads. I do not trust it: the supplement below shows the thin path mid bounces by itself (dP_next on dP_past -0.135, t -8.6), which produces a negative dP~gap with no lead at all.
- Cross-lagged test (spec B, 540 event-frames, 4 events). A past ladder move does not predict the next path move (+0.006, se 0.038). A past path move does not predict the next ladder move (+0.003, se 0.004). Both are zero within noise.
- Fee wall. At 1 sd of the gap (5.3c in B, 8c in A) the largest implied move is 0.88c (B, h=4, path moving toward the ladder, interval -1.41 to -0.35c). The path-book wall is 2.1c on average (median 1.4c, p90 4.4c, i.e. 0.07*p*(1-p) plus half the spread) and 3.0 to 3.5c in the rule samples. The ladder-book wall is 1.5 to 2.0c. No lead clears it.
- Causal trading rule (signal = gap minus the rung's own past median, at least 8 prior frames). Net of the one-way wall it is negative in 45 of 48 cells (spec A and B, h=1/2/4/8, thresholds 3/5/10c, both directions). The 3 positive cells are all spec B, h=8, path-leads: net +0.24c, +0.45c, +4.84c at thresholds 3/5/10c (gross +1.9c, +2.0c, +6.9c, cluster se 1.3, 1.7, 0.7c; 164, 132, 39 rows, from 2 to 3 events and 2 to 4 rungs). The 10c cell is 2 rungs of 2 events, and spec A in that cell gives +1.2c gross (-0.4c net, one rung). The mechanism is the diesel level falling about 1.5c a day, which moved the ladder under a persistent gap. I do not read it as a lead.
- Parity bound P(path) >= P(terminal beyond K): never violated beyond fee. Spec B has 0.4% of rows below -5c and spec A none. The mean path premium over the ladder is +5.1c (B) and +6.9c (A).

## What was computed
- Path rungs: KXAAAGASMAXM/MINM, KXAAAGASMAX/MIN and KXDIESELMAXY/MINY, all closing 2026-12-31, both sides quoted, spread at most 8c. Path mid = (yb+ya)/2.
- Ladder-implied value at the same level K:
  - Spec A: the bot's own `terminal()` rungs (two-sided, spread at most 3c, mid in [.01,.99]; diesel MON+YE merged), the bot's `curve()` and `z_of()` on rung mids, leave-one-out (a rung at exactly K is dropped), K inside the anchors, and bracketing anchors within 4.5% of K (the bot's anchor_gap rule). MAX rungs use P(term > K) and MIN rungs use 1 - P(term > K).
  - Spec B: the ladder rung mid at exactly K, where one exists.
- Gap at frame t is path mid minus ladder-implied. The outcomes dL and dP are changes of the same rung's ladder value and path mid over h = 1, 2, 4, 8 frames. A pair is kept only if the elapsed time is at most 1.5*h*median spacing.
- Regressions are OLS with CR1 cluster-robust SEs by path event. Two samples: rung-level pooled, and event-frame aggregated (nested rungs of one event averaged to one observation per frame, which is what "one bet" means here). With and without event fixed effects. SEs by underlying are printed but G=2 makes them meaningless.
- Rung-level pooled spec A is more significant (for example h=4: dL~gap +0.018, t 5.9; h=8: +0.054, t 7.9; with G=3 the p values are 0.02 to 0.03). I report it only to show it is overlapping rungs of the same event counted separately, and the gain disappears when they are collapsed.

## Why the slopes cannot be read as a lead
- Spec A: interpolation error in the ladder value (6.5c gas and 15.3c diesel from the earlier leave-one-out audit) enters gap with a minus sign and the next ladder change reverts, which fakes dL~gap > 0. In the worked example the leave-one-out value sits 20 to 35c from the exact rung.
- The thin path mid (median spread 2.0c) has its own bounce: dP_next on dP_past is -0.135 (t -8.6) in spec B, which fakes dP~gap < 0. Spec B removes only the first bias.
- Several gas rungs sit at the 1 to 2c floor on both books, so dL is exactly 0 there and only the path book can move.
- Power: 3 to 4 events on 2 underlyings and one window end, over 5.5 days of one diesel and one gas trend. A true lead worth a few cents would have to show up as a slope many times larger than these SEs. The 95% intervals for slope times sd(gap) in the .out.txt include 0 for the ladder move in every B cell and are 0.35c (h=1) to 3.0c (h=8) wide for the path move.

## Worked example: KXDIESELMINY-26DEC31-T4.90, the 12-24 07:34Z NO buy of 4 @0.10
P(YES) = P(running min <= 4.90). Ladder = P(terminal diesel < 4.90), exact rung of KXDIESELMON/YE. Hours before the entry (12-23 12:09Z to 12-24 07:34Z), from the .out.txt table:
- 12-23 12:09 to 12:40Z: path mid 0.605 (0.60/0.61, flat). Exact ladder 0.395. Gap +21c, the path book well above a repricing ladder.
- 12-23 13:11Z: the ladder jumped to 0.660 (+27c in one frame) and the path stayed 0.605 for 2 more frames (gap -5.5c, a brief parity violation in the exact rung). The path then moved to 0.65 (14:12Z), 0.735 (14:42Z) and 0.795 (15:12Z), so the path lagged the ladder by about 1 to 2 hours on that move.
- 12-23 15:12Z to 12-24 07:34Z: path 0.795 to 0.905, exact ladder 0.715 to 0.785. The gap swung between +0.5c (19:18Z) and +12c (07:34Z). The 07:34Z gap of +12c is the structural barrier premium plus a thin retail book, which is the premise of the NO entry.
- After the entry the wedge did not close from the path side: by +8 frames (11:39Z) the path was -1.5c and the exact ladder +6c; by 23:54Z the exact ladder was 0.940 (path 0.93) and at 12-25 12:38Z the path was 0.97/0.98 against the exact ladder 0.88. The ladder moved up to and through the path level, the opposite of what the NO needed. The next-day level fell from 4.9875 to 4.9675, and the AAA diesel daily values (hindsight) are 5.0557, 5.0203, 5.0186, 5.0046, 4.9881 on 12-20 to 12-24. The NO lost to a falling underlying, not to a lead-lag effect. The path book did not lead that move (the one clean jump, 13:11Z, was ladder first); it is one episode and shows nothing about the average.
- The leave-one-out gap the bot sees in this market runs +6c to +35c (ladder 0.44 to 0.58) against -5.5c to +21c from the exact rung. That 20c-plus difference is the diesel interpolation error and is the reason spec A and spec B disagree.
- Market not settled (`settled.json` has no entry); the NO is a mark-to-bid loss (bid 0.02 against a 0.10 fill), not a settled one.

## What I did not verify
- No outcome has settled, so none of this says anything about who is right, only about who moves first.
- Frames are 30 min apart. A lead faster than a frame is invisible here, and a one-frame stale quote in a thin book can look like a lag.
- Spec A uses mid rungs, not the bot's two-curve (bid/ask) band. Using the band would widen the gap noise, not narrow it.
- The trading rule marks to mid and charges one-way cost only. A round trip would double the spread part of the wall.
- I did not test the bot's own model bracket as an alternative to the ladder interpolation.
- 3 path events (gas MAX, gas MIN yearly in spec A; diesel MAXY) were never usable in the primary spec, so the result says nothing about them.
