# P7 copper ladders: does the implied vol fall with time to close, and is a fixed 0.26 fair rich on OTM YES rungs near the close? (Quant P7, 2026-12-25)

Answers desk request #2 of 2026-12-24 (`pods/P7/desk/2026-12-24.md`). No edge claimed, nothing seated, `pods/` untouched.
Code `research/notes/code/p7_ladder_vol_horizon.py`, output `research/notes/code/p7_ladder_vol_horizon.out.txt` (deterministic, checked with PYTHONHASHSEED 1, 2, 3, 7), new outcome inputs `research/notes/code/p7_ladder_vol_horizon_inputs.json`. Every number below is copied from that output.
The script's header holds the protocol (windows, filters, model list, grids), written before the full run. Two additions were made after a first run: the centre-matched control (3g) and the placebo columns in 4b, both because the first run showed the sample's one-sided drift. All variants that were run are printed.

## 5-line conclusion

1. **The ladder-implied vol does fall toward the close, and it tracks a horizon-matched realised vol, not the 7-day one.** Ladder fit vol (A, median over frames): 0.268 (>12 h), 0.272 (6-12 h), 0.227 (3-6 h), 0.177 (1.5-3 h); per-rung implied vol (B-all) 0.134 in the last 1.5 h (8 frames, 4 settles). Implied over trailing RV with window = time to close: median 0.85-1.27 in every bucket; implied over 7-day RV: 1.02 at >12 h, 0.70 at 1.5-3 h, 0.61 at <1.5 h. Within the last 23 h the vol falls in 3 of 4 settles (A), 2 of 4 (wings only), and the 12-24 pair alone is flat (Spearman -0.13), so "falls" is a bucket-median fact over 4 settles, not a per-expiry law.
2. **A fixed 0.26 is not rich on OTM YES rungs in the last hours on this sample, it is the opposite.** Mean (0.26 fair - outcome) on rungs above the perp: -0.155 (<1.5 h, 7 rung-frames, 3 settles), -0.103 (1.5-3 h, 18, 4), -0.154 (3-6 h, 45, 4); the ladder mid is lower still (-0.263, -0.164, -0.190). The 12-24 forecast of "10-20c rich" held for that one close (T5.52 and W T5.53 settled NO) and failed on D21-D23, where OTM strikes were reached. The realised move to close was at least as large as 0.26 implies in the last 6 h (mean z^2 0.68 / 0.75 / 1.02 for <1.5 / 1.5-3 / 3-6 h) and much smaller at >12 h (0.28), so 0.26 is too high only for long horizons.
3. **Horizon-conditional vol beats the ladder, but not by a margin 4 settles can certify.** Leave-one-settle-out, log loss / Brier, mean of 4 settles: ladder mid 0.3734 / 0.1162, fixed 0.26 0.3606 / 0.1148, F1 (RV over a window = time to close) 0.3446 / 0.1108, F3 (7-day RV, m2 style) 0.3703 / 0.1176. F1 - 0.26: -0.0160 / -0.0040, better in 3 of 4 settles, paired t -0.79 (p 0.24), worse on D23 (+0.0376 / +0.0093). F1 - mid: -0.0287 / -0.0054, better in 4 of 4, but -0.0128 of that is the ref-centred 0.26 fair against the mid (ladder centred about 0.2 c below the perp ref, settles mostly above), not vol. Centre-matched (every model centred on the ladder's own fitted centre): F1c - ladder fit vol -0.0250 log loss (4 of 4 settles; D21-D23 alone -0.0463, -0.0250, -0.0154) and -0.0041 Brier (3 of 4); nominal t -3.30, p 0.023 on 3 degrees of freedom, which I do not trust. The leave-one-out scale calibration F1* is worse than F1 (0.3807 vs 0.3446): the D23 fold picks s = 0.6.
4. **No taker edge after the half-spread and the exact fee in any bucket or class.** Buy NO on OTM-YES rungs at q = 100 nets -0.277 (<1.5 h), -0.182, -0.211, -0.103, -0.220 per contract (positive in 0-2 of 3-4 settles); buy YES nets +0.05 to +0.25 on every class, but the no-signal placebo (take every scored rung) nets +0.11 to +0.19, so that is drift (every settle finished above most strikes: YES share 0.62, 0.74, 0.85, 0.83), not a signal. Model-signalled F1 entries are not distinguishable from the placebo (4b). Mean half-spread 0.9-1.6 c, fee at q = 100 0.3-1.75 c per contract.
5. **The sample cannot decide.** n_eff is 4 (5 expiries; KXCOPPERD-26DEC2413 and KXCOPPERW-26DEC2413 settle on the same candle), the best exact sign test is p = 0.0625, the near-close cells hold 3-7 OTM rung-frames from 2-4 settles, and the hypothesis was raised after seeing the 12-24 ladders. Needed: at least 8 settles for the centre-matched vol comparison (4 more; Mon-Thu closes 12-28 to 12-31 if the D ladders list as they did 12-21 to 12-24, the copper perp reopens 12-27 23:00Z; last on 2026-12-31) and about 40 for "F1 beats a fixed 0.26" (37 more, about 2027-03-03 at one settle per Mon-Thu; sd across 4 settles is itself uncertain, so treat as order of magnitude).

## 1. The expiries (counted from the snapshots, results from settled.json plus public get_market)

| expiry | close | rung history (all frames / kept frames, h) | rungs | settle result (highest YES, lowest NO strike) | frames | dropped: perp closed | dropped: Thu freeze | kept |
|---|---|---|---|---|---|---|---|---|
| KXCOPPERD-26DEC2117 | 12-21 22:00Z | 46.4 / 23.0 | 13 | YES <= 5.48, NO >= 5.50 | 91 | 46 | 0 | 45 |
| KXCOPPERD-26DEC2217 | 12-22 22:00Z | 30.4 / 30.4 | 15 | YES <= 5.46, NO >= 5.48 | 60 | 0 | 0 | 60 |
| KXCOPPERD-26DEC2317 | 12-23 22:00Z | 35.4 / 35.4 | 16 | YES <= 5.50, NO >= 5.52 | 70 | 0 | 0 | 70 |
| KXCOPPERW-26DEC2413 | 12-24 18:45Z | 115.1 / 91.8 | 11 | YES <= 5.50, NO >= 5.53 | 225 | 46 | 5 | 174 |
| KXCOPPERD-26DEC2413 | 12-24 18:45Z | 29.6 / 29.6 | 14 | YES <= 5.50, NO >= 5.52 | 58 | 0 | 5 | 53 |

All five have at least 6 h of history, so the desk's "4" is 4 independent settles, not 4 expiries. Only W T5.35-5.44, D21 T5.42-5.48 and D22 T5.42-5.46 were in `settled.json`; the other rungs come from public `get_market` results (earlier inputs file, plus six fetched 2026-12-25T03:30Z for 12-24: D T5.50 YES, T5.52 NO; W T5.47 YES, T5.50 YES, T5.53 NO, T5.56 NO) and strike monotonicity; no rung is left without an outcome. 12-24 settled R in {5.51, 5.52} (D NO at 5.52, W YES at 5.50). The connector returns results only, so S is known as a bracket (mid-points: D21 5.495, D22 5.475, D23 5.515, 12-24 5.515).

Frames dropped from every estimate: 504 raw frame-events (225 distinct snapshots with a ladder still open); 92 frame-events (46 snapshots) with a closed perp (the Sunday 12-20 pre-open frames of D21 and W), 10 (5 snapshots) in the Thursday 07:55-10:10Z freeze; 402 kept. The realised-vol estimators also drop any step overlapping the freeze, a closed bar, or a gap.

## 2. Implied vs realised vol by time to close (kept frames; median over frames; n frames / settles)

IV A = least-squares fit of centre and vol to rung mids (>= 3 rungs, spread <= 5c, mid 0.04-0.96, both sides >= 1 contract). IV B = per-rung implied vol with centre = ref (all rungs; wings = OTM YES, mid <= 0.40). RV = annualised RMS of steps, data up to the frame only.

| bucket | frames | IV A | IV B-all | IV B-wing | RV 1.5h bars | RV 3h bars | RV 24h bars | RV 24h candles | RV 7d candles |
|---|---|---|---|---|---|---|---|---|---|
| <1.5h | 15 | n/a (0/0) | 0.134 (8/4) | 0.134 (3/2) | 0.138 | 0.141 | 0.213 | 0.225 | 0.230 |
| 1.5-3h | 13 | 0.177 (6/3) | 0.180 (13/4) | 0.165 (7/4) | 0.143 | 0.178 | 0.220 | 0.238 | 0.231 |
| 3-6h | 30 | 0.227 (22/4) | 0.231 (30/4) | 0.217 (23/4) | 0.224 | 0.241 | 0.223 | 0.235 | 0.229 |
| 6-12h | 50 | 0.272 (43/4) | 0.278 (50/4) | 0.262 (40/4) | 0.175 | 0.200 | 0.213 | 0.225 | 0.230 |
| >12h | 294 | 0.268 (226/4) | 0.268 (275/4) | 0.262 (157/4) | 0.179 | 0.213 | 0.212 | 0.228 | 0.260 |

RV cells: 13-15 frames with a value at <3 h, 30 at 3-6 h, 42-50 at 6-12 h, 248-294 at >12 h (3 settles for the 24 h windows at >12 h, 4 otherwise; counts per cell are in the output). Tape 10-min RV exists only for the last 24 h, i.e. the 12-24 pair: 1.5 h 0.139 (<1.5h, 6 frames), 0.209 (1.5-3h, 4), 0.310 (3-6h, 12), 3 h 0.185 / 0.281 / 0.274: one settle, a cross-check only (the 10-min steps are not available for D21-D23, see below).

Implied over realised (median of frame ratios; frames / settles):

| bucket | IV A / RV(window=T) | IV A / RV 7d | IV B-all / RV(T) | IV B-all / RV 7d | IV B-wing / RV(T) |
|---|---|---|---|---|---|
| <1.5h | n/a | n/a | 1.069 (8/4) | 0.607 | 1.016 (3/2) |
| 1.5-3h | 0.998 (6/3) | 0.700 | 1.176 (13/4) | 0.713 | 1.115 (7/4) |
| 3-6h | 0.924 (21/4) | 0.916 | 0.933 (28/4) | 0.955 | 0.848 (22/4) |
| 6-12h | 1.265 (39/4) | 1.053 | 1.259 (46/4) | 1.103 | 1.159 (37/4) |
| >12h | 1.207 (144/3) | 1.024 | 1.232 (187/4) | 1.011 | 1.156 (124/4) |

Per-settle medians (the independent unit), A / B-wing: D21 0.177 / 0.183 at 1.5-3h (1 frame), 0.215 / 0.219 at 3-6h, 0.264 / 0.244 at 6-12h; D22 0.183 / 0.187, 0.223 / 0.232, 0.256 / 0.253, wing 0.125 in <1.5h (2 frames); D23 0.160 / 0.145, 0.197 / 0.185, 0.309 / 0.270; 12-24 pair: A none in the last 3 h, 0.279 / 0.226 at 3-6h, 0.285 / 0.280 at 6-12h, wing 0.146-0.152 in the last 3 h (1 frame each). The fit needs 3 rungs inside 0.04-0.96, which near the close leaves 0 frames (A, <1.5h) and 6 frames (1.5-3h): the "falls toward the close" claim rests on 8 + 13 B-all frames inside 3 h.

Within-settle Spearman(T, vol) over frames with T <= 23 h (positive = falls toward close): A 0.254, 0.724, 0.349, -0.129; B-wing -0.038, 0.681, 0.402, -0.016; trailing 1.5 h RV 0.476, 0.055, -0.346, 0.010. Positive in 3 of 4 (A), 2 of 4 (wings), 3 of 4 (RV 1.5 h).

Realised move to the settle (S bracket mid-point against the frame ref, bracket error up to +-0.2%, so <1.5 h is contaminated; mean z^2 equal weight per settle, 1 = vol right):

| bucket | vs ladder fit vol | vs fixed 0.26 | vs F1 horizon RV |
|---|---|---|---|
| <1.5h | n/a | 0.68 (15 fr) | 2.59 |
| 1.5-3h | 2.94 (6 fr, 3 settles) | 0.75 | 1.90 |
| 3-6h | 1.41 (22) | 1.02 | 1.27 |
| 6-12h | 0.67 (43) | 0.84 | 0.98 |
| >12h | 0.28 (226) | 0.28 | 0.43 |

The ladder's vol is too high at >6 h and a little low inside 6 h on these four paths; 0.26 is too high at >12 h. Mean ln(S/ref) still to come, per settle at 6-12 h: +0.00%, +0.61%, +1.28%, +0.04% (D21, D22, D23, 12-24); at 3-6 h: +0.24%, +0.31%, +1.05%, -0.25%. Three of four settles finished above the perp ref seen 3-12 h earlier.

## 3. Out-of-sample rung settlement (leave one settle out; 984 scored rung-frames: 77 / 171 / 201 / 535 for D21 / D22 / D23 / 12-24)

Models: MID ladder mid; F0 fixed 0.26; F0* fixed vol chosen on the other settles (grid 0.10-0.40); F1 trailing RV over a window = max(1.5 h, time to close); F1* F1 times a scale chosen on the other settles (grid 0.5-2.0); F2 window = 2 x time to close; F3 7-day RV. Centre = perp ref, strike + 0.005, probabilities clipped to [0.01, 0.99].

| held-out settle | MID | F0 0.26 | F0* | F1 | F1* | F2 | F3 7d |
|---|---|---|---|---|---|---|---|
| D21 | 0.0693 / 0.2499 | 0.0760 / 0.2673 | 0.0696 / 0.2417 | 0.0640 / 0.2150 | 0.0640 / 0.2150 | 0.0679 / 0.2304 | 0.0828 / 0.2934 |
| D22 | 0.0977 / 0.3213 | 0.1004 / 0.3270 | 0.0962 / 0.3094 | 0.0888 / 0.2868 | 0.0888 / 0.2868 | 0.0935 / 0.3002 | 0.1026 / 0.3361 |
| D23 | 0.1800 / 0.5451 | 0.1686 / 0.4850 | 0.2001 / 0.6360 | 0.1779 / 0.5226 | 0.2053 / 0.6669 | 0.1722 / 0.4928 | 0.1739 / 0.5028 |
| 12-24 pair | 0.1180 / 0.3770 | 0.1144 / 0.3629 | 0.1102 / 0.3430 | 0.1125 / 0.3540 | 0.1125 / 0.3540 | 0.1126 / 0.3537 | 0.1110 / 0.3488 |
| mean of 4 (Brier / log loss) | 0.1162 / 0.3734 | 0.1148 / 0.3606 | 0.1190 / 0.3825 | **0.1108 / 0.3446** | 0.1177 / 0.3807 | 0.1115 / 0.3443 | 0.1176 / 0.3703 |

Calibrations picked with the settle held out: F0* 0.22, 0.22, 0.14, 0.20 (unstable); F1* scale 1.0, 1.0, 0.6, 1.0. A per-expiry 5-fold variant (3c in the output; the 12-24 D and W each see the other's settle, so leaky) gives the same ordering (mean log loss F1 0.3332, F2 0.3330, F0 0.3489, MID 0.3614).

By bucket (Brier / log loss, rung-frames pooled over the folds, equal weight per settle): the horizon vol F1 has the lower Brier than 0.26 in all five buckets (<1.5 h 0.0907 vs 0.1102; 1.5-3 h 0.1449 vs 0.1551; 3-6 h 0.1229 vs 0.1235; 6-12 h 0.0973 vs 0.1024; >12 h 0.1113 vs 0.1151) on 18 / 35 / 103 / 200 / 628 rung-frames (4 / 4 / 4 / 4 / 3 settles). Log loss is mixed (F1 worse than 0.26 at 1.5-3 h: 0.4963 vs 0.4864). Differences are small against the spread between settles.

Paired by settle (negative = row model better; Brier, log loss):

| pair | D21 | D22 | D23 | 12-24 | mean | settles better |
|---|---|---|---|---|---|---|
| F1 - F0 | -0.0120 / -0.0523 | -0.0116 / -0.0402 | +0.0093 / +0.0376 | -0.0019 / -0.0089 | -0.0040 / -0.0160 | 3 of 4 |
| F1 - MID | -0.0053 / -0.0349 | -0.0089 / -0.0346 | -0.0021 / -0.0225 | -0.0055 / -0.0230 | -0.0054 / -0.0287 | 4 of 4 |
| F0 - MID | +0.0067 / +0.0174 | +0.0027 / +0.0056 | -0.0114 / -0.0601 | -0.0036 / -0.0141 | -0.0014 / -0.0128 | 2 of 4 |
| F3 - F0 (7-day, m2 style) | +0.0068 / +0.0261 | +0.0022 / +0.0091 | +0.0054 / +0.0178 | -0.0033 / -0.0141 | +0.0028 / +0.0097 | 1 of 4 |
| F1* - F1 (LOO scale) | 0 | 0 | +0.0274 / +0.1443 | 0 | worse | 0 of 4 |

Centre-matched control (853 rung-frames with an A fit; FIT = the ladder's own fitted vol, all models on the fitted centre; Brier / log loss, mean of 4 settles): FIT 0.1201 / 0.3844; 0.26 0.1198 / 0.3746; F1c 0.1160 / 0.3594; F2c 0.1171 / 0.3605; F3c 7-day 0.1235 / 0.3871. F1c - FIT per settle (Brier / log loss): -0.0121 / -0.0463, -0.0077 / -0.0250, +0.0061 / -0.0154, -0.0025 / -0.0132. By bucket the control has 0 rung-frames at <1.5 h and 22 (3 settles) at 1.5-3 h, so it says nothing about the last 3 hours.

The 7-day vol (LADDERFAIR-714 m2 style) is the worst model in the centre-matched control (log loss 0.3871 vs 0.3844 for the ladder's own vol) and loses to 0.26 in 3 of 4 settles in the main table. That is consistent with the earlier descriptive check (7-day RV overstating next-day vol by 25%), and with the ladders pricing a shorter horizon.

## 4. Taker edge after the half-spread and the exact fee (q = 100 per order; fee ceil(0.07 q p (1-p)) to the cent; no maker fills)

| bucket | class | rung-frames / settles | half-spread | net buy NO | net buy YES | pooled net at q = 1 (NO / YES) |
|---|---|---|---|---|---|---|
| <1.5h | OTM-YES | 7 / 3 | 0.009 | -0.277 (2 of 3 settles +) | +0.247 (1 of 3) | -0.081 / +0.041 |
| <1.5h | ITM-YES | 11 / 4 | 0.016 | -0.135 (0 of 4) | +0.088 (4 of 4) | -0.136 / +0.081 |
| 1.5-3h | OTM-YES | 18 / 4 | 0.011 | -0.182 (2 of 4) | +0.145 (2 of 4) | -0.268 / +0.218 |
| 1.5-3h | ITM-YES | 17 / 4 | 0.009 | -0.227 (0 of 4) | +0.188 (4 of 4) | -0.234 / +0.185 |
| 3-6h | OTM-YES | 45 / 4 | 0.013 | -0.211 (1 of 4) | +0.167 (3 of 4) | -0.169 / +0.114 |
| 3-6h | ITM-YES | 58 / 4 | 0.010 | -0.123 (1 of 4) | +0.085 (3 of 4) | -0.110 / +0.061 |
| 6-12h | OTM-YES | 81 / 4 | 0.014 | -0.103 (2 of 4) | +0.053 (2 of 4) | -0.176 / +0.116 |
| 6-12h | ITM-YES | 119 / 4 | 0.012 | -0.182 (0 of 4) | +0.142 (4 of 4) | -0.189 / +0.138 |
| >12h | OTM-YES | 200 / 3 | 0.014 | -0.220 (0 of 3) | +0.166 (2 of 3) | -0.285 / +0.219 |
| >12h | ITM-YES | 428 / 3 | 0.013 | -0.225 (0 of 3) | +0.179 (3 of 3) | -0.234 / +0.179 |

The ITM buy-YES column is positive in 4 of 4 settles because the four closes finished above those strikes more often than the market priced (mean market mid minus outcome is -0.06 to -0.25), which is the sample's one-sidedness, not a mispricing a model located. Model-signalled entries (4b of the output) against the placebo, all scored rungs, buy YES, net per contract: placebo +0.114 / +0.188 / +0.109 / +0.120 / +0.180 by bucket (<1.5 h to >12 h); F1 at theta 0: +0.088 / +0.223 / +0.098 / +0.139 / +0.149; F0 at theta 0: +0.232 / +0.188 / +0.062 / +0.070 / +0.113. Buy NO, same buckets: placebo -0.155 / -0.227 / -0.149 / -0.165 / -0.229; F1 theta 3c +0.012 (2 rung-frames) / +0.035 (3) / -0.129 / -0.119 / -0.204; F1 theta 0 -0.013 (5) / -0.096 / -0.139 / -0.044 / -0.262. The only positive buy-NO cells rest on 2-3 rung-frames from 2-3 settles. **No bucket or class shows a taker edge distinguishable from the placebo.**

## What this does not establish, and what was not reproduced

- **n_eff 4.** Rung-frames are 30 minutes apart and share one outcome per rung; every p-value above treats settles as the unit and has 3 degrees of freedom. About 10 model contrasts were computed in this run, none corrected for multiplicity; the F1 window rule (k = 1) and F2 (k = 2) were both declared before the run, nothing was tuned on outcomes, but the idea came from the 12-24 ladders, so 12-24 is not clean out-of-sample for the hypothesis (D21-D23 alone point the same way for F1 vs MID, F1c vs FIT and F1 vs 0.26 on two of three).
- **10-minute steps are not available for D21-D23.** `perp_tape.json` holds 24 h (12-24 03:27Z onward); the matched windows for all five expiries use the 30-min bars (1.5 h = 3 steps, 3 h = 6; relative sampling error of a 3-step vol is about 40%) and the hourly candles (24 h, 7 d). The 10-min tape version covers only the 12-24 pair (6 / 4 / 12 / 10 frames in the buckets) and is a cross-check.
- **The 12-24 17:20Z pre-registration's tape vols were not reproduced exactly.** At 17:19:52Z this script gets 0.140 / 0.240 / 0.248 / 0.225 (12 h) / 0.218 (24 h) against the note's 0.115 / 0.261 / 0.295 / 0.257 / 0.226 for 1.5 / 3 / 6 / 12 / 24 h; the tape then began 24 h earlier (139 steps in the 24 h window, 68-82 now), and the resampling convention probably differs. The qualitative statement (short-window RV well under the 24 h figure) holds in both.
- **Settlement values are not in the ledger**, only rung results, so the z^2 table uses a bracket mid-point with up to +-1 c error, which dominates sigma sqrt(T) inside 1.5 h.
- **Near-close coverage is thin by construction**: the ladders keep 3 rungs inside 0.04-0.96 only until about 3 h before close, so there are 0 A fits at <1.5 h and 6 at 1.5-3 h; F1 inputs are missing for 155 of 402 kept frame-events (mostly the long W history and the pre-open frames of D21, where the trailing window reaches into the weekend closure), so the scored set over-represents the last 12 h of each expiry.
- Taker P&L uses quotes as logged at 30-minute snapshots with size >= 1 contract at the touch; depth at q = 100 is not checked, which flatters buy-side results if anything.
- Not read in full: CROSSTENOR-608/609/624 and LADDERFAIR-108 (titles and status only); this test is within-expiry vol against time to close with a leave-one-settle-out fair, not a tenor term structure, a ratio, or the by-tenor favourite-longshot table of CROSSTENOR-624, but I did not compare numbers with 624.

## What decides it, and when

| claim | settles needed in total | more | earliest date (one settle per Mon-Thu from 12-28; D listing assumed from the 12-21 to 12-24 pattern; the one Friday probe, KXCOPPERD-26DEC1817-T5.46, returned 404) |
|---|---|---|---|
| F1c beats the ladder's own vol (log loss), centre-matched | 8 (the desk's floor; the t rule alone says 4) | 4 | 2026-12-31 |
| same on Brier | 24 | 20 | 2027-02-01 |
| F1 beats fixed 0.26 (log loss / Brier) | 41 / 40 | 37 / 36 | 2027-03-03 / 2027-03-02 |
| m2-style 7-day RV beats 0.26 | not supported: the sign is the other way (+0.0097 log loss, 1 of 4 settles better); about 21 settles would be needed to confirm even that | 17 | 2027-01-26 |
| taker edge in any bucket | not estimable: no bucket shows a positive net after fee, and near-close buckets hold 3-7 rung-frames | n/a | n/a |

Needed beyond the count (my suggestion, not a desk rule): copper closes of both signs (so far 3 of 4 settles ended above the 3-12 h-earlier ref) and the near-close cells filled (for example at least 30 rung-frames from at least 8 settles in each of the two last buckets; today 18 and 35 rung-frames). The first four of these settles cannot exist before the copper perp reopens on Sun 12-27 23:00Z, so the earliest first look is the evening of 12-31 (D and W closes of 12-28 to 12-31 if listed; the W for 12-31 is not in the 12-25 02:59Z snapshot, which lists only KXCOPPERMON-26DEC3117).

## Facts worth keeping (for the desk files)

- 12-24 18:45Z copper D and W settled R in {5.51, 5.52} (D T5.50 YES, T5.52 NO; W T5.47 and T5.50 YES, T5.53 and T5.56 NO), public get_market 2026-12-25T03:30Z. The desk's earlier notes say the D24 tape ref is due "12-24 22:00Z"; KXCOPPERD-26DEC2413 and KXCOPPERW-26DEC2413 both close at 18:45Z (1:45 PM EST). Tape ref at that close (script section 7): last row 18:44:29Z ref 5.5105, range 5.5095-5.5125 over close-8min..close+2min, inside the settle bracket [5.505, 5.525). These rows leave the rolling 24 h tape from about 12-25 18:44Z, so copy them into `p7_copper_settle_refs.json` before then (that file is the desk's).
- Ladder-fit centre minus perp ref, median over 297 fits: -0.2 c (no fit at the +-1% bound), residual rms of the fit over rung mids median 0.0051, p90 0.0149.
