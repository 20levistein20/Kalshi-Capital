# P6: is the gold/silver last-hour NO cell just the metals' drift? (audit, 2026-12-27)

Quant auditor, desk P6. Paper only; nothing seated, nothing under `pods/`, `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched. Data synced 2026-12-27 02:23Z (tick 334). Every number below is printed by a command listed under "Commands"; the scripts and their raw outputs are in `research/notes/code/p6_shoulder_*`.

## Verdict (i) / (ii) / (iii)

**(iii) not distinguishable from luck at this n; and what the sample does show is not independent of drift.**

- The cell reproduces (cell.py's own line: *positive but not told apart from luck: +6.17c over 41 close days, t 1.46 (bar 2.0)*). **n_eff = 41 independent close days** (57 events; gold and silver event nets correlate +0.68 on the 16 days both are in; day-to-day autocorrelation -0.12, so I do not credit more than 41). Only **5 rungs hit YES** (4 days) against 9.4 expected at the mids; P(X<=5) = 0.076 by rung, 0.036 by day, before any look-count (146 looks passed to `--tried`; the fund scan's bar for 818 cells is t 4.01).
- **Drift is the same size as the pay, and within noise.** Shift every print up by +0.05 of the last hour's sd (about the pro-rata hourly share of the 4-month downtrend, -0.042/-0.045 sd per moving hour) and the cell falls from +6.17c to +4.95c; by +0.10 sd it is +0.07c; by +0.14 sd it is -2.37c. The metals' actual last-hour mean move was -2.56 bp gold (se 2.47), -3.36 bp silver (se 5.10) = -0.13 / -0.085 sd (se about 0.13). The drift needed to erase the pay is inside one standard error of zero, so it can be neither confirmed nor excluded.
- **Mirror and decomposition.** The mirror (YES 75-90c) is -1.54c (40 days, t -0.27): one-sided, not a pure width error. Split into a symmetric part S and a one-sided part A (identity, equal weights): S = +4.2c, A = +3.9c, each with se about 3.5c. About half the calibration gap is a premium both wings share, about half is a down-lean; neither is separate from zero.
- **Against "pure drift":** the cell does not pay more after a falling 24 h (m24<0: +2.9c, 20 days; m24>=0: +7.7c, 15 days), lost in November (-4.7c; gold -8.4%, silver -16.4%, the steepest fall) and was best in flat December (+15.1c, 9 days, 0 losses); S is positive on all four series (gold 4.6, silver 2.2, WTI 2.1, copper 9.5c at 0-2 h in the scanner) and copper and WTI cells are positive on BOTH sides. **But** the 24 h move does not predict the last-hour move (gold -0.6 bp after a fall vs -4.5 bp after a rise; silver -8.5 vs +2.8; all |t|<1.5), so the ex-ante split has no power to confirm drift or to rule it out.
- Net of costs the symmetric part is about +2.3c a contract (S 4.2 less half-spread 0.96 and fee 0.91), which needs about 550 independent close days to reach t 2; the realised +6.17c needs 77.

I would record it, seat nothing on it, and not describe it as an edge independent of drift.

## (a) The cell and the sample

Commands (about 6 s each):
```
python3 scripts/cell.py --series KXGOLDD,KXSILVERD --placebo KXWTI --band 10-25 --side no --h 0.5-1.5 --tried 20 --no-write
python3 scripts/cell.py --series KXGOLDD,KXSILVERD --placebo KXWTI,KXCOPPERD --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.cell.md
python3 scripts/cell.py --series KXWTI    --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.kxwti.cell.md
python3 scripts/cell.py --series KXCOPPERD --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.kxcopperd.cell.md
```
- Today: NO 10-25c, gold+silver, 41 close days, 57 events (gold 29, silver 28), +6.17c a day, t 1.46, 4 losing days (-86.8, -84.0, -80.2, -36.8c), halves +6.62c / +5.74c; mirror -1.54c, 40 days. (This morning's 12-26 run said +5.98c over 40 days: the history backfill added a close day. cell.py reads it live.) Every entry is the candle exactly 1.0 h before the close (`hours between entry quote and close: [1.0]`).
- **Candle vs recorded.** Candle-based: 67 gold and 67 silver daily closes 2026-08-24 to 2026-12-17 (71 distinct close days with a print incl. recorded); 41 of those have a rung in the cell. Recorded by the engine: 4 settled close days, 12-21, 22, 23, 24 (12-25 to 12-27 no metals close, 12-28 not yet). **Under cell.py's rule (newest recorded frame 0.5-1.5 h out) the recorded books give 0 cell events** (the newest frame in the window lands at 0.6 to 1.0 h, where no gold/silver rung is in 10-25c with spread <= 5c) and 2 mirror events (silver 12-21 +20.8c, gold 12-23 +18.9c). Variant (frame nearest to 1.0 h): 1 cell event, silver 12-22 T41.50, YES mid 23.5c with 525 shown, **YES hit, -78.2c**. The near-close two-minute frames exist for 12-26/27 only, and no metal closed on those days. The recorded sample is 4 days and says nothing about the pay.
- The perp candles for gold and silver start 2026-09-10, so 8 of the 57 cell events (4 gold, 4 silver, the first week) have no perp variable; the m24 splits use 35 of 41 days.

## (b) Regimes (known at entry), gold+silver by close day

Regime variable `m24` = ln(perp close at the entry quote / perp close 24 h earlier), standardised per metal (sd 158 bp gold, 288 bp silver over 60 close days), day z = mean of the two. Second variable `mpr` = ln(print of the previous close / print before it), the ladder's own prior-close prints (sd 157 / 289 bp, 69 days). Stamps: a perp candle by its period end, never after the entry quote. "Pair" = cell + mirror on the same day (2 contracts). **Rows with fewer than ~10 days or no losing day have meaningless t (e.g. t 14); read the means only.**

| regime (m24) | cell NO 10-25: days, net/day, t, lost | mirror YES 75-90 | pair |
|---|---|---|---|
| all with the variable | 35, +4.97c, 1.01, 4 | 34, -1.35c, -0.22, 6 | 27, +5.00c, 0.62 |
| m24 < 0 (fell) | 20, +2.92c, 0.40, 3 | 19, -3.81c, -0.44, 4 | 17, +7.05c, 0.70 |
| m24 >= 0 (rose/flat) | 15, +7.71c, 1.21, 1 | 15, +1.76c, 0.21, 2 | 10, +1.52c, 0.11 |
| z <= -0.5 | 14, +4.28c, 0.54, 2 | 12, -6.17c, -0.54, 3 | 11, +3.24c, 0.26 |
| abs z < 0.5 | 14, +2.21c, 0.23, 2 | 15, -5.63c, -0.56, 3 | 12, -1.84c, -0.13 |
| z >= +0.5 | 7, +11.87c, (0 lost) | 7, +16.08c, (0 lost) | 4, +30.4c |

| regime (mpr) | cell | mirror | pair |
|---|---|---|---|
| all | 40, +5.98c, 1.38, 4 | 39, +0.72c, 0.13, 6 | 28, +5.79c, 0.74 |
| mpr < 0 | 23, +3.82c, 0.62, 3 | 22, -1.04c, -0.14, 4 | 15, -1.93c, -0.17 |
| mpr >= 0 | 17, +8.90c, 1.47, 1 | 17, +2.99c, 0.39, 2 | 13, +14.71c, 1.46 |
| z <= -0.5 | 15, -0.96c, -0.10, 3 | 12, +6.21c, 0.72, 1 | 9, +4.36c, 0.29 |
| abs z < 0.5 | 17, +7.81c, 1.31, 1 | 19, -4.23c, -0.51, 4 | 14, +3.90c, 0.34 |
| z >= +0.5 | 8, +15.12c, (0 lost) | 8, +4.23c, 0.35, 1 | 5, +13.65c |

Reading: the pay is **not** concentrated after falling days by either variable; if anything it is larger after rising ones. That is the opposite of the LADDERFAIR-617 pattern. It is weak evidence, because (see (e)) the 24 h move does not predict the final hour.

**Ex post (NOT known at entry; shows how the pay is built).** By the metal's move from entry to close (z by sd; 1-hour sd 23.0 bp gold, 44.9 bp silver; 49 cell events with a perp close):

| move entry -> close | cell NO 10-25 | mirror YES 75-90 |
|---|---|---|
| fell | 15 days, +14.53c, 0 lost (22 of 49 events) | 17 days, -16.75c, 6 lost |
| rose/flat | 20 days, -2.20c, 4 lost (27 events) | 19 days, +14.11c, 0 lost |
| fell >= 0.5 sd | 7 days, +15.33c, 0 lost | 8 days, -47.08c, 5 lost |
| abs move < 0.5 sd | 23 days, +14.90c, 0 lost (29 events) | 22 days, +10.09c, 1 lost |
| rose >= 0.5 sd | 7 days, -35.34c, 4 lost | 7 days, +14.31c, 0 lost |

All five losing events (4 days) are rises of 22.9 to 66.9 bp inside the last hour (part 2 (e3)); the cell never lost when the metal fell and earned +14.9c on the calm days. The pay is a short-tail, short-upside book that collects on calm and down hours and loses on up-moves, as expected of any NO on out-of-the-money upside rungs. By calendar month (e4): Aug +11.0c (2 days), Sep +9.7c (10), Oct +4.5c (10), Nov -4.7c (10), Dec +15.1c (9, 0 lost); the mirror was -3.7c, -1.0c, -5.0c, +16.6c in Sep, Oct, Nov, Dec.

## (c) Calibration: longshot premium or drift?

- Cell rungs: 57, mean YES mid 16.41c, YES hit rate 8.77c; **mid - hit = +7.64c**. Mean half-spread 0.96c, mean fee 0.91c. **Expected net if the hit rate equalled the mid: -1.87c a rung** (= -(half-spread) - fee). Realised +5.77c a rung (+6.17c by day) = 7.64 - 0.96 - 0.91; so the entire pay is the 7.64c hit shortfall. Day-level (mid - hit): +8.04c, t 1.91. Gold +6.07c (t 1.09, 3 hits of 4.76 expected), silver +9.27c (t 1.88, 2 of 4.59). By the m24 regime the gap is +6.52c after falling days and +6.23c after rising/flat days (per rung).
- Which part is premium and which is drift (section (i) of part 2; u = upper-wing overpricing, d = lower-wing overpricing, S = (u+d)/2, A = (u-d)/2, c a contract, day-level, se in brackets, independence between the two day-sets assumed):

| pool | u (cell) | d (mirror) | S | A | cell net | mirror net |
|---|---|---|---|---|---|---|
| gold+silver | +8.04 (4.21) | +0.32 (5.66) | +4.18 (~3.5) | +3.86 (~3.5) | +6.17 | -1.54 |
| KXWTI | +3.29 (5.88) | +2.86 (5.69) | +3.08 | +0.21 | +1.55 | +1.10 |
| KXCOPPERD | +6.83 (6.22) | +8.73 (6.29) | +7.78 | -0.95 | +4.59 | +6.50 |

- The scanner's own cells by horizon (`calibration.py --history`, fresh run to the scratchpad, `p6_shoulder_calib_by_horizon.out.txt`): at 0-2 h gold u +6.76/d +2.50 (S 4.6, A 2.1), silver +6.83/-2.50 (S 2.2, A 4.7); at 24-72 h gold +5.45/-3.84 (A 4.6), silver +6.61/-6.24 (A 6.4), 72h+ silver +10.7/-7.9 (A 9.3): at long horizons the gold/silver pattern is mostly one-sided (the downtrend), at the last hour it is about half symmetric. WTI at 24-72 h is the opposite sign (u -5.0). The cell is not a scanner candidate: gold 0-2 h 10-25 NO +4.90c t 0.93 (31 events), silver +4.91c t 0.90 (30), copper +5.40c t 1.14 (30), WTI -2.09c t -0.44 (58), against a Bonferroni bar of 4.01 over 818 cells (that scan's cell is looser than cell.py's: no 5c spread cap, last pre-close frame).
- Exact count: expected YES hits 9.36 (sd 2.78), observed 5.
- Sensitivity of the hits: the 5 YES hits cleared their strike by only +5.7 to +36.3 bp of the strike; 5 more rungs were NO wins by under 5 bp (1.6, 3.6, 1.9, 3.4, 1.6 bp). The pay moves by whole losing days: it is knife-edge by construction.

## (c2) Drift removed (same rungs, prints shifted)

Observed mean drift removed (in-sample decomposition, not a test): by perp last-hour move (gold -3.22 bp se 3.35, silver -6.14 bp se 6.69) the cell goes from +6.17c to **-3.59c** (8 losing days), mirror -1.54c to +0.96c; by ln(print/perp at entry) (gold -6.43 bp, silver -9.70 bp, which includes the perp-vs-print basis) the cell goes to -12.12c. Basis decomposition at the 25 closes with a fitted ladder (part 2 (h)): print is -2.5 bp (gold) and -3.8 bp (silver) below the perp at the close, stable by month (Sep -2.9, Oct -3.6, Nov -5.5, Dec -1.1 gold), and the fitted ladder centre already sits -3.1 / -2.9 bp under the perp at entry: the ladder prices the basis, so the remaining lean is last-hour drift (-6.8 bp gold, -13.3 bp silver on those 16 / 9 closes, se 5.3 / 12.1). Ladder PIT at the 1 h quote (fitted closes only: gold 25, silver 19): mean z -0.28 (se 0.14) and -0.34 (se 0.18); sd z 0.70 and 0.80 (ladder too wide in the last hour, as the symmetric part says); WTI mean z -0.01, sd 0.92 (54 closes); copper +0.42, sd 0.91 (42). The fit needs at least 4 two-sided rungs in 2-98c so these are the better-quoted closes, not all of them.

## (d) Placebos

Trend over the sample (prints, `p6_shoulder_trend.py`): gold -24.6%, silver -48.1%, **copper -18.2%**, WTI -4.9%. So WTI is a no-trend placebo and copper is a trending one.

| series | cell NO 10-25 | mirror YES 75-90 | reading |
|---|---|---|---|
| KXWTI | 31 days, +1.55c, t 0.26, 4 lost; halves +7.64c / -4.16c | 36 days, +1.10c, t 0.19 | calibrated, no trend: nothing |
| KXCOPPERD | 23 days, +4.59c, t 0.74, 2 lost | 22 days, +6.50c, t 1.04 | pays on BOTH sides: width, not drift (S +7.8c, A -1.0c) |

Regime splits on the placebos are tiny (WTI m24: 11 cell days; copper 8) and I do not use them; with `mpr` (WTI 30/35 days, copper 23/22): WTI cell after a fall -3.64c (11) vs after a rise +3.84c (19); copper +2.27c (9) vs +6.09c (14): the same "no more pay after falls" shape as gold/silver. The copper result matters: a trending series whose cell is as positive as gold/silver and whose mirror is positive too is what a ladder that is too wide in the last hour looks like, and it argues that the symmetric part of the gold/silver cell is not drift. The one-sided part appears only in gold/silver.

## (e) Dependence, power, what I would need

- Day-level lag-1 autocorrelation -0.117; Newey-West (lag 5) t 2.17 against plain t 1.46; moving-block bootstrap of the day series (5000 draws, seed 7): block 1: 95% CI [-2.66, +13.35]c, P(mean<=0) 0.084; block 5: [-0.22, +12.23], 0.030; block 10: [+1.45, +10.73], 0.005. Longer blocks narrow the interval; I have not diagnosed why (the 4 losing days of -37 to -87c are not adjacent), and they are not independent evidence of a better t. With 4 losing days I quote the plain t 1.46 and the exact counts above (0.076 / 0.036).
- Power (`p6_shoulder_power.out.txt`): day sd 27.0c; at the realised +6.17c about 77 independent close days for t 2 and 173 for t 3; at half of it 307 / 691; at the symmetric part net of cost (2.3c) about 553 / 1,243. Cell days arrive at about 11 a month (41 days between 08-24 and 12-17), so that is roughly 7 months for t 2 at the realised mean and over 4 years at the symmetric part.
- The sample is one regime (gold -24.6%, silver -48.1% in four months). A forward test needs a period in which the metals do not fall.

## What I would do with it

Nothing seated. Re-run the first command weekly and watch two things, not t alone: (1) the mirror (YES 75-90c) must stay near zero or positive, otherwise the pair collapses to the down-lean; (2) the cell must keep paying in weeks when the metals rise. If the pair (cell + mirror) is positive in an up-trending month, the symmetric ladder-width premium is real and is about +2c a contract net of cost, which is not worth a seat on its own after the 20-contract depth assumption.

## Every variant, band, window and pool looked at (the `--tried` count, 146)

- Inherited: 12 (Fable's 12-26 note) + 8 (the 12-26 recheck's `--tried 8`) = 20, counted additively because they may not overlap.
- This audit: band 10-25c (cell) and 75-90c (mirror); window 0.5-1.5 h plus cell.py's horizon rows at 1, 2, 3, 6 h; pools gold+silver, gold, silver, WTI, copper; regime variables m24 and mpr, each at 6 cuts (12 rows); ex-post move variables mcl and Y, each at 6 cuts (12 rows); placebo regime rows WTI and copper x (m24 6, mpr 6, ex-post 6) = 36; drift-shift table and break-even grid about 15 reported values; month rows 5; the scanner's 4 series x 5 horizons x 2 bands = 40 cells; recorded-frame rule and its variant 2; PIT fits 4. Total 146. The quantity of rows is large and almost none is individually informative.

## Caveats

1. Hourly candle closes, not trades; sizes unknown; taker fill at the touch assumed. 24.6% of two-sided records repeat the prior hour (p6 hist-pit note).
2. 8 of 57 cell events pre-date the perp candles; the m24 splits use 35 days; the PIT fits use 25/19 closes.
3. The drift counterfactuals are in-sample decompositions; the shift curve is discrete (a single knife-edge event moves the day mean by 1 to 2c).
4. S and A are an identity, and their se assumes the cell's and the mirror's days are independent; they share days.
5. The scanner (`calibration.py`) selects events differently from cell.py (31 vs 29 gold events), so its numbers are a cross-check on the sign pattern, not a reproduction.
6. Nothing here uses depth. The recorded sample is 4 close days.

## Commands (all read-only; run from the repo root)

```
bash scripts/sync_data.sh
python3 scripts/status.py
python3 scripts/cell.py --series KXGOLDD,KXSILVERD --placebo KXWTI --band 10-25 --side no --h 0.5-1.5 --tried 20 --no-write
python3 scripts/cell.py --series KXGOLDD,KXSILVERD --placebo KXWTI,KXCOPPERD --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.cell.md
python3 scripts/cell.py --series KXWTI --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.kxwti.cell.md
python3 scripts/cell.py --series KXCOPPERD --band 10-25 --side no --h 0.5-1.5 --tried 146 --out research/notes/p6-shoulder-drift-audit-2026-12-27.kxcopperd.cell.md
python3 -I research/notes/code/p6_drift_explore.py            # event counts, candle vs recorded (exploration, output not saved)
python3 -I research/notes/code/p6_drift_recorded.py           # recorded frames 0.4-1.6 h out (exploration, output not saved)
python3 -I research/notes/code/p6_shoulder_drift_audit.py  > research/notes/code/p6_shoulder_drift_audit.out.txt    # (a) (b) (c) (c2) (d), n_eff
python3 -I research/notes/code/p6_shoulder_drift_audit2.py > research/notes/code/p6_shoulder_drift_audit2.out.txt   # (e1-e4) (f) (g) (h) (i)
python3 scripts/calibration.py --history --out <scratchpad>/cal                        # fresh scan to a scratch dir, repo files untouched
python3 -I research/notes/code/p6_shoulder_calib_by_horizon.py <scratchpad>/cal > research/notes/code/p6_shoulder_calib_by_horizon.out.txt
python3 -I research/notes/code/p6_shoulder_power.py        > research/notes/code/p6_shoulder_power.out.txt
python3 -I research/notes/code/p6_shoulder_trend.py        > research/notes/code/p6_shoulder_trend.out.txt
python3 scripts/validate.py --strict                        # valid: 32 roster entries, 32 active bots, 8 pods
```
The audit scripts import `scripts/cell.py` (`collect`, `score`, `events_of`, `by_day`, `stats`) so the cell is scored by the fund's own code; part 1 asserts its event list is identical to `cell.events_of` for the cell and the mirror, on gold+silver, WTI and copper (printed as `identical ... True`). Both audit scripts were re-run and are byte-identical on the same data.
