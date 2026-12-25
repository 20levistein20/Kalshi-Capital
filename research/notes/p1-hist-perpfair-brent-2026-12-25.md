# P1 perp-fair on Brent history: does a perp-built fair price the Brent ladders better than the ladder's own mid?

Quant P1 (paper only, read-only). Pre-registration: `research/notes/p1-hist-perpfair-2026-12-25.prereg.txt` (frozen before any number was computed). Script: `research/notes/p1-hist-perpfair-brent-2026-12-25.py`; full output: `research/notes/p1-hist-perpfair-brent-2026-12-25.out.txt`. Every figure and table below is pasted from that output; the script is deterministic (a second run gives a byte-identical file).

## Verdict (per the prereg's bars)

**No edge shown, and the pass bar to build a bot is NOT met at any horizon.** Details:

* Overlap: the Brent series (KXBRENTD + KXBRENTW) has 16 events with a valid model fair (D 12, W 4), so the prereg's "fewer than 10 events per series" stop rule is not triggered for the series, but the weekly ladder alone (4 events) and the test half (8 events) are below 10. The 30-cluster "candidate" bar cannot be met by any cell (largest cluster count 16). The test half has 8 clusters, so no cell can be called "no edge" there either: every test cell is `unproven`.
* Brier (model A minus ladder mid B, event clusters; negative = model better): A's mean Brier is higher (worse) than the mid at 2, 4 and 8 hours before close and about level at 24 hours (rows below). The CI excludes zero, on the wrong side, only for the 2-hour cell on the full sample and the 8-hour cell on the test half. A beats the mid nowhere with a CI excluding 0.
* Entry P&L at margins 3c and 5c after the taker fee: no cell is distinguishable from zero in the favourable direction; test-half 5c means are negative at 4, 8 and 24 hours and +2.11 at 2 hours with a CI around 0 (table below). The mechanical "no edge" label on the full-sample rows (|t| < 1 with at least 10 clusters) is NOT strong evidence of absence: the bootstrap CIs are tens of cents wide.
* The ladder's own leave-one-out lognormal fit (C) is indistinguishable from the mid (B minus C is within a few thousandths of a Brier point, section 6 of the output), so A versus C repeats A versus B.
* A plausible reason A loses at short horizons (descriptive, not a tested claim): the print differs from the perp close at the event close by a noise (basis sd 0.591%) as large as the model's own diffusion at 2 hours (ratio 0.98 in section 9d), and the model, frozen as registered, ignores that noise.

## What was run (as frozen; implementation choices the prereg left open are listed in the script header, I1-I8)

* Fair A: perp hourly candle that ends at or before the frame ts, trading-time realised vol of the 7 latest trading dates (floor 0.15, never binding), expanding basis b (0 until 3 prior events), lognormal, T = open perp hours to the close. B = ladder mid. C = the scorer's `loo_fair`, copied verbatim from `research/notes/code/p6_ladder_event_scorer.py` (fit to all two-sided uncrossed rungs, at least 5).
* Rung set: two-sided, spread <= 0.10, mid in [0.03, 0.97]. Cluster = event. Entry: YES if A - ask - fee >= m, NO if (1-A) - noask - fee >= m, m in {3c, 5c}, held to settlement, fill at the touch. Bootstrap: 10,000 resamples of events, seed 20261225. Train = first 8 events by close, test = last 8.
* Fee: `engine.fees.kalshi_fee(p, 1)`, one contract rounded up to the cent (the prereg's formula read as ceil(0.07 p (1-p) 100)/100); the independent formula matched it on every price. The 100-lot average fee is shown only as a descriptive column.

## Data hygiene and caveats

```
history markets.jsonl lines for KXBRENTD/KXBRENTW: 1820, distinct ids 1820, ids with more than one line: 0 (history_markets keeps the first)
events with two market ids at the same strike: 0
history events 81 (D 64, W 17); recorded-only events 6
history frames read from the first candle end (Wed 11-25 02:00): 579 (off-the-hour ts: 0); duplicate market ids inside one frame: 0; recorded frames from 2026-12-19: 277
rung-quote observations in HISTORY Brent frames (from the first candle): 14894; two-sided 11987; bid only 1602; ask only 1305; neither 0; crossed (ya < yb, among two-sided) 0
history rungs without print or result: 0; rungs with print == strike (ties): 1; rungs whose result differs from (print > strike): 0
  ties (event, strike, print, result): [('KXBRENTD-26SEP2117', 96.0, 96.0, 0.0)] ; close of the latest tie: Mon 09-21 21:00 (the candle window starts 2026-11-25, so no tie is in the overlap)
  ladder closes at 21:00Z (EDT, before the clocks changed): 48, Mon 08-24 21:00 .. Fri 10-30 21:00; all other closes are 22:00Z
panel.outcomes vs history result disagreements: 0
history events whose print equals the previous event's print exactly: 1 [('Fri 12-11 22:00', 83.04)]
```

* No duplicates, no crossed quotes, one tie (print == strike, a September event outside the overlap; result 0, consistent with "above"). One-sided quotes are common (bid only and ask only above) and grow towards the close: at 2 hours most rungs are one-sided, which is why only about 50 rungs are scorable at 2 hours (overlap table).
* History quotes are the closing bid and ask of one hour with no depth; "fill at the touch" is an assumption. Recorded frames (from 2026-12-19) are used only as the labelled second sample.
* In the overlap window the daily ladders (Mon-Thu) and the weekly ladder (Fri) never share a close, so clusters are not duplicated there (on 12-24 the recorded daily and weekly do share one, in the second sample). The 24-hour frame of a daily ladder is the hour in which the previous day's ladder settles, when the next ladder's closing quotes are wide (one event, 12-10, had 14 two-sided rungs and none passed the spread filter), so the 24-hour cell has fewer rungs than its neighbours.
* The 24-hour frame before a Monday close is a Sunday frame whose spot is Friday's close (stale 47-49 h in three cells); the model, as frozen, has no weekend jump term.

### Perp hours and candle gaps

```
candles 488, first open Wed 11-25 01:00, last open Thu 12-24 19:00 (a candle at ts_open covers [ts_open, ts_open+1h)); duplicate opens 0
candles failing high >= max(o,c) / low <= min(o,c): 0; zero-volume candles: 0; close range 0.8224..0.9609 (x100 = USD)
gaps between consecutive candle opens (hours step: count): {2: 16, 3: 5, 4: 1, 50: 3, 52: 1}
gaps over 4 h: [('Fri 11-27 20:00', 'Mon 11-30 00:00', 52.0), ('Fri 12-04 22:00', 'Mon 12-07 00:00', 50.0), ('Fri 12-11 22:00', 'Mon 12-14 00:00', 50.0), ('Fri 12-18 22:00', 'Mon 12-21 00:00', 50.0)]
observed weekly schedule: hour slots counted open (>= 75% of weekday-matched dates 2026-11-30..12-23): 113 per week; H = 5896.2 open hours/year; repo-rule H = 6209.2
  Mon open slots 23, closed hour-starts (Z): [23]
  Thu open slots 21, closed hour-starts (Z): [9, 10, 23]
  Fri open slots 23, closed hour-starts (Z): [23]
  Sat open slots 0, closed hour-starts (Z): all
  Sun open slots 0, closed hour-starts (Z): all
repo closure (Fri 22:00-Sun 23:00Z) vs observed: the perp has a candle opening Fri 22:00 (inside the repo closure) and none Sun 23:00 (outside it); Brent ladders close 22:00Z, so no event's T includes the Friday 22:00 hour, and the Sunday 23:00 hour differs by 1 h only for frames in the weekend.
ladder settlement time (market close) hours seen: ['21:00', '22:00'] (22:00Z = 5pm EST); weekdays of closes: D ['Mon', 'Thu', 'Tue', 'Wed'], W ['Fri', 'Thu']
```

The perp is not on the repo's closure clock: it has no Saturday or Sunday candles, closes every day for the 23:00-24:00Z hour, and is shut Thursday 09:00-11:00Z; the Friday 22:00Z hour trades (inside the repo closure). The model uses the observed schedule intersected with the repo rule (section 9b reruns it with the repo rule alone: the same conclusions).

### Basis (print/100 over the perp close at the event close) and rolls

```
close            series     print   perp_cl     b_e %    d_b pp  settle_h note
Wed 11-25 22:00  D          90.84    0.9133    -0.537                1.52 
Mon 11-30 22:00  D          90.66    0.9092    -0.286    +0.251      1.19 
Tue 12-01 22:00  D          94.65    0.9442     0.244    +0.530      1.02 JUMP>=0.5pp
Wed 12-02 22:00  D          95.78    0.9517     0.641    +0.397      1.17 
Thu 12-03 22:00  D          92.85    0.9250     0.378    -0.263      1.18 
Fri 12-04 22:00  W          91.43    0.9127     0.175    -0.203      1.01 
Mon 12-07 22:00  D          89.38    0.8891     0.529    +0.353      1.18 
Tue 12-08 22:00  D          90.14    0.8997     0.189    -0.340      3.02 
Wed 12-09 22:00  D          89.24    0.8911     0.146    -0.043      2.01 
Thu 12-10 22:00  D          88.32    0.8899    -0.753    -0.899      1.34 JUMP>=0.5pp
Fri 12-11 22:00  W          83.04    0.8395    -1.084    -0.331      2.02 
Mon 12-14 22:00  D          83.04    0.8406    -1.213    -0.129      1.51 
Tue 12-15 22:00  D          81.90    0.8233    -0.522    +0.691      1.03 JUMP>=0.5pp
Wed 12-16 22:00  D          84.91    0.8581    -1.049    -0.527      1.34 JUMP>=0.5pp
Thu 12-17 22:00  D          87.45    0.8828    -0.940    +0.109      1.34 
Fri 12-18 22:00  W          88.24    0.8898    -0.832    +0.109      1.18 
Mon 12-21 22:00  D          88.73    0.8927    -0.605    +0.227      1.02 
Tue 12-22 22:00  D          91.51    0.9197    -0.500    +0.105      1.02 
Wed 12-23 22:00  D          88.28    0.8895    -0.753    -0.253      1.02 
events in the candle period with a print but no candle ending at the close (excluded from the basis, still scored): [('Fri 11-27 22:00', 'KXBRENTW'), ('Thu 12-24 22:00', 'KXBRENTW'), ('Thu 12-24 22:00', 'KXBRENTD')]
events in the candle period with a print but no candle ending at the close (excluded from the basis, still scored): [('Fri 11-27 22:00', 'KXBRENTW'), ('Thu 12-24 22:00', 'KXBRENTW'), ('Thu 12-24 22:00', 'KXBRENTD')]
basis over 19 events: mean -0.356%, sd 0.591%, min -1.213%, max 0.641%; consecutive-change jumps >= 0.5pp (descriptive threshold, set before running): [('Tue 12-01 22:00', 0.53), ('Thu 12-10 22:00', -0.899), ('Tue 12-15 22:00', 0.691), ('Wed 12-16 22:00', -0.527)]
(Brent futures roll monthly; the January contract expired 2026-11-30.  Look at the rows around 11-30 / 12-01 above.)
```

The basis is not stable. Its mean, sd and range over the 19 events are in the line above; consecutive changes of at least 0.5pp occur at 12-01 (right after the January contract expired on 11-30), 12-10, 12-15 and 12-16. Section 9d (post-hoc, descriptive) shows a level shift between the first nine events and the last ten. The expanding mean b therefore lags and carries a sd that is as large as the 2-hour diffusion. Three events (11-27 weekly, 12-24 weekly and daily) have no candle ending at the close and do not feed the basis.

## Overlap per cell (events and rungs actually used)

```
universe (history events with a valid model fair at h = 2): 16 events -> train 8 (closes Fri 11-27 22:00 .. Tue 12-08 22:00), test 8 (closes Wed 12-09 22:00 .. Fri 12-18 22:00)
group     h events   ev_scr    rungs two-sided  crossed one-sided   scored   with_C    ent3c    ent5c
BRENT     2     16       16      233        71        0       162       50       34       41       38
BRENT     4     16       16      222       111        0       111       91       84       49       44
BRENT     8     16       16      233       174        0        59      156      146       77       61
BRENT    24     16       15      210       181        0        29      154      138       71       56
model inputs over 64 evaluated cells: max staleness of the spot candle vs the frame ts 49.0 h; cells with spot older than 3 h: 3 (weekend / holiday frames carry the last close)
realised vol (annualised, before the floor) over evaluated cells: min 0.309 median 0.327 max 0.361; below the 0.15 floor in 0 of 64 cells
  train cells 32: realised vol min 0.315 median 0.324 max 0.340, floor binds in 0; basis b used: min -0.193% median 0.000% max 0.163%
  test cells 32: realised vol min 0.309 median 0.330 max 0.361, floor binds in 0; basis b used: min -0.272% median -0.033% max 0.167%
look-ahead check: evaluated cells whose basis uses an event closed before the frame but not yet settled at the frame ts: 0
```

## Brier and log-loss: A vs B (BRENT, event clusters)

Full sample then test half; `A-B` negative would mean the model is better. (Log-loss, the common set with C, the train half and the D / W sub-splits are in section 6 of the output; the W sub-split has 4 events and is descriptive only.)

```
[ALL h= 2] A vs B, every scored rung: events 16 rungs 50 | Brier A 0.1560 B 0.0763 | A-B n=16 mean +0.0796 sd 0.1524 t +2.09 CI[+0.0061,+0.1510] -> unproven
[ALL h= 4] A vs B, every scored rung: events 16 rungs 91 | Brier A 0.1223 B 0.0889 | A-B n=16 mean +0.0334 sd 0.0738 t +1.81 CI[-0.0026,+0.0674] -> unproven
[ALL h= 8] A vs B, every scored rung: events 16 rungs 156 | Brier A 0.1119 B 0.0917 | A-B n=16 mean +0.0202 sd 0.0704 t +1.15 CI[-0.0137,+0.0526] -> unproven
[ALL h=24] A vs B, every scored rung: events 15 rungs 154 | Brier A 0.1698 B 0.1798 | A-B n=15 mean -0.0100 sd 0.0719 t -0.54 CI[-0.0453,+0.0257] -> no edge

[test h= 2] A vs B, every scored rung: events 8 rungs 23 | Brier A 0.1928 B 0.0909 | A-B n=8 mean +0.1019 sd 0.2107 t +1.37 CI[-0.0382,+0.2338] -> unproven
[test h= 4] A vs B, every scored rung: events 8 rungs 42 | Brier A 0.1134 B 0.0695 | A-B n=8 mean +0.0439 sd 0.0936 t +1.33 CI[-0.0213,+0.1011] -> unproven
[test h= 8] A vs B, every scored rung: events 8 rungs 72 | Brier A 0.1179 B 0.0786 | A-B n=8 mean +0.0394 sd 0.0525 t +2.12 CI[+0.0071,+0.0746] -> unproven
[test h=24] A vs B, every scored rung: events 7 rungs 68 | Brier A 0.1860 B 0.1778 | A-B n=7 mean +0.0081 sd 0.0879 t +0.24 CI[-0.0502,+0.0683] -> unproven
```

A versus the ladder's own leave-one-out fit (C), full sample, common set (at least 5 two-sided rungs); the four rows are h = 2, 4, 8, 24 in that order:

```
     common set with C (>= 5 two-sided rungs): events 9 rungs 34 | Brier A 0.2054 B 0.0699 C 0.0701 | A-B n=9 mean +0.1355 sd 0.1231 t +3.30 CI[+0.0653,+0.2132] | A-C n=9 mean +0.1353 sd 0.1286 t +3.16 CI[+0.0611,+0.2164] | B-C n=9 mean -0.0002 sd 0.0090 t -0.06 CI[-0.0058,+0.0053]
     common set with C (>= 5 two-sided rungs): events 12 rungs 84 | Brier A 0.1444 B 0.0882 C 0.0896 | A-B n=12 mean +0.0562 sd 0.0596 t +3.27 CI[+0.0251,+0.0894] | A-C n=12 mean +0.0548 sd 0.0591 t +3.21 CI[+0.0237,+0.0874] | B-C n=12 mean -0.0014 sd 0.0037 t -1.30 CI[-0.0034,+0.0006]
     common set with C (>= 5 two-sided rungs): events 13 rungs 146 | Brier A 0.1154 B 0.0999 C 0.0977 | A-B n=13 mean +0.0154 sd 0.0770 t +0.72 CI[-0.0255,+0.0540] | A-C n=13 mean +0.0176 sd 0.0782 t +0.81 CI[-0.0243,+0.0567] | B-C n=13 mean +0.0022 sd 0.0092 t +0.86 CI[-0.0010,+0.0076]
     common set with C (>= 5 two-sided rungs): events 11 rungs 138 | Brier A 0.1593 B 0.1837 C 0.1834 | A-B n=11 mean -0.0244 sd 0.0635 t -1.27 CI[-0.0601,+0.0101] | A-C n=11 mean -0.0241 sd 0.0636 t -1.26 CI[-0.0598,+0.0107] | B-C n=11 mean +0.0003 sd 0.0021 t +0.49 CI[-0.0009,+0.0015]
```

## Entry P&L, cents per contract after the taker fee (BRENT; event = cluster)

Full sample:

```
sample  h    m |   ent  clus events   mean_c      sd       t   win%          boot95 CI | verdict   | DESCRIPTIVE cluster mean at 100-lot fee
ALL     2   3c |    41    15     16    -5.58   23.53   -0.92  34.1%     [-16.41,+6.76] | no edge   | -5.11
ALL     2   5c |    38    15     16    -5.07   23.64   -0.83  31.6%     [-15.96,+7.12] | no edge   | -4.59
ALL     4   3c |    49    15     16    +0.02   30.25   +0.00  30.6%    [-13.61,+16.01] | no edge   | +0.48
ALL     4   5c |    44    13     16    -6.66   24.77   -0.97  25.0%     [-18.60,+7.67] | no edge   | -6.23
ALL     8   3c |    77    14     16    +0.99   23.59   +0.16  61.0%    [-10.66,+12.93] | no edge   | +1.45
ALL     8   5c |    61    12     16    -5.02   27.81   -0.62  54.1%    [-19.58,+10.12] | no edge   | -4.58
ALL    24   3c |    71    13     16   +14.00   41.00   +1.23  54.9%     [-6.82,+35.68] | unproven  | +14.43
ALL    24   5c |    56    11     16    +9.02   41.82   +0.72  50.0%    [-14.18,+33.02] | no edge   | +9.47
```

Test half:

```
sample  h    m |   ent  clus events   mean_c      sd       t   win%          boot95 CI | verdict   | DESCRIPTIVE cluster mean at 100-lot fee
test    2   3c |    21     8      8    +1.90   26.29   +0.20  42.9%    [-14.67,+19.77] | unproven  | +2.35
test    2   5c |    20     8      8    +2.11   26.38   +0.23  40.0%    [-14.52,+19.99] | unproven  | +2.57
test    4   3c |    30     8      8    +0.66   20.22   +0.09  36.7%    [-10.48,+15.64] | unproven  | +1.11
test    4   5c |    27     8      8    -2.09   21.35   -0.28  29.6%    [-13.68,+13.67] | unproven  | -1.63
test    8   3c |    35     6      8    -6.82   21.92   -0.76  42.9%    [-21.25,+10.54] | unproven  | -6.31
test    8   5c |    26     5      8   -16.96   19.29   -1.97  30.8%     [-30.87,-0.10] | unproven  | -16.45
test   24   3c |    36     6      8    -2.64   35.78   -0.18  33.3%    [-26.50,+25.07] | unproven  | -2.16
test   24   5c |    30     6      8    -5.61   39.51   -0.35  30.0%    [-32.87,+25.19] | unproven  | -5.14
```

## Pass bar to build a bot (test half)

```
pass bar to build a bot (test half): model beats ladder mid on Brier with the event-cluster bootstrap CI wholly below 0,
AND >= 10 test entries on >= 8 clusters with positive mean at m = 5c.  By horizon (BRENT, test):
  h= 2  Brier A-B mean +0.1019 CI[-0.0382,+0.2338] wholly below 0: no | 5c: entries 20 clusters 8 mean +2.11 positive: yes | PASS: no
  h= 4  Brier A-B mean +0.0439 CI[-0.0213,+0.1011] wholly below 0: no | 5c: entries 27 clusters 8 mean -2.09 positive: no | PASS: no
  h= 8  Brier A-B mean +0.0394 CI[+0.0071,+0.0746] wholly below 0: no | 5c: entries 26 clusters 5 mean -16.96 positive: no | PASS: no
  h=24  Brier A-B mean +0.0081 CI[-0.0502,+0.0683] wholly below 0: no | 5c: entries 30 clusters 6 mean -5.61 positive: no | PASS: no
PASS BAR MET AT ANY HORIZON: NO
```

## Descriptive extras (not pre-registered)

Second sample (5 recorded events from 2026-12-19, snapshot-time frames, sizes ignored; far too few to test anything):

```
second-sample cluster stats (Brier A - B; 5c P&L); n is tiny, descriptive only:
  h= 2 Brier A-B n=5 mean +0.0161 sd 0.0972 t +0.37 CI[-0.0664,+0.0895] | 5c P&L n=4 mean -0.38 sd 48.7226 t -0.02 CI[-31.25,+46.38]
  h= 4 Brier A-B n=5 mean -0.0153 sd 0.0509 t -0.67 CI[-0.0528,+0.0231] | 5c P&L n=4 mean +13.08 sd 31.4635 t +0.83 CI[-16.83,+33.17]
  h= 8 Brier A-B n=5 mean +0.0501 sd 0.0892 t +1.26 CI[+0.0011,+0.1304] | 5c P&L n=4 mean -11.44 sd 17.0839 t -1.34 CI[-27.71,-0.17]
  h=24 Brier A-B n=5 mean -0.0055 sd 0.0366 t -0.34 CI[-0.0331,+0.0221] | 5c P&L n=3 mean +21.71 sd 57.0435 t +0.66 CI[-34.00,+80.00]
```

Model sd versus basis noise (section 9d):

```
  basis b_e: sd across the 19 events 0.591%; mean of b_e for events closed up to Wed 12-09 22:00: 0.164% (n=9), from Thu 12-10 22:00 on: -0.825% (n=10)  [split chosen after looking at section 3: post-hoc]
  h= 2 model sd of the move to the close: median 0.601% (min 0.580%, max 0.661%); basis sd / median model sd = 0.98
  h= 4 model sd of the move to the close: median 0.852% (min 0.825%, max 0.941%); basis sd / median model sd = 0.69
  h= 8 model sd of the move to the close: median 1.190% (min 1.140%, max 1.287%); basis sd / median model sd = 0.50
  h=24 model sd of the move to the close: median 2.032% (min 1.913%, max 2.181%); basis sd / median model sd = 0.29
```

Which side the model leans, rung-level (not clustered): the NO entries at 8 and 24 hours are positive on average and the YES entries negative, a pattern that comes from few events and is not tested.

```
  h= 2 YES entries 29 mean -4.93 | NO entries 9 mean -24.56
  h= 4 YES entries 36 mean -11.53 | NO entries 8 mean -24.38
  h= 8 YES entries 34 mean -12.09 | NO entries 27 mean +11.74
  h=24 YES entries 38 mean -6.53 | NO entries 18 mean +56.33
```

## Verification in a second code path

```
V1 model fair of KXBRENTD-26DEC0917 strike 89.50, h=4 frame Wed 12-09 18:00: main path A = 0.4378167855 ; second path = 0.4378167855 ; abs diff 0.00e+00
   second-path inputs: S 0.8923 T 4.000 sigma 0.33266 b 0.00167 nret 146 | main-path inputs: S 0.8923 T 4.000 sigma 0.33266 b 0.00167 nret 146
V2 BRENT ALL h=4 m=5c: main path entries 44 clusters 13 mean -6.662821 t -0.969925 ; second path entries 44 clusters 13 mean -6.662821 t -0.969925
   abs diff of cluster mean 0.00e+00, of t 0.00e+00
```

The second path re-derives the weekday and open-slot schedule, the trading hours, the spot, the 7-date realised vol, the expanding basis, the normal CDF (`math.erf`) and the fee from the raw candle file and the prints, and re-runs the whole BRENT h=4, m=5c cell from the stored quotes and results. Both numbers agree exactly.

## Honest reading

* This is a small, short, single-regime sample: 16 events over four weeks, one holiday week, a basis level shift in the middle, 5 to 15 clusters behind each P&L cell. It cannot show an edge and does not show one. It also cannot rule one out: the P&L CIs are tens of cents wide.
* What it does show: the frozen model, with its expanding-mean basis and no allowance for the print-versus-perp noise, is no better than reading the ladder's mid; at 2 to 8 hours it is worse on Brier, and the ladder's own lognormal fit adds nothing over the mid either.
* Not done (and not needed to reach this verdict): a variant with basis noise added to the diffusion would be a new pre-registration; it is not run here.
* A result found on candles is a lead to confirm on recorded frames, not a seat (Roles `_COMMON`). The recorded second sample is too small to confirm anything. Re-run this script as the perp candles and recorded Brent events accumulate; it is read-only and deterministic.
