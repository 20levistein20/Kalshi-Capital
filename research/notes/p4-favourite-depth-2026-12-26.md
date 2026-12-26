# P4 favourite cells at 95-99c: depth, losses, and the earliest honest seat (2026-12-26)

Paper only, read-only. Script `research/notes/p4-favourite-depth-2026-12-26.py` (pre-declared in its docstring), output `.out.txt` (rerun byte-identical), 16 `scripts/cell.py` reports `p4-favourite-depth-2026-12-26.<series>.<side>.<h>.cell.md`.

**Question.** For a taker who buys the YES ask at 95-99c, or the NO ask where the YES quote is 1-5c, and holds to settlement, net of 0.07 p (1-p): (1) is there size at that ask (the PM's reopen test for PASSTHROUGH-412)? (2) is any of the nine zero-loss favourite cells an edge, or only an unproven one?

**Answer.** (1) Depth is there on the daily ladders. (2) The loss-free premise is gone: pooled over the 16 cells there are **3 losing close days of 103** (2.9% observed, 95% upper bound 7.4%) against a break-even of **1.59%**. Nothing here is an edge, and nothing may be seated. Earliest justifiable date for the whole pool: **2028-01-13** if no further loss ever arrives; the single cleanest cell cannot reach its bound before 2027-06-22.

Not found: `research/ideas/PASSTHROUGH-412.md` and `-413.md` do not exist (411 and 415 do). I used the two notes the brief named and the `pods/P4/decisions.jsonl` rows for 412/413 (reopen conditions there: "recorded depth of dozens of lots at 95-99c asks, ~150 loss-free close days, or Aug-Sep candles").

## 1. Depth (recorded frames, `panel.frames`; 301 frames, 2026-12-19 23:36Z to 12-26 09:06Z, one every 30.6 min)

Unit "ladder-frame" LF = one event in one frame. qLF = LF with a rung whose ask (YES) or NO ask (1 - YES bid) rounds to 95-99c. Shares are of all LF, so a missing quote counts as no depth. Size = `yas` (YES) or `ybs` (NO), displayed contracts at the best level only; the paper engine fills half. Sample: 7 daily and 2 weekly events per series, **6.4 days**.

**YES at the 95-99c ask**

| series | h to close | LF | qLF | >=10 | >=50 | >=200 (of LF) | median / p10 size |
|---|---|---|---|---|---|---|---|
| KXAAAGASD | 0.5-1.5 | 13 | 8 | 61.5% | 61.5% | 61.5% | 4,093 / 3,021 |
| KXAAAGASD | 2-4 | 27 | 20 | 74.1% | 74.1% | 74.1% | 3,230 / 1,028 |
| KXAAAGASD | all h | 198 | 155 | 77.8% | 77.8% | 77.3% | 3,107 / 1,000 |
| KXAAAGASW | 0.5-1.5 | 2 | 0 | 0% | 0% | 0% | none |
| KXAAAGASW | 2-4 | 4 | 0 | 0% | 0% | 0% | none |
| KXAAAGASW | all h | 281 | 175 | 62.3% | 62.3% | 55.9% | 2,054 / 200 |
| KXDIESELD | 0.5-1.5 | 13 | 8 | 53.8% | 53.8% | 53.8% | 1,021 / 2 |
| KXDIESELD | 2-4 | 27 | 20 | 74.1% | 70.4% | 66.7% | 2,001 / 70 |
| KXDIESELD | all h | 197 | 127 | 62.9% | 62.4% | 60.9% | 2,000 / 106 |
| KXDIESELW | 0.5-1.5 | 2 | 0 | 0% | 0% | 0% | none |
| KXDIESELW | 2-4 | 4 | 4 | 100% | 50% | 25% | 100 / 41 |
| KXDIESELW | all h | 286 | 229 | 79.7% | 76.2% | 73.4% | 2,000 / 1,000 |

**NO at the 95-99c ask (YES bid 1-5c)**

| series | h to close | LF | qLF | >=10 | >=50 | >=200 (of LF) | median / p10 size |
|---|---|---|---|---|---|---|---|
| KXAAAGASD | 0.5-1.5 | 13 | 5 | 38.5% | 38.5% | 38.5% | 3,044 / 2,158 |
| KXAAAGASD | 2-4 | 27 | 18 | 66.7% | 63.0% | 63.0% | 1,675 / 261 |
| KXAAAGASD | all h | 198 | 145 | 72.2% | 71.2% | 69.2% | 2,084 / 252 |
| KXAAAGASW | 0.5-1.5 | 2 | 0 | 0% | 0% | 0% | none |
| KXAAAGASW | 2-4 | 4 | 0 | 0% | 0% | 0% | none |
| KXAAAGASW | all h | 281 | 222 | 78.6% | 77.6% | 77.2% | 2,054 / 222 |
| KXDIESELD | 0.5-1.5 | 13 | 13 | 100% | 100% | 100% | 3,500 / 3,000 |
| KXDIESELD | 2-4 | 27 | 27 | 100% | 100% | 100% | 3,000 / 1,001 |
| KXDIESELD | all h | 197 | 189 | 95.9% | 95.9% | 95.9% | 3,000 / 1,002 |
| KXDIESELW | 0.5-1.5 | 2 | 0 | 0% | 0% | 0% | none |
| KXDIESELW | 2-4 | 4 | 0 | 0% | 0% | 0% | none |
| KXDIESELW | all h | 286 | 227 | 79.4% | 78.0% | 74.1% | 2,000 / 1,000 |

Other buckets (0-0.5, 1.5-2, 4-8, 8-16, 16h+) and every event are in the `.out.txt`. Reading:

- **Where a 95-99c quote exists on a daily ladder, it is large**: of qualifying GASD ladder-frames in the two cell windows 100% show >=200 on YES and 94-100% on NO; DIESELD NO shows >=200 on every one. Median displayed is 1,000-4,000 contracts, against the 200 the history backtest assumes and "dozens of lots" in the reopen rule. By that wording the reopen test is **met for the daily ladders**.
- **Availability is the weaker half**: at 0.5-1.5 h only 38-62% of GASD ladder-frames and 54% (YES) of DIESELD carry a qualifying quote, because a rung that is wrong has its bid or ask gone (see the 12-21 loss below).
- **Weeklies cannot be judged**: 2 and 4 LF inside the two windows, none qualifying (the weekly ladder is deep only 16 h+ before the close). KXDIESELW YES at 2-4 h shows 41-100 contracts (4 quotes).
- **Round numbers dominate** (DIESELD: 2,000 x75, 3,000 x45, 4,000 x44, 1,000 x29 of 410 quotes): resting maker size, not proof it stays when hit.
- Risk sizing: 200 contracts at 97c is $194; the 0.5%-of-pod-capital per-market cap on a $100,000 desk is $500 (about 515 contracts), so the loss cap, not the book, would bind. Displayed depth is not a fill; nothing was tested by trading.

## 2. The 16 cells (`--tried 16`; each verdict line whole)

`scripts/cell.py` scores the candle history only for the verdict; its recorded-books section is separate.

| series | side, band | h | verdict line |
|---|---|---|---|
| KXAAAGASD | YES 95-99 | 0.5-1.5 | **Verdict (pool by close day): unproven: no losing day in 49 (a short-tail book has shown nothing until it has lost).** |
| KXAAAGASD | YES 95-99 | 2-4 | **Verdict (pool by close day): unproven: no losing day in 59 (a short-tail book has shown nothing until it has lost).** |
| KXAAAGASD | NO 1-5 | 0.5-1.5 | **Verdict (pool by close day): unproven: no losing day in 62 (a short-tail book has shown nothing until it has lost).** |
| KXAAAGASD | NO 1-5 | 2-4 | **Verdict (pool by close day): unproven: no losing day in 62 (a short-tail book has shown nothing until it has lost).** |
| KXAAAGASW | YES 95-99 | 0.5-1.5 | **Verdict (pool by close day): not evidence yet: 5 close days, 20 needed.** |
| KXAAAGASW | YES 95-99 | 2-4 | **Verdict (pool by close day): not evidence yet: 7 close days, 20 needed.** |
| KXAAAGASW | NO 1-5 | 0.5-1.5 | **Verdict (pool by close day): not evidence yet: 10 close days, 20 needed.** |
| KXAAAGASW | NO 1-5 | 2-4 | **Verdict (pool by close day): not evidence yet: 12 close days, 20 needed.** |
| KXDIESELD | YES 95-99 | 0.5-1.5 | **Verdict (pool by close day): positive but not told apart from luck: +0.06c over 62 close days, t 0.04 (bar 2.0).** |
| KXDIESELD | YES 95-99 | 2-4 | **Verdict (pool by close day): positive but not told apart from luck: +0.14c over 63 close days, t 0.09 (bar 2.0).** |
| KXDIESELD | NO 1-5 | 0.5-1.5 | **Verdict (pool by close day): LOSES: -0.09c a contract over 66 close days.** |
| KXDIESELD | NO 1-5 | 2-4 | **Verdict (pool by close day): unproven: no losing day in 70 (a short-tail book has shown nothing until it has lost).** |
| KXDIESELW | YES 95-99 | 0.5-1.5 | **Verdict (pool by close day): not evidence yet: 2 close days, 20 needed.** |
| KXDIESELW | YES 95-99 | 2-4 | **Verdict (pool by close day): not evidence yet: 2 close days, 20 needed.** |
| KXDIESELW | NO 1-5 | 0.5-1.5 | **Verdict (pool by close day): not evidence yet: 0 close days, 20 needed.** |
| KXDIESELW | NO 1-5 | 2-4 | **Verdict (pool by close day): not evidence yet: 3 close days, 20 needed.** |

No cell is "holds". Five say "unproven" (one of them, GASD NO 2-4, hides a recorded loss, below), two are "not told apart from luck" and one "LOSES" (all three contain a loss), and eight are too short (under 20 close days).

**cell.py's own verdict understates one loss.** The GASD NO 1-5 2-4 h cell says "no losing day in 62", but its own recorded-books section lists `K:KXAAAGASD-26DEC21 -99.1c x1` (4 events, 1 losing day). The verdict is computed from candles only (62 days); the recorded frames hold a 63rd-66th day with a loss. Union (candle + recorded, an event in both counted once; none were) is 1 lost of 66 days.

Also read from the cell reports: the mirror cell and the 6 h row behave the same as the cell (GASD YES 95-99 at 6 h: +0.05c, t 0.03), so the +1.7c at 1-3 h is not a feature of the price band alone.

## 3. Losses

Re-derived by the script on candles plus recorded frames, same filters as cell.py (YES mid in [lo, hi), spread <= 5c, newest frame in the window, binary result). A day is lost when any qualifying rung lost.

| close day | series | rung held | price | what happened |
|---|---|---|---|---|
| 2026-10-22 | KXDIESELD | YES T6.310 | 98-99c | settled NO (candle sample) |
| 2026-12-18 | KXDIESELD | NO T5.110 | 96c | YES won (candle sample) |
| 2026-12-21 | KXAAAGASD | NO 3.3400 | 99c | YES won: print 3.3403 vs strike 3.3400 (0.03c). Recorded book: YES ask 0.02 from 21:58Z to 04:24Z, YES bid 0.01 or none, bid size 1,870 at 02:51Z (2.1 h out); no bid at 03:53Z and 04:24Z, YES 0.07-0.08 at 04:54Z |

| scope | lost days / close days | observed | CP 95% upper | rule of three | break-even loss (1 - price - fee) |
|---|---|---|---|---|---|
| KXAAAGASD | 1 / 96 | 1.04% | 4.8% | | 1.65% |
| KXAAAGASW | 0 / 13 | 0% | 20.6% | 23.1% | 1.88% |
| KXDIESELD | 2 / 98 | 2.04% | 6.3% | | 1.50% |
| KXDIESELW | 0 / 5 | 0% | 45.1% | 60.0% | 1.74% |
| **all 16 cells pooled** | **3 / 103** | **2.91%** | **7.4%** | | **1.59%** |
| pooled, by print-day (gas and diesel counted apart; correlated) | 3 / 196 | 1.5% | 3.9% | | 1.59% |

By side: YES 1 lost of 97 days (upper 4.8%), NO 2 of 100 (upper 6.2%). By cell: the zero-loss cells are GASD YES 0.5-1.5 (0/53, upper 5.5%), GASD YES 2-4 (0/63, 4.6%), GASD NO 0.5-1.5 (0/64, 4.6%), DIESELD NO 2-4 (0/76, 3.9%), each against a break-even of 1.3-1.7%; the weekly cells have 0-12 days. Every upper bound is above break-even, as in the earlier screens. Pooled realised net by close day is +0.65c, t 1.11 (the point estimate is positive, resting on 100 days of +1.7c and three days of about -97c). The loss count equals 3 distinct rungs; the 16 cells contain 4 loss rows because the same T6.310 sits in both DIESELD YES windows.

If every distinct rung were priced fair, the sum of (1 - price) is 8.6 expected lost rungs against 3 observed. That is inside luck for 517 nested rungs and is context, not evidence of a premium: it ignores nesting (rungs of one print lose together).

## 4. Earliest date a seat could be justified

Rule used (stated before computing): the 95% Clopper-Pearson upper bound on the day loss rate must fall to the break-even, counting the losses already seen; a lost day is priced as a full one-rung loss (conservative where nested rungs mostly win). Accrual is close days per calendar day: **1.00 per day** for the pooled sample (30 of the last 30 days; the daily gas and diesel ladders close every day), 0.52-0.77 per day for one cell (its window needs a qualifying quote), and 0.07 per day for the weeklies.

| pool | now | clean closes needed (no further loss) | earliest date | if one more loss arrives |
|---|---|---|---|---|
| all 16 cells | 3 / 103 | 486 total, +383 | **2028-01-13** | 574 total, +471, 2028-04-10 |
| gas D+W | 1 / 98 | 280, +182 | 2027-06-26 (at 0.97/day: 2027-07-02) | 372, +274 |
| diesel D+W | 2 / 98 | 415, +317 | 2027-11-08 | 512, +414 |
| single cleanest cells (per cell accrual) | | | | |
| GASD YES 95-99, 2-4 h | 0 / 63 | 173, +110 | 2027-06-22 | 274 total, 2027-12-02 |
| DIESELD NO 1-5, 2-4 h | 0 / 76 | 223, +147 | 2027-07-05 | 353 total, 2027-12-22 |
| GASD YES 95-99, 0.5-1.5 h | 0 / 53 | 174, +121 | 2027-08-16 | 276 total, 2028-02-28 |

The single-cell dates are not a recommendation: those cells are the ones that happen to be clean (the window that shows the GASD 12-21 loss is one the 0.5-1.5 h window never sees, because the bid had vanished by then), so a bound computed on them is a selected one. The pooled line is the honest one.

Two further conditions the bound does not cover. (1) The code never labels a loss-free cell "candidate" (`scripts/calibration.py` `add_verdicts`; `roles/QUANT.md`: "`unproven` means no event in the cell has lost yet: keep recording, do not seat"), and "candidate" needs net > 0 with t above the Bonferroni threshold (3.95 on 652 tests). At the pooled +0.65c a day and t 1.11, t >= 2.0 (cell.py's bar) needs about 334 close days (+231, 2027-08-14) and t >= 3.95 about 1,300 (+1,200, 2030-04-10), assuming mean and spread hold. (2) Four of the sixteen cells now contain a loss, so the "9 favourite cells with 0 losses" premise is already smaller than it was on 12-26 01:50Z.

## 5. What I could not verify

- **Fillability of the displayed size.** 30-minute snapshots, 6.4 days, 7 daily events a series. Round sizes suggest resting orders; nobody hit them. The paper engine fills half of the display.
- **Weekly depth** near the close: no qualifying quote in the 0.5-4 h windows (2-4 LF each).
- **Candle entry prices.** The history frames carry the closing quote of an hour with no size; 53.9% of rung-hours had no trade (PASSTHROUGH-412 note), so some of the hist entries may not have been executable at that price.
- **Selection.** `cell.py` drops one-sided quotes, which are the most lopsided rungs: the sample of 95-99c quotes is partly selected for markets that never went wrong enough to lose a side.
- **`--tried 16`** counts only the cells of this run, as briefed. The same favourite family was already screened in PASSTHROUGH-412 (48 cells), -413 (80 cells) and `calibration.py --history` (652 tests); the true family is larger than 16, so the t-values above are optimistic.
- **Break-even** uses the mean price paid across rungs (98.3-98.7c incl. fee), not the 95-97c the brief mentioned; at 95c the break-even is 4.7% and at 97c 2.8%, but the sample sits at 98c.
- **Day unit.** cell.py counts events of one close day as one day, so gas and diesel (different prints) share a day: conservative on n (103), against 196 print-days at an upper bound of 3.9%. Both are above break-even.
- The idea files for 412 and 413 are missing from `research/ideas/`.
