# P8: ladder's own centre vs perp ref as predictor of the exact daily settlement print (2026-12-25)

Paper money, read-only. Script: `p8-ladder-centre-vs-print-2026-12-25.py` (run `python3 -I research/notes/p8-ladder-centre-vs-print-2026-12-25.py` from the repo root; deterministic). Output: `p8-ladder-centre-vs-print-2026-12-25.out.txt` (every observation, every skip, every check).

## Conclusion (one sentence)
On the few observations that exist, the ladder's own centre sat closer to the print than the perp ref at every horizon (pooled rms 58 vs 117 bp at 4 h, 29 vs 255 bp at 30 min), but this rests on 4 closes per underlying, 3 or fewer usable at 4 h and only natgas at 60 and 30 min, and a large part of the gap is the perp's fixed basis to the print (natgas ref x10 sits about 2.5% above the print), not forecasting skill, so it is a lead, not a significant result (pooled 4 h paired t = -1.5; the 30 min t = -7 comes from 4 natgas observations that are one underlying on 4 days).

## Data and rules
* Events: `data/meta/settle_values.json`, series KXGOLDD, KXSILVERD, KXBRENTD, KXWTI, KXNATGASD, KXCOPPERD. **4 distinct closes per underlying (2026-12-21 to 12-24), 24 events in total.** Gold, silver and copper closed at 18:45Z on 12-24 (event suffix 13), others at 22:00Z (WTI 23:30Z). 4 is too few to claim significance; standard errors below are given anyway and are themselves unreliable at n of 2 to 4. The 12-28 and 12-29 WTI events are unsettled and excluded.
* Frame: the latest `data/snaps` frame with `ts <= close - h` and not older than 15 min (strict). Frames are ~30 min apart (median 1838 s, max 2797 s), so about half the (event, horizon) slots have no frame in the 15 min window and are skipped (listed in the .out.txt). Observations built: 31 of 96 slots.
* Rungs: markets of the event with `strike.type = greater` (ticker `T<strike>`), two-sided quote (`yb` and `ya` both present), mid = (yb+ya)/2. Fit rungs: mid in [0.03, 0.97] inclusive, at least 4, else skipped. Fit `P(YES at K) = 1 - Phi((K-c)/s)`, unweighted least squares on mids (Levenberg-Marquardt in (c, ln s)); independent second fit by successive grid zoom: all 31 fits agree (max |dc|/s = 0.00000), **0 fits failed**.
* **Why so many skips: most of the ladder near the close is one-sided.** E.g. WTI: 0 two-sided rungs of 16 to 30 at 2 h, 1 h and 30 min on every day; the rungs show only an ask (0.02) above the price and only a bid below. WTI is therefore usable only at 4 h on 2 of 4 days. Gold, silver, Brent and copper lose the band as the ladder collapses (fewer than 4 rungs between 0.03 and 0.97 within an hour of the close). Natgas has a wide, dense ladder and supplies almost all the 2 h, 1 h and 30 min observations.
* Perp: tape = `stitch(data, extra=research/perp_tape)`; the row is the latest with `ts <= frame ts` and at most 300 s old (the actual perp-row age was at most 121 s in all 31 observations). Ticker map: GOLD KXGOLDPERP, SILVER KXSILVERPERP, BRENT KXBRENTFUTURE, WTI KXWTIFUTURE, NATGAS KXHHGASFUTURE, COPPER KXCOPPERPERP. Scale = power of ten nearest the median print/ref at close-30 min (4 events each): gold x1000 (ratio 1000.5), silver x10 (10.02), Brent x100 (99.4), WTI x100 (100.0), Henry Hub x10 (9.77), copper x1 (1.001). Ref = tape ref, mid = (bid+ask)/2 of the same row, times the scale.
* Pooled numbers use errors in basis points of the print (units differ across underlyings); per-underlying tables are native units.

## Results (main run)
Errors are print minus predictor. `ctr-ref` is the signed ladder-centre minus ref offset (the market-maker quantity).

### 240 min before close (n=17: gold 3, silver 3, Brent 3, WTI 2, natgas 3, copper 3)
| und | n | mean(pr-ctr) | rms | mean(pr-ref) | rms | mean(pr-mid) | rms | mean(ctr-ref) | se | lower rms |
|---|---|---|---|---|---|---|---|---|---|---|
| GOLD | 3 | 9.606 | 10.944 | 9.760 | 11.122 | 8.827 | 10.196 | +0.154 | 0.711 | centre |
| SILVER | 3 | 0.336 | 0.362 | 0.325 | 0.347 | 0.315 | 0.337 | -0.010 | 0.011 | ref |
| BRENT | 3 | -0.022 | 0.269 | -0.570 | 0.611 | -0.548 | 0.583 | -0.548 | 0.047 | centre |
| WTI | 2 | 0.417 | 0.428 | 0.495 | 0.504 | 0.470 | 0.480 | +0.078 | 0.002 | centre |
| NATGAS | 3 | -0.006 | 0.021 | -0.071 | 0.077 | -0.053 | 0.061 | -0.066 | 0.011 | centre |
| COPPER | 3 | 0.022 | 0.032 | 0.018 | 0.029 | 0.018 | 0.030 | -0.005 | 0.001 | ref |
| pooled bp | 17 | 28.3 (se 12.7) | 58.0 | -20.2 (se 28.9) | 117.4 | -10.4 | 97.9 | -48.5 (se 20.0) | | centre |

Pooled: centre closer in 11 of 17 observations; paired mean(e_ctr^2 - e_ref^2) = -10,419 bp^2, se 7,106, t = -1.47.

### 120 min (n=7: gold 1, silver 1, natgas 3, copper 2; Brent and WTI 0)
| und | n | mean(pr-ctr) | rms | mean(pr-ref) | rms | mean(pr-mid) | rms | mean(ctr-ref) | se | lower rms |
|---|---|---|---|---|---|---|---|---|---|---|
| GOLD | 1 | 3.056 | 3.056 | 2.540 | 2.540 | 0.940 | 0.940 | -0.516 | n/a | ref |
| SILVER | 1 | 0.175 | 0.175 | 0.177 | 0.177 | 0.165 | 0.165 | +0.002 | n/a | centre |
| NATGAS | 3 | -0.008 | 0.014 | -0.078 | 0.081 | -0.075 | 0.077 | -0.070 | 0.008 | centre |
| COPPER | 2 | 0.026 | 0.030 | 0.020 | 0.025 | 0.020 | 0.026 | -0.006 | 0.001 | ref |
| pooled bp | 7 | 9.2 (se 17.4) | 43.6 | -89.0 (se 59.6) | 171.1 | -86.4 | 163.6 | -98.3 (se 44.8) | | centre |

Pooled: centre closer in 4 of 7; paired t = -1.72.

### 60 min (n=3, all natgas) and 30 min (n=4, all natgas)
| h | und | n | mean(pr-ctr) | rms | mean(pr-ref) | rms | mean(pr-mid) | rms | mean(ctr-ref) | se |
|---|---|---|---|---|---|---|---|---|---|---|
| 60 | NATGAS | 3 | -0.009 | 0.013 | -0.079 | 0.081 | -0.072 | 0.073 | -0.070 | 0.005 |
| 30 | NATGAS | 4 | -0.006 | 0.009 | -0.080 | 0.080 | -0.070 | 0.071 | -0.074 | 0.005 |

Pooled bp (= natgas only): 60 min centre rms 41.1 vs ref 256.3 (ctr-ref -223.4 bp); 30 min centre rms 29.0 vs ref 255.4 (ctr-ref -233.8 bp). Lower rms: centre at every horizon pooled; per underlying centre at 240 min for GOLD, BRENT, WTI, NATGAS, ref for SILVER and COPPER (differences for these two are 0.015 and 0.003 in price units, inside noise), and at 120 min centre for SILVER and NATGAS, ref for GOLD and COPPER.

### Interpolated 0.5 crossing
Within 0.062 s of the fitted centre in every observation (max |cross50 - c| / s over all 31; column `cross50` in the .out.txt); its rms equals the fitted-centre rms to the printed precision (pooled 240 min 57.6 vs 58.0 bp; 30 min 29.1 vs 29.0). The probit fit adds nothing over the interpolation here.

### Leave-one-out (refit without the fitted rung nearest the print; diagnostic only, it uses the print)
Centre moves by at most 0.075 s (mean |move| 0.008 s at 240 min, 0.022 s at 120 min, 0.001 s at 60 min, 0.019 s at 30 min); in basis points at most 2.6 bp (mean 0.5 to 0.7 bp). The fitted centre does not depend on any single rung.

### Sensitivity (same code, not the main spec; pooled rms in bp, centre | ref)
| spec | 240 min | 120 min | 60 min | 30 min |
|---|---|---|---|---|
| main | n17: 58 \| 117 | n7: 44 \| 171 | n3: 41 \| 256 | n4: 29 \| 255 |
| frame age <= 35 min | n22: 56 \| 126 | n14: 32 \| 140 | n5: 32 \| 233 | n4: 29 \| 255 |
| rungs in [0.05, 0.95] | n14: 60 \| 125 | n4: 38 \| 223 | n3: 41 \| 256 | n4: 29 \| 255 |

The ordering (centre closer than ref) does not change with either relaxation. Mean ctr-ref stays between -48 and -234 bp.

## What this says for a market maker
* The ladder's centre minus the (scaled) ref is not zero and is signed: -0.07 per MMBtu (about -230 bp) for natgas at 30 to 120 min, -0.55 for Brent at 4 h, about 0 for gold, silver, copper and (n=2) WTI. For natgas the offset is about the size of the print-minus-ref error itself (-0.07 to -0.08), i.e. the ladder is pricing the print and the perp (a 1M-future Henry Hub) trades at a roughly constant premium to it. A quote that anchors on ref x10 for a daily natgas or Brent ladder is biased by that offset before any view.
* That makes the comparison unfair to the ref as a raw level: a basis-corrected ref (ref plus the last known print-minus-ref) was not tested, and it could close much of the gap. It is the obvious next test and needs no new data (each day's basis is known after the previous close).

## Assumptions
* Mid of the ladder = (yb+ya)/2 from the frame; rungs with a missing side are never used (not replaced by bid or ask, not patched); no fee, depth or fill adjustment (this is a forecasting comparison, not a P&L).
* The frame time is the snapshot `ts`; the perp row is the latest at or before it. Frame is up to 15 min before `close - h`, so the "horizon" is nominal (actual age is in the observation table; it is 103 s to 834 s).
* `greater` strikes are treated as P(print > K); at or above vs above is not distinguished (rungs are 0.5 to 1 tick apart).
* The settlement print and the perp ref are for the same underlying but not verified to be the same instrument (natgas: the perp is the Henry Hub future `KXHHGASFUTURE`; what the Kalshi print references was not checked).
* The 0.03 to 0.97 band is inclusive; the 15 min and 300 s tolerances are as specified / chosen before running.

## Not checked / limits
* Significance: 4 closes per underlying, observations at different horizons are the same events (not independent), and gold, silver, copper, Brent and WTI move together on a day, so the effective sample is smaller than the pooled n. The standard errors are naive (sd / sqrt(n)) and the paired t values are not valid inference. No multiple-comparison correction.
* The result at 60 and 30 min is natgas alone, so "pooled" there says nothing about gold, silver, copper or the crudes; their ladders are too thin or one-sided within an hour of the close for a two-sided mid fit.
* One-sided rungs (an ask of 0.02 above the price, a bid of 0.98 below it) do bracket the print for WTI, Brent and others; a bracket-based centre was not computed because the brief says two-sided mids.
* Intraday timing of the print (what price Kalshi's print is taken from, and when) was not checked against exchange data; I did not call the Kalshi connector.
* The scale per perp was chosen with the help of the print (power of ten only, from 4 events per perp), the leave-one-out uses the print to pick the rung. Neither feeds a forecast.
* No test on the 12-25 closes (not settled), none out of sample, no basis-corrected or time-series model of the ref.
* 31 of 96 (event, horizon) slots are observations; the 65 skipped: 25 no frame within 15 min (the strict rule), 40 fewer than 4 fit rungs, 0 for a missing perp row.
* Per the brief, no commits were made; the PM commits.

## Method checks (printed in the .out.txt)
Frame pick bisect vs linear scan; perp-row pick bisect vs scan; 0.5 crossing loop vs np.interp; mean, rms and se numpy vs pure python; centre scipy vs grid zoom (max difference 0.00000 s); pooled rms recomputed from the printed observation list (matches at all four horizons). Assertions abort the run on any mismatch; the run finished.
