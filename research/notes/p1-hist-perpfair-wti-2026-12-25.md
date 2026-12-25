# P1 prereg measurement: does a perp + trading-time-vol fair price the WTI ladders better than the ladder mid? (2026-12-25)

Quant P1 (Wendell Achebe-Ross desk), paper fund, **measurement only**: no bot built, nothing under `data/ engine/ fund/ config/ scripts/ tests/` touched, no Kalshi tool or connector called, no git command run.
Pre-registration (written before any statistic was computed, executed as frozen): `research/notes/p1-hist-perpfair-2026-12-25.prereg.txt`.
Script: `research/notes/p1-hist-perpfair-wti-2026-12-25.py` (read-only, numpy + scipy, deterministic: two runs with different hash seeds were byte-identical). Exact output: `research/notes/p1-hist-perpfair-wti-2026-12-25.out.txt`. **Every number below is a line or table extracted from that output by program, not retyped.**

## Verdict (the prereg's bars, in words; figures are in the pasted blocks)

* **Sample.** Perp candles start 2026-11-25 and history frames end 2026-12-19, so pooled WTI has fewer than the 30 clusters the `candidate` bar needs: **`candidate` is unreachable in this sample by construction**. KXWTIW alone has fewer than 10 overlapping events, so by the prereg it stops at the descriptive table (section 6 of the output); pooled WTI and KXWTI alone have at least 10, so the frozen tests were run on pooled WTI (cluster = event).
* **P&L cells (8 per split, margins 3c and 5c, horizons 2/4/8/24 h).** No cell is `candidate`. On all events the cells are `no edge` or `unproven`; on the test half every cell is `unproven`; the verdict counts are in the SUMMARY block below.
* **Formal pass bar to build a bot** (test-half Brier A better than mid with bootstrap CI excluding 0, AND >= 10 entries on >= 8 clusters with positive mean at 5c): **met on paper at h = 4 and h = 8**, failed at h = 2 and h = 24 (section 5 table below). **I do not read that as edge**, and the reasons are all in the same output: (1) the same two horizons have the OPPOSITE sign on the train half (model Brier worse than the mid, entry P&L negative), and on all 20 events no horizon has a Brier gain whose CI excludes 0 and the P&L cells at 2, 4 and 8 h are `no edge` (the 24 h cell is positive on train, test and all events but is `unproven`, and fails the bar on Brier); (2) at h = 2 the model is significantly WORSE than the mid on the test half; (3) every headline Brier cell has Bonferroni-adjusted p of 1.00 over the 36 reported cells (the descriptive sensitivity without the 23:30Z event is lower, output section 7, still not a pass of the prereg's t bar family-wide) and the only adjusted p below 1 in the P&L family is a 3c cell, not the 5c cell the bar uses; (4) the second sample of recorded frames (5 events, descriptive, section 6) is mixed: positive at 4 h on 4 events, the model worse than the mid and P&L negative at 8 and 24 h; (5) the fills are assumed at the touch of an hourly CLOSING quote with no sizes. A half-split of 20 events that flips sign between halves is what noise looks like. **Verdict: unproven. Not a seat; a lead to re-test on recorded frames as events accrue.**
* The ladder's own leave-one-out fit C is never better than the mid B by a margin that clears a bar (columns "Brier B-C" in section 2 below; its largest gap is the test half at h = 2, where the MID is closer), so the ladder fit adds nothing the mid does not already carry here.

## SUMMARY BLOCK (verbatim from the output, section 10)

```
OVERLAP: 20 WTI events with a valid cell (KXWTI 16, KXWTIW 4); train 10, test 10; pooled WTI >= 10: yes; KXWTIW alone >= 10: NO
BASIS: 22 distinct closes, mean +24.3 bp, sd 51.9 bp
TEST half (second 10 events by close), Brier A - B (negative = model better), event-cluster mean [boot CI], t, p_bonf(N=36):
  h= 2  events 10  rungs  45  A 0.1133  B 0.0542  A-B +0.0592 [+0.0176, +0.1096]  t +2.41  p_bonf 1.00
  h= 4  events 10  rungs  67  A 0.0751  B 0.1158  A-B -0.0407 [-0.0707, -0.0105]  t -2.50  p_bonf 1.00
  h= 8  events 10  rungs 101  A 0.0709  B 0.0873  A-B -0.0164 [-0.0324, -0.0046]  t -2.15  p_bonf 1.00
  h=24  events 10  rungs 123  A 0.1310  B 0.1439  A-B -0.0130 [-0.0306, +0.0045]  t -1.36  p_bonf 1.00
TRAIN half (first 10 events by close), Brier A - B (negative = model better), event-cluster mean [boot CI], t, p_bonf(N=36):
  h= 2  events 10  rungs  54  A 0.2035  B 0.1670  A-B +0.0365 [-0.0520, +0.1286]  t +0.75  p_bonf 1.00
  h= 4  events 10  rungs  82  A 0.1607  B 0.1298  A-B +0.0309 [-0.0049, +0.0663]  t +1.65  p_bonf 1.00
  h= 8  events 10  rungs 111  A 0.1927  B 0.1588  A-B +0.0338 [+0.0094, +0.0623]  t +2.35  p_bonf 1.00
  h=24  events 10  rungs 130  A 0.1320  B 0.1406  A-B -0.0086 [-0.0312, +0.0111]  t -0.76  p_bonf 1.00
ALL 20 events, Brier A - B (negative = model better), event-cluster mean [boot CI], t, p_bonf(N=36):
  h= 2  events 20  rungs  99  A 0.1584  B 0.1106  A-B +0.0479 [-0.0014, +0.0995]  t +1.80  p_bonf 1.00
  h= 4  events 20  rungs 149  A 0.1179  B 0.1228  A-B -0.0049 [-0.0320, +0.0233]  t -0.33  p_bonf 1.00
  h= 8  events 20  rungs 212  A 0.1318  B 0.1231  A-B +0.0087 [-0.0093, +0.0281]  t +0.89  p_bonf 1.00
  h=24  events 20  rungs 253  A 0.1315  B 0.1423  A-B -0.0108 [-0.0250, +0.0028]  t -1.50  p_bonf 1.00
TEST half (second 10 events by close), entry P&L of A, cents/contract, cluster mean [boot CI], t, p_bonf, clusters, entries, verdict:
  h= 2 m=3c  events scored 10  clusters  9  entries  37  mean -2.27 [-9.42, +4.50]  t -0.61  p_bonf 1.00  unproven
  h= 2 m=5c  events scored 10  clusters  9  entries  30  mean -1.97 [-9.62, +5.65]  t -0.48  p_bonf 1.00  unproven
  h= 4 m=3c  events scored 10  clusters 10  entries  51  mean +14.53 [+4.42, +23.39]  t +2.79  p_bonf 0.76  unproven
  h= 4 m=5c  events scored 10  clusters 10  entries  47  mean +13.73 [-0.15, +25.20]  t +1.98  p_bonf 1.00  unproven
  h= 8 m=3c  events scored 10  clusters 10  entries  57  mean +14.06 [+7.30, +21.26]  t +3.76  p_bonf 0.16  unproven
  h= 8 m=5c  events scored 10  clusters  9  entries  40  mean +17.40 [+5.13, +29.18]  t +2.65  p_bonf 1.00  unproven
  h=24 m=3c  events scored 10  clusters  9  entries  49  mean +19.20 [-8.77, +47.47]  t +1.26  p_bonf 1.00  unproven
  h=24 m=5c  events scored 10  clusters  8  entries  29  mean +31.51 [+0.19, +63.20]  t +1.81  p_bonf 1.00  unproven
TRAIN half (first 10 events by close), entry P&L of A, cents/contract, cluster mean [boot CI], t, p_bonf, clusters, entries, verdict:
  h= 2 m=3c  events scored 10  clusters 10  entries  44  mean +3.47 [-12.06, +19.96]  t +0.40  p_bonf 1.00  no edge
  h= 2 m=5c  events scored 10  clusters 10  entries  37  mean +4.28 [-13.92, +23.37]  t +0.42  p_bonf 1.00  no edge
  h= 4 m=3c  events scored 10  clusters 10  entries  50  mean -15.60 [-30.36, +0.63]  t -1.86  p_bonf 1.00  unproven
  h= 4 m=5c  events scored 10  clusters 10  entries  36  mean -19.72 [-40.95, +1.85]  t -1.71  p_bonf 1.00  unproven
  h= 8 m=3c  events scored 10  clusters  9  entries  59  mean -24.76 [-44.32, -5.18]  t -2.37  p_bonf 1.00  unproven
  h= 8 m=5c  events scored 10  clusters  8  entries  39  mean -24.24 [-47.30, -0.30]  t -1.90  p_bonf 1.00  unproven
  h=24 m=3c  events scored 10  clusters  9  entries  52  mean +15.95 [-5.11, +37.62]  t +1.37  p_bonf 1.00  unproven
  h=24 m=5c  events scored 10  clusters  9  entries  36  mean +13.33 [-7.69, +35.02]  t +1.15  p_bonf 1.00  unproven
ALL 20 events, entry P&L of A, cents/contract, cluster mean [boot CI], t, p_bonf, clusters, entries, verdict:
  h= 2 m=3c  events scored 20  clusters 19  entries  81  mean +0.75 [-8.28, +10.01]  t +0.15  p_bonf 1.00  no edge
  h= 2 m=5c  events scored 20  clusters 19  entries  67  mean +1.32 [-9.14, +12.09]  t +0.24  p_bonf 1.00  no edge
  h= 4 m=3c  events scored 20  clusters 20  entries 101  mean -0.54 [-11.90, +10.34]  t -0.09  p_bonf 1.00  no edge
  h= 4 m=5c  events scored 20  clusters 20  entries  83  mean -2.99 [-17.69, +10.67]  t -0.39  p_bonf 1.00  no edge
  h= 8 m=3c  events scored 20  clusters 19  entries 116  mean -4.33 [-18.03, +7.93]  t -0.63  p_bonf 1.00  no edge
  h= 8 m=5c  events scored 20  clusters 17  entries  79  mean -2.19 [-18.76, +13.01]  t -0.26  p_bonf 1.00  no edge
  h=24 m=3c  events scored 20  clusters 18  entries 101  mean +17.57 [+0.29, +35.55]  t +1.89  p_bonf 1.00  unproven
  h=24 m=5c  events scored 20  clusters 17  entries  65  mean +21.89 [+3.15, +41.78]  t +2.16  p_bonf 1.00  unproven
VERDICT COUNTS over the 8 P&L cells per split (prereg bars: candidate needs >= 30 clusters; no edge needs >= 10 clusters and |t| < 1): {'all:no edge': 6, 'all:unproven': 2, 'test:unproven': 8, 'train:no edge': 2, 'train:unproven': 6}
PASS BAR TO BUILD A BOT MET (formal, test half, any horizon): YES
```

## 1. Overlap (output section 2)

```
events whose close is inside the candle window: KXWTI 17, KXWTIW 4, pooled WTI 21 (hist frames end 12-19).  Events with at least one valid cell: KXWTI 16, KXWTIW 4, pooled 20.
| series | h | events with a valid cell | scored rungs | rungs with a C fit | skipped: reasons |
|---|---|---|---|---|---|
| KXWTI | 2 | 16 | 83 | 80 | {'vol history < 24 returns': 1} |
| KXWTI | 4 | 16 | 129 | 129 | {'vol history < 24 returns': 1} |
| KXWTI | 8 | 16 | 185 | 185 | {'vol history < 24 returns': 1} |
| KXWTI | 24 | 16 | 224 | 224 | {'no spot': 1} |
| KXWTIW | 2 | 4 | 16 | 8 | - |
| KXWTIW | 4 | 4 | 20 | 20 | - |
| KXWTIW | 8 | 4 | 27 | 27 | - |
| KXWTIW | 24 | 4 | 29 | 29 | - |
| POOLED | 2 | 20 | 99 | 88 | {'vol history < 24 returns': 1} |
| POOLED | 4 | 20 | 149 | 149 | {'vol history < 24 returns': 1} |
| POOLED | 8 | 20 | 212 | 212 | {'vol history < 24 returns': 1} |
| POOLED | 24 | 20 | 253 | 253 | {'no spot': 1} |
Split (D11): 20 valid events sorted by (close, id): first 10 = train (closes 11-27 19:30Z .. 12-08 19:30Z), last 10 = test (closes 12-09 19:30Z .. 12-18 23:30Z).
### 2a. Train-half sanity (b and the sigma floor; nothing was tuned on it)
train: 40 cells; sigma floored (realised < 0.15) in 0 cells; realised annualised vol: min 0.330, median 0.351, max 0.388; modelled sigma used: median 0.351; b used: min -0.0004, median +0.0017, max +0.0029; cells with b = 0 (fewer than 3 prior closes): 13
test: 40 cells; sigma floored (realised < 0.15) in 0 cells; realised annualised vol: min 0.318, median 0.343, max 0.367; modelled sigma used: median 0.343; b used: min +0.0025, median +0.0038, max +0.0041; cells with b = 0 (fewer than 3 prior closes): 0
```

Train-half sanity (output section 2a): nothing was tuned on it.

```
train: 40 cells; sigma floored (realised < 0.15) in 0 cells; realised annualised vol: min 0.330, median 0.351, max 0.388; modelled sigma used: median 0.351; b used: min -0.0004, median +0.0017, max +0.0029; cells with b = 0 (fewer than 3 prior closes): 13
test: 40 cells; sigma floored (realised < 0.15) in 0 cells; realised annualised vol: min 0.318, median 0.343, max 0.367; modelled sigma used: median 0.343; b used: min +0.0025, median +0.0038, max +0.0041; cells with b = 0 (fewer than 3 prior closes): 0
```

## 2. Brier / log-loss (output section 3; pooled WTI, test half then all events; negative A-B = model better)

```
| split | h | events | rungs | Brier A (model) | Brier B (mid) | Brier A-B event mean [boot 95% CI] t p_bonf | LogLoss A | LogLoss B | LogLoss A-B [CI] t | C common set | Brier A / B / C on the common set | Brier A-C | Brier B-C | LogLoss A / B / C common |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| test | 2 | 10 | 45 | 0.1133 | 0.0542 | +0.0592 [+0.0176, +0.1096] t +2.41 p_b 1.00 | 0.3439 | 0.2179 | +0.1261 [+0.0338, +0.2399] t +2.27 | 8 ev / 38 r | 0.0912 / 0.0592 / 0.0658 | +0.0254 t +1.29 | -0.0066 t -4.19 | 0.294 / 0.234 / 0.246 |
| test | 4 | 10 | 67 | 0.0751 | 0.1158 | -0.0407 [-0.0707, -0.0105] t -2.50 p_b 1.00 | 0.2513 | 0.3588 | -0.1075 [-0.1866, -0.0290] t -2.53 | 10 ev / 67 r | 0.0751 / 0.1158 / 0.1157 | -0.0406 t -2.63 | +0.0001 t +0.03 | 0.251 / 0.359 / 0.355 |
| test | 8 | 10 | 101 | 0.0709 | 0.0873 | -0.0164 [-0.0324, -0.0046] t -2.15 p_b 1.00 | 0.2356 | 0.2954 | -0.0598 [-0.0980, -0.0310] t -3.21 | 10 ev / 101 r | 0.0709 / 0.0873 / 0.0905 | -0.0196 t -2.77 | -0.0032 t -1.11 | 0.236 / 0.295 / 0.298 |
| test | 24 | 10 | 123 | 0.1310 | 0.1439 | -0.0130 [-0.0306, +0.0045] t -1.36 p_b 1.00 | 0.4204 | 0.4658 | -0.0455 [-0.1079, +0.0132] t -1.39 | 10 ev / 123 r | 0.1310 / 0.1439 / 0.1437 | -0.0127 t -1.38 | +0.0003 t +0.31 | 0.420 / 0.466 / 0.478 |
| all | 2 | 20 | 99 | 0.1584 | 0.1106 | +0.0479 [-0.0014, +0.0995] t +1.80 p_b 1.00 | 0.5167 | 0.3644 | +0.1523 [-0.0048, +0.3302] t +1.73 | 17 ev / 88 r | 0.1419 / 0.1147 / 0.1162 | +0.0257 t +0.90 | -0.0015 t -0.81 | 0.462 / 0.380 / 0.385 |
| all | 4 | 20 | 149 | 0.1179 | 0.1228 | -0.0049 [-0.0320, +0.0233] t -0.33 p_b 1.00 | 0.3661 | 0.3781 | -0.0120 [-0.0830, +0.0601] t -0.32 | 20 ev / 149 r | 0.1179 / 0.1228 / 0.1223 | -0.0043 t -0.30 | +0.0005 t +0.40 | 0.366 / 0.378 / 0.372 |
| all | 8 | 20 | 212 | 0.1318 | 0.1231 | +0.0087 [-0.0093, +0.0281] t +0.89 p_b 1.00 | 0.4322 | 0.3919 | +0.0402 [-0.0310, +0.1259] t +0.97 | 20 ev / 212 r | 0.1318 / 0.1231 / 0.1244 | +0.0074 t +0.74 | -0.0013 t -0.91 | 0.432 / 0.392 / 0.391 |
| all | 24 | 20 | 253 | 0.1315 | 0.1423 | -0.0108 [-0.0250, +0.0028] t -1.50 p_b 1.00 | 0.4143 | 0.4480 | -0.0337 [-0.0768, +0.0061] t -1.57 | 20 ev / 253 r | 0.1315 / 0.1423 / 0.1420 | -0.0105 t -1.48 | +0.0002 t +0.38 | 0.414 / 0.448 / 0.455 |
```

Train rows, the series split and the sensitivities are in the output (sections 3, 6, 7).

## 3. Entry P&L of the model fair A (output section 4; cents per contract, net of fee, held to settlement, cluster = event)

```
| split | h | margin | events scored | clusters with entries | entries | per-entry mean c | cluster mean c | sd | [boot 95% CI] | t | p | p_bonf | clusters > 0 | verdict (prereg bars) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| test | 2 | 3c | 10 | 9 | 37 | -1.56 | -2.27 | 11.26 [-9.42, +4.50] | -0.61 | 0.561 | 1.00 | 56% | unproven |
| test | 2 | 5c | 10 | 9 | 30 | -2.10 | -1.97 | 12.40 [-9.62, +5.65] | -0.48 | 0.647 | 1.00 | 56% | unproven |
| test | 4 | 3c | 10 | 10 | 51 | +19.00 | +14.53 | 16.49 [+4.42, +23.39] | +2.79 | 0.021 | 0.76 | 80% | unproven |
| test | 4 | 5c | 10 | 10 | 47 | +20.41 | +13.73 | 21.97 [-0.15, +25.20] | +1.98 | 0.079 | 1.00 | 80% | unproven |
| test | 8 | 3c | 10 | 10 | 57 | +15.70 | +14.06 | 11.82 [+7.30, +21.26] | +3.76 | 0.004 | 0.16 | 90% | unproven |
| test | 8 | 5c | 10 | 9 | 40 | +19.02 | +17.40 | 19.73 [+5.13, +29.18] | +2.65 | 0.029 | 1.00 | 89% | unproven |
| test | 24 | 3c | 10 | 9 | 49 | +20.28 | +19.20 | 45.81 [-8.77, +47.47] | +1.26 | 0.244 | 1.00 | 56% | unproven |
| test | 24 | 5c | 10 | 8 | 29 | +28.98 | +31.51 | 49.18 [+0.19, +63.20] | +1.81 | 0.113 | 1.00 | 62% | unproven |
| train | 2 | 3c | 10 | 10 | 44 | +2.55 | +3.47 | 27.73 [-12.06, +19.96] | +0.40 | 0.702 | 1.00 | 50% | no edge |
| train | 2 | 5c | 10 | 10 | 37 | +2.46 | +4.28 | 32.24 [-13.92, +23.37] | +0.42 | 0.684 | 1.00 | 50% | no edge |
| train | 4 | 3c | 10 | 10 | 50 | -8.37 | -15.60 | 26.48 [-30.36, +0.63] | -1.86 | 0.095 | 1.00 | 40% | unproven |
| train | 4 | 5c | 10 | 10 | 36 | -8.24 | -19.72 | 36.54 [-40.95, +1.85] | -1.71 | 0.122 | 1.00 | 40% | unproven |
| train | 8 | 3c | 10 | 9 | 59 | -21.57 | -24.76 | 31.32 [-44.32, -5.18] | -2.37 | 0.045 | 1.00 | 33% | unproven |
| train | 8 | 5c | 10 | 8 | 39 | -24.30 | -24.24 | 35.99 [-47.30, -0.30] | -1.90 | 0.098 | 1.00 | 25% | unproven |
| train | 24 | 3c | 10 | 9 | 52 | +11.02 | +15.95 | 34.86 [-5.11, +37.62] | +1.37 | 0.207 | 1.00 | 67% | unproven |
| train | 24 | 5c | 10 | 9 | 36 | +9.14 | +13.33 | 34.79 [-7.69, +35.02] | +1.15 | 0.283 | 1.00 | 56% | unproven |
| all | 2 | 3c | 20 | 19 | 81 | +0.67 | +0.75 | 21.20 [-8.28, +10.01] | +0.15 | 0.880 | 1.00 | 53% | no edge |
| all | 2 | 5c | 20 | 19 | 67 | +0.42 | +1.32 | 24.46 [-9.14, +12.09] | +0.24 | 0.816 | 1.00 | 53% | no edge |
| all | 4 | 3c | 20 | 20 | 101 | +5.45 | -0.54 | 26.45 [-11.90, +10.34] | -0.09 | 0.929 | 1.00 | 60% | no edge |
| all | 4 | 5c | 20 | 20 | 83 | +7.98 | -2.99 | 33.99 [-17.69, +10.67] | -0.39 | 0.698 | 1.00 | 60% | no edge |
| all | 8 | 3c | 20 | 19 | 116 | -3.26 | -4.33 | 30.04 [-18.03, +7.93] | -0.63 | 0.538 | 1.00 | 63% | no edge |
| all | 8 | 5c | 20 | 17 | 79 | -2.37 | -2.19 | 34.94 [-18.76, +13.01] | -0.26 | 0.799 | 1.00 | 59% | no edge |
| all | 24 | 3c | 20 | 18 | 101 | +15.51 | +17.57 | 39.52 [+0.29, +35.55] | +1.89 | 0.076 | 1.00 | 61% | unproven |
| all | 24 | 5c | 20 | 17 | 65 | +17.99 | +21.89 | 41.84 [+3.15, +41.78] | +2.16 | 0.047 | 1.00 | 59% | unproven |
```

## 4. The prereg's pass bar (output section 5)

```
| h | test events | Brier A-B mean | CI | CI excludes 0 and A better | entries at 5c | clusters at 5c | cluster mean at 5c | positive | pass |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 10 | +0.0592 | [+0.0176, +0.1096] | no | 30 | 9 | -1.97 | no | fail |
| 4 | 10 | -0.0407 | [-0.0707, -0.0105] | yes | 47 | 10 | +13.73 | yes | PASS |
| 8 | 10 | -0.0164 | [-0.0324, -0.0046] | yes | 40 | 9 | +17.40 | yes | PASS |
| 24 | 10 | -0.0130 | [-0.0306, +0.0045] | no | 29 | 8 | +31.51 | yes | fail |
PASS BAR MET AT ANY HORIZON: YES
```

## 5. Data hygiene (output section 1)

```
candles: 490, first ts_open 11-25 01:00Z, last ts_open 12-24 19:00Z (covers to 12-24 20:00Z); duplicate ts_open: 0; not on the hour: 0; sorted: True
OHLC inconsistent candles: 0; zero-volume candles: 0; hourly close-to-close |log return| max 0.0222, p99 0.0121, sd 0.00421
repo-open hours with NO candle: 32, of which hour 23:00Z (daily break, every day): 21, other: 11 ['11-26 09:00Z', '11-26 10:00Z', '11-26 21:00Z', '11-26 22:00Z', '11-27 21:00Z', '12-03 09:00Z', '12-03 10:00Z', '12-10 10:00Z', '12-17 10:00Z', '12-24 09:00Z', '12-24 10:00Z']
candles INSIDE the repo closure window: 3 ['12-04 22:00Z', '12-11 22:00Z', '12-18 22:00Z'] (all Friday 22:00Z; the perp trades to 23:00Z on those Fridays; treated as closed for returns, usable as a last price)
hour-23:00Z candles in the file: 0 (so T over-counts that hour by 1 h when a span contains it: decision D4)
closure rule vs scripts/backtest.in_weekend_closure over the candle span: 0 disagreeing hours
returns used by the vol estimator: 460 of 489 consecutive-hour pairs
history/markets.jsonl: 27713 lines, 27713 distinct ids; WTI-series ids appearing more than once: 0 (first line wins); conflicting duplicates (res or print differ): 0
history WTI markets: 3074 (KXWTI 2615, KXWTIW 459); events 99 (KXWTI 82, KXWTIW 17); strike types {'greater': 2632, 'less': 17, 'between': 425}
events with more than one close among their rungs: 0; events without a print: 0; events whose rungs carry different prints: 0; rungs without a result: 0
result vs (print, strike) recomputed with greater: print > floor, less: print < cap, between: floor <= print <= cap: 0 mismatches over 3074 rungs; rungs with print == strike boundary: 2 [('K:KXWTI-26DEC0214-T86.99', 86.99, 'greater', 86.99, None, 0.0), ('K:KXWTI-26OCT0814-T91.49', 91.49, 'greater', 91.49, None, 0.0)]
hourly frames from the candle start: 640 (ts 11-22 13:00Z .. 12-19 04:00Z; duplicate frame ts: 0; not on the hour: 0; markets repeated inside a frame, dropped: 0)
WTI rung-frame records of events closing on/after the first candle: {'crossed (ya<yb)': 0, 'no quote': 0, 'zero spread': 0, 'records': 29380, 'one-sided': 6839, 'two-sided': 22541, 'scored-set eligible': 20003, 'spread > 0.10': 243, 'mid outside [.03,.97]': 2295}
quotes: yb/ya are the CLOSING best bid/ask of the hour; sizes are 0 (depth unknown: a taker fill at the touch is an assumption); na = 1 - yb, nb = 1 - ya (history frames); a rung with no candle that hour is absent from that frame.
basis over 22 closes: mean +24.3 bp, sd 51.9 bp, min -91.4, max +103.1; sd of the mean 11.1 bp; first-half mean +37.6, second-half mean +11.0; mean |change| between consecutive closes 57.5 bp.  A 1 bp basis moves a rung's fair by about (0.01 x density) = typically 0.1-0.4c near the money; a 100 bp basis moves S by about $0.80.
timing noise alone: the print is the 14:30 ET settlement (19:30Z) but the last perp candle ends 19:00Z, so half an hour of perp diffusion is in every basis observation: expected sd = hourly return sd x sqrt(0.5) = 29.8 bp (hourly sd 42.1 bp)
trend of the basis across closes: slope -1.51 bp per close (p = 0.400)
```

Event calendar and the per-close basis table: output sections 1c and 1d. The two closes at 23:30Z on Fridays/weekdays (`...18` daily events, 4 h after the 19:30Z settlement clock that carries the same print as the same-date weekly) are listed there; the descriptive sensitivity (output section 7 (i)) drops the one in the main sample.

## 6. Second sample: recorded frames from 2026-12-19 (DESCRIPTIVE; output section 8)

```
skipped K:KXWTI-26DEC2818: print none, rungs without result 14 (unsettled or no print: excluded)
skipped K:KXWTI-26DEC2918: print none, rungs without result 8 (unsettled or no print: excluded)
events: 5 settled WTI events from the recorded frames; frames are the engine's own (sizes exist, perps exist but are NOT used: fair uses the candle file as above); frame = last recorded frame with ts <= close - h (D7), so a frame is older than the target by up to the recording cadence.  Of these, closes at 23:30Z: 4 (their print is the 14:30 ET settlement, 4 h before the close, so T to the close over-counts 4 h of diffusion that never happens).
| h | events | Brier A | Brier B | A-B event mean (t) | P&L 3c cluster mean (clusters) | P&L 5c cluster mean (clusters) |
|---|---|---|---|---|---|---|
| 2 | 2 | 0.1216 | 0.1173 | +0.0043 (t +0.05) | +25.46 (2) | +25.46 (2) |
| 4 | 4 | 0.0873 | 0.0944 | -0.0071 (t -0.32) | +20.24 (4) | +20.24 (4) |
| 8 | 5 | 0.0921 | 0.0661 | +0.0260 (t +2.10) | -11.16 (4) | -11.29 (4) |
| 24 | 5 | 0.1928 | 0.1713 | +0.0215 (t +1.21) | -9.05 (5) | -4.47 (5) |
fewer than 10 events: no t-test is a verdict here.

```

## 7. Self-check, second code path (output section 9)

```
(a) loo_gen(starts=(0.003,)) vs the verbatim loo_fair on K:KXWTI-26DEC0114 h=4 (15 two-sided rungs): max abs difference 5.46e-07 (the multi-start version differs only if a start finds a lower cost)
(b) K:KXWTI-26DEC0114 h=4 frame 12-01 15:00Z: main path S 0.8470 sigma(real) 0.357865 T 4.5000 b -0.000352 | second path S 0.8470 sigma(real) 0.357865 T 4.5000 b -0.000352
    max |A_main - A_second| over the event's 12 scored rungs: 1.11e-16
    hand number 1: rung KXWTI-26DEC0114-T86.49 (K 86.49): S' = 0.8470 x 100 x (1 -0.000352) = 84.6702; s = 0.357865 x sqrt(4.5000 / 6188) = 0.009651; A = 1 - Phi((ln 86.49 - ln 84.6702) / 0.009651) = 0.013777 (main path 0.013777)
    hand number 2: event Brier A 0.186900 (main 0.186900), Brier B 0.046833 (main 0.046833); 5c entries 9 (main 9), mean P&L +0.8533 c (main +0.8533 c)
    hand number 3: first 5c entry in the table, K:KXWTI-26DEC0114 h=2 N side on KXWTI-26DEC0114-T85.49: ask 0.84 (yes) / 0.18 (no), outcome 1, fee-inclusive P&L by hand -19.0400 c vs main -19.0400 c
look-ahead audit over all valid cells: 0 cells with a spot candle ending after the frame ts or a frame later than close - h
basis input audit: cells whose basis used a close at or after the frame ts: 0 by construction (o['close'] < t); inconsistencies counted: 0
(c) cluster t, test h=8 m=5c: n 9, statistics.mean 17.402459 vs 17.402459, hand t 2.645854 vs cstat 2.645854 vs scipy ttest_1samp 2.645854
(c) cluster t, test h=4 m=3c: n 10, statistics.mean 14.526683 vs 14.526683, hand t 2.786121 vs cstat 2.786121 vs scipy ttest_1samp 2.786121
```

## 8. Implementation decisions the prereg left open (script docstring; fixed before any statistic, none tuned)

```
  D1 fee per contract = engine.fees.kalshi_fee(p, 100) / 100 (the 100-lot, rounded up to the cent, spread per contract; equals
     ceil(7 p (1-p) 100 - 1e-9) / 10000, checked on all 99 prices).  The task text's "/100" is per 100 contracts.
  D2 non-threshold rungs (KXWTIW has bracket 'between' and tail 'less' rungs): with G(K) = P(S > K) = Phi((ln S' - ln K)/s):
     greater(floor) = G(floor); less(cap) = 1 - G(cap); between(floor, cap) = G(floor) - G(cap), at the strike numbers as listed.
  D3 spot S_t = close of the last perp candle that ENDS at or before the frame ts (ts_open + 3600 <= t), allowed only if at most
     2 repo-open hours lie between that end and t (a stale spot skips the cell).
  D4 trading hours = hours outside the repo's weekend closure (Fri 22:00Z to Sun 23:00Z, scripts/backtest.py in_weekend_closure);
     T = those hours between t and the event close (fractional, closes are on :30).  H = 119 open hours x 52 weeks = 6188.
     Because the perp candle file never has a 23:00Z candle, T over-counts that daily hour by 1 h when it is inside the span
     (only the 24 h horizon and the 23:30Z closes cross it).  Kept literal; flagged in the caveats.
  D5 realised vol: sample sd (ddof 1) of close-to-close hourly log returns r_s = ln(c_s / c_{s-1h}) where candle s and candle s-1h
     both exist and both lie in repo-open hours (a missing hour, the closure, or a return across either is dropped = closed),
     over the last 167 repo-open hours (= 7 trading days x 119/5) before t; annualised by sqrt(H); floor 0.15; at least 24 returns
     or the cell is skipped (the candle file starts 2026-11-25 01:00Z, so the first events lack history).
  D6 basis b: one observation per distinct event CLOSE (a daily and a weekly on the same close share the print and the perp
     close) = (print/100) / (close of the last perp candle ending at or before that close, <= 2 repo-open hours stale) - 1;
     b(t) = mean over observations whose close < t, 0 while fewer than 3 observations exist.
  D7 frame = last hourly frame with ts <= close - h, no older than 90 min before that target (else the cell is skipped).
  D8 scored rungs: two-sided (yb, ya present, ya >= yb), spread <= 0.10, mid in [0.03, 0.97].  Entries use the same rungs.
     Entry cluster value = mean over that event's entries; events with no entry are not in that cell's cluster mean.
  D9 C = the scorer's loo_fair (research/notes/code/p6_ladder_event_scorer.py, copied verbatim) fitted to ALL two-sided rungs of
     the event in the frame (>= 5), predicting the held-out rung.  KXWTIW also has bracket rungs, which that function cannot
     take: loo_gen extends the identical fit (same (L, sd) lognormal, same bounds and start) to brackets; it is asserted equal
     to loo_fair on threshold-only ladders and uses sd starts (0.003, 0.01, 0.03), lowest cost.
  D10 log-loss clips probabilities to [0.001, 0.999].
  D11 split = events (distinct event ids with at least one valid cell) sorted by (close, id); first floor(n/2) = train, rest = test.
```

## 9. Caveats

* **Quotes** are the CLOSING best bid and ask of each hour (one quote an hour), sizes are 0, so a taker fill at the touch is an assumption and every P&L figure is an upper-bound style estimate; a rung with no candle that hour is absent. One-sided records (counted in the hygiene block) are not scored.
* **Small sample**: pooled WTI events with a valid cell are in the overlap block; train and test halves are the first and last half by close; per-event P&L has a large sd (see the table), so a t-statistic over so few clusters is fragile and the bootstrap CI is only as good as the events.
* **Basis b** is the mean of a noisy per-close ratio (see the basis block): its sd across closes is larger than the sd the 30-minute timing mismatch alone would give, and the train half runs mostly on b = 0 or on a mean of very few closes, while the test half runs on a stable positive b. That the test half has the better b is a hypothesis about why the halves differ; it was not tested here.
* **23:30Z closes**: the Dec-18 `18` daily event (in the main sample) and the four recorded `18` dailies close 4 h after the print's settlement clock, so T to the close over-counts diffusion that never happens and the ladder is already settled at the 2 h and 4 h frames; kept as frozen (close = K_event), sensitivity in output section 7 (i).
* **T** counts the 23:00Z hour although the perp file never has a candle in it (decision D4), over-stating T by one hour only in spans that contain it (the 24 h horizon and the 23:30Z closes).
* **KXWTIW** (bracket rungs): the model and the leave-one-out fit are extended to `between` and `less` rungs (decisions D2, D9); too few events to test.
* The prereg set the Brent series too; this note covers WTI only (the Brent run is a separate file).
