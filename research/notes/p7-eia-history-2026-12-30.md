# P7: KXEIACRUDEW on every settled week on file (quant P7, 2026-12-30): PRE-REGISTRATION

Paper only. MEASUREMENT, no order, no bot, no seat. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched; no Kalshi account tool;
the shell never reached Kalshi (synced ledger only: `bash scripts/sync_data.sh` at 19:47Z, tick 508; no sync between this note and the runs).
Code (written after this section, `research/notes/code/p7_eia_hist_*.py`, outputs `*.out.txt` beside them). Everything above the line
`<!-- END PRE-REGISTRATION -->` was written BEFORE any script of this study ran; the sha256 of the file in that state is in
`p7-eia-history-2026-12-30.prereg.sha256` (with its byte length: `head -c <N> note | sha256sum` re-checks it after the results are appended below the line).

## 0. What I had looked at before writing this (so the reader can judge the pre-registration)
Only inventories, no statistic: the list of the 18 KXEIACRUDEW events on file (SEP02 ... DEC30), which have a print in `panel.prints`, how many rungs
and hourly frames each has in `panel.history_frames`, the close/expiry fields, the ledger's `todo` for the history (27,215 markets still to candle), and
`research/notes/inventory-eia-wcestus1-weekly-2016-2026.txt` (the desk's EIA series file: its tail, and the fact that its 573 weekly values 2016-01-01 to
2026-12-18 are 7 days apart with no gap). I saw the printed numbers of the 14 weeks that have a print and the four that do not. I had NOT computed a
ladder fit, a z, a calibration or a P&L of any week, nor run `cell.py`. The first four hold-out months of the engine's history do not exist for this
series (first event SEP02, market open 2026-08-26): there is no unseen block, so the split is first half / second half of the weeks in time order.
Two weeks, DEC23 and DEC30, were studied before by this desk (`p7-eia-spr-scored-2026-12-23.md`, `p7-eia1230-freeze-2026-12-26.md`): they are not out-of-sample.

## 1. Sample, print rule, horizons
- **One week = one event = one bet** (nested rungs one bet). 18 events: 26SEP02 ... 26DEC30; the week ending is the event date minus 5 days (Wed label, Fri week end).
- **Print, in million barrels (M bbl).** `panel.prints(...)['v']`; RULE: `v > 5000` is thousand barrels and is divided by 1000. Cross-check asserted in code: the rule fires for exactly the events whose
  `close` is before 2026-09-16 (SEP02, SEP09) and for none after (SEP16 on: 423.4 and later are already M bbl, resolution 0.1). A print must also lie inside the rung bracket
  (highest rung that settled YES, lowest that settled NO]; a week that fails is dropped and named.
- **Four weeks have no print in the ledger** (OCT21, NOV25, DEC09, DEC16). MAIN SET = weeks with a ledger print. SENSITIVITY SET = main + those four, whose print is the desk's EIA series value for the
  week ending (file value / 1000 rounded to 0.1, the venue's resolution), accepted only if it lies inside the rung bracket; the file is a transcription of the page's CURRENT series (not first prints, and read by a small
  model), so it is never the main set. The file is also checked against the 14 ledger prints (differences listed).
- **Close time**: the `close` field of the event's rungs (not an assumed 15:29Z). Expected from the fields already seen: 14:29Z (EDT weeks) / 15:29Z (EST weeks) with `exp` = close + 1 min = the EIA release; the delayed
  weeks (SEP09 Thursday, OCT14 Thursday) have their own. Reported in section 3 of the results.
- **Horizon h** (168, 72, 24, 6, 2 hours; plus `last` = newest frame at or before the close): the NEWEST frame with `ts <= close - h*3600`, i.e. time to close in [h, h+1) on hourly candle frames (closes sit at :29, frames at :00, so
  the 24 h frame is 24.48 h out; the 30-minute recorded frames of DEC23/DEC30 are 0 to 0.5 h nearer to h). `cell.py --h h-(h+1)` selects the same frame. A week with no frame there, or fewer than 4 usable rungs, has no value at that horizon and is counted as missing, not imputed. h = 168 will be mostly missing (markets open 6.3 to 7 days out, after the previous release); a descriptive `open` row (first frame with >= 4 usable rungs) is added and is not a pre-registered horizon.
- **Sources, stated in every table**: HISTORY frames (hourly CLOSING best bid/ask of that hour, sizes 0; all weeks closed before 2026-12-19) and RECORDED frames (30-minute frames and, for DEC30 only, near-close
  frames every ~2 min with displayed sizes; DEC23, DEC30). The two are scored separately in every cell test (`cell.py` rule); the ladder-centre errors list both with a source column.
- The history window is still filling (`todo` 27,215): weeks with no candle frames (expected: SEP02, SEP23, and the partly filled SEP09, SEP16, SEP30) drop out of the horizons they lack. I print the first and last close day used and per week the number of frames. A re-run after a later sync can differ; the runs below are on one sync.

## 2. Measurements (descriptive, no verdict of their own; one number each, fixed now)
**(1) Ladder centre vs the print.** At each horizon: rungs with both sides quoted, spread <= 12c, >= 4 rungs; fit a normal to the mids of P(L > K) by least squares on `p7_scorekit_eia1230.fit` (grid mean 400..460 step 0.05, sd 0.5..8.4 step 0.1); mu, sd.
Per horizon over weeks: n, bias = mean(L - mu), RMSE, mean sd, z = (L - mu)/sd: mean, std, share |z| < 1 (68% if calibrated) and < 2, and RMSE/mean(sd). z std > 1 = ladder too narrow, < 1 = too wide. Bias t = mean/(sd/sqrt(n)); z-std 95% interval from the chi-square law (normal-z assumption).
**Weekly change.** With L_prev = the previous week's print (ledger print if present, else the EIA series value, flagged), for each week with a previous level and a fit: change D = L - L_prev; ladder-implied change c = mu - L_prev.
Benchmarks, all known before the week: N0 = L_prev (zero change); N1 = L_prev + mean of the 52 weekly changes of the EIA series ending with the previous week's change; N2 = L_prev + mean change of the same calendar week in
2016..(year-1) of the series (weeks whose week-ending date is within +-3 days of the target's, same year shift). Report: n; corr(c, D), OLS slope of D on c (1 = the ladder is right on average); sign agreement of c and D (build/draw); RMSE of ladder (L - mu), N0, N1, N2;
paired difference of squared errors (ladder - benchmark) mean and t. HEADLINE horizon for this comparison: 24 h (named now); other horizons shown.
**(2) Calibration by price band net of the taker fee.** Bands on the YES mid: 3-15, 15-35, 35-65, 65-85, 85-97 (c, low inclusive), spread <= 10c, side YES (buy at the ask) and NO (buy at 1 - bid), fee `cell.py`'s (the 100-lot ceil of 0.07*p*(1-p)),
horizons 168, 72, 24, 6, 2: **50 look-cells, a descriptive table**. Per cell: weeks, rungs, mean YES mid vs YES hit rate, net c per contract (event mean, nested rungs one bet), t. The cells below are 10 of these 50.
**(3) Last hour and the book.** Per week: close/exp/settle times; the `last` frame's time to close, rungs two-sided, median spread; centre error at 2 h vs at `last`; contracts traded (history `volh`, recorded `vol`) in the last 1 h, 3 h and the week. For DEC23 and DEC30 (recorded books): at marks 120, 60, 30, 10 and 3 minutes before the close, rungs with both sides quoted (two-sided counts), spread, the displayed size on the bid and the ask (median, 10th percentile). State plainly which source a number is from.

## 3. The cells (NUMBER TRIED = 10; they are a subset of the 50 descriptive cells, so the honest `--tried` for `cell.py` is 50)
Buy at the taker price, hold to settlement, YES-mid band, spread <= 10c, window = `--h h-(h+1)`, `--series KXEIACRUDEW --max-spread 10 --horizons 2,6,24,72 --tried 50`.
| # | horizon (h) | YES-mid band | side | what it asserts |
|---|---|---|---|---|
| C1 | 24 | 3-15 | YES | longshot YES (upper tail underpriced) |
| C2 | 24 | 85-97 | NO | longshot NO (lower tail underpriced) |
| C3 | 24 | 85-97 | YES | favourite YES |
| C4 | 24 | 3-15 | NO | favourite NO |
| C5 | 2 | 3-15 | YES | longshot YES |
| C6 | 2 | 85-97 | NO | longshot NO |
| C7 | 2 | 85-97 | YES | favourite YES |
| C8 | 2 | 3-15 | NO | favourite NO |
| C9 | 6 | 3-15 | YES | longshot YES |
| C10 | 6 | 85-97 | NO | longshot NO |
A ladder too narrow pays the longshots (C1, C2, C5, C6, C9, C10); too wide pays the favourites (C3, C4, C7, C8); a mirror pays on both sides of its pair (C1 with C2, etc.).
**Verdict rule (fixed now).** Unit = a week (event mean over nested rungs). Net = payout - price - fee, c per contract, on the HISTORY (candle) pool, which is the pool the verdict is on; recorded weeks (DEC23, DEC30) are listed beside and added in a
labelled "mixed" line, never in the verdict. Labels:
- **not evidence**: fewer than 8 weeks;
- **null**: 8 or more weeks and mean net <= 0, or t < 2.0;
- **unproven**: 8 to 19 weeks, mean > 0, t >= 2.0, both halves (first half / second half of the weeks in time order) > 0; the loss-rate upper bound (one-sided 95% Clopper-Pearson on losing weeks, and for a
  cell with 0 losing weeks 1 - 0.05^(1/n)) is stated against the break-even loss rate (mean price paid);
- **holds**: only with >= 20 independent weeks, mean > 0, t >= 2.8 (Bonferroni for the 10 cells) and both halves > 0. **With the weeks on file (at most 14 with a candle ladder + 2 recorded) no cell can hold; this is
  stated before the run: nothing under 20 weeks is an edge.** No idea file and no strategy file follow from an `unproven`; an INVENTORY idea (the next free number is 720) is written only for a cell that holds.
**Kill rule.** A cell is dead for this desk when its first-half and second-half means have opposite signs, or its pool mean is <= 0, or at 20 weeks its t is < 2.8. It is not rescued by another band, another horizon, or by adding the recorded weeks.

## 4. Checks fixed now
Scripts deterministic (no clock, no random numbers); run twice, md5 of each `.out.txt` identical; one week recomputed by hand from the raw candle/market files (not through `engine.panel` frames) with a different optimiser,
the week chosen by a rule, not by its result: the earliest week with a ledger print and a fit at 24 h.

<!-- END PRE-REGISTRATION -->

---
# RESULTS (appended after the pre-registration; one ledger sync, tick 508 at 2026-12-30 19:47Z; all scripts run twice, md5 identical)

Pre-registration check: `head -c 10193 p7-eia-history-2026-12-30.md | sha256sum` = `77f1b3b03fb7ec8e9439769e203da2de2ea2185205d691e7f7311bb306cf0b94` = the sidecar. Code and outputs in `research/notes/code/`:
`p7_eia_hist_common.py` (loader), `_centre.py/.out.txt` (parts 1 + print table), `_calib.py/.out.txt` (50 look-cells + the 10 cells), `_cells.sh/.out.txt` (the real `scripts/cell.py` for each cell, `--tried 50`),
`_lasthour.py/.out.txt` (close time, last hour, book), `_byhand.py/.out.txt` (one week from the raw files), `p7_eia_hist_centre_wide.out.txt` (NOT pre-registered, see 1).

## 0. Deviations and corrections (all listed)
1. The pre-registration said `exp` = close + 1 min = the release. Wrong: `exp` is the contract's latest expiry (7 days after the close). The real times: `close` field 14:29Z for the EDT weeks (SEP02 to OCT28), 15:29Z from NOV04 (EST); the release is 10:30 ET = close + 1 min (an inference from the EIA schedule, not a field). Two Thursday closes (SEP09 15:55Z, OCT14 14:29Z). **NOV11's close field is 11-11 15:29Z but the venue settled it 11-12 17:50Z (26 h later): the release was a day late (Veterans Day) and the ladder's close was not moved, so every NOV11 horizon is about 24 h further from the print than its label.** I added a not-pre-registered block "main set excluding the delayed week" beside every main-set table.
2. Not pre-registered, added: a re-run of part 1 with the fit's spread filter at 25c instead of 12c (`_centre_wide`), because the 12c filter leaves only 6 to 9 main-set weeks per horizon (candle closes of a thin ladder are often 20 to 90c wide: OCT28's last frame is 0.01/0.99 on every rung). It is one extra look and is labelled; the pre-registered numbers are the 12c ones.
3. Sample actually available: of 18 events, SEP02 and SEP23 have no candle frames (the history is still filling, `todo` 27,215) and SEP09/SEP16 have one rung, so candle ladders exist for 12 weeks (first close day used 2026-09-30, last 2026-12-16) and recorded ladders for 2 (DEC23, DEC30). Cell weeks are 3 to 9, not 14.

## 1. The print and its unit
Rule `v > 5000 -> /1000` fires for exactly SEP02 (424460) and SEP09 (424069): the same two events whose close is before 2026-09-16 (asserted in code); SEP16 on is already M bbl (423.4). 14 weeks have a ledger print (main set); OCT21, NOV25, DEC09, DEC16 have none and are filled from the desk's EIA series file (412.5, 418.9, 424.6, 422.5), each inside its rung bracket (sensitivity set, 18 weeks). On the 13 weeks where both exist, ledger and file differ by at most 0.04 M bbl (rounding). Every print lies inside its rung bracket. The file is a transcription of the page's current series, not first prints.

## 2. (1) Ladder centre vs the print (fit on rungs with both sides quoted, spread <= 12c, >= 4 rungs; err = print - mean; z = err/sd; z std > 1 = ladder too narrow)
| horizon | main n | bias (t) | RMSE | mean sd | z mean | **z std [95%]** | sens. n, z std |
|---|---|---|---|---|---|---|---|
| 168 h | 0 | no ladder with >= 4 rungs inside 12c a week out | | | | | 0 |
| 72 h | 8 | -0.06 (-0.03) | 4.82 | 5.00 | +0.10 | 1.02 [0.67, 2.08] | 12, 0.86 |
| 24 h | 6 | +0.90 (+0.68) | 3.10 | 4.82 | +0.23 | 0.61 [0.38, 1.51] | 9, 0.57 |
| 6 h | 6 | -0.47 (-0.35) | 3.03 | 4.22 | +0.14 | 1.04 [0.65, 2.55] | 9, 0.86 |
| 2 h | 7 | -0.66 (-0.56) | 2.98 | 4.76 | +0.08 | 0.93 [0.60, 2.05] | 10, 0.80 |
| last | 6 | -0.97 (-0.54) | 4.13 | 6.07 | +0.08 | 1.11 [0.70, 2.73] | 9, 0.91 |
Wide-filter run (25c, not pre-registered), sensitivity set, n 13/13/13/13/11 at 72/24/6/2/last: bias -0.39 to +0.36, z std 0.82/0.73/0.77/0.72/0.82, every 95% interval contains 1 (24 h: [0.52, 1.21]). **Reading: bias is nil (|t| < 0.9 everywhere); the ladder is NOT too narrow (no interval has its lower end above 1, z std below 1 in all 10 sensitivity-set cells, the 12c and the 25c runs together); too wide is suggested at 24 h and in the wide run but never separated from 1; n is 6 to 13 weeks.** The candle frames are CLOSING quotes of an hour (size 0). Examples of what it misses: OCT07 centre 428.80 at 24 h and at the last frame, print 424.1 (err -4.7, z -0.8); DEC30 centre 429.4 at 60 min, 432.3 at 3 min, print 428.3.
Hand check (`_byhand`): OCT07 at 24.48 h, raw candle rows and markets file, scipy multi-start least squares: mean 428.83 sd 5.78 vs the script's grid 428.80 / 5.8 (agrees within the grid step); print 424.1, z -0.82 vs -0.81.

**Weekly change: is the ladder centre better than last print (+ mean change)?** (previous level = last week's print; D = print - previous, c = ladder mean - previous; N0 last print, N1 + 52-week mean change, N2 + same-calendar-week mean change 2016-2025 of the series file; headline h = 24 named in advance)
| horizon | n main (sens) | corr(c, D) | slope | sign hits | RMSE ladder | N0 | N1 | N2 | ladder-sq minus N0-sq (t) |
|---|---|---|---|---|---|---|---|---|---|
| **24 h (headline)** | 6 (9) | -0.27 (-0.27) | -1.11 | 3/6 | 3.10 | 3.03 | 3.20 | 3.84 | +0.41 (+0.15) |
| 6 h | 6 (9) | +0.77 (+0.77) | +0.94 | 4/6 (7/9) | 3.03 | 4.67 | 4.76 | 7.20 | -12.6 (-1.11) |
| 2 h | 7 (10) | +0.79 (+0.78) | +0.86 | 5/7 (8/10) | 2.98 | 4.66 | 4.77 | 6.67 | -12.8 (-1.31) |
At 24 h the ladder centre is not better than the last print (RMSE 3.10 vs 3.03; t +0.15) nor than last print + mean change (3.20; t -0.22), n = 6 (9). At 6 h and 2 h the centre tracks the change (corr +0.77/+0.79, slope near 1) and its RMSE is 3.0 against 4.7 for the naive, but the paired t is -1.1 to -1.5 on 6 to 10 weeks: **suggestive, not significant, and not an edge: it only says the market ladder knows more than last week's print, which is expected (the API is public by Tuesday night).** The ladder does not beat a free-standing model of the print here; nothing was tested that the ladder lacks.

## 3. (2) Calibration by band, net of fee, and the 10 cells
Descriptive 50-cell table in `p7_eia_hist_calib.out.txt` (5 horizons x 5 bands x 2 sides). Pattern, descriptive only: YES mid 85-97c settles YES on 14 of 14 rungs (24 h), 9/9 (6 h), 15/15 (2 h) against a mean mid of 89 to 91c (chance of no loss at those mids about 0.2 to 0.4 if rungs were independent, which they are not); 65-85c YES hit 0.95/1.00/0.92 against 77-78c (net +15.4c/+20.2c/+11.2c, 8/6/7 weeks, t 3.9 at 24 h; the Bonferroni t for 50 cells on 7 df is 5.4: not met); 15-35c YES hit 0.14/0.10/0.08 against 24c (YES net -7.7/-15.0/-16.4c, so NO +1.8/+8.3/+9.0c, t 0.2-0.7). This is the same direction as a ladder a little too wide, and is the same 9 weeks at three horizons, not three findings.
**The 10 pre-registered cells** (candle pool is the verdict; `scripts/cell.py` itself prints "not evidence yet: n close days, 20 needed" for all ten):
| cell | h | YES mid band, side | weeks | net c/contract | t | wins (weeks) / break-even win rate | halves | recorded week(s) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| C1 | 24 | 3-15, YES | 3 | -13.44 | -8.8 | 0/3, 13.4% | -15.9 / -12.2 | DEC30 +93.6 | not evidence |
| C2 | 24 | 85-97, NO | 9 | -12.50 | -11.8 | 0/9 (upper bound 28.3%), 12.1% | -10.4 / -14.2 | DEC23 -10.1 | **null** |
| C3 | 24 | 85-97, YES | 9 | +9.37 | 9.4 | 9/9 (lower bound 71.7%), 91.3% | +7.0 / +11.3 | DEC23 +5.6 | **unproven** |
| C4 | 24 | 3-15, NO | 3 | +10.63 | 9.4 | 3/3, 89.4% | +12.2 / +9.8 | DEC30 -95.3 | not evidence |
| C5 | 2 | 3-15, YES | 5 | +2.55 | 0.2 | 1/5, 7.7% | -5.9 / +8.2 | none | not evidence |
| C6 | 2 | 85-97, NO | 9 | -11.56 | -9.0 | 0/9, 11.8% | -14.1 / -9.6 | DEC30 -11.4 | **null** |
| C7 | 2 | 85-97, YES | 9 | +6.50 | 5.9 | 9/9 (lower bound 71.7%), 93.8% | +9.4 / +4.2 | DEC30 +4.9 | **unproven** |
| C8 | 2 | 3-15, NO | 5 | -6.22 | -0.6 | 4/5, 96.1% | +3.4 / -12.6 | none | not evidence |
| C9 | 6 | 3-15, YES | 5 | +11.18 | 0.5 | 1/5, 9.8% | -7.9 / +23.9 | none | not evidence |
| C10 | 6 | 85-97, NO | 7 | -11.98 | -13.1 | 0/7, 11.4% | -13.1 / -11.2 | DEC30 -11.2 | not evidence (7 weeks, loses) |
C3 and C7 are "unproven" only under the rule as written (mean > 0, t >= 2, both halves positive): their t is the absence of variance (0 losing weeks, so the t is huge and meaningless). The win-rate bound is the test: 9 wins in 9 weeks give a 95% lower bound of 71.7% against a break-even of 91.3% (C3) and 93.8% (C7); **break-even is not excluded, and it would take 33 (C3) or 47 (C7) straight winning weeks to exclude it.** Their weeks are the same 9, so they are one observation of "deep in-the-money rungs have not lost yet", not two. The longshot NO cells (C2, C6, C10) lost 11 to 12.5c a contract in every week (a 12c price on a rung that always settled YES); the mirror longshot-YES cells are 3 to 5 weeks. Cell kill rule: C2, C6 are dead (mean <= 0); C1/C4/C5/C8/C9/C10 are not evidence (under 8 weeks); C3/C7 stay as one unproven observation, not rescued by the recorded weeks.
Number tried: 10 cells pre-registered, 50 look-cells in the descriptive table, plus the 25c robustness run and the NOV11 exclusion; `cell.py --tried 50`.

## 4. (3) The last hour and the book
- **Close/release**: see 0.1; candle frames end at the :00 hour, so the **newest candle frame is 29 minutes before the close** (ttc 0.48 h), and the last 29 minutes before the release are not in any history frame. Settle follows the close by 0.5 to 1.3 h from SEP23 on (2.2 to 3.4 h for SEP02, SEP09, SEP16 and OCT14; 26 h for NOV11).
- **Candle quotes (hist, size 0, closing bid/ask of the hour)**, newest frame: usable (<= 12c) rungs 0 to 12 of 1 to 13 listed, spreads median 0.01 to 0.98 (OCT28 0.01/0.99 on every rung; OCT21 0.56; NOV04 0.24); volume in the last candle hour 0 to 381 contracts, last three hours 0 to 20,873 (NOV11), whole week 1 to 69,658 contracts (history-file lifetime volume, 14 weeks, median about 5,900). Centre move from 6 h to 2 h before the close: mean 0.13 M bbl (n 8); 2 h to the last frame: 1.39 (n 7), mostly OCT14 (6.8, from 418.65 to 411.85 against a print of 415.6) and NOV11 (2.4).
- **Recorded books (rec, displayed size; DEC30 has frames every ~2 min)**: DEC30, 12 rungs two-sided at every mark, but spread median 0.08 to 0.10, only 1 to 3 rungs within 5c, 2 to 5 with both sides displaying >= 10 contracts and 7 to 9 with both sides >= 1; the 10th percentile of displayed size is 0.01 (dust) at every mark from 120 to 10 minutes. Last frame 62 s before the close: bids 0.87-0.89 on T418-T423 with 0.01 to 150 contracts, asks 0.94-0.99, T427-T429 bids 0.11-0.13 against asks 0.76-0.79. Centre 429.35 (120/30 min), 432.35 (10 min), 432.25 (3 min) vs print 428.3: the ladder moved away from the print in the last 20 minutes. DEC23 has only 30-minute frames: its last (16.5 min before the close) has 6 of 11 rungs two-sided, median spread 0.35, 1 within 5c.
- **Cells on recorded size (`cell.py` entry tables)**: C7 YES at 90-92c on DEC30 shows an ask of median 1,660 at 90 min but 2, 2, 2, 1 contracts at 45, 30, 20, 10 minutes (10th percentile 0 from 90 min); C6's NO side shows a median of 20 contracts at 90 min and 0 at 10. The paper engine fills half of what is displayed, so a favourite at 91c in the last hour is a 1-lot trade.
- Sources: hist = candle closing quotes (sizes 0, one quote an hour, nothing in between); rec = recorded frames with displayed sizes (two weeks). I used rec only for size/thickness and the cells' recorded line, never inside a verdict.

## 5. Verdicts
- **Ladder centre bias:** null, 6 to 13 weeks, |t| < 0.9. **Width:** not too narrow (no 95% interval above 1); too wide not separated from calibrated (z std 0.57 to 1.11, interval always contains 1). **Centre vs last print + mean change:** unproven, n = 6 (9) at the 24 h headline, ladder not better (t +0.15 / -0.22); at 2-6 h the ladder is closer (RMSE 3.0 vs 4.7) at |t| 1.1 to 1.5 on 6 to 10 weeks.
- **Cells:** C2, C6 null (0 wins in 9 weeks, -12.5c/-11.6c); C3, C7 unproven (9 weeks, 9 wins, +9.4c/+6.5c, win-rate lower bound 71.7% vs 91-94% break-even, 33 to 47 straight wins needed); the other six not evidence (3 to 7 weeks). **No cell holds; no edge: every number is under the 20-week floor (at most 9 candle weeks per cell, 2 recorded).** No idea file (INVENTORY-720 stays unused) and no strategy file.
- Book: a favourite or longshot in the last hour is 0 to 150 contracts per rung on DEC30, mostly dust or 1-2 lots; history frames cannot show size.

## 6. Limitations
Candle closing quotes only for 12 weeks (no size, 29 minutes before the close at best); SEP02/SEP23/SEP09/SEP16 lack usable ladders (the history is still filling, so these counts can grow: re-run all five scripts when `data/health.json` stats.history.todo is 0; the pre-registration stands); the prints of four weeks are file-filled in the sensitivity set only; DEC23 and DEC30 were studied before this note; NOV11's close was a day before the print; the fit is a normal least squares on 4 to 13 mids, wide quotes and non-monotone candle closes make single weeks noisy; the ladder at 2-6 h embeds the API number, which the ledger does not have, so the ladder-vs-naive comparison is not an API test; no consensus was used.
