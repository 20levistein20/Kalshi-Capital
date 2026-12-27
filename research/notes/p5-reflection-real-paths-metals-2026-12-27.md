# P5: is the reflection touch probability calibrated on real hourly metals perp paths? (2026-12-27)

Script `p5-reflection-real-paths-metals-2026-12-27.py`, output `.out.txt` (real run, deterministic, 1 s). Data: `engine.panel.perp_candles('data')` (archive + cache), hourly candles, ts = period end.

## Question
When the reflection model (driftless, `p = 2(1-Phi(|ln(B/S)|/sigma_H))`, trailing realised vol) says p, how often did the hourly high (upper barrier) or low (lower barrier) touch within the horizon? Sign and size of the miscalibration = sign and size of P5's touch-rung edge.

## Design, as pre-registered (written into the script docstring before any result was read; not changed)
- Series: gold, silver, copper, platinum, palladium, aluminum; use those with >= 60 days. **Used:** GOLD 2026-09-10..12-26 (106.4 d), SILVER same (106.4 d), PLATINUM 09-23..12-25 (93.3 d), PALLADIUM 09-27..12-25 (89.0 d). **Excluded (28.7 d):** COPPER, ALUMINUM (11-26..12-24).
- t = every hour end with a candle; S = close at t; sigma_hat = sd of hourly log returns over the 336 calendar hours ending at t, non-flat bars only, previous bar exactly 1 h earlier (>= 100 returns required). Variant A: sigma_H = sigma_hat*sqrt(H) (calendar). Variant B: sigma_hat*sqrt(H*f), f = non-flat bars / 336. Both reported, neither chosen.
- H = 24, 72, 168, 336 h; d = ln(B/S)/(sigma_hat*sqrt(H)) in +-0.5, 1, 1.5, 2; touch = any hourly high (low) of a candle ending in (t, t+H] beyond B. Under A, p is a function of |d| only: 0.617, 0.317, 0.134, 0.046.
- Samples: (a) all t, overlapping, point estimate only; (b) non-overlapping (every H hours, each of the H phases, averaged), n_eff = windows per phase. 95% interval = union of a calendar-block bootstrap of (a) (168 h blocks, 336 h for H=336, 2000 resamples, seed 20261227) and a Wilson interval on (b) with n = n_eff. Halves = first/second half of each series' prediction span. Pooled by model-p bucket per H.
- Lead = interval excludes 0 in both halves (same sign) AND full-sample n_eff >= 15. Everything else: not told apart from the model.
- Pipeline self-test (simulated driftless 5-minute Brownian path, same code): diff within -0.07..+0.01 of 0 (the -0.07 is an H=168 cell with 12 windows), every interval contains 0 (top of `.out.txt`). The code is not the source of the miscalibrations below.

## Data
Gold/silver trade through weekends (17-18 missing hours in 2555, 0.2-0.3% flat bars, f = 0.99). Platinum/palladium have a ~49-50 h weekly gap plus ~2 h daily gaps (30% of hours missing, f = 0.70), so Variant A and B differ only there. No OHLC inconsistencies, no zero-volume bars, no duplicate or off-hour timestamps; max 1 h move 2.2-4.1%.
**All four series fell over the sample**: gold -16.5%, silver -33.8%, platinum -20.7%, palladium -25.1% (first/second half: gold -2.7/-12.0, silver -15.5/-20.1, platinum -9.4/-5.2, palladium -17.4/-1.1%). Mean forward return z = -0.16 sigma (H=24) to -0.9 sigma (H=336).

## Results
Primary cells (series x H x d x variant) = 256; 128 have n_eff >= 15 (H=24 and H=72 for all four series; H=168/336 never, n_eff 3-12). Per-series tables are in the output; summary:

**1. Side asymmetry, the biggest effect, is the sample's downtrend.** Mean (obs - p) over cells: upper barriers -0.096 (A) / -0.064 (B); lower barriers +0.132 (A) / +0.163 (B). Of the 44 cells whose full-sample interval excludes 0 (A 18, B 26), all 44 carry the drift sign: 37 are lower barriers with obs > p (A 13, B 24) and 7 upper barriers with obs < p (A 5, B 2). That is a regime (a falling market), not a stable model bias: the sign of this "edge" flips when the trend does, and "both halves" is no independent confirmation, since both halves fell.

**2. Pooled calibration, Variant A (all series, all d; n overlaps heavily, read the interval):**

| H | p bucket | mean p | obs | diff [95%] |
|---|---|---|---|---|
| 24 | 0-0.1 | 0.046 | 0.087 | +0.042 [+0.013,+0.078] * |
| 24 | 0.1-0.3 | 0.134 | 0.166 | +0.033 [-0.005,+0.075] |
| 24 | 0.3-0.5 | 0.317 | 0.302 | -0.015 [-0.051,+0.025] |
| 24 | 0.5-0.7 | 0.617 | 0.546 | -0.071 [-0.112,-0.031] * |
| 72 | 0-0.1 / .1-.3 / .3-.5 / .5-.7 | .046/.134/.317/.617 | .087/.172/.336/.596 | +.041 / +.038 / +.019 / -.021, all intervals contain 0 |
| 168 | same | same | .083/.184/.344/.634 | +.038 / +.051 / +.026 / +.017, all contain 0 |
| 336 | same | same | .117/.198/.368/.627 | +.071 / +.064 / +.051 / +.010, all contain 0 |

The 0.7-1 bucket is empty (max p = 0.617). Variant B pooled (full table in output): H=24 buckets +0.057 *, +0.047 *, +0.005, -0.045 *; H=72 first bucket +0.058 *; H=168 first bucket +0.058 *; the rest contain 0. B has more significant cells because it lowers p for platinum/palladium while their realised ratio is ~1.2 (below).

**3. Shape at H=24 (the only horizon with enough windows):** the realised curve is flatter than the model: far barriers (p 0.05) touch ~2x as often (8.7% vs 4.6%), near barriers (p 0.62) touch less (54.6% vs 61.7%). That is a fat-tail / vol-of-vol signature (excess kurtosis of the 24 h z: gold 1.8, silver 1.3, palladium 2.0, platinum 0.6) rather than a vol-level error. Post-hoc two-sided average (up and down touch averaged, which cancels first-order drift; not pre-registered, not lead-eligible): |d|=2, H=24 diff gold +0.064 [+0.015,+0.144], silver +0.052 [+0.006,+0.130], platinum +0.014, palladium +0.016 (A); |d|=0.5 H=24 diff -0.086, -0.057, -0.073, -0.070 (all contain 0). Averaged over the 16 series x |d| cells, two-sided diff by H: A -0.007, +0.011, +0.024, +0.045 for H = 24, 72, 168, 336; B +0.024, +0.043, +0.055, +0.076, rising with H and with no full-sample two-sided interval excludes 0 beyond H=24 (the four that do are H=24).

**4. Vol forecast vs path shape (RMS of realised/trailing z, block-bootstrap CI always contains 1 for A):** gold 1.07 [0.87,1.28] at H=24, 1.14 at 72, silver 1.09 [0.91,1.27], 1.13; platinum 1.02, 1.06; palladium 0.99, 0.92. The sd of z (drift removed) is 0.96-1.10 for gold/silver at every H and 0.83-1.03 for platinum/palladium (A): the trailing-vol level is about right in A; the RMS excess at long H is drift. **Variant B understates Pt/Pd vol by ~20% (RMS 1.10-1.27; weekend gaps carry variance that hourly returns omit)**, so A is the better-behaved scaling on those two; both are shown, neither was selected.

## Leads and counts
- **Tried:** 256 primary cells + 512 half views + 32 non-empty pooled cells = **800 interval computations (288 primary tests)**; plus 384 post-hoc (two-sided) computations = 1184 total.
- **Leads flagged by the rule: 5**, all lower barriers at d = -2: gold H=24 (A and B: obs 0.151 vs 0.046, +0.105 [+0.046,+0.193]), gold H=72 (A and B: obs 0.177, +0.132 [+0.035,+0.302]), platinum H=24 (B only: obs 0.085 vs 0.017, +0.068 [+0.019,+0.171]). Treat as **drift-confounded, not as edge**: the same cells on the upper side are negative or null, and the two-sided gold |d|=2 effect is significant in the first half only. Everything else: not told apart from the model.

## Caveats
- ~3.5 months of one falling regime; 4 series, two correlated pairs (gold/silver, platinum/palladium), so pooled n_eff (upper bound 579 at H=24) overstates independence. H=168/336 have 3-12 windows per series and cannot detect anything.
- Hourly highs/lows vs a one-minute touch: **not measurable** here (no sub-hourly OHLC archive; the 2-minute perp tape spans ~25 hours). If the contract resolves on a finer print than the candle's extremes, observed touch rates are understated, i.e. true model-too-low gaps are larger.
- sigma_hat from hourly closes, 14 days; the window is not tuned. Copper and aluminum excluded (28.7 d); platinum/palladium H=336 has 3 windows.
- Archive lag: gold/silver end 2026-12-26 01:00 and the others 12-25 22:00 although the run was ~12-27 01:00 UTC; the last day is not in.

## What would falsify
A lead needs: the same-sign miscalibration at d=+2 and d=-2 on the same series (drift cancelled), in a sample that includes a rising stretch, with n_eff >= 15 at H=72+. If the lower-minus-upper split flips in an up-trending sample while the two-sided tail excess (~+0.04 at |d| >= 1.5, H=24) stays, the fat-tail correction is real; if the two-sided excess falls to 0, it was drift. Re-run when copper/aluminum pass 60 days and after a rally.
