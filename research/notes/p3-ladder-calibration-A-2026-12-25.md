# P3: is the KXNATGASD ladder's own fitted distribution calibrated to the settle? (2026-12-25, P3 quant) - measurement only, NO EDGE, no bot

Files: `p3-ladder-calibration-A-2026-12-25.prereg.txt` (written first), `.py` (stdlib, deterministic, `python3 -I` from repo root, read-only on data/), `.out.txt` (every number below is a line of it; rerun is byte-identical).
Nothing under data/, engine/, fund/, config/, scripts/, tests/ or another desk's files was touched; nothing committed.

## Verdict (honest)
**n = 4 days. The data are DESCRIPTIVE ONLY; they allow neither "calibrated" nor "miscalibrated".** The pre-registered claim rule needs n >= 10 independent days and p < 0.05.
What the four days do show: the ladder's centre was never far from the settle (|z| <= 1.51 in all 17 usable cells; pooled mean z between -0.57 and +0.15 at every lead, none distinguishable from 0), and the ladder's sd was **larger** than the realised miss at every lead: pooled rms z = 0.37 (24h), 0.39 (6h), 0.70 (3h), 0.83 (1h), all below 1, and the ladder-implied annualised vol (0.61-0.83) is 1.4-1.9x the realised hourly vol of the HH perp (0.43-0.45). Direction is "ladder too wide", but nominal one-sided p (exact chi-square, H0 rms = 1) is 0.030 (24h) and 0.038 (6h), 0.25 (3h), 0.40 (1h), unadjusted for five leads, from the SAME four settle prints (leads of one day are not independent), so this is a hint to be re-tested, not a finding. With n = 4 the power to detect rms 0.8 is **0.107** and rms 1.25 is **0.194**; the 90% interval for rms z under H0 at n=4 is [0.42, 1.54], so rms 0.37 is just below it and 0.70/0.83 are well inside it.
No tradable gap follows: even if the ladder is too wide, the width bias would have to survive the spread and fee, which this note does not test.

## Settlement verification (connector `get_market`, fetched 2026-12-25T04:00:32Z, status finalized on all 8 calls)
| day | lower rung result | upper rung result | bracket (lo, hi] | mid | vs note |
|---|---|---|---|---|---|
| 12-21 `KXNATGASD-26DEC2117` | T3.130 yes | T3.135 no | (3.130, 3.135] | 3.1325 | match |
| 12-22 `...26DEC2217` | T3.160 yes | T3.165 no | (3.160, 3.165] | 3.1625 | match |
| 12-23 `...26DEC2317` | T3.175 yes | T3.180 no | (3.175, 3.180] | 3.1775 | match |
| 12-24 `...26DEC2417` | T3.100 yes | T3.105 no | (3.100, 3.105] | 3.1025 | match |
All four VERIFIED, **no mismatch**. Both boundary strikes appear as rungs in the frames and no listed rung lies between them (the settle rounds to 3 decimals, so the true value is one of five thousandths inside the bracket; midpoint error <= 0.0025, negligible against ladder sd 0.013-0.12). Close times in the market records are 22:00Z of the ticker date. I verified only the two boundary rungs per day (as the task specified), not monotonicity of the rest of each ladder.

## Per-day, per-lead (primary filter; z = (bracket mid - ladder median)/ladder sd; z_perp uses the HH perp ref/cs of the same frame if open)
| day | L | frame | median | sd | z | PIT | z_perp | IV | RV |
|---|---|---|---|---|---|---|---|---|---|
| 12-21 | 24 | 12-20 21:58 | 3.1373 | 0.1233 | -0.04 | 0.485 | closed | 0.751 | - (candle missing) |
| 12-21 | 12 | MISSING (latest frame 30.0 min before target) | | | | | | | |
| 12-21 | 6 | 12-21 15:37 | 3.1255 | 0.0600 | +0.12 | 0.547 | -1.28 | 0.733 | 0.428 |
| 12-21 | 3 | 12-21 18:42 | 3.1518 | 0.0339 | -0.57 | 0.284 | -3.02 | 0.581 | 0.255 |
| 12-21 | 1 | 12-21 20:44 | 3.1343 | 0.0138 | -0.13 | 0.447 | -6.12 | 0.412 | n<3 |
| 12-22 | 24 | 12-21 21:47 | 3.1212 | 0.1008 | +0.41 | 0.659 | -0.55 | 0.617 | 0.493 |
| 12-22 | 12 | MISSING (27.0 min) | | | | | | | |
| 12-22 | 6 | 12-22 15:44 | 3.2095 | 0.0709 | -0.66 | 0.254 | -1.88 | 0.844 | 0.458 |
| 12-22 | 3 | 12-22 18:48 | 3.1874 | 0.0394 | -0.63 | 0.264 | -2.70 | 0.668 | 0.515 |
| 12-22 | 1 | 12-22 20:51 | 3.1846 | 0.0146 | -1.51 | 0.066 | -6.73 | 0.430 | n<3 |
| 12-23 | 24 | 12-22 21:52 | 3.1525 | 0.1197 | +0.21 | 0.583 | -0.53 | 0.725 | 0.355 |
| 12-23 | 12 | 12-23 09:37 | 3.1624 | 0.0985 | +0.15 | 0.561 | -0.60 | 0.841 | 0.374 |
| 12-23 | 6 | 12-23 15:43 | 3.1941 | 0.0761 | -0.22 | 0.414 | -1.02 | 0.911 | 0.459 |
| 12-23 | 3 | 12-23 18:48 | 3.1438 | 0.0341 | +0.99 | 0.838 | -0.98 | 0.587 | 0.525 |
| 12-23 | 1 | 12-23 20:50 | 3.1863 | 0.0129 | -0.68 | 0.248 | -5.69 | 0.379 | n<3 |
| 12-24 | 24 | 12-23 21:52 | 3.1628 | 0.1055 | -0.57 | 0.284 | -1.32 | 0.637 | - (candles end 12-24 19:00Z) |
| 12-24 | 12 | MISSING (9 quoted rungs, none within spread 0.10) | | | | | | | |
| 12-24 | 6 | 12-24 15:44 | 3.0817 | 0.0624 | +0.33 | 0.631 | -0.46 | 0.773 | - |
| 12-24 | 3 | 12-24 18:48 | 3.1258 | 0.0475 | -0.49 | 0.311 | closed | 0.821 | - |
| 12-24 | 1 | 12-24 20:51 | 3.1021 | 0.0157 | +0.02 | 0.510 | closed | 0.475 | - |
17 of 20 cells usable; the 3 missing are listed (two by the 25-minute rule, one by the spread filter). No filter was loosened.

## Pooled per lead (primary)
| L | n days | mean z | rms z | p_low (rms<1) | p_high | mean z * sqrt(n) | n (z_perp) | mean z_perp | rms z_perp | IV pooled | RV pooled | IV/RV (n) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 24h | 4 | +0.002 | 0.367 | 0.030 | 0.970 | 0.00 | 3 | -0.80 | 0.88 | 0.673 | 0.430 | 1.57 (2) |
| 12h | 1 | +0.154 | 0.154 | 0.122 | 0.878 | 0.15 | 1 | -0.60 | 0.60 | 0.841 | 0.374 | 2.25 (1) |
| 6h | 4 | -0.108 | 0.391 | 0.038 | 0.962 | -0.22 | 4 | -1.16 | 1.27 | 0.832 | 0.449 | 1.86 (3) |
| 3h | 4 | -0.177 | 0.696 | 0.253 | 0.747 | -0.35 | 3 | -2.24 | 2.41 | 0.613 | 0.449 | 1.36 (3) |
| 1h | 4 | -0.574 | 0.830 | 0.401 | 0.599 | -1.15 | 3 | -6.18 | 6.19 | - | - | - (0; n<3 returns) |
- The 12h row is n = 1: not a statistic. z_perp is NOT a calibration of anything: the perp ref sits 0.05-0.09 above the settle (as the P8 note found; closes of -3 to -7 sd at 1-3h), so z_perp is the perp's offset divided by the ladder sd. It confirms the ladder is the better anchor than the perp ref; no more.
- IV/RV: RV is the realised vol of hourly perp candle closes only, so it omits within-hour moves and the perp-to-index basis noise, and the window counts calendar hours at one annualisation (8760). IV/RV > 1 is also what a ladder pricing jump/tail risk would show. Only 2-3 days enter each ratio; 12-24 has none (candle cache ends 19:00Z that day) and the Sunday 24h window for 12-21 has a missing candle.
- EXPLORATORY variant (spread cap 0.20, rms cap 0.05; pre-named, run regardless): every pooled number is identical to the primary within rounding (24h 12-21 cell changes median 3.1373 -> 3.1385; 12-24 6h 3.0817 -> 3.0816); the 12-24 12h cell stays missing. It adds nothing; the primary table is the result.

## Power: minimum independent days (exact chi-square, H0 variance 1, z_i iid N(0, r^2), mean known 0, one-sided 5%, 80% power)
- rms 0.8 (too wide): reject if sum z^2 <= chi2_{n,0.05}; power(n) = P(chi2_n <= chi2_{n,0.05}/0.64). **n >= 66 days** (power 0.801).
- rms 1.25 (too narrow): reject if sum z^2 >= chi2_{n,0.95}; power(n) = P(chi2_n >= chi2_{n,0.95}/1.5625). **n >= 60 days** (power 0.801).
- Centre, |mean z| = 0.5: n = ((1.645+0.84)/0.5)^2 = 24.7 days. At n = 4 the 90% half-width on mean z is 0.82 sd, so a centre bias of up to ~0.8 sd would be invisible.
- Daily-ladder days accrue ~1 per trading day, so ~60 days is roughly 12 trading weeks (more if one requires non-overlapping, non-holiday days). Leads of one day cannot be pooled to shorten this.

## What n = 4 can and cannot show
Can: the centre did not miss by more than 1.5 sd, the pipeline (bracket verification, frame selection, fit, z, IV/RV, power) works end to end, and the direction of the width bias is "ladder wider than realised" at 24h/6h/3h/1h and in IV vs RV.
Cannot: establish calibration or miscalibration, size the width bias, separate lead-dependent from day-dependent effects (four settles, one regime: gas drifting ~3.10-3.18), or support any trade. The repeated hint (rms z < 1) must be re-run on new days with this same prereg before anyone uses it.

## Frame-level facts that look like data defects (all from the script's checklist)
1. **Frame cadence vs the 25-minute rule**: frames are ~30.6 min apart (min 29.7, max 46.6), so a 25-min window misses by construction a share of targets; two cells (12-21 12h, 12-22 12h) were lost this way (30.0 and 27.0 min). The window rule is pre-registered and was kept.
2. One gap > 45 min: 12-21 01:03Z -> 01:50Z (47 min). No frame has ok=false; no duplicate/non-increasing ts; filenames agree with ts; no crossed quotes; all KXNATGASD rows are type `greater`; market close fields are 22:00Z of the ticker date.
3. **Thin 24h ladders**: at the 24h frames only 4-11 rungs are quoted (12-24: 4, 12-22 and 12-23: 6). A 2-parameter fit to 4-6 points passes rms <= 0.03 almost automatically (rms 0.0026-0.0039); the 24h sd rests on very few rungs.
4. **Empty book at 12-24 09:36Z**: 9 rungs quoted, yes bid 0.09-0.14 vs ask 0.47-0.93 (spreads 0.38-0.79); the cell fails the spread filter correctly, but the frame shows a one-sided quote void for the future-money rungs.
5. Non-monotone mids (mid rising with strike) among filtered rungs: 14-18 frames per day over the whole life of each ladder; inside the 17 used cells only 5 pairs (12-22 3h and 6h: 1 each; 12-23 6h: 2; 12-24 6h: 1).
6. **HH perp open flag**: 0/7 open on Fri frames, 2/47 Sun, 36/47 Thu; the Thu 12-24 frames at 18:48Z and 20:51Z (the 3h and 1h cells) have open = 0, i.e. closed ~3h before the settle on Christmas Eve (likely an early exchange close; not verified). 62 consecutive closed-frame pairs carry an identical stale ref. Where closed, z_perp is marked missing as pre-registered, but `perp_last` and `ref` in those frames are stale-priced (3.1700 ref vs 3.1340 last on 12-24 at 18:48 and 20:51).
7. **Candle cache**: `data/cache/perp_candles.json` HH candles run 11-25 01:00Z to 12-24 19:00Z with 10 hourly breaks, so RV is missing for 12-24 and for the 12-21 24h window. The candle ts convention (END) was taken from the P8 note; my check (9 frames within 3 min after the hour) is slightly favourable to END (median |frame last - close| 0.0005 vs 0.0008 for START) but n = 9 is too small to confirm it.
8. The perp ref is between 0.2% below and 1.15% above `last` in the same frame on the cells used (e.g. 12-24 15:44Z: ref 3.131, last 3.107; 12-22 15:44Z: 3.296 vs 3.275): the engine `ref` is the 1M-reference, not the traded price (consistent with the P8 note's mechanism; not verified here).

## Not verified
- That each ladder's interior rungs (other than the boundary pair) resolved monotonically.
- The perp candle timestamp convention beyond the 9-frame check; the cause of the 12-24 perp closure.
- Anything about fees, depth or executable edge.
