# P4-07 shoulder: does the edge depend on the price regime? (2026-12-26, read-only)

Script `research/notes/p4-shoulder-regime-2026-12-26.py`, output `p4-shoulder-regime-2026-12-26.out.txt` (run with `python3 -I`, seeds fixed). Data: `engine.panel` history frames (hourly candle CLOSES; size unknown), `panel.outcomes`, `panel.history_markets` (results cross-checked, 0 disagreements on 68 rungs), `panel.prints`. No Kalshi tool was called; nothing outside this file trio was written.

## Verdict
No regime cut separates the cell: the sub-cells are too small to tell a difference (smallest detectable difference between two halves is about 12c a day, more than the whole pooled edge of 8.45c), so any regime story is a lead and nothing more. The one visible gap (cut 3: +13.8c with no loss after a 5-day rise vs +5.3c with all 3 losses after a 5-day fall) has permutation p 0.15 (about 0.46 after the 3 cuts), rests on a zero-loss cell that a 5.5% loss rate produces 29% of the time, and is mostly the calendar: Aug-Sep (22 days, 0 YES hits in 32 rungs) vs Oct-Dec (33 days) differs by the same +9.2c (p 0.135).

## 1. Reproduction (my own code, same rules as `scripts/cell.py`)
**Exact match:** 55 close days (gas 39 events, diesel 27; 66 events, 68 rungs), +8.45c a day, sd 22.45, t 2.79, 3 losing days, worst -86.8c, halves +10.15c / +6.80c, per series +9.10c (t 2.56) / +9.16c (t 2.57). Same code path as cell.py: newest history frame with 0.5-1.5 h to the close (always the candle ending at 0.98 h, about 23:00 ET), `greater` rungs, spread <= 5c, YES mid 10 <= mid < 25c, NO at 1 - yb plus `kalshi_fee` on 100, nested rungs one event, events of one UTC close day one day. Recorded frames are not pooled (cell.py does not either); the pool's last close day is 2026-12-03 (Dec has 2 days). Nothing failed to reproduce.
Losing days: gas 10-05 (-80.2c), diesel 10-24 (-81.1c), gas 11-05 (-86.8c), each one rung that hit. **YES hits: 3 of 68 rungs** (3 of 66 events).

| month | close days | rungs | rungs with YES hit | net c/day | t | losing days | worst day |
|---|---|---|---|---|---|---|---|
| Aug (from 08-24) | 3 | 3 | 0 | +14.11 | 8.57 | 0 | +11.3 |
| Sep | 19 | 29 | 0 | +13.92 | 15.47 | 0 | +7.5 |
| Oct | 19 | 22 | 2 | +3.46 | 0.51 | 2 | -81.1 |
| Nov | 12 | 12 | 1 | +5.94 | 0.69 | 1 | -86.8 |
| Dec (to 12-03) | 2 | 2 | 0 | +10.31 | 10.92 | 0 | +9.4 |
| Oct-Dec | 33 | 36 | 3 | +4.78 | 0.97 | 3 | -86.8 |

(The Oct-Dec line equals the blind check: +4.78c, t 0.97.) The t values of the zero-loss months are not evidence of anything: with no loss in the cell the sample sd is a few cents.

## 2. Regime cuts (pre-registered: exactly these three; labels from `panel.prints` of the event's own series, only prints whose settle time is before the entry frame; the newest such print is the previous day's event for all 66 events, at least 12.9 h before entry; windows of 6 prints are all 24 h-consecutive)
Flat = exact zero at the 4-decimal print (fixed before scoring; it never occurs on a scored day, so "flat" cells are empty). Cut 2 splits at the per-series median of the trailing 5-change sd (gas 0.0088, diesel 0.0079; low < median <= high). Cuts 2 and 3 need 6 prints, so the first day (08-24) is unlabelled: 54 days. A day with a gas and a diesel event in different regimes counts in both cells (3, 5, 3 days).
MDE = smallest true net a cell could show at t 2 = 2 sd / sqrt(days); "own sd" collapses in a cell with no loss, so use the pooled-cell sd column. About 1.4x either figure for 80% power.

| cut | regime | close days | net c/day | t | losing days | worst day | MDE@t2 own sd | MDE@t2 pooled sd |
|---|---|---|---|---|---|---|---|---|
| pooled | all | 55 | +8.45 | 2.79 | 3 | -86.8 | 6.1 | 6.1 |
| 1 prev. print change | up | 22 | +9.77 | 2.21 | 1 | -81.1 | 8.8 | 9.6 |
| | down | 36 | +7.97 | 2.09 | 2 | -86.8 | 7.6 | 7.5 |
| | flat | 0 | - | - | - | - | - | - |
| 2 trailing 5d sd | low | 29 | +7.73 | 1.68 | 2 | -81.1 | 9.2 | 8.4 |
| | high | 30 | +9.82 | 2.87 | 1 | -86.8 | 6.9 | 8.3 |
| 3 5-day cumulative change | up | 22 | +13.82 | 15.74 (not meaningful) | 0 | +7.5 | 1.8 (not meaningful) | 9.7 |
| | down | 35 | +5.32 | 1.14 | 3 | -86.8 | 9.3 | 7.7 |
| | flat | 0 | - | - | - | - | - | - |

Contrasts (days shuffled 20,000 times): cut 1 up - down +1.79c, Welch t 0.31, p 0.65; cut 2 high - low +2.09c, t 0.36, p 0.89; cut 3 up - down +8.50c, t 1.79, p 0.15. Smallest difference detectable at t 2 with the pooled sd: 12.1c, 11.8c, 12.3c a day. Cut 3 by period: up Aug-Sep +14.38c (18 days) / Oct-Dec +11.26c (4 days, 0 losses); down Aug-Sep +12.25c (6) / Oct-Dec +3.89c (29, 3 losses). Cut 2 with an expanding median (threshold also knowable; first 8 events unlabelled): low +7.67c (30 days) vs high +4.04c (12 days), diff -3.63c, p 0.58, so even the sign of cut 2 flips with the threshold rule.

**What each sub-cell can detect.** With 22-36 days every sub-cell has an MDE of 7.5-10c a day, about the size of the pooled estimate itself (8.45c): a sub-cell can only be told from zero if its true edge is as big as the whole pooled edge, and the two halves of a cut can only be told apart if they differ by more than 12c a day. On the loss side, 3 of 55 days is a rate of 5.5% with an exact 95% interval of 1.1-15.1%; the sub-cell intervals run from [0, 15%] (cut 3 up, 0 of 22) to [2, 23%] (cut 3 down, 3 of 35), and a cell of 22 days has no loss 29% of the time at the pooled rate. **No sub-cell conclusion is more than a lead**, in either direction: the data neither support "the edge needs a falling market" (cut 3 up is the best cell, not the worst) nor show it is regime-free. All 3 losses came on days after a 5-day fall, but 65% of days were like that; the 24 'up' events of cut 1 are 36% of events, in line with prints rising on 29-32% of days.

**Tried:** 3 cuts (7 sub-cells, 3 contrasts) + month table + 1 expanding-median sensitivity + 1 period x label cross-tab = 6 looks on top of the pooled cell, which is one of at least ~170 cells (~500 counting PASSTHROUGH-416) already tried on these ladders (`p4-aaa-shoulder-mechanism-2026-12-26.md`). None of the regime p-values survives a count of 3, let alone 170.

## 3. The retire rule
Facts: 3 losing events of 66 (4.5%; 3 of 55 days = 5.5%); mean win +13.5c, mean loss -82.7c, so the break-even loss rate is 14.0%, and the 95% interval of the measured rate (1-15%) reaches it. At the $100 cap (about 116 contracts) a win is about +$15 and a loss about -$100; 2 losses with 8 wins is about -$75 (3% of the $2,500 Rookie seat), and the bot ladder's -10% halving (-$250) already caps capital. Events come 0.65 a calendar day, so 10 settled events take about 15 days.

Simulation, losses i.i.d. per event, share of paths retired by event N (details in the .out.txt):

| true loss rate per event | rule | N=10 | N=20 | N=40 | N=66 |
|---|---|---|---|---|---|
| 4.5% (measured, edge real) | **2 in 10 (committee)** | 0.07 | 0.18 | 0.35 | 0.52 |
| 4.5% | 3 in 10 (the THESIS text) | 0.01 | 0.03 | 0.07 | 0.12 |
| 14-15% (break-even) | 2 in 10 | 0.45 | 0.76 | 0.95 | 0.99 |
| 14-15% | 3 in 10 | 0.18 | 0.42 | 0.71 | 0.88 |
| 20% (a rising-price regime) | 2 in 10 | 0.63 | 0.89 | 0.99 | 1.00 |

On the real sequence (loss positions 37, 49, 55 of 66 events) 2-in-10 fires at event 55 (2026-11-05), when the book stood at +454c a contract (+8.3c an event) and the 11 later events made +148c with no loss; 3-in-10 never fires.

**Recommendation.** 2-in-10 is sensible only as a fast risk stop, not as a test of the edge: if the edge is real at the measured loss rate it still retires the bot in about 1 path of 5 before the 20 events the pre-declared test wants, and in about half the paths by 66 events, ending the only experiment that can tell the recorded-book size and out-of-sample months. Because the dollars are small and the bot ladder already enforces -10% / -15%, I would align the retire rule with the THESIS (3 in any 10, or realised net a contract not above 0 after 20 settled events) and treat a 2nd loss in 10 as a PM review trigger, not an automatic retirement. Note the two texts disagree today (PASSTHROUGH-420 / THESIS: 3 of 10; pods/P4/NOTES.md committee: 2nd losing event in 10). The rule is the PM's and owner's call; neither rule can see a regime turn before it costs two losses.

## Flags
- Everything reproduced; nothing is unexplained.
- The history pool is Aug 24 - Dec 3: one falling-price window (previous print up on only 22 of 55 days), and the 22 Aug-Sep days hold no YES hit at all. Recorded books add 1 event.
- Per-series own-print labels, not one national label: a day can sit in two cells, so cell day counts add to slightly more than 55.
- Cut 2's median uses the whole sample's distribution of the trailing sd (labels themselves only use pre-entry prints); the expanding-median check is the strict version and is reported.
