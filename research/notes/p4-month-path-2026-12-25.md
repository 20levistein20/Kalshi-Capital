# P4: month-end and path ladders (KXAAAGASM / MAXM / MINM, 12-31) vs a daily-print random walk — MEASUREMENT, NO EDGE CLAIMED (2026-12-25)

Script `research/notes/code/p4_month_path_2026-12-25.py` (run `python3 -I` from the repo root, ~20 s, seed 20261225, 200,000 paths, common random numbers), raw output `research/notes/p4-month-path-2026-12-25.out.txt` (md5 f136f771…; re-run from scratch twice, byte-identical). Read-only: `data/snaps` (258 frames, 12-19 23:36Z to 12-25 11:07Z), `data/meta/settle_values.json`, the committed history CSV. No connector, no account tool, nothing under `data/ engine/ fund/ config/ scripts/ tests/` or another desk touched; nothing committed. Every number below is in the `.out.txt` (section numbers match).

## 0. Verdict

**No mispricing is detectable. The one mechanical mark is the 1c floor on MAXM 3.55 and it is a tail artefact, not an edge. Everything here is ONE independent bet (one expiry).**

- **Near-money rungs: the three requested drift assumptions straddle the quote and their range is up to 56 c wide, so they cannot confirm or refute it.** KXAAAGASM 3.34 (bid 0.31 / ask 0.34): model 66.7 (zero drift) / 32.1 (ladder-implied) / 10.3 (trailing 14d). MINM 3.30 (0.20 / 0.23): 6.6 / 26.0 / 55.5. Model range vs spread: 56 c vs 3 c.
- **The only market-anchored drift, the W-28 ladder's (−0.42 c/day), reproduces the month ladder:** model centre 3.3248 vs ladder fit 3.3288, model scale 3.29 c vs ladder 3.08 c (ladder 1.165 c/day vs the model's 1.242). At that drift the rung gaps (model − mid) are −5.9 c at 3.30, −6.6 at 3.32, −0.4 at 3.34, +1.6 at 3.36, and the sign of the MINM 3.30 gap flips across the sd choices (18.4 / 26.0 / 40.6 vs quote 20 / 23). So there is no sd-robust gap.
- **Marks (model range entirely beyond the quote by more than the taker fee, ask-based so the half spread is included): 1 of 21 rungs, MAXM 3.55 BUY-NO (bid 0.01, +0.9 c net), identical under the primary grid, all 9 drift × sd combinations, and the D-25-start sensitivity.** It is the longshot-premium sale (99c at risk for 0.93c) the 12-21 note already rejected: the walk gives exactly 0 because a +20c rise in 7 prints is ~6 sigma of a sample that contains no rise (largest up day +1.03c; 0 of 53 rising 6-day windows), and the sample cannot measure that tail. Not counted as a finding.
- **Independent bets: 1.** KXAAAGASM, MINM, MAXM and the 12-28 weekly are all functions of one path of 7 remaining prints (12-25 .. 12-31); the 21 rungs are not 21 bets.
- **Next dated tests:** (a) the 12-25 print (lands in `settle_values.json` after ~13:20Z; the D-25 ladder crossed at 3.3477 at 04:30Z; a check of the start level, not a score); (b) the 12-28 print (W-28 ladder crossing 3.3374, i.e. −0.42 c/day); (c) the 12-31 print (settles M, MAXM, MINM; MINM 3.30 resolves earlier if any print is ≤ 3.30).
- **Wrong-if:** the "ladders ≈ a walk with the W-28 drift, no mispricing" reading is wrong if the 12-31 print lands outside the month ladder's own 10-90% interval **[3.2893, 3.3683]** (centre 3.3288, scale 3.08c) or if any print through 12-31 is ≤ 3.30 (MINM 3.30 YES, which the W-drift model gives 26%, the zero-drift 7%, the trailing-14 56%). One print can separate those rules by a likelihood ratio of about 2 at most (26% vs 56%), so even a miss is one observation of n = 1, never significant.

## 1. History: what the data can say (sections 1a-1g)

**Sample.** 59 consecutive daily prints **2026-10-27 .. 2026-12-24** (58 one-day changes; 53 overlapping six-day windows ≈ 8 independent). Provenance (repo CSV `p4-aaa-history-2026-12-24-d24/gas_prints.csv`, built from Kalshi settled D-ladder rungs through public connector reads; no outside source used): 44 rows are 0.5c or 1c rung brackets (mid used), 9 are 1-2c fixture rows (12-10..12-18, rounding error up to ±1c), 1 is an AAA page figure quoted in a repo note (12-19, not a ladder result), 5 are exact ledger prints (12-20..12-24, which replace the bracket mids). EIA weekly aggregates (data not in the repo) and the WebFetch weekly AAA figures were NOT used.

| one-day change, cents | n | mean | sd | skew | ex. kurtosis | min / max |
|---|---|---|---|---|---|---|
| all 10-28..12-24 | 58 | −1.57 | 1.24 | +0.27 | −0.69 | −3.50 / +1.03 |
| four blocks of 14: 10-30..11-12 / 11-13..11-26 / 11-27..12-10 / 12-11..12-24 | 14 each | −2.29 / −2.50 / −0.66 / −0.79 | 0.96 / 0.92 / 1.05 / 0.93 | | | |
| last 30 | 30 | −0.86 | 1.07 | | | |

Days: 5 up (> +0.25c), 4 flat, 49 down.

**Which moment is stable.**
- **sd is stable**: block sds 0.92-1.05, pooled within-block 0.965 c; first half 0.91 vs second 1.05 (Levene p = 0.56). Thin tails (excess kurtosis −0.69; nothing beyond −3.5 / +1.03).
- **The mean drift is not**: block means span −2.50 .. −0.66; halves −2.34 vs −0.80 (Welch p = 2e-07). A fitted drift is a regime label (November slew → December slowdown), not a parameter. That is why the model uses the three requested assumptions and no fitted one.
- **Autocorrelation:** lag-1 +0.59 raw (2/√n = 0.26), lag-2/3 +0.33 / +0.33; after removing a centred 15-day mean +0.22 / −0.26 / −0.15; within December only (n = 24) +0.17. The raw value is mostly the slow change of the mean, not a stable daily law.
- **Six-day change** (53 overlapping windows): mean −9.81, sd 5.26, range −18.5 .. −0.59 (none positive); variance ratio vs an iid walk 2.99 (again the drifting mean). **Out-of-sample** (origin ≥ 14 changes in, drift = mean of the last 14 changes): h = 6: error mean +2.52, sd 4.61 (n = 39, ~6 independent); h = 7: +3.08 / 5.38 (n = 38, ~5 independent). Zero-drift RMSE 9.81 / 11.37. So the trailing drift over-predicted the fall (the fall slowed) and its 7-day error sd is 1.6× the iid sd·√7 = 3.29 c. **Used:** the 1-day sd, primary = full-sample 1.242 c; sensitivities 0.965 (within-regime) and 2.035 (= 5.38/√7, out-of-sample). Chosen from the history before any quote was compared.
- **Day of week** (print weekday, ~8 each): raw ANOVA p = 0.17; after removing a centred 15-day mean p = 0.009 (permutation 0.011), 21-day detrend p = 0.012, December only p = 0.30, split-half correlation of the seven weekday means +0.14 (same sign on 4 of 7). Not stable enough to use: one regime, several weekday tests run (section 5), and the seven remaining prints cover every weekday once so the detrended weekday means sum to +0.14 c over the 12-31 level (+0.37 c to the 12-28 print). Hypothesis only (Monday's fall smaller than trend by ~0.9 c).

**Up-tail caveat.** The sample has no rise of any size, so P(MAXM ≥ 3.55) and every far-tail rung is not estimable here; the weekly AAA figures in the 12-24 note (+27/+35/+28 c weeks in March) show that a different regime exists but were selected to find rises and are not used.

## 2. Latest frame (12-25 11:07Z) vs the model (section 2)

Start: last print in `settle_values.json` = **12-24 3.3541** (settle ts 12-24 14:20Z), 7 prints to come (12-25 .. 12-31). **D-26 is not in the frames yet** (listed ~13:10Z; the newest D event is D-25, closed 04:59Z, not yet settled), so the weekly and month ladders are the market's only read of 12-25..12-31, and the D-25 closing ladder (crossing 3.3477, 28 min before close) is used only in a sensitivity (6 prints left, start from a ladder-derived level, not a print). Drifts (c/day): zero; W-28 ladder-implied **−0.418** ((3.3374 − 3.3541)/4); trailing-14 **−0.792**. Month ladder crossing 3.3283 (0.91c below the W-28 crossing). Dec min so far 3.3403 (12-21), Dec max so far 3.5025 (12-03), so every open MINM strike (≤ 3.30) and MAXM strike (≥ 3.55) depends only on future prints. MC vs the analytic normal for P(final > K): max difference 0.0019.

Model P in cents at the primary sd (1.242) for zero / W-implied / trailing-14; "9-range" = min..max over 3 drifts × 3 sds; mid only for two-sided books; sizes in contracts.

| rung | bid / ask | mid | zero | W | tr14 | 9-range | W-drift @ sd 0.97 / 1.24 / 2.03 | mark |
|---|---|---|---|---|---|---|---|---|
| M 3.26 | 0.98 / none | | 99.8 | 97.6 | 88.2 | 76.5..100 | 99.4 / 97.6 / 88.7 | none |
| M 3.28 | 0.94 / 0.95 | 94.5 | 98.8 | 91.5 | 71.5 | 63.6..99.8 | 96.1 / 91.5 / 79.9 | none |
| M 3.30 | 0.83 / 0.84 | 83.5 | 95.1 | 77.6 | 48.4 | 47.9..98.4 | 83.6 / 77.6 / 67.9 | none |
| M 3.32 | 0.62 / 0.63 | 62.5 | 85.1 | 55.9 | 25.7 | 20.0..91.0 | 57.5 / 55.9 / 53.6 | none |
| M 3.34 | 0.31 / 0.34 | 32.5 | 66.7 | 32.1 | 10.3 | 5.3..71.0 | 27.5 / 32.1 / 38.9 | none |
| M 3.36 | 0.11 / 0.14 | 12.5 | 42.9 | 14.1 | 3.1 | 0.8..45.6 | 8.3 / 14.1 / 25.6 | none |
| M 3.38 | 0.06 / 0.07 | 6.5 | 21.4 | 4.7 | 0.7 | 0.1..31.4 | 1.5 / 4.7 / 15.1 | none |
| M 3.40 | 0.01 / 0.02 | 1.5 | 8.1 | 1.1 | 0.1 | 0.0..19.5 | 0.2 / 1.1 / 8.1 | none |
| M 3.50 | none / 0.01 | | 0.0 | 0.0 | 0.0 | 0.0..0.3 | | none |
| MINM 3.30 | 0.20 (311) / 0.23 (10) | 21.5 | 6.6 | 26.0 | 55.5 | 2.1..58.8 | 18.4 / 26.0 / 40.6 | none |
| MINM 3.25 | none / 0.01 | | 0.1 | 1.2 | 7.2 | 0.0..20.7 | | none |
| MINM 3.20, 3.15, 2.85, 2.80 | none / 0.01-0.02 | | 0.0 | 0.0 | 0.0-0.1 | 0.0..3.6 | | none |
| MAXM 3.55 | 0.01 (1761) / 0.03 (13991) | 2.0 | 0.0 | 0.0 | 0.0 | 0.0..0.0 | 0.0 | **BUY-NO +0.9c (tail artefact)** |
| MAXM 3.60, 3.65, 3.70, 4.10 | none / 0.01-0.02 | | 0.0 | 0.0 | 0.0 | 0.0..0.0 | | none |

(M 2.50 is 100 in all cells against bid 0.99 / no ask; the 12 rungs without a two-sided book can be bought only on one side.) Fees used: ceil_to_cent(0.07·q·p(1−p)) per contract at q = 100, and the 1c-per-contract minimum at q = 1: e.g. M 3.32 ask 1.64 | 2.00 c, MINM 3.30 ask 1.24 | 2.00 c. The M 3.30..3.38 near-money gaps at the W drift (−5.9 to −0.4 c at sd 1.24) are inside the model's own sd uncertainty (column "W-drift @ sd"), so they do not reach a mark even in isolation; the "mark" definition used the 3-drift range as requested.

**MINM 3.30 ladder-only bound** (no model): P(min ≤ 3.30) ≥ P(final ≤ 3.30) = 1 − M(3.30) = 16.5 c (16.0..17.0 from the bid/ask), and ≲ 2× that (33 c, driftless reflection) — the quote 20 / 23 is inside the bound and 4-7c above the floor. Consistent with 12-25's earlier note (0.14-0.18 at the W drift).

**Marks counted:** 21 rungs; 252 model cells (21 × (3 primary + 6 extra sd combos + 3 D-25-start)).

## 3. Leave-one-out fit of the month ladder (section 3)

Probit-linear fit P(above K) = 1 − Φ((K − c)/s), OLS on two-sided rungs with mid in [0.03, 0.97] (latest frame: 3.28, 3.30, 3.32, 3.34, 3.36, 3.38), drop one, fit, score the dropped rung.
- In-sample: centre 3.3288, scale 3.083 c; residuals −0.16, −0.98, −1.22, **+3.36, +3.10**, −1.65 (RMS 2.09 c): a normal does not fit this ladder to better than ~2-3 c.
- LOO errors (pred − mid, c): 3.28 −0.34, 3.30 −1.40, 3.32 −1.50, **3.34 +4.12, 3.36 +4.54**, 3.38 −3.06; mean abs 2.49 c; prediction inside the bid/ask on 1 of 6. Net executable edge after the fee: BUY-YES 3.34 +1.04, 3.36 +2.19, BUY-NO 3.38 +2.16 c (all others negative).
- **Across the 38 frames with ≥ 5 eligible rungs (12-24 16:15Z .. 12-25 11:07Z; 241 LOO fits):** the error pattern is the same sign in every rung throughout: mean error 3.28 +0.58, 3.30 −1.62, 3.32 −1.45, 3.34 +2.23, 3.36 +2.34, 3.38 −1.55 c, i.e. a persistent shape misfit of a two-parameter normal (the 3.34/3.36 rungs trade ~2-3c below it), not a transient error. The "net executable edge > 0" share of frames is 0.42 (3.34 YES), 0.45 (3.36 YES), 0.58 (3.38 NO) — highly autocorrelated frames of one expiry, and its size (2-4 c) equals the in-sample misfit. It says the ladder is not normal; it does not say which rung is wrong. Resolved by one print.

## 4. Model vs ladder over time (section 4)

23 six-hourly frames (12-19 23:36Z .. 12-25 06:01Z), last print known at the frame by the engine's settle timestamp (no look-ahead; the print is ~one day staler than the market's between ~05Z and ~14Z each day), primary sd, 40,000 paths. 267 model-vs-mid cells.
- The M-minus-W-28 crossing gap was ≈ 0 (−0.08 .. +0.60 c) from 12-21 18Z to 12-24 12Z (the ladders implied no further fall from 12-28 to 12-31) and became **−1.05, −0.55, −0.66 c** in the last three frames: the month ladder now prices ~−0.3 c/day more fall between 12-28 and 12-31. Same-path, 3-day-apart ladders; a 0.9 c gap is within the W-28 ladder's own rung spacing.
- Model − mid averaged over the core rungs (frames with ≥ 3 core rungs): zero drift +0.31 c (mean |.| 7.11 over 19 frames), W-implied −3.27 c (11 frames), trailing-14 −26.67 c (19 frames). The W-implied drift is the only rule that stays within a few cents of the ladder (by construction: it is derived from the weekly ladder).
- MINM 3.30 quote (bid/ask) vs model zero / W / tr14: 12-24 18:17Z 0.31/0.33 vs 0.066 / 0.380 / 0.558; 12-25 06:01Z 0.20/0.27 vs 0.066 / 0.267 / 0.558. At the W drift the quote sat 6-14 c below the model on 12-24 and has since converged to within the spread.

## 5. What was looked at (no best-of-many)

21 rungs (10 M, 6 MINM, 5 MAXM); 252 model cells in section 2 (3 marks definitions applied to them: 1 hit); 241 distinct LOO fits (+6 repeated for the latest frame); 267 cells in section 4 over 23 frames; section 1 is descriptive; hypothesis tests run: Welch, Levene, four weekday ANOVAs (raw, 15-day and 21-day detrend, December only), one permutation test, one split-half correlation. One expiry.

## 6. Limits

- One falling regime (10-27..12-24): the mean drift, the up-tail and the sd's persistence beyond ~58 days are untested. The sd choice moves the near-money P by up to 16 c at the ladder-implied drift (3.30: 83.6 / 77.6 / 67.9).
- Series quality: 9 fixture rows (±1c) and 1 non-ladder page figure inside the sample; 12-19 .. 12-24 are exact. The 12-25 print exists in the world but not in `settle_values.json`; the model starts from 12-24 as asked.
- The marks use the taker fee and the touch at 100 contracts; MINM 3.30 ask size is 10, MAXM 3.55 bid size 1761.
- Another session was writing to the same scratch directory while I worked (a scratch run file was overwritten by foreign output); no repo file was affected and the final output was produced and re-run directly from the script.
