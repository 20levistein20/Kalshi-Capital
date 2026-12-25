# P4: do the national AAA gasoline and diesel ladders mis-price net of fee and half-spread? (2026-12-25)

Paper money, read-only. Script `research/notes/code/p4_natladder_calib_2026-12-25.py` (run `python3 -I research/notes/code/p4_natladder_calib_2026-12-25.py` from the repo root; no clock, no randomness). Raw output `research/notes/p4-natladder-calib-2026-12-25.out.txt` (375 lines; a second run from scratch is byte-identical, sha256 5eb3e739...a9a95). Every number below is copied from that file. `data/` and `research/calibration/latest.md` were not touched (I ran `scripts/calibration.py --series ...` with `--out` in a scratch directory; my own observation set matches `calibration.build_observations` on all 124 (market, horizon) keys with max difference 0.000000000 c).

## Verdict (one paragraph)

**No: nothing a taker or maker bot could trade is demonstrated, and the sample cannot demonstrate it.** The settled sample is **12 events on 10 independent prints** (gas D x5 and W x1, diesel D x5 and W x1; a D and a W event with the same close share one print; the four 12-25 and 12-28 events are unsettled and excluded). Taker net of fee and half-spread: ALL4 +7.67 c (t +1.50, 7 of 12 events positive) buying YES and -10.33 c (t -2.02, 4 of 12 positive) buying NO; no cell with 10 or more events passes at m = 28 with a losing event; the one nominally significant positive cell (YES at mid 90-100 c, 6-24 h, 19 rungs, 10 events, +2.47 c, t +5.93, p_adj 0.006) has **no losing event, so it is unproven, not edge**: the null (quotes calibrated) gives at least 54% chance of zero losses and the 95% upper bound on the per-print loss rate after 8 loss-free prints is 31% against a break-even of about 3.2%. The ladder's own centre is an excellent one-day-ahead nowcast (error sd 0.15-0.54 c) and unbiased within what 4-5 events can resolve (smallest bias detectable 0.25-1.13 c), so there is no centre to fade. The leave-one-out test flags 74-77% of core rung-frames beyond fee + half-spread, but the fits have 3-6 informative rungs (degrees of freedom 1-4), the same method flags 0% on a placebo ladder that is exactly the model, and the first-flag trades earn +0.9 c / +8.9 c per event with t +0.11 / +0.98 over 6 events (depth-filtered -4.9 c / +0.4 c): noise. Maker side is untestable here (no trade tape, so no fill or adverse-selection measurement); the only descriptive fact is that the rms change of a core rung's mid between frames 30 minutes apart is 2.9 to 4.6 times its half-spread, so a resting quote is exposed to large moves. Claim limited by n = 12 events / 10 prints (6 events in the leave-one-out); a +1 c per-event effect at the observed spreads would need hundreds of events.

## Data and rules

* Series matched exactly (`series` field, so KXAAAGASWNJ etc. are excluded), strike type `greater`, 258 frames (12-19 23:36Z to 12-25 11:07Z, 0 unreadable), outcomes from `settled.json`, prints from `settle_values.json`. All 12 settled events: 0 rungs whose outcome disagrees with (print > floor) (section 0).
* **D events are listed only 15.7-15.9 h before their close** (04:59Z), so **the requested 20-30 h window is empty for every D event.** Only the two weekly events of 12-21 (one print each) have frames 20-30 h out. I added a 10-16 h window (A') as the earliest the D ladders have and kept 2-6 h (B). D 12-20 has only 5.4 h of frames (no A').
* No look-ahead: a quote counts only if `ts < close` and `ts < settle ts` of that market (Part 1) or `< print recorded ts` (Part 2). The previous-day print counts as "available" only if its recorded time precedes the frame (always true at A' and B; false at 20-30 h).
* Fee `ceil(0.07 q p (1-p))` on a 100 lot via `engine.fees.kalshi_fee`, multiplier 1.0 on all these markets. Taker YES net = payout - ask - fee; NO net = (1 - payout) - NO ask - fee (both already include the half-spread).
* Unit of evidence = event: rungs of one event are averaged first; t is over event means, Student-t p, Bonferroni over every t-test run (m = 28: 18 Part 1 cell-sides with at least 10 events, 8 Part 2, 2 Part 3). The 83 non-empty Part 1 cells with fewer than 10 events are descriptive and labelled INSUFFICIENT (no test is run on them).
* Design was fixed after the event inventory and before results, except the POST-RUN items (zero-loss bound, minimum detectable bias, pooled D row, placebo, n_fit >= 5 sensitivity, depth-filtered variant, maker context, reworded labels), all descriptive and outside the ledger.

## 1. Calibration by series x time to close x price bucket

Full grid (83 cells with counts of events and prints, mid, hit, calibration, half-spread, fee, YES/NO net with t and events positive/negative, label): `.out.txt` lines 24-118. Series totals by horizon (all price buckets pooled), events positive / events:

| series | horizon | events | cal c | half-spread c | YES net c (ev+) | NO net c (ev+) | label |
|---|---|---|---|---|---|---|---|
| KXAAAGASD | 0-2h | 4 | +23.41 | 0.55 | +22.60 (2/4) | -24.18 (2/4) | insufficient |
| KXAAAGASD | 2-6h | 5 | +9.67 | 0.77 | +8.60 (2/5) | -10.72 (2/5) | insufficient |
| KXAAAGASD | 6-24h | 4 | +6.29 | 0.73 | +5.09 (2/4) | -7.46 (2/4) | insufficient |
| KXDIESELD | 0-2h | 5 | -0.62 | 1.50 | -2.34 (2/5) | -1.12 (1/5) | insufficient |
| KXDIESELD | 2-6h | 5 | -0.13 | 1.17 | -1.65 (3/5) | -1.42 (1/5) | insufficient |
| KXDIESELD | 6-24h | 4 | +9.31 | 1.15 | +7.68 (3/4) | -10.89 (1/4) | insufficient |
| KXAAAGASW, KXDIESELW | all | 1 each | - | - | - | - | insufficient (one print) |
| ALL4 | 0-2h | 11 | +18.09 | 1.17 | +16.50 (6/11) | -19.70 (3/11) | not significant / negative |
| ALL4 | 2-6h | 12 | +12.39 | 0.97 | +11.13 (7/12) | -13.67 (3/12) | not significant / negative |
| ALL4 | 6-24h | 10 | +9.17 | 0.93 | +7.77 (7/10) | -10.56 (3/10) | not significant / negative |
| ALL4 | all | 12 (10 prints) | +9.01 | 0.99 | +7.67 (7/12), t +1.50 | -10.33 (4/12), t -2.02 | not significant / negative |

Reading: the gross calibration is large and positive (hit 0.50 against mid 42.9), far above the 1.4 c wall of half-spread plus fee, but its event-level t is +1.76 on 12 events: it comes from a few events in which a quoted low rung resolved YES (ALL4 0-2 h, mid 0-10 c: hit 0.14 against 3.0 c, 2 of 10 events positive), the signature of a binary-payout cell with a handful of events, not a measured miscalibration. Gas D and diesel D differ in sign at 0-6 h; neither is distinguishable from zero. The extreme cells are a selected sample (rungs with no ask are not in the table).

Cells with at least 10 events and a positive taker mean, none with both significance and a losing event:

* YES at mid 90-100 c, 2-6 h: 13 rungs, 11 events (10 prints), +2.03 c, t +3.79, p_adj 0.099, events 11/0: **unproven**.
* YES at mid 90-100 c, 6-24 h: 19 rungs, 10 events (8 prints), +2.47 c, t +5.93, p_adj 0.006, events 10/0: **unproven (no event lost)**. Part 1c: expected losing rungs under calibrated quotes 0.61; P(no loss) at least 0.54; 95% upper bound on the per-print loss rate 31% against a mean (100 - mid) of 3.21 c, i.e. the data cannot rule out a loss rate several times the break-even. The matching NO side is significantly negative (t -5.4), which only says the favourites did not lose yet.

Candidates (positive, p_adj < 0.05, at least one losing event): **0**.

## 2. One-day-ahead centre-error log

Centre = strike where the two-sided rung mids cross 0.5, linear between adjacent two-sided rungs (widest gap 0.03 dollars), last frame in the window with a computable centre. Error = centre - print, in cents of a dollar. Per-event log: `.out.txt` section 2 (each row has the frame time and lead, centre, print, error, the previous-day print and whether it was available, the naive error, and the number of later frames that had no centre). Hand check: D 12-24 gas at 12-24 02:58Z, mids 0.985 at 3.350 and 0.115 at 3.355, centre 3.35279.

| series | window | events | mean err c | sd c | t | sign (+/-) | MAE c | naive 1 (prev-day print) mean / sd / MAE c, same n | min. detectable bias c |
|---|---|---|---|---|---|---|---|---|---|
| gas D | 20-30 h | 0 | - | - | - | - | - | - | - |
| gas D | 10-16 h | 4 | -0.06 | 0.26 | -0.45 | 1/3 | 0.22 | -0.29 / 0.77 / 0.65 (n 4) | 0.54 |
| gas D | 2-6 h | 5 | -0.08 | 0.15 | -1.17 | 2/3 | 0.13 | -0.29 / 0.77 / 0.65 (n 4; ladder on those 4: MAE 0.16) | 0.25 |
| diesel D | 20-30 h | 0 | - | - | - | - | - | - | - |
| diesel D | 10-16 h | 4 | -0.41 | 0.54 | -1.52 | 1/3 | 0.51 | +1.69 / 1.39 / 1.69 (n 4) | 1.13 |
| diesel D | 2-6 h | 5 | +0.08 | 0.18 | +0.97 | 3/2 | 0.17 | +1.69 / 1.39 / 1.69 (n 4; ladder on those 4: MAE 0.16) | 0.29 |

* **Bias: none detectable.** Gas D is -0.06 / -0.08 c (sign mostly negative, 3 of 4 and 3 of 5), diesel D -0.41 c at 10-16 h and +0.08 c at 2-6 h; all |t| < 1.6 on 4-5 events (raw p 0.23-0.69, p_adj 1). With n = 4-5 a bias below roughly 0.25-1.1 c cannot be seen. Pooled gas D + diesel D (descriptive): 10-16 h n 8 mean -0.24 c sd 0.44; 2-6 h n 10 mean -0.00 c sd 0.17.
* **The ladder beats the previous day's print as a forecast of the next print** on every event pair with both (|ladder error| minus |naive error| negative in 3 of 4 events in three of the four series-windows and 4 of 4 for diesel D at 2-6 h), mean differences -0.43 and -0.50 c (gas) and -1.18 and -1.53 c (diesel), paired t -1.35 to -2.32 on 4 events, raw p 0.10-0.27, p_adj 1: suggestive, not significant. The previous day's print was the strictly available latest print at both A' and B (naive 2 is identical). Print-to-print moves are 0.2-1.0 c for gas and 0.2-3.5 c for diesel (12-20 to 12-21 diesel -3.54 c).
* Weekly events (same print, n = 1 each, not tested): gas W 12-21 at 25.8 h centre error -0.34 c, at 13.6 h -0.43 c; diesel W at 20.2 h +0.68 c, at 14.7 h +0.94 c; no computable centre in any of the 8 frames 2-6 h before the close (reason not broken down by the script).
* Resolution caveat: strikes are 0.5 c apart, so an error sd of 0.15-0.26 c is about the grid; the centre carries no information finer than that, and the ladder is a close-to-certain nowcast of the print by 2-6 h, so it cannot be faded as a forecast.

## 3. Leave-one-out

Setup (`.out.txt` section 3): every event frame with at least 5 two-sided rungs; drop one two-sided rung, fit a normal or logistic survival curve by unweighted least squares to the other two-sided rungs' mids in 0.03-0.97 (at least 3, straddling 0.5), flag a YES buy if fit - mid > half-spread + fee(ask), a NO buy if mid - fit > half-spread + fee(NO ask). Core = dropped mid 0.05-0.95 and strike inside the fitted span; tail rungs are descriptive.

* **Applicable only in 6-24 h and only for 6 events** (gas and diesel D of 12-22, 12-23, 12-24; scored frames 18, 13, 8, 6, 11, 15). D 12-20 and 12-21 never had enough two-sided rungs; inside 6 h the ladders collapse to 4 or fewer two-sided rungs (flags by lead: 0-2 h 0, 2-6 h 0 core).
* The informative-rung count per fit is median 4 (min 3, max 6; 78% have 4 or fewer) for two fitted parameters.
* Core rung-frames 133 over 24 rungs: normal fit flags 103 (77.4%; 24 of 24 rungs at least once), logistic 99 (74.4%; 22 of 24); median |residual| 7.8 c (normal) / 6.7 c against a median wall (half-spread + fee) of 2.85 c; max 27.6 c. Beyond wall + 2 c: 90 and 82. Tail rungs (206 rung-frames): 88% and 82% flagged, median |residual| 1.6 c against a 0.74 c wall.
* **Placebo (POST-RUN):** the same frames, strikes and spreads with the mids replaced by the model itself, rounded to 1 c ticks: 0 of 52 (normal) and 0 of 63 (logistic) core rung-frames flagged, median |residual| 0.33-0.36 c. So the method is not noise-limited; the real ladders simply depart from a one-parameter-pair CDF by far more than the wall (steep ladders: P goes from 0.83 to 0.33 across one 0.5 c strike, thin informative band).
* **Evidence rule (first flag per rung, taker, hold to settlement, net of fee, event-clustered, in the ledger):** normal 24 trades, 6 events, +0.87 c per event, se 8.03, t +0.11, events 3 positive / 3 negative; logistic 22 trades, +8.94 c, se 9.12, t +0.98, 4 positive / 2 negative. Per-event means range -26.8 c to +26.0 c. Depth-filtered (at least 10 contracts at the touch, descriptive): -4.91 c (t -0.77) and +0.41 c (t +0.05). 16 of the 24 normal first flags and 12 of 22 logistic ones sit in the first hour after listing (lead 15 h or more); 3 and 4 first flags have touch depth below 10 contracts.
* Count answering "rungs where the leave-one-out edge exceeds fee + half-spread": core 24/24 rungs (normal) and 22/24 (logistic) at some frame, 103 and 99 rung-frames; but flags are not predictive of the outcome.
* Maker context (POST-RUN, descriptive, quotes only, includes unsettled 12-25 events): next-frame (about 30 min) mid change on core rungs, mean |change| 5.3 c on gas D (mean half-spread 1.8 c), 6.4 c on diesel D (3.5 c), 1.6 c on both weeklies (0.8 / 1.3 c); rms change is 4.6, 3.2, 3.6 and 2.9 times the mean half-spread. Without a trade tape there is no fill model, so a maker edge cannot be measured; this only shows the adverse-selection exposure is large relative to the spread captured.

## 4. Tests run and what limits the claim

m = 28 t-tests (list in `.out.txt` section 4). Three have p_adj < 0.05: ALL4 6-24 h YES at 90-100 c (+, unproven, no losing event), and the NO side of the same two 90-100 cells (negative net, which is just the mirror). Nothing else; smallest raw p 0.0002.

What would change the answer: the sample is 5 settle dates (12-20 to 12-24), 12 events, 10 prints, at one stretch of calm gasoline (prints 3.34-3.36) with a holiday on the last day; cells that need 10 or more events exist only after pooling gas and diesel. The 90-100 c favourite bucket needs roughly 100 loss-free independent prints before the 95% upper bound on the loss rate falls to the 3% break-even (rule of three: 3 / 0.03). The two 12-25 D events (frames recorded, prints not yet in `settle_values.json`) and the two 12-28 W events will add 4 events as they settle.

## Things for the caller

* The `/tmp/claude-0/.../scratchpad` directory is shared with other concurrent sessions: a file `run1.txt` I had written there was overwritten with another run's text mid-session. My deliverable files are under `research/notes/` and were produced and re-run from there. Other new untracked files in `research/notes/` (`p4_month_path_*`, `p4_state_cd_*`, `p4-month-path-*`) are not mine.
* Not committed, not pushed.
