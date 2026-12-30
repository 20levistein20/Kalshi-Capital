# P7: do the Hormuz traffic ladders offer an edge on their history? (Quant P7, 2026-12-30)

Paper only. Measurement; no bot, no seat, no account tool, no PortWatch fetch. **Status: PRE-REGISTRATION written and hashed before any bias, calibration or cell number was computed. Results are appended below it.**

Pre-registration file `research/notes/p7-hormuz-history-2026-12-30.prereg.txt`, **sha256 `cbce0eedddbf9fa16d1af33a6b028299fb5815fa99d373a3b852eff060040e64`** (the scripts print the hash of the file they read). The text of the file, verbatim:

```
PRE-REGISTRATION  p7-hormuz-history-2026-12-30   (desk P7 quant; written BEFORE any bias, calibration, return or cell statistic was computed)
Paper money. Series: KXHORMUZWEEKLY (W, weekly count of transit calls), KXHORMUZPEAK (P, the week's highest single-day count),
KXMAXSHIPSHORMUZ (M, the month's highest daily count; monthly, 5 candled months). Reads data only through engine.panel and scripts/cell.py.
Scripts: research/notes/code/p7_hormuz_hist_{common,implied,calib,wpeak,cells}.py; outputs beside them (.out.txt).

WHAT I LOOKED AT BEFORE WRITING THIS (structure only, no quote-derived or outcome-derived statistic):
 - which settled Hormuz events the history holds, their closes, rung counts and prints (62 events; 3 weekly ladders, 3 PEAK and the M ladders have print None);
 - which of them have hourly candle frames (candle days start 2026-08-24: 17 weekly, 16 PEAK, 5 M candled events; 2 more weeks, 26DEC20 and 26DEC27,
   are on recorded frames); health.json stats.history todo = 27215 candled markets still to file, so older weeks may appear later;
 - the flow facts: recorded 12-19..12-29 flow is KXHORMUZWEEKLY 750k, KXHORMUZPEAK 186k; the 206k "MAX" of the census is KXHORMUZMAX (in no
   desk's list), KXMAXSHIPSHORMUZ recorded 232 contracts; lifetime volume on file: W 10.3M, P 2.2M, M 0.84M;
 - the previous note's implied-mean code (p7_hormuz_weekly_implied.py) and scripts/cell.py's selection rules. I had read its two-week result
   (a ladder centre within 1.8 calls on 26DEC20/26DEC27); nothing below is tuned on it.

DATA (stated in every output): hourly CANDLE CLOSING best bid/ask (one quote an hour, sizes 0, depth unknown) for every week before 2026-12-19;
RECORDED 30-minute frames (real displayed size) for 26DEC20, 26DEC27 and later. A candle quote is not an executable fill price at that instant.
The first close day the run used is printed. Weeks closing before 2026-08-22 are a HOLD-OUT nobody has looked at (none is candled today): the scripts
split main / hold-out on that date and print both, so the same files re-run when todo = 0 give the hold-out without change.

FRAME RULE (same as scripts/cell.py): for horizon h hours before the close, take the NEWEST frame whose time to the close is in [h-0.5, h+0.5].
Never a later frame. Price used for a rung: mid = (yb+ya)/2 with yb missing read as 0 when ya <= 0.05 and ya missing read as 1 when yb >= 0.95;
a rung with any other missing side, or ya <= yb, is not used. A week-frame is used only with >= 4 rungs and at least one rung with mid >= 0.5 and one
with mid <= 0.5 (the median is bracketed); dropped week-frames are counted in the output.

(1) LADDER MOMENTS. S(K)=P(X>K) from rung mids, forced non-increasing in K (pool-adjacent-violators), linear in K between quoted rungs.
 Left wing: mass 1-S(lo) spread uniformly on the integers 0..lo. Right wing: mass S(hi) spread uniformly on hi+1 .. hi+ceil((hi-lo)/2).
 pmf(k)=S(k-1)-S(k); implied mean m and sd s from the pmf. Sensitivity (reported, never the headline): right wing at hi+1 and at hi+(hi-lo).
 Horizons 168, 120, 72, 48, 24, 6 h. Per series and horizon, over weeks with a print: n, bias = mean(m - print), its t, RMSE, MAE, z=(print-m)/s
 (mean z, std z), mid-PIT mean, share |z|>1 (0.32 expected) and |z|>2 (0.05). Weeks with print None are excluded and counted.
 Reading rule: BIASED if |t of bias| >= 3 at two adjacent horizons AND |bias| >= 1 call (W) or 0.5 call (P); TOO NARROW if std z >= 1.5 and TOO WIDE
 if std z <= 0.6 at three or more of the six horizons with >= 12 weeks. Neither is a claim of edge (no trade is defined); a follow-up trade cell
 needs its own pre-registration on the hold-out.

(2) CALIBRATION, TWELVE CLAIM CELLS (the number tried for the verdicts is 12; --tried 12 everywhere).
 cell = series in {KXHORMUZWEEKLY, KXHORMUZPEAK} x side/band in {LS-YES: buy YES at the ask on rungs with YES mid 3-15c; FAV-YES: buy YES at the
 ask on rungs with YES mid 85-97c} x horizon in {72, 24, 6} h (window +-0.5 h), spread at most 5c, taker, held to the print, fee as the fund's taker fee
 (the note uses 0.07*p*(1-p) per contract; cell.py rounds up on a 100 lot: both are printed). Unit = the WEEK: the mean over the week's nested rungs in the band
 is one bet, clustered by week. W and P are separate cells (the same week is one bet per cell, not pooled).
 Kill rules, per cell, n = weeks with a rung in the band: HOLDS only if n >= 20 AND mean net > 0 AND t >= 3.2 AND both halves (time order) > 0.
 NULL if mean net <= 0 (any n >= 8) or (n >= 12 and t < 1.0). UNPROVEN otherwise (including every cell with n < 20). For a cell with 0 losing weeks the
 95% upper bound on the weekly loss rate, 1-0.05^(1/n), is printed against the break-even loss rate.
 Not claim cells: the mirror (NO) side that scripts/cell.py prints, KXMAXSHIPSHORMUZ (n <= 6 months: UNPROVEN by construction), the six horizon
 columns of cell.py, and a DESCRIPTIVE calibration grid (YES-mid bands 1-3, 3-15, 15-35, 35-65, 65-85, 85-97, 97-99 x buy YES / buy NO x 72/24/6 h x
 W, P: 84 cells) printed with realised frequency against the mid. Any cell found only in that grid is a new idea needing its own pre-registration.

(3) WEEKLY vs PEAK. For each week with both ladders and a frame at h: g = m_P - m_W/7. Logic: PEAK >= weekly count/7 and PEAK <= weekly count, so g >= 0
 in truth. Report share of week-horizons with g < 0, mean g, and the realised gap print_P - print_W/7 (any realised < 0 is a data fault, listed).
 Predictive: Pearson r and Spearman rho of g with e_W = print_W - m_W and with e_P = print_P - m_P, per horizon, t = r*sqrt((n-2)/(1-r^2)); flag
 only if |t| >= 3 at two or more horizons with >= 12 weeks. Also: realised ratio print_P/(print_W/7) against the implied ratio m_P/(m_W/7).
 Hard bounds on rung quotes (descriptive counts, no claim): P(W>7K) <= P(P>K) <= P(W>K) at the same frame, on mids and on executable quotes
 (bid of the smaller above ask of the larger).

(4) cell.py: every cell in (2) is also run through scripts/cell.py (--tried 12, --h h-0.5 to h+0.5, --horizons 6,24,72) and its verdict quoted whole;
 my own script recomputes the same cells independently; differences are explained by fee rounding or reported. First half / second half is cell.py's
 split (and the script's own: time-ordered weeks). One week is recomputed by hand from raw panel rows (p7_hormuz_hist_handcheck.py).

VERDICT per cell: holds / unproven / null with n close WEEKS and t or the loss-rate bound. No edge is claimed from fewer than 20 independent weeks.
If a cell holds: research/ideas/HORMUZ-701.md, no strategy file.
Number tried: 12 claim cells + 84 descriptive grid cells + the cells of (1) and (3), which carry no trade claim.
```


---

# RESULTS (appended after the pre-registration was hashed; ledger as of tick 508, 2026-12-30 19:47Z, `bash scripts/sync_data.sh` run once before anything else)

Scripts (all `python3 -I`, stdlib + `engine.panel`, deterministic) and outputs, in `research/notes/code/`: `p7_hormuz_hist_common.py` (loader, ladder moments), `p7_hormuz_hist_implied.py` (part 1), `p7_hormuz_hist_calib.py` (part 2, independent of cell.py), `p7_hormuz_hist_wpeak.py` (part 3), `p7_hormuz_hist_cells.py` (part 4, runs `scripts/cell.py` on the 12 cells, `--tried 12`; it reads `p7_hormuz_hist_calib.claims.json`, so run calib first), `p7_hormuz_hist_handcheck.py` (one week from raw rows). Each was run twice and the outputs compared: implied md5 `f9f2e8601bf71d212859b234a68540f2`, calib `7a42b917b223b54c091eea1c1815b644`, wpeak `989740345766d9f2de7d5bd2f6e3f98a`, cells `b09ff59034887f19bc10501027c9a27a` (cell.py's `Generated <time>` line is dropped), handcheck `1f678ec2668a0417ff3ec99867da1da2`: identical pairs. Every number below is in one of those `.out.txt` files.

## Data, and what it cannot say
- **First close day used: KXHORMUZWEEKLY 2026-08-25 (week 26AUG23), KXHORMUZPEAK 2026-09-01, KXMAXSHIPSHORMUZ 2026-09-01.** Candle days on file start 2026-08-20; `stats.history.todo` was still 27,215 candled markets, so the older weeks (the hold-out, close before 2026-08-22, 0 weeks today) are not there yet. Re-run the same scripts when `todo` is 0: they split main / hold-out on that date without a change.
- Weeks: WEEKLY 19 settled (17 candle + 2 recorded: 26DEC20, 26DEC27), 16 with a print; PEAK 18 (16 + 2), 12 with a print; KXMAXSHIPSHORMUZ 5 candled months, no print. Prints missing for WEEKLY 26SEP06, 26SEP13, 26DEC13 and PEAK 26AUG30, 26SEP06, 26SEP13, 26SEP27, 26OCT04, 26DEC13; their rung results bracket the print (listed in the output). The 279 rungs of the weeks with a print agree with the print (print > K iff the rung paid YES): 0 inconsistent.
- Quotes: HOURLY CANDLE CLOSING bid/ask (one quote an hour, sizes 0, depth unknown; not an executable price at that instant) for the 33 candle weeks; recorded 30-minute frames with real size for 26DEC20 and 26DEC27 (reported apart, never pooled). History mode's `--hist-depth` is not used.
- **A correction to the brief:** the 206k contracts in the census were KXHORMUZMAX (in no desk's list, no history filed). KXMAXSHIPSHORMUZ (the monthly highest daily count, `at least K`, rungs closing at their own times) recorded 232 contracts in 10 days; its 5 months are descriptive only.

## (1) Ladder-implied mean and sd against the print (weeks with a print; err = implied mean − print)
| series | h | n | bias | t | RMSE | std z | mean implied sd |
|---|---|---|---|---|---|---|---|
| WEEKLY | 168 | 15 | +2.29 | +1.51 | 6.14 | 0.48 | |
| WEEKLY | 120 | 15 | +0.31 | +0.25 | 4.74 | 0.54 | |
| WEEKLY | 72 | 15 | −0.37 | −0.31 | 4.46 | 0.63 | |
| WEEKLY | 48 | 15 | +0.70 | +0.71 | 3.73 | 0.59 | |
| WEEKLY | 24 | 16 | +0.44 | +0.48 | 3.55 | 0.59 | 7.5 |
| WEEKLY | 6 | 16 | +0.27 | +0.30 | 3.42 | 0.59 | 6.3 |
| PEAK | 168 | 11 | +0.43 | +0.79 | 1.78 | 0.67 | |
| PEAK | 72 | 11 | −0.24 | −0.54 | 1.45 | 0.80 | |
| PEAK | 24 | 11 | −0.44 | −0.94 | 1.54 | 0.79 | 2.1 |
| PEAK | 6 | 12 | −0.20 | −0.47 | 1.46 | 0.89 | 1.9 |
- **Bias: none.** No horizon has |t| ≥ 3 for either ladder; the sign flips between horizons and between halves (WEEKLY 24 h first half +1.37, second half −0.49). The centre is right on average and loose week by week: RMSE 3.4-3.6 calls (about 15-20% of the mean) at 24 h and 6 h, when the week is already over and the print is not yet out.
- **Width (pre-registered rule): WEEKLY too wide, PEAK neither.** WEEKLY std z 0.48-0.63 at all six horizons (≤ 0.6 at five), mean z about 0, share |z| > 1 0.00-0.13 (0.32 expected), |z| > 2 zero in 92 week-horizons. The ladder's own sd (6-7.5 calls) is about twice its realised error. PEAK std z 0.66-0.89 (not ≤ 0.6).
- Post-hoc sensitivities (not pre-registered, labelled in the output): (a) bringing the three WEEKLY weeks with no print back via their rung bracket raises std z to 0.50-0.72 (0.64-0.72 from 72 h in; n 17-19; still under 1) and for PEAK to 0.92-1.13 (three of the six unscored PEAK weeks were outside every rung: 26SEP27 and 26OCT04 settled at or under the lowest rung of ladders centred on 6-8, 26DEC13 above the highest); so the PEAK "not too wide" is the pre-registered reading and the censored weeks decide it; (b) refitting on rungs with spread ≤ 3c or ≤ 2c leaves WEEKLY std z at 0.56-0.61, so it is not quote noise; (c) the wing assumptions move the WEEKLY mean by +1.03 / −0.33 calls at most at 168 h and +0.45 / −0.15 at 24 h.
- No trade follows from "wide": the pre-registered economic test of the wings is part 2, where it does not pay. **Base rate for the open freeze (KXHORMUZWEEKLY-27JAN03, rule |err| ≤ 1.5 at both 24 h and 6 h versus ≥ 3 at 24 h):** history gives 4 of 16 weeks within 1.5 at both horizons, 9 of 16 at ≥ 3 at 24 h. A pass at 1.5 is a 25% event, a miss at 3 a 56% event: neither reading of the frozen rule will carry information.
- Cross-check against the 12-29 note on the two recorded weeks: 24 h mean 26.14 (note 25.98) and 17.74 (17.76); the wing rule differs (the old code assumed P(X>K) = 1 below the lowest rung).

## (2) Calibration by price band, twelve claim cells (candle weeks; net per contract after 0.07·p·(1−p); one bet = one week; `--tried 12`)
| cell (buy YES at the ask) | weeks | rungs | win share / break-even | net / week | t | losing weeks | halves | drop best week | verdict |
|---|---|---|---|---|---|---|---|---|---|
| WEEKLY LS-YES 3-15c h72 | 16 | 28 | .143 / .094 | +2.03c | 0.27 | 14 | −7.38 / +11.45 | −4.00 | **null** |
| WEEKLY LS-YES 3-15c h24 | 16 | 34 | .235 / .088 | +5.14c | 0.70 | 13 | −1.26 / +11.55 | −0.46 | **null** |
| WEEKLY LS-YES 3-15c h6 | 16 | 23 | .261 / .088 | +9.90c | 1.02 | 13 | −8.78 / +28.58 | +4.44 | unproven |
| WEEKLY FAV-YES 85-97c h72 | 12 | 16 | .938 / .940 | +1.60c | 0.37 | 1 | −3.43 / +6.63 | +0.81 | **null** |
| WEEKLY FAV-YES 85-97c h24 | 14 | 17 | 1.000 / .938 | +6.12c | 6.56 | 0 (bound 19.3%) | +6.28 / +5.95 | +5.65 | unproven |
| WEEKLY FAV-YES 85-97c h6 | 14 | 18 | .944 / .931 | +3.45c | 0.93 | 1 | +0.08 / +6.82 | +2.78 | **null** |
| PEAK LS-YES 3-15c h72 | 12 | 18 | .056 / .069 | −2.73c | −0.69 | 11 | −6.60 / +1.15 | −6.65 | **null** |
| PEAK LS-YES 3-15c h24 | 13 | 20 | .200 / .080 | +11.21c | 1.10 | 10 | +9.92 / +12.32 | +4.61 | unproven |
| PEAK LS-YES 3-15c h6 | 12 | 14 | .214 / .084 | +12.46c | 1.07 | 9 | +8.87 / +16.05 | +4.99 | unproven |
| PEAK FAV-YES 85-97c h72 | 10 | 12 | .833 / .938 | −13.79c | −1.01 | 2 | −34.0 / +6.42 | −16.6 | **null** |
| PEAK FAV-YES 85-97c h24 | 10 | 12 | .750 / .934 | −23.45c | −1.56 | 3 | −53.5 / +6.55 | −27.0 | **null** |
| PEAK FAV-YES 85-97c h6 | 12 | 12 | .833 / .946 | −11.29c | −1.02 | 2 | −29.1 / +6.55 | −13.4 | **null** |

**Zero cells hold; 8 null, 4 unproven; none has 20 weeks (10-16).** `scripts/cell.py` (same cells, `--tried 12`) reports for each of the twelve: "not evidence yet: N close days, 20 needed"; its events, net, t and halves equal the independent calculation in 12 of 12 cells (max difference 0.010c, the 100-lot fee rounding).
- **The only cell that looks like something, WEEKLY FAV-YES 85-97c at 24 h, is the best of three correlated looks at the same 14 weeks.** 0 losing weeks, +6.12c, "t 6.56" is the absence of a loss (week sd 3.5c), the 95% upper bound on the weekly loss rate after 0 of 14 is 19.3% against a break-even of 6.2%. The same rungs at 72 h and 6 h lose once each (26OCT04, −45.8c and −43.9c; at 24 h only one 26OCT04 rung was in the band, 96c, and it won), and pooled over the three horizons the favourites won 49 of 51 rungs (96.1% against 93.0% priced, 0.9 sd of a binomial, not independent). UNPROVEN, kill rule not fired, not an edge. Recorded books (2 weeks, +5.6c): displayed size at the quote median 2,874, 10th percentile 1 contract; at 6 h median 41.
- The LS-YES "positives" are single weeks: dropping one week (26DEC13 for WEEKLY h24/h6 and PEAK h6, 26OCT18 for PEAK h24) takes WEEKLY h24 to −0.46c and the others to +4.4 to +5.0c with t about 0.5. The mirror (buy NO on the same rungs) is negative or zero in every WEEKLY cell (−4.5c, −7.5c, −12.7c for NO on 3-15c; −3.7c, −9.0c, −5.9c for NO on 85-97c, t −0.6 to −1.6 except −7.6 which is the same zero-loss favourite seen from the other side). **"The WEEKLY ladder is too wide" does not become a profitable wing sale on these weeks.**
- PEAK favourites (YES 85-97c) lose: 2-3 of 10-12 weeks lost at 90-96c (26SEP27 and 26OCT04 settled under the lowest rung, 26OCT25 at 24 h), −11 to −23c, t −1.0 to −1.6; null on the pre-registered rule, which says nothing for or against the NO side (n 10-12, t +0.8 to +1.4, not a claim cell).
- Descriptive grid (84 cells, not a claim source; in the output): the 1-3c YES rung won 0 of 38-40 rungs for WEEKLY at every horizon (2% priced: 0.8 expected, chance of none about 0.45), the 97-99c favourite won every time (1.2-1.4c, the fee-and-spread floor); nothing else stands out and with 84 cells a few would. KXMAXSHIPSHORMUZ (5 months, 42 grid cells of which 14 had a quote, n = 1 each) is unproven by construction.

## (3) WEEKLY against PEAK (18 weeks with both ladders, 12 with both prints)
- Realised: PEAK ≥ W/7 and ≤ W in all 12 weeks; the ratio PEAK / (W/7) has mean 1.91, median 1.85, range 1.47-2.62.
- **The two ladders imply consistent centres.** g = m_P − m_W/7 is positive in every week at every horizon (0 of 13-16 negative, min +1.75, mean +2.7 to +3.2) and the implied ratio (1.89-1.94) equals the realised one (1.91-1.94) at every horizon.
- **The gap predicts nothing:** corr(g, WEEKLY error) −0.67 at 168 h (t −2.73) and |t| ≤ 1.3 at the other five; corr(g, PEAK error) t −2.1 to −0.2; n 11-12. No horizon reaches |t| 3: not flagged by the pre-registered rule.
- Hard rung bounds, P(W>7K) ≤ P(P>K) ≤ P(W>K): 0 violations in 4,122 + 3,461 rung-frame pairs, on mids and on executable quotes. The cross-ladder logic is arbitraged; the empirical ratio band (1.5-2.6) is a different, unpriced claim and its n is 12 weeks.

## One week recomputed by hand from raw panel rows (`p7_hormuz_hist_handcheck.py`, plus arithmetic on paper)
KXHORMUZWEEKLY-26NOV15, frame 24.0 h before the close (print 16): raw rows K 15, 20, 23, 25, 27, 30, 35, 40, 50 with bid/ask .96/.97, .79/.80, .33/.35, .11/.12, .05/.06, .01/.02, none/.01 ×3; mids .965, .795, .34, .115, .055, .015, .005 ×3 (already non-increasing). Body mean = 16·S(15) + Σ_{j=16..49} S(j) − 50·S(50) = 15.440 + 6.4745 − 0.250 = 21.6645 (the script's unrounded 21.6625); left wing 0.035 spread on 0..15 adds 0.2625; right wing 0.005 on 51..68 adds 0.2975; **implied mean 22.22 (script 22.2225), sd 4.95, error +6.22 against the print 16, z −1.26.** The cell: the 96.5c rung K15 bought at .97, fee 0.07·.97·.03 = 0.204c, paid 1: net +2.796c, the +2.8 in the calibration output for that week.

## Verdict per cell (n = close WEEKS)
Holds: none. Unproven (positive, n < 20): WEEKLY FAV-YES 85-97c h24 (14 weeks, 0 lost, loss-rate bound 19.3% vs break-even 6.2%), WEEKLY LS-YES h6 (16, t 1.02), PEAK LS-YES h24 (13, t 1.10), PEAK LS-YES h6 (12, t 1.07). Null (mean ≤ 0, or t < 1.0 on ≥ 12 weeks): the other eight. **No HORMUZ idea file is written (nothing holds).**

## Limits
Candle closes with size 0; 14-16 weeks per cell against 20 needed, in one regime (WEEKLY prints 12-35 since late August; the July prints of 85-228 are before the candle window); the weeks with missing prints are in the cells (they use rung results) but not in the part 1 table; the 17-week sample is not the whole year (todo 27,215 candled markets): the hold-out arrives with the back-fill and the scripts re-run unchanged; no recorded week has more than 2 events, so the real-book test of any cell is days away; 12 claim cells plus 84 grid cells plus the part 1 and 3 tables (no trade claim) were looked at. The 12 pre-registered cells were not changed after the first run; the post-hoc blocks are labelled in the output. Nothing here is a seat, and no strategy file was written.

## Next
Re-run the five scripts when `data/health.json` `stats.history.todo` is 0 and quote the hold-out lines apart; the open 27JAN03 freeze (settle 2027-01-05) should be read against the base rate above (4 of 16 within 1.5, 9 of 16 at 3 or more) and not as a third event.
