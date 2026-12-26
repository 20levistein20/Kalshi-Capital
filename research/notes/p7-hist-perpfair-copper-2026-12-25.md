# P7 copper: does a perp-built fair price the KXCOPPERD / KXCOPPERW ladders better than the ladder's own mid, on Kalshi's own history?

Quant P7 (copper), paper only, read-only. Pre-registration (written before any score was computed): `research/notes/p7-hist-perpfair-copper-2026-12-25.prereg.txt`, a declared fork of desk P1's Brent/WTI prereg. Script: `research/notes/code/p7_hist_perpfair_copper.py`. Full output: `research/notes/p7_hist_perpfair_copper.out.txt` (two runs byte-identical, and identical under a different hash seed). Every figure below is pasted from that output; the prose only restates what the pasted lines show.

## Summary (verdict first)

**Verdict: UNPROVEN, with no sign of an edge, and the bar to build a copper bot is NOT met by any of the three models at any horizon. Recommendation: NO, this evidence does not justify a copper bot.**

1. **Sample.** The perp candle file starts 2026-11-25, so only the ladders that close after it can be priced by the perp fair: 18 of the 84 history events (D 14, W 4), 17 clusters with a model fair at h = 2 (train 8, test 9). History frames exist for 84 events, but 66 of them closed before the first candle, so they have ladder quotes and no perp. The 30-cluster "candidate" bar needs 13 more clusters; no cell can be a candidate. Section 4 of the output:

```
4. OVERLAP: clusters and rungs actually available (history frames x perp candles)
universe (history clusters with a valid model fair at h = 2): 17 -> train 8 (closes Thu 11-26 19:30 .. Mon 12-07 22:00), test 9 (closes Tue 12-08 22:00 .. Fri 12-18 22:00)
  COPPER   universe clusters 17
  COPPERD  universe clusters 13
  COPPERW  universe clusters 4   <-- FEWER THAN 10: descriptive only
history clusters closing after the first candle: 18; with no model fair at h = 2: 1
  those without a fair at h=2: [('Wed 11-25 22:00', ['few_returns'])]
reasons an (event, h) cell is not evaluated, over ALL history events (key (h, reason): count): {(2, 'few_returns'): 1, (2, 'no_frame'): 66, (4, 'few_returns'): 1, (4, 'no_frame'): 66, (8, 'few_returns'): 1, (8, 'no_frame'): 66, (24, 'few_returns'): 1, (24, 'no_frame'): 67, (24, 'stale_spot'): 3}
```

2. **Brier, model against the ladder mid (negative = model better).** The frozen model M0 has a Brier above the mid's at 2, 4 and 8 hours and level at 24; the only cells whose CI excludes 0 are on the wrong side (ALL, h = 2, M0 and V1). On the test half no cell excludes 0 in either direction. V1 (basis off) is within a few thousandths of M0 at every horizon, so the basis correction is not what drives the result. V2 (same perp centre, the ladder's own fitted vol) is mixed in sign around the mid. Primary series, ALL clusters then TEST clusters:

```
[ALL   h= 2 M0] vs B, scored rungs: clusters 17 rungs  80 | Brier model 0.1153 B 0.0852 | model-B n=17 mean +0.0302 sd 0.0605 t +2.06 CI[+0.0014,+0.0580] -> unproven
[ALL   h= 2 V1] vs B, scored rungs: clusters 17 rungs  80 | Brier model 0.1150 B 0.0852 | model-B n=17 mean +0.0298 sd 0.0564 t +2.18 CI[+0.0026,+0.0550] -> unproven
[ALL   h= 2 V2] vs B, scored rungs: clusters 15 rungs  75 | Brier model 0.1011 B 0.0862 | model-B n=15 mean +0.0149 sd 0.0828 t +0.70 CI[-0.0227,+0.0571] -> no edge
[ALL   h= 4 M0] vs B, scored rungs: clusters 17 rungs 123 | Brier model 0.1035 B 0.0950 | model-B n=17 mean +0.0085 sd 0.0292 t +1.20 CI[-0.0046,+0.0222] -> unproven
[ALL   h= 4 V1] vs B, scored rungs: clusters 17 rungs 123 | Brier model 0.1011 B 0.0950 | model-B n=17 mean +0.0061 sd 0.0321 t +0.78 CI[-0.0085,+0.0210] -> no edge
[ALL   h= 4 V2] vs B, scored rungs: clusters 16 rungs 120 | Brier model 0.0870 B 0.0912 | model-B n=16 mean -0.0042 sd 0.0269 t -0.62 CI[-0.0164,+0.0087] -> no edge
[ALL   h= 8 M0] vs B, scored rungs: clusters 17 rungs 216 | Brier model 0.1060 B 0.0958 | model-B n=17 mean +0.0102 sd 0.0388 t +1.08 CI[-0.0080,+0.0277] -> unproven
[ALL   h= 8 V1] vs B, scored rungs: clusters 17 rungs 216 | Brier model 0.1034 B 0.0958 | model-B n=17 mean +0.0076 sd 0.0363 t +0.86 CI[-0.0098,+0.0233] -> no edge
[ALL   h= 8 V2] vs B, scored rungs: clusters 17 rungs 216 | Brier model 0.1012 B 0.0958 | model-B n=17 mean +0.0054 sd 0.0405 t +0.55 CI[-0.0129,+0.0240] -> no edge
[ALL   h=24 M0] vs B, scored rungs: clusters 13 rungs 164 | Brier model 0.1300 B 0.1296 | model-B n=13 mean +0.0004 sd 0.0173 t +0.09 CI[-0.0090,+0.0089] -> no edge
[ALL   h=24 V1] vs B, scored rungs: clusters 13 rungs 164 | Brier model 0.1301 B 0.1296 | model-B n=13 mean +0.0005 sd 0.0185 t +0.09 CI[-0.0096,+0.0094] -> no edge
[ALL   h=24 V2] vs B, scored rungs: clusters 13 rungs 164 | Brier model 0.1255 B 0.1296 | model-B n=13 mean -0.0041 sd 0.0102 t -1.46 CI[-0.0099,+0.0005] -> unproven
```
```
[test  h= 2 M0] vs B, scored rungs: clusters  9 rungs  41 | Brier model 0.1122 B 0.0977 | model-B n=9 mean +0.0145 sd 0.0647 t +0.67 CI[-0.0266,+0.0520] -> unproven
[test  h= 2 V1] vs B, scored rungs: clusters  9 rungs  41 | Brier model 0.1103 B 0.0977 | model-B n=9 mean +0.0126 sd 0.0656 t +0.58 CI[-0.0291,+0.0508] -> unproven
[test  h= 2 V2] vs B, scored rungs: clusters  7 rungs  36 | Brier model 0.1001 B 0.1034 | model-B n=7 mean -0.0033 sd 0.0804 t -0.11 CI[-0.0593,+0.0496] -> unproven
[test  h= 4 M0] vs B, scored rungs: clusters  9 rungs  61 | Brier model 0.1164 B 0.1064 | model-B n=9 mean +0.0101 sd 0.0328 t +0.92 CI[-0.0103,+0.0294] -> unproven
[test  h= 4 V1] vs B, scored rungs: clusters  9 rungs  61 | Brier model 0.1143 B 0.1064 | model-B n=9 mean +0.0079 sd 0.0361 t +0.66 CI[-0.0146,+0.0291] -> unproven
[test  h= 4 V2] vs B, scored rungs: clusters  8 rungs  58 | Brier model 0.1127 B 0.1001 | model-B n=8 mean +0.0126 sd 0.0211 t +1.69 CI[-0.0001,+0.0269] -> unproven
[test  h= 8 M0] vs B, scored rungs: clusters  9 rungs 114 | Brier model 0.1097 B 0.1069 | model-B n=9 mean +0.0028 sd 0.0417 t +0.20 CI[-0.0237,+0.0270] -> unproven
[test  h= 8 V1] vs B, scored rungs: clusters  9 rungs 114 | Brier model 0.1101 B 0.1069 | model-B n=9 mean +0.0032 sd 0.0421 t +0.23 CI[-0.0239,+0.0271] -> unproven
[test  h= 8 V2] vs B, scored rungs: clusters  9 rungs 114 | Brier model 0.1069 B 0.1069 | model-B n=9 mean -0.0000 sd 0.0401 t -0.00 CI[-0.0259,+0.0231] -> unproven
[test  h=24 M0] vs B, scored rungs: clusters  8 rungs  95 | Brier model 0.1304 B 0.1315 | model-B n=8 mean -0.0012 sd 0.0181 t -0.18 CI[-0.0146,+0.0090] -> unproven
[test  h=24 V1] vs B, scored rungs: clusters  8 rungs  95 | Brier model 0.1304 B 0.1315 | model-B n=8 mean -0.0012 sd 0.0199 t -0.17 CI[-0.0159,+0.0101] -> unproven
[test  h=24 V2] vs B, scored rungs: clusters  8 rungs  95 | Brier model 0.1264 B 0.1315 | model-B n=8 mean -0.0051 sd 0.0122 t -1.18 CI[-0.0142,+0.0015] -> unproven
```

3. **Does acting on disagreements make money?** No cell shows it. Test-half 5c means for M0 are around zero or negative with CIs of tens of cents; the 5c cell with the best test mean (h = 8, +2.89) rests on 5 clusters. No cell reaches the prereg's "candidate" bar (30 clusters, t >= 3.300). The "no edge" labels on the ALL rows (|t| < 1 on at least 10 clusters) are mechanical and weak: the bootstrap CIs are tens of cents wide. Primary series, header then ALL and TEST rows (cents per contract, net of the taker fee):

```
sample mdl  h    m |   ent  clus  clall   mean_c      sd       t   win%          boot95 CI | verdict   | DESCRIPTIVE cluster mean at 100-lot fee
ALL    M0   2   3c |    60    17     17    -7.02   20.96   -1.38  23.3%     [-16.48,+2.86] | unproven  | -6.49
ALL    M0   2   5c |    56    17     17    -7.03   21.01   -1.38  23.2%     [-16.42,+3.04] | unproven  | -6.52
ALL    M0   4   3c |    76    17     17    +2.12   15.24   +0.57  22.4%      [-4.86,+8.80] | no edge   | +2.63
ALL    M0   4   5c |    59    16     17    +4.07   23.12   +0.70  18.6%     [-5.85,+15.59] | no edge   | +4.58
ALL    M0   8   3c |    94    14     17    -3.51   19.66   -0.67  29.8%     [-13.22,+6.67] | no edge   | -3.03
ALL    M0   8   5c |    69    13     17    -3.69   23.75   -0.56  31.9%     [-15.90,+8.90] | no edge   | -3.23
ALL    M0  24   3c |    35     8     13    -3.76   29.27   -0.36  20.0%    [-18.64,+17.64] | unproven  | -3.30
ALL    M0  24   5c |    16     5     13    +5.79   44.86   +0.29  12.5%    [-20.07,+45.52] | unproven  | +6.09
test   M0   2   3c |    31     9      9    -1.14   24.16   -0.14  35.5%    [-14.83,+14.14] | unproven  | -0.62
test   M0   2   5c |    28     9      9    -0.39   23.72   -0.05  39.3%    [-13.99,+14.74] | unproven  | +0.12
test   M0   4   3c |    35     9      9    +0.75   18.54   +0.12  22.9%    [-10.47,+12.29] | unproven  | +1.22
test   M0   4   5c |    24     8      9    -2.76   19.58   -0.40  12.5%    [-13.41,+10.85] | unproven  | -2.25
test   M0   8   3c |    37     6      9    +0.60   23.64   +0.06  45.9%    [-15.72,+18.34] | unproven  | +1.10
test   M0   8   5c |    28     5      9    +2.89   28.61   +0.23  46.4%    [-18.74,+24.53] | unproven  | +3.34
test   M0  24   3c |     6     3      8   -16.33   10.69   -2.65   0.0%     [-28.00,-7.00] | unproven  | -15.76
test   M0  24   5c |     2     1      8   -13.00     n/a     n/a   0.0%                n/a | unproven  | -12.74
```

4. **The vol-ratio diagnostic (how P7-01 failed): the model's vol does NOT sit under the ladder's here. It sits above it, at every horizon.** Median model log-sd / the ladder's own fitted log-sd (R) is above 1 at all four horizons, no horizon is "UNDER" (median R < 0.9), and the floor never binds. The ratio is largest at 2 and 4 hours, where the ladder's fitted vol falls well below the model's flat 7-day hourly vol. So the P7-01 failure mode (a fair whose vol is below the market's, hence a fair that only wins by being cheap on the way up) is not present in this model; the opposite miscalibration is, and it costs Brier near the close.

```
VOL-RATIO SUMMARY (model log-sd / the ladder's own fitted log-sd, one value per evaluated event cell with a >= 5-rung fit; DESCRIPTIVE diagnostic frozen in the prereg; 'UNDER' = median R < 0.9)
  h= 2 cells 15 (clusters 15): median R 1.848  min 0.658  max 2.491 | R < 1: 1  R < 0.9: 1  R < 0.75: 1 | median model sigma 0.341, median ladder-fitted annualised 0.165 | not under | floor binds 0.0%
  h= 4 cells 16 (clusters 16): median R 1.683  min 0.753  max 2.165 | R < 1: 1  R < 0.9: 1  R < 0.75: 0 | median model sigma 0.337, median ladder-fitted annualised 0.184 | not under | floor binds 0.0%
  h= 8 cells 17 (clusters 17): median R 1.185  min 0.774  max 1.459 | R < 1: 4  R < 0.9: 1  R < 0.75: 0 | median model sigma 0.326, median ladder-fitted annualised 0.296 | not under | floor binds 0.0%
  h=24 cells 13 (clusters 13): median R 1.197  min 0.900  max 1.486 | R < 1: 1  R < 0.9: 1  R < 0.75: 0 | median model sigma 0.318, median ladder-fitted annualised 0.277 | not under | floor binds 0.0%
  ladder fits whose sd sits at an optimiser bound (5e-4 or 0.2): 0 of 61 fitted cells
```

5. **What does carry information, and what does not.** Pricing at the ladder's own vol (V2) removes the over-dispersion, and the Brier difference to the mid and to the ladder's own leave-one-out fit (C) is then mixed in sign and inside the CIs at every horizon on the ALL and TEST samples; the perp-centre-only fair shows no stable gain over the ladder's own centre. B (the mid) and C (the ladder's leave-one-out fit) are indistinguishable. Common-set differences, ALL clusters (B-C, M0-V2, V2-C):

```
[ALL h= 2] B-C  n=15 mean -0.0057 sd 0.0223 t -0.99 CI[-0.0168,+0.0054]
[ALL h= 2] M0-V2 n=15 mean +0.0152 sd 0.0332 t +1.77 CI[-0.0021,+0.0294]   (centre-and-vol vs centre only)
[ALL h= 2] V2-C n=15 mean +0.0092 sd 0.0718 t +0.49 CI[-0.0226,+0.0463]   (same ladder vol, perp centre vs the ladder's own centre)
[ALL h= 4] B-C  n=16 mean +0.0023 sd 0.0095 t +0.97 CI[-0.0025,+0.0066]
[ALL h= 4] M0-V2 n=16 mean +0.0159 sd 0.0199 t +3.21 CI[+0.0065,+0.0254]   (centre-and-vol vs centre only)
[ALL h= 4] V2-C n=16 mean -0.0019 sd 0.0211 t -0.36 CI[-0.0117,+0.0083]   (same ladder vol, perp centre vs the ladder's own centre)
[ALL h= 8] B-C  n=17 mean +0.0004 sd 0.0033 t +0.54 CI[-0.0010,+0.0020]
[ALL h= 8] M0-V2 n=17 mean +0.0048 sd 0.0070 t +2.84 CI[+0.0016,+0.0079]   (centre-and-vol vs centre only)
[ALL h= 8] V2-C n=17 mean +0.0058 sd 0.0390 t +0.61 CI[-0.0116,+0.0242]   (same ladder vol, perp centre vs the ladder's own centre)
[ALL h=24] B-C  n=13 mean -0.0002 sd 0.0015 t -0.41 CI[-0.0010,+0.0006]
[ALL h=24] M0-V2 n=13 mean +0.0045 sd 0.0114 t +1.44 CI[-0.0015,+0.0103]   (centre-and-vol vs centre only)
[ALL h=24] V2-C n=13 mean -0.0043 sd 0.0098 t -1.57 CI[-0.0098,+0.0002]   (same ladder vol, perp centre vs the ladder's own centre)
```

The one place V2 looked good did not replicate: at h = 4 the TRAIN half has V2 better than the mid and than C with CIs that exclude 0, and the TEST half has it the other way. Train then test, h = 4:

```
[train h= 4 V2] vs B, scored rungs: clusters  8 rungs  62 | Brier model 0.0612 B 0.0822 | model-B n=8 mean -0.0210 sd 0.0215 t -2.77 CI[-0.0338,-0.0064] -> unproven
[test  h= 4 V2] vs B, scored rungs: clusters  8 rungs  58 | Brier model 0.1127 B 0.1001 | model-B n=8 mean +0.0126 sd 0.0211 t +1.69 CI[-0.0001,+0.0269] -> unproven
[train h= 4] V2-C n=8 mean -0.0156 sd 0.0160 t -2.75 CI[-0.0252,-0.0044]   (same ladder vol, perp centre vs the ladder's own centre)
[test h= 4] V2-C n=8 mean +0.0118 sd 0.0164 t +2.03 CI[+0.0026,+0.0234]   (same ladder vol, perp centre vs the ladder's own centre)
```

## Recommendation (yes/no)

**No.** On 17 history clusters over four weeks the perp fair is no better than the ladder mid at any horizon, loses on Brier at the short horizons, makes no money net of the fee in a way that distinguishes itself from zero, and the one control that removes its vol mismatch (V2) shows the perp centre adds nothing measurable beyond the ladder's own. None of this proves the absence of an edge ("unproven" is the right word, the CIs are wide), but there is nothing to seat. Do not build a copper bot from this idea on this evidence.

## What would change it
* **More clusters.** The bar needs 30; the history universe has 17 and the output prints how many are short (section 8). The recorded sample adds 4 settled clusters (below, descriptive only) and cannot be pooled as is (different frame cadence).
* **A longer candle history.** 66 of the 84 history events cannot be scored by a perp fair because the candle file starts on 2026-11-25. If Engineering can backfill `KXCOPPERPERP` hourly candles to August (not verified: I did not check whether the venue serves them), the same frozen script scores them with no change.
* **A vol that matches the ladder's horizon** would be a NEW pre-registration, not a rerun. The post-hoc line in section 9e shows why the flat vol is wrong near the close (the last two hourly returns before a 22:00Z close have far lower RMS than the average), but V2 already shows that fixing the vol alone leaves nothing over the ladder's own centre on this sample. Only a test with many more clusters could say whether the centre information is worth a bot.
* **Depth and fills.** History quotes are one closing bid and ask per hour with sizes 0. A positive result here would still need a fill model; a negative one does not.

## What was run (as frozen)

Declared fork of the P1 design with copper constants. Fair M0: spot = close of the perp candle that ends at or before the frame ts (rejected if older than 3 h), T = open perp hours to the close (observed schedule), sigma = RMS of hourly returns over the 7 latest trading dates annualised on open hours, floored at 0.15 (inherited from P1, chosen before any copper return was computed; never binding), expanding basis from prints already public at the frame ts (0 until 3 closes), K_eff = K + 0.005. Alternatives: B ladder mid, C the scorer's leave-one-out fit. Variants (three models in total): M0, V1 basis off, V2 vol-matched control. Rung filter: two-sided, spread <= 0.10, mid in [0.03, 0.97]. Entry: YES if fair - ask - fee >= m, NO if (1 - fair) - noask - fee >= m, m in {3c, 5c}, held to settlement. Cluster = one close (nested rungs are one bet; the 12-24 daily and weekly share a close and are merged, which only matters in the recorded sample). Bootstrap: 10,000 resamples of clusters, seed 20261225. Bonferroni over 36 reported cells per sample; the bar is max(3.3, z):

```
   Bonferroni over the 36 reported cells per sample (3 models x 4 horizons x {Brier, P&L 3c, P&L 5c}): z = 3.197; bar used for 'candidate' = max(3.3, z) = 3.300
```

## Data checks (output sections 1 to 3)

Units: perp candles are USD/lb on the same scale as the strikes and prints (no /100 as for Brent):

```
UNITS check: strikes in the scoreable history frames 5.06..6.02 USD/lb; prints 5.30..5.69; perp candle closes 5.2643..5.7185 (same scale, no /100)
```
```
history markets.jsonl lines for KXCOPPERD/KXCOPPERW: 3918, distinct ids 3918, ids with more than one line: 0 (history_markets keeps the first)
events with two market ids at the same strike: 0
rung-quote observations in HISTORY copper frames (from the first candle): 18776; two-sided 16143; bid only 889; ask only 1744; neither 0; crossed (ya < yb, among two-sided) 0
history two-sided quotes with a stored NO ask: 16143, of which na != 1 - yb: 0
history rungs without print or result: 0; rungs with print == strike (ties): 34; rungs whose result differs from (print > strike): 0
panel.outcomes vs history result disagreements: 0
clusters with more than one event (shared close): [('Thu 12-24 18:45', ['KXCOPPERD-26DEC2413', 'KXCOPPERW-26DEC2413'])]
```

Ties (print == strike) settle NO, consistent with "strictly above", which is why the fair uses K + 0.005. The perp trades about 24 hours on weekdays (no daily break, a Thursday 09:00-11:00Z gap, a Friday hour 23:00Z gap, nothing at the weekend), unlike Brent (measured from the candles, not assumed):

```
observed weekly schedule: hour slots counted open (>= 75% of weekday-matched dates 2026-11-30..12-23): 117 per week; H = 6104.9 open hours/year (the perp's observed trading-time year)
annualisation basis: vols here are per sqrt(open-hour year, H = 6104.9 h); the desk's earlier copper notes use a wall-clock year (8766 h) with closed hours removed from T, so a vol on that basis = a vol here x sqrt(6104.9/8766) = x 0.835
  Mon open slots 24, closed hour-starts (Z): []
  Tue open slots 24, closed hour-starts (Z): []
  Wed open slots 24, closed hour-starts (Z): []
  Thu open slots 22, closed hour-starts (Z): [9, 10]
  Fri open slots 23, closed hour-starts (Z): [23]
  Sat open slots 0, closed hour-starts (Z): all
  Sun open slots 0, closed hour-starts (Z): all
```

Vols in this note are per sqrt(open-hour year), so they are not directly comparable to the desk's earlier wall-clock-year figures; the conversion is printed (the vol ratio R is basis-free):

```
annualisation basis: vols here are per sqrt(open-hour year, H = 6104.9 h); the desk's earlier copper notes use a wall-clock year (8766 h) with closed hours removed from T, so a vol on that basis = a vol here x sqrt(6104.9/8766) = x 0.835
```

### Basis and floor sanity (train half is for these only)

The expanding basis is small next to the model's own diffusion (basis sd over model sd in section 9d: 0.39 at 2 hours down to 0.12 at 24), and V1 (basis off) is within a few thousandths of M0 on Brier, so the basis is not what decides the result.

```
basis over 19 closes: mean 0.029%, sd 0.234%, min -0.429%, max 0.488%; consecutive-change jumps >= 0.5pp (descriptive threshold, set before running): [('Fri 12-04 22:00', 0.918), ('Fri 12-11 22:00', 0.612)]
  basis b_e: sd across the 19 closes 0.234%; mean 0.029%
  h= 2 model sd of the move to the close: median 0.597% (min 0.504%, max 0.963%); basis sd / median model sd = 0.39
  h= 4 model sd of the move to the close: median 0.849% (min 0.716%, max 1.260%); basis sd / median model sd = 0.28
  h= 8 model sd of the move to the close: median 1.179% (min 1.009%, max 1.759%); basis sd / median model sd = 0.20
  h=24 model sd of the move to the close: median 1.991% (min 1.684%, max 2.533%); basis sd / median model sd = 0.12
```
```
realised vol (annualised on open hours, before the floor) over evaluated cells: min 0.278 median 0.328 max 0.465; below the 0.15 floor in 0 of 64 cells
  train cells 29: realised vol min 0.341 median 0.369 max 0.465, floor binds in 0; basis b used: min -0.173% median 0.000% max 0.000%
  test cells 35: realised vol min 0.278 median 0.309 max 0.340, floor binds in 0; basis b used: min -0.063% median -0.027% max -0.018%
floor binds per horizon (share of evaluated universe cells; > 10% = FLOOR-DRIVEN): {2: '0.0%', 4: '0.0%', 8: '0.0%', 24: '0.0%'}
look-ahead check: evaluated cells whose basis uses a print published after the frame ts: 0 (by construction); (cell, close) pairs with a close before the frame but the print not yet public, hence NOT used: 0
```

## Vol ratio per cluster (the frozen diagnostic, one row per cluster)

R = model log-sd / the ladder's own fitted log-sd (all two-sided uncrossed rungs, at least 5). R > 1 means the model's vol is ABOVE the ladder's. Columns h = 2, 4, 8, 24 hours before the close:

```
VOL-RATIO PER CLUSTER (R = model log-sd / the ladder's own fitted log-sd; n/a = fewer than 5 two-sided uncrossed rungs or no model fair; events sharing a close are shown separately)
close              split |    h=2    h=4    h=8   h=24
Thu 11-26 19:30 D  train |   1.41   1.11   1.13    n/a
Fri 11-27 19:45 W  train |   1.70   1.51   1.44   1.28
Mon 11-30 22:00 D  train |   2.49   1.99   1.20    n/a
Tue 12-01 22:00 D  train |   2.36   2.17   1.38   1.41
Wed 12-02 22:00 D  train |   2.35   2.02   1.46   1.49
Thu 12-03 22:00 D  train |   2.33   2.04   1.40   1.38
Fri 12-04 22:00 W  train |   2.24   2.06   1.19   1.26
Mon 12-07 22:00 D  train |   1.82   1.97   1.27    n/a
Tue 12-08 22:00 D  test  |   1.84   1.67   1.19   1.47
Wed 12-09 22:00 D  test  |   0.66   0.75   0.77   1.07
Thu 12-10 22:00 D  test  |   1.80   1.52   1.05   0.90
Fri 12-11 22:00 W  test  |    n/a   1.67   1.02   1.05
Mon 12-14 22:00 D  test  |   1.90   1.44   1.00    n/a
Tue 12-15 22:00 D  test  |   1.71   1.70   0.96   1.04
Wed 12-16 22:00 D  test  |   1.85   1.64   0.95   1.00
Thu 12-17 22:00 D  test  |   2.09   1.77   1.17   1.16
Fri 12-18 22:00 W  test  |    n/a    n/a   1.25   1.20
```

The one cluster with R below 1 at 2, 4 and 8 hours is Wed 12-09 22:00, where the ladder's fitted vol exceeds the model's. Its four rows of the detail table (section 5: frame, inputs, R, then Brier of M0 / V1 / V2 / B / C and entry counts; the columns are labelled in the output):

```
close              split   h frame_ts            S     b%    T_h   nret stale   two  scr   wC |    sig   lann     R   hsd%   lsd% |   brM0   brV1   brV2    brB    brC    rms |  e3  e5
Wed 12-09 22:00D   test    2 Wed 12-09 20:00 5.6557 -0.035   2.00    159   0.0    11    8    8 |  0.278  0.423  0.66  0.504  0.766 | 0.1679 0.1575 0.1490 0.2543 0.2405 0.0478 |   7   7
Wed 12-09 22:00D   test    4 Wed 12-09 18:00 5.6581 -0.035   4.00    157   0.0    17   15   15 |  0.280  0.372  0.75  0.716  0.951 | 0.0769 0.0726 0.0769 0.0777 0.0747 0.0167 |   4   0
Wed 12-09 22:00D   test    8 Wed 12-09 14:00 5.6196 -0.035   8.00    153   0.0    18   16   16 |  0.279  0.360  0.77  1.009  1.303 | 0.1552 0.1502 0.1457 0.0855 0.0904 0.0242 |   9   7
Wed 12-09 22:00D   test   24 Tue 12-08 22:00 5.5835 -0.031  24.00    160   0.0    10    9    9 |  0.285  0.267  1.07  1.787  1.672 | 0.3011 0.2969 0.3094 0.3414 0.3405 0.0100 |   0   0
```

Per cluster inputs, Brier of every alternative and entry counts for all clusters are in section 5.

Post-hoc and descriptive (NOT pre-registered, written after seeing the ratios; no model and no P&L cell uses it): the perp's hourly return RMS by hour of day, which is where the ladder's lower near-close vol seems to come from:

```
  all consecutive-candle returns 493: annualised RMS 0.297
  by candle end hour (Z): 00:0.11(n16) 01:0.21(n16) 02:0.17(n21) 03:0.64(n22) 04:0.55(n22) 05:0.27(n22) 06:0.14(n22) 07:0.34(n22) 08:0.31(n22) 09:0.22(n22) 10:0.31(n17) 11:0.28(n17) 12:0.21(n17) 13:0.21(n22) 14:0.23(n22) 15:0.33(n22) 16:0.40(n22) 17:0.30(n22) 18:0.25(n22) 19:0.23(n22) 20:0.14(n22) 21:0.14(n21) 22:0.20(n19) 23:0.17(n19)
  the last two returns before a 22:00Z close (ending 21:00 and 22:00): annualised RMS 0.171 (n 40); the last four (ending 19-22): 0.181 (n 84); ratio to all returns 0.58 and 0.61
```

## Pass bar to build a bot (test half), all 12 (model, horizon) combinations

```
pass bar to build a bot (test half): model beats ladder mid on Brier with the cluster bootstrap CI wholly below 0,
AND >= 10 test entries on >= 8 clusters with positive mean at m = 5c; a FLOOR-DRIVEN horizon cannot pass.  All 12 (model, horizon) combinations:
  M0 h= 2  Brier model-B n=9 mean +0.0145 CI[-0.0266,+0.0520] wholly below 0: no | 5c: entries 28 clusters 9 mean -0.39 positive: no | not floor-driven: yes | PASS: no
  M0 h= 4  Brier model-B n=9 mean +0.0101 CI[-0.0103,+0.0294] wholly below 0: no | 5c: entries 24 clusters 8 mean -2.76 positive: no | not floor-driven: yes | PASS: no
  M0 h= 8  Brier model-B n=9 mean +0.0028 CI[-0.0237,+0.0270] wholly below 0: no | 5c: entries 28 clusters 5 mean +2.89 positive: yes | not floor-driven: yes | PASS: no
  M0 h=24  Brier model-B n=8 mean -0.0012 CI[-0.0146,+0.0090] wholly below 0: no | 5c: entries 2 clusters 1 mean -13.00 positive: no | not floor-driven: yes | PASS: no
  V1 h= 2  Brier model-B n=9 mean +0.0126 CI[-0.0291,+0.0508] wholly below 0: no | 5c: entries 28 clusters 9 mean -0.39 positive: no | not floor-driven: yes | PASS: no
  V1 h= 4  Brier model-B n=9 mean +0.0079 CI[-0.0146,+0.0291] wholly below 0: no | 5c: entries 26 clusters 8 mean -1.42 positive: no | not floor-driven: yes | PASS: no
  V1 h= 8  Brier model-B n=9 mean +0.0032 CI[-0.0239,+0.0271] wholly below 0: no | 5c: entries 29 clusters 5 mean +4.10 positive: yes | not floor-driven: yes | PASS: no
  V1 h=24  Brier model-B n=8 mean -0.0012 CI[-0.0159,+0.0101] wholly below 0: no | 5c: entries 3 clusters 1 mean -11.33 positive: no | not floor-driven: yes | PASS: no
  V2 h= 2  Brier model-B n=7 mean -0.0033 CI[-0.0593,+0.0496] wholly below 0: no | 5c: entries 15 clusters 6 mean -2.73 positive: no | not floor-driven: yes | PASS: no
  V2 h= 4  Brier model-B n=8 mean +0.0126 CI[-0.0001,+0.0269] wholly below 0: no | 5c: entries 8 clusters 4 mean -26.06 positive: no | not floor-driven: yes | PASS: no
  V2 h= 8  Brier model-B n=9 mean -0.0000 CI[-0.0259,+0.0231] wholly below 0: no | 5c: entries 26 clusters 5 mean +2.33 positive: yes | not floor-driven: yes | PASS: no
  V2 h=24  Brier model-B n=8 mean -0.0051 CI[-0.0142,+0.0015] wholly below 0: no | 5c: entries 0 clusters 0 mean n/a positive: no | not floor-driven: yes | PASS: no
PASS BAR MET (a pass with a neighbouring horizon of the same model also passing): NO
single-cell passes, not a bot (12 looks): none
```

## Test half, V1 and V2 rows (the other two models; the same primary series)

```
sample mdl  h    m |   ent  clus  clall   mean_c      sd       t   win%          boot95 CI | verdict   | DESCRIPTIVE cluster mean at 100-lot fee
test   V1   2   3c |    33     9      9    +1.46   24.10   +0.18  36.4%    [-12.49,+16.51] | unproven  | +1.97
test   V1   2   5c |    28     9      9    -0.39   23.72   -0.05  39.3%    [-13.99,+14.74] | unproven  | +0.12
test   V1   4   3c |    35     9      9    -1.40   19.35   -0.22  20.0%    [-12.93,+11.02] | unproven  | -0.95
test   V1   4   5c |    26     8      9    -1.42   20.33   -0.20  11.5%    [-12.49,+13.05] | unproven  | -0.93
test   V1   8   3c |    40     7      9    -2.86   23.45   -0.32  42.5%    [-17.90,+13.62] | unproven  | -2.37
test   V1   8   5c |    29     5      9    +4.10   27.98   +0.33  48.3%    [-16.78,+24.99] | unproven  | +4.56
test   V1  24   3c |     8     3      8    -8.37   22.06   -0.66  12.5%    [-28.00,+15.50] | unproven  | -7.83
test   V1  24   5c |     3     1      8   -11.33     n/a     n/a   0.0%                n/a | unproven  | -10.98
test   V2   2   3c |    23     7      9    +6.42   31.16   +0.54  65.2%    [-15.87,+26.60] | unproven  | +6.93
test   V2   2   5c |    15     6      9    -2.73   38.70   -0.17  53.3%    [-29.89,+26.23] | unproven  | -2.28
test   V2   4   3c |    11     5      9   -34.45   20.60   -3.74  18.2%    [-46.70,-15.75] | unproven  | -34.01
test   V2   4   5c |     8     4      9   -26.06   19.16   -2.72  25.0%     [-40.12,-7.06] | unproven  | -25.58
test   V2   8   3c |    35     5      9    +4.46   26.45   +0.38  48.6%    [-14.92,+24.47] | unproven  | +4.96
test   V2   8   5c |    26     5      9    +2.33   34.94   +0.15  46.2%    [-23.63,+28.32] | unproven  | +2.79
test   V2  24   3c |     2     1      8   +15.50     n/a     n/a  50.0%                n/a | unproven  | +15.96
test   V2  24   5c |     0     0      8      n/a     n/a     n/a   nan%                n/a | unproven  | n/a
```

Share of M0's 5c entries that V2 (same centre, the ladder's own vol) also takes on the same side: fewer than half at 2 and 4 hours, 69.6% at 8, none at 24, so most of M0's short-horizon entries are a vol disagreement rather than a centre disagreement:

```
  h= 2 M0 entries with a V2 value 53, also taken by V2 on the same side 24 (45.3%); M0 entries with no V2 value (< 5 two-sided rungs) 3
  h= 4 M0 entries with a V2 value 57, also taken by V2 on the same side 20 (35.1%); M0 entries with no V2 value (< 5 two-sided rungs) 2
  h= 8 M0 entries with a V2 value 69, also taken by V2 on the same side 48 (69.6%); M0 entries with no V2 value (< 5 two-sided rungs) 0
  h=24 M0 entries with a V2 value 16, also taken by V2 on the same side 0 (0.0%); M0 entries with no V2 value (< 5 two-sided rungs) 0
```

## Descriptive extras (not tested)

**Second sample: RECORDED frames from 2026-12-19, clearly labelled, 4 clusters.** Snapshot frames at about 30-minute cadence (not hour closes), sizes ignored, the same M0 from the same candles (the frames' own perp ref is only printed next to the candle spot in the detail table, no model uses it). Too few clusters to test anything; nothing here confirms or contradicts the history result:

```
second-sample cluster stats (Brier M0 - B pooled over each cluster's events; 5c P&L of M0); n is tiny, descriptive only:
  h= 2 Brier M0-B n=4 mean +0.0430 sd 0.0767 t +1.12 CI[-0.0297,+0.1059] | 5c P&L n=4 mean -7.88 sd 24.9627 t -0.63 CI[-25.92,+13.92]
  h= 4 Brier M0-B n=4 mean +0.0682 sd 0.1624 t +0.84 CI[-0.0374,+0.2305] | 5c P&L n=4 mean -5.34 sd 23.5347 t -0.45 CI[-24.53,+13.85]
  h= 8 Brier M0-B n=4 mean -0.0205 sd 0.0297 t -1.38 CI[-0.0439,+0.0031] | 5c P&L n=4 mean +23.50 sd 34.9881 t +1.34 CI[-6.50,+49.75]
  h=24 Brier M0-B n=3 mean +0.0169 sd 0.0129 t +2.26 CI[+0.0024,+0.0274] | 5c P&L n=0
```

Side lean of M0's 5c entries (rung level, not clustered), model-free B versus C over every history copper close (these use ladder history from before the candles exist, 40 to 47 closes, no perp involved), and the basis noise against the model's own sd:

```
  h= 2 YES entries 29 mean -2.48 | NO entries 27 mean -1.41
  h= 4 YES entries 29 mean +6.38 | NO entries 30 mean -3.80
  h= 8 YES entries 36 mean +9.36 | NO entries 33 mean -15.18
  h=24 YES entries 16 mean -5.75 | NO entries 0 mean n/a

```
```
  h= 2 closes 40  Brier B - C n=40 mean -0.0051 sd 0.0198 t -1.64 CI[-0.0111,+0.0009]
  h= 4 closes 46  Brier B - C n=46 mean -0.0006 sd 0.0089 t -0.46 CI[-0.0032,+0.0019]
  h= 8 closes 47  Brier B - C n=47 mean +0.0015 sd 0.0047 t +2.20 CI[+0.0003,+0.0029]
  h=24 closes 47  Brier B - C n=47 mean +0.0010 sd 0.0082 t +0.84 CI[-0.0007,+0.0036]
```
```
9d. is the basis noise the same size as the model's own diffusion?  (model log-sd to the close, % of price; basis b_e = print / perp close at each close)
  basis b_e: sd across the 19 closes 0.234%; mean 0.029%
  h= 2 model sd of the move to the close: median 0.597% (min 0.504%, max 0.963%); basis sd / median model sd = 0.39
  h= 4 model sd of the move to the close: median 0.849% (min 0.716%, max 1.260%); basis sd / median model sd = 0.28
  h= 8 model sd of the move to the close: median 1.179% (min 1.009%, max 1.759%); basis sd / median model sd = 0.20
  h=24 model sd of the move to the close: median 1.991% (min 1.684%, max 2.533%); basis sd / median model sd = 0.12
```

Read: the ladder's leave-one-out lognormal fit is no better than its own mid at 2 and 4 hours and a little better at 8 (h = 8 CI excludes 0 by a few thousandths of a Brier point); the basis noise is small relative to the model's own diffusion at every horizon (P1 found it as large as the 2-hour diffusion for Brent).

## Verification in a second code path

```
VER1 model fair of KXCOPPERD-26DEC0817 strike 5.58, h=4 frame Tue 12-08 18:00: main path A = 0.3442256758 ; second path = 0.3442256758 ; abs diff 0.00e+00
   second-path inputs: S 5.5702 T 4.000 sigma 0.28835 b -0.00031 nret 156 | main-path inputs: S 5.5702 T 4.000 sigma 0.28835 b -0.00031 nret 156
VER2 COPPER ALL h=4 m=5c M0: main path entries 59 clusters 16 mean 4.072768 t 0.704779 ; second path entries 59 clusters 16 mean 4.072768 t 0.704779
   abs diff of cluster mean 0.00e+00, of t 0.00e+00

```

Also checked: the fee formula against the module at every price (0 differences, section 0); `loo_fair` against the scorer's function on 8 held-out rungs (identical to 1e-12, done outside the script); the look-ahead check (no basis uses a print published after the frame, section 4).

## Honest reading and what I could not verify

* **Small, short, one regime.** 17 clusters from the closes of 2026-11-26 to 2026-12-18, one holiday week with two half-day closes, prints ranging over the span in the units check above. P&L cells have 5 to 17 clusters and CIs tens of cents wide: this can neither show nor exclude an edge. "Unproven" is the correct label.
* **Quotes are hourly closes with no depth.** A taker fill at the touch is an assumption; sizes are 0 in history frames.
* **The model has no weekend jump or time-of-day vol.** Monday 24-hour cells (spot older than 3 h) are dropped by the frozen rule (3 cells, output section 4), so the 24-hour cells never test the weekend. The flat vol is above the ladder's near the close (post-hoc line above); that is the reading of the diagnostic, not a tested mechanism.
* **A perp candle is not the Pyth print.** The basis between them is estimated from at most 19 closes; the three half-day closes (11-26, 11-27, 12-24) have no candle ending at the close and do not feed it.
* **Copper perp schedule.** The candle file has no Sunday 23:00Z candle, while the desk's earlier notes say the perp reopens Sunday 23:00Z; I used only what the candles show and did not resolve the difference.
* **Recorded sample:** the candle spot can lag the frame's perp ref by up to an hour (output section 9a, last column), so that sample is a cruder test than the history one.
* **Variants.** Three models in total (M0, V1, V2); all printed; none selected. A pass in any single cell would have been reported as "single-cell pass, not a bot"; none occurred.
