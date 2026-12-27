# P5: is the reflection touch probability calibrated on real ENERGY perp paths? (2026-12-27)

Script `p5-reflection-real-paths-energy-2026-12-27.py`, output `.out.txt` (deterministic; every number below is in it). Read-only study of `engine.panel.perp_candles('data')`, hourly bars, last bar 12-24 19:00Z.

## Question
When the model says p = 2(1-Phi(|ln(B/S)|/(sigma_hat sqrt(H_eff)))), how often did the hourly high (upper barrier) or low (lower barrier) touch B within H hours? Sign and size of the gap is the sign and size of P5's edge on touch rungs. **This calibrates each perp's own path only. The HH perp is not the venue's natgas (basis sd 338 bp, `p5-natgas-basis-2026-12-26.md`).**

## Design (pre-registered in the script docstring before any result; unchanged)
Prediction time t = every hour end that is a non-flat bar; S = its close. sigma_hat = sd of close-to-close log returns of non-flat bars in the 336 calendar hours to t (cut at series start, needs >= 120 returns; a reopen bar carries the gap move). **V1** scales by sqrt(H) calendar hours, **V2** by sqrt(f*H), f = non-flat share of the window; both reported. H = 24/72/168/336 h; d = ln(B/S)/(sigma_hat sqrt(H_eff)) in {+-0.5, +-1, +-1.5, +-2}, so model p is the constant 0.617 / 0.317 / 0.134 / 0.046 per |d| (the 0.7-1 bucket is empty by construction). Touch = any hourly high (low) in (t, t+H] beyond B. Overlapping times give point estimates only; the non-overlapping sample (every H hours, averaged over all H phase offsets) gives n_eff and the Wilson interval; a calendar-week bootstrap on the overlapping sample is a cross-check. Halves split at the midpoint of each (series, H) prediction range. **Lead** = interval excludes model p in both halves, same sign, full n_eff >= 15. **Closed books** appear in the archive as *missing* hours (only 3 flat bars in Brent, 2 HH, 1 WTI), so missing hours are treated as flat.

## Data actually available (spans)
WTI 1,155 bars 10-14..12-24 (71 d); Brent 632 and HH 654 bars 11-16..12-24 (38 d); RBOB and diesel 238 bars each 12-10..12-24 (14 d); **TTF 50 bars, 2.1 days: excluded**. RBOB/diesel reach n_eff 4 at H=24, under 1 at H=72, nothing at 168/336: they say almost nothing. At H=168/336 even WTI has n_eff 5.5 / 2.4. Pooled n_eff is **summed over series and overstated**: daily-return correlation WTI/RBOB/diesel 0.90-0.91, Brent 0.89-0.90 (WTI-Brent 0.65), HH about -0.1. Crude and products are one bet, not four.

## Pooled calibration by model-p bucket (five series, both sides; diff = observed - model, 95% Wilson on summed n_eff; h1/h2 = halves)
| H | var | bucket (|d|) | n_eff | model | obs | diff [95%] | h1/h2 |
|---|---|---|---|---|---|---|---|
| 24 | V1 | 0.3-0.5 (1.0) | 184 | .317 | .215 | **-.102** [-.155,-.037] | excl / inside |
| 24 | V1 | 0.5-0.7 (0.5) | 184 | .617 | .489 | **-.128** [-.200,-.057] | excl / inside |
| 24 | V1 | 0-0.1 / 0.1-0.3 (2.0 / 1.5) | 184 | .046 / .134 | .058 / .107 | +.012 / -.026 | inside |
| 24 | V2 | 0.5-0.7 (0.5) | 184 | .617 | .552 | -.065 [-.137,+.005] | excl(-) / inside |
| 24 | V2 | 0.3-0.5 (1.0) | 184 | .317 | .288 | -.029 [-.090,+.040] | inside |
| 24 | V2 | 0-0.1 (2.0) | 184 | .046 | .092 | +.046 [+.013,+.097] | inside / excl(+) |
| 72 | V1 | 0.3-0.5 / 0.5-0.7 | 55 | .317 / .617 | .217 / .475 | -.100 [-.189,+.026] / -.142 [-.269,-.013] | -/. |
| 72 | V2 | 0.3-0.5 / 0.5-0.7 | 55 | .317 / .617 | .272 / .553 | -.045 / -.064 (both include 0) | . |
| 168 | V1/V2 | all four | 21 | | | no bucket excludes the model; diffs -.10 to +.04 | . |
| 336 | V1/V2 | all four | 8 | | | intervals span roughly [-.2,+.3]: nothing | . |

Pooled by d and side (section 3/5): at H=24 V1 the gap is -.09 to -.13 for |d| = 0.5 and 1.0 on **both** the upper and lower side, about 0 at |d| = 2; V2 shrinks it to -.03 to -.07 and turns the far tail positive (+.04 to +.05). Per series at H=24 V1, d=+-0.5: WTI -.08, Brent -.20, HH -.11/-.18 (V2: WTI -.01, Brent -.12/-.17, HH -.06/-.09).

At H=168/336 the upper and lower sides split (pooled H=336 V1: +0.5 -.235, -0.5 +.091), which is one regime: WTI fell 0.94 to 0.80 in the sample (mean z -0.24 at H=168, -0.43 at H=336), so those cells measure drift in four or five independent windows, not calibration.

## Vol forecast versus path shape (pooled, section 6/6b)
sd(z) of the next-H return over sigma_hat sqrt(H_eff): H=24 **0.96 (V1) / 1.17 (V2)**; H=72 0.88 / 1.08; H=168 0.79 / 0.96 (mean z -0.24); H=336 0.56 / 0.69. So V1's trailing vol is about right at 24h and V2 is a bit low; neither explains a -0.10 touch gap at |d| <= 1 by itself. The post-hoc split (not pre-registered, not counted) shows why: at H=24 the touch share is about 1.8-2.0 times the terminal-exceedance share (M/T, Brownian value 2), so the **path shape is roughly Brownian**; the error is in the **terminal distribution**: terminal exceedance of |d| = 0.5-1 is only 0.67-0.82 of the normal value (V1), and of |d| = 2 is 1.8-2.7 times it under V2 (centre-heavy, fat-tailed returns, the signature of vol clustering and a 14-day sd that is a mixture of regimes). Excess kurtosis of the 24h z is 1.0-2.0 for WTI, Brent, HH.

## Reopen wicks
First touching bar is a reopen bar (gap >= 2 h or after a flat bar): **7% of touch windows at H=24** (271 of 3,847), 14% at H=72, 16% at H=168, 13% at H=336. Gaps of 12 h or more: none at H=24 and 145-274 windows at H=72-168. HH gas: 28-38% of its touch windows at H=168-336 come from 12 h+ reopens but from **5 distinct bars**; WTI H=24 touches rest on 12 distinct reopen bars. These are the wicks the venue's index may not print; none of the calibration gaps above is large enough to be explained by them at H=24.

## Findings
1. **Tried 416** cells (320 per-series, of which 288 have data, + 64 pooled + 32 buckets). **Leads flagged: 0.** The two pooled cells nearest the rule (H=24 V1 |d|=1 and 0.5, both sides) are below the model in the first half and inside in the second; one V2 tail cell (H=24, d=-2.0) is above in the second half and inside in the first. 4 pooled and 2 per-series cells exclude p in the full sample, about what chance gives (3 of 64 pooled cells expected at 95%; per-series cells have wide intervals, 2 of 288 observed).
2. **Sign of any edge**: at H=24-72, |d| <= 1, the reflection p at trailing vol is **too high** by about 0.10-0.13 (V1) or 0.03-0.07 (V2), so selling YES on touch rungs near the money is the side the data leans toward, buying the far tail (|d| = 2, V2) the other. This is a point estimate that is **not told apart from the model** by the pre-registered rule and rests on two independent clusters (crude+products, gas) over 5 to 10 weeks.
3. The gap is a **terminal-distribution/vol-clustering error**, not a failure of the reflection mechanism, and the V1/V2 choice moves it by about 0.06. A touch bot should size on V2-like scaling and widen the far tail.

## Caveats
Hourly highs/lows understate a one-minute touch, so every observed frequency is biased **down**, which is the same sign as the gap measured (the true gap is smaller by an unmeasured amount). The window is a single regime: 5 to 10 weeks, a down-trend in crude, no data after 12-24 19:00Z. Brent's trailing sd is inflated for 14 days by one bar (11-24 22:00Z low 0.8009 vs open 0.8925, -10.8%, then +10.2%, 417k volume), not trimmed per the design; ex-Brent the H=24 gaps shrink by 0.01-0.02 (section 5b, post-hoc). The week bootstrap is degenerate for H >= 168 (blocks shorter than the window). Hourly drift is not modelled (the reflection formula is driftless).

## What would falsify this
A touch-rung record of at least 15 independent non-overlapping windows per cell, by month, in which the pooled |d| 0.5-1 gap at H=24 is inside +-0.03; or the same gap with one-minute highs/lows (it would shrink if the hourly high is clipping); or an ex-Brent, post-January sample in which the V1 gap disappears. A bot that sells touch YES on this gap has no fund evidence yet.
