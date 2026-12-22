# P8 ladder flow markout, all six commodity daily ladders — 2026-12-22 (research, read-only)

Author: researcher, desk P8. Everything below is printed by `research/notes/p8-ladder-flow-markout-2026-12-22.py` (run `python3 -I research/notes/p8-ladder-flow-markout-2026-12-22.py` from the repo root, about 2 s, deterministic, reads only `data/`); the exact output is `research/notes/p8-ladder-flow-markout-2026-12-22.out.txt`. Nothing in `data/` was edited, no network, no Kalshi account tool was called. Numbers are tagged by where they come from: unmarked numbers are script output; [read] = read from a file; INFERENCE = my reading.

## 1. Verdict
**Null. No series x hours-to-close cell shows a positive passive-quote markout that can be tested, and the pooled markout is negative.** Variant A (one tick inside, fill at or through, the pre-registered base) has 208 fills (1,474 contracts) in 125 (event, frame) clusters on 9 events and 4 UTC dates, and pooled M_mid is -2.88c per contract (raw 95% CI -4.48 to -1.49), M_bid -4.05c (-5.61 to -2.70). The strictly-through variant B (-3.40c pooled) and the two-ticks-inside variant C (-4.41c pooled) are worse, not better.

Literal bar (adjusted 99.72% CI lower bound on M_mid > 0, variant A): three cells pass, KXSILVERD 3-12h, KXSILVERD <3h and KXNATGASD 3-12h, each with exactly **1 cluster** (1, 2 and 1 fills; 10, 20 and 2 contracts). A one-cluster bootstrap has zero variance, so those three "passes" are an artefact of the bar, not evidence; I added a post-hoc label saying so (it changes no number). **No cell with >= 5 clusters passes** and none comes near: the two best cells with >= 5 clusters are KXBRENTD >12h (16 clusters; -0.00c mid, adjusted CI -1.66 to +1.84; -1.90c at the bid mark, adjusted CI -3.96 to +0.25) and KXGOLDD >12h (43 clusters; -0.15c mid, adjusted CI -1.15 to +0.57; -1.33c at the bid mark, adjusted CI -2.26 to -0.65): a point estimate of zero at the mid, negative at the bid. Two of the three literal passes also pass on M_bid (SILVER <3h, NATGAS 3-12h) and the NATGAS cell is 2 contracts. Variant C shows only the NATGAS 3-12h cell again (1 fill, 2 contracts).

INFERENCE: on this ledger, resting one tick inside the best bid/ask on the daily ladders pays about the half-spread it posts (static edge 0 to +1c) and gives it back, with about 1c more lost at the bid mark (pooled -2.88c mid vs -4.05c bid), to flow that is informed about the next 30 minutes; the loss grows toward the close (>12h -0.54c, 3-12h -3.09c, <3h -11.59c pooled mid) as the underlying moves and rungs settle through the quote. That is a statement about 2.5 days, not about the structure of these markets.

## 2. Counts
```
P8 LADDER FLOW MARKOUT - six commodity daily ladders
numpy 2.5.3, python 3.13.18; frames 101; first 2026-12-19 23:36Z, last 2026-12-22 02:55Z
fee table (data/cache/kalshi_series.json): {'KXGOLDD': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}, 'KXWTI': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}, 'KXBRENTD': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}, 'KXSILVERD': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}, 'KXCOPPERD': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}, 'KXNATGASD': {'c': 'Commodities', 'f': 'quadratic', 'm': 1.0}}
settled.json: 17 rungs; of the six series: ['K:KXBRENTD-26DEC2117-T88', 'K:KXBRENTD-26DEC2117-T89', 'K:KXBRENTD-26DEC2117-T89.50', 'K:KXBRENTD-26DEC2117-T90', 'K:KXCOPPERD-26DEC2117-T5.42', 'K:KXCOPPERD-26DEC2117-T5.44', 'K:KXCOPPERD-26DEC2117-T5.46', 'K:KXCOPPERD-26DEC2117-T5.48', 'K:KXGOLDD-26DEC2117-T3608', 'K:KXGOLDD-26DEC2117-T3618', 'K:KXWTI-26DEC2118-T80.49', 'K:KXWTI-26DEC2118-T80.99', 'K:KXWTI-26DEC2118-T81.49', 'K:KXWTI-26DEC2118-T81.99']
intervals (gap <= 2700s): 99 of 100
unique prints, all series 7951; six series 4652; listed in an earlier step than their window end (ts > own step ts): 916
  prints KXGOLDD: 2350
  prints KXWTI: 1202
  prints KXBRENTD: 733
  prints KXSILVERD: 106
  prints KXCOPPERD: 187
  prints KXNATGASD: 74
perp KXGOLDPERP     valid intervals  99/99; |ln move| 2/3-quantile (moving threshold) = 0.0822%; median 0.0397%; max 0.3274%
perp KXWTIFUTURE    valid intervals  50/99; |ln move| 2/3-quantile (moving threshold) = 0.1709%; median 0.1262%; max 0.4907%
perp KXBRENTFUTURE  valid intervals  50/99; |ln move| 2/3-quantile (moving threshold) = 0.1570%; median 0.1075%; max 0.5054%
perp KXSILVERPERP   valid intervals  99/99; |ln move| 2/3-quantile (moving threshold) = 0.1618%; median 0.0724%; max 0.8274%
perp KXCOPPERPERP   valid intervals  53/99; |ln move| 2/3-quantile (moving threshold) = 0.1231%; median 0.0893%; max 0.4304%
perp KXHHGASFUTURE  valid intervals  53/99; |ln move| 2/3-quantile (moving threshold) = 0.2667%; median 0.2013%; max 1.1247%

======================================================================================================================================================
VARIANT A (at or through, offset 1): quote-sides posted 9180; fills 208; contracts 1474
  diagnostic (not a variant): fills whose prints were all listed only in the step BEFORE their window end (ts > own step ts; engine/replay.py would drop them): 29 of 208 fills, 159 of 1474 contracts; contracts if only replay-visible prints counted: 1290
```
- Variant A: quote-sides posted 9,180 (spread >= 2 ticks, mid 0.05-0.95, both sides of each rung), 208 fills, 1,474 contracts. B: 188 fills, 1,323 contracts. C: 6,562 quote-sides, 110 fills, 763 contracts.
- Fill rate is 208 of 9,180 quote-sides (2.3%, variant A). Coverage caveat: the recorder's prints are a thin sample of true volume (earlier P8 work measured 3-25% tape coverage by series [read: maker-replay-2026-12-21.md section 5]), so n here is a floor on real fills; it does not change the sign test, but it does mean fills are the liquid, event-heavy intervals.
- KXWTI <3h has 0 fills (0 quotes); KXNATGASD >12h has 1,838 quote-sides and 0 fills.
- One UTC trading day is one observation: each cell with fills has 1-4 distinct UTC dates and 1-3 distinct events (table below). Nothing here is a sample of days.

## 3. Cell table, variant A (pre-registered base)
Cents per contract, contract-weighted. `static` = (mid at posting - fill price), what the quote "earns" before anything moves. M_mid = mid at next frame minus fill price (sign-flipped for an ask). M_bid = best-bid mark of the token held minus fill price. `unmk` = fills with no M_mid (rung gone and not settled). `settled` = n fills / contracts / mean M_settle on rungs in `data/meta/settled.json`. CIs: raw cluster bootstrap 95%, then the 18-cell adjusted 99.72% (alpha 0.05/18).
```
series    hours   quotes fills ctrcts clust events dates  static | M_mid c/ctr [raw95 CI]     adj99.7 CI         | M_bid [raw95 CI]           adj99.7 CI         |  unmk | settled n/ctrcts/mean
KXGOLDD   >12h      1302    74    515    43      2     4   +0.26 |   -0.15 [  -0.77,  +0.34]  [  -1.15,  +0.57]  |   -1.33 [  -1.88,  -0.86]  [  -2.26,  -0.65]  |     0 | 3/27/-2.89
KXGOLDD   3-12h       86     9     61     6      1     1   +0.00 |   -4.04 [  -6.71,  -1.43]  [  -8.11,  -0.17]  |   -4.67 [  -7.32,  -1.89]  [  -8.69,  -0.67]  |     0 | 3/24/+14.00
KXGOLDD   <3h          4     2     20     2      1     1   +0.75 |  -49.75 [ -69.00, -30.50]  [ -69.00, -30.50]  |  -50.00 [ -69.00, -31.00]  [ -69.00, -31.00]  |     0 | 2/20/-63.50
KXWTI     >12h      1974    11     65     7      2     2   +0.36 |   -2.11 [  -5.78,  +1.35]  [  -7.03,  +1.91]  |   -2.95 [  -6.47,  +0.49]  [  -7.57,  +1.14]  |     0 | 8/49/-14.02
KXWTI     3-12h       72    28    207    11      1     1   +0.20 |   -3.62 [  -9.26,  +1.45]  [ -12.12,  +3.60]  |   -4.70 [ -10.40,  +0.45]  [ -13.59,  +2.93]  |     0 | 25/180/+4.29
KXWTI     <3h          0     0      0     0      0     0   (no fills)
KXBRENTD  >12h       972    18    119    16      2     3   +0.42 |   -0.00 [  -1.13,  +1.19]  [  -1.66,  +1.84]  |   -1.90 [  -3.20,  -0.58]  [  -3.96,  +0.25]  |     0 | 5/35/-24.63
KXBRENTD  3-12h      124    17    144    11      1     1   +0.25 |   -2.51 [  -5.77,  +0.76]  [  -7.42,  +3.12]  |   -3.47 [  -6.58,  -0.36]  [  -8.36,  +1.66]  |     0 | 8/54/-16.48
KXBRENTD  <3h         10     3     30     3      1     1   +0.67 |   -2.67 [  -5.50,  -0.50]  [  -5.50,  -0.50]  |   -3.33 [  -6.00,  -1.00]  [  -6.00,  -1.00]  |     0 | 2/20/-8.00
KXSILVERD >12h       784     5     35     5      1     2   +0.54 |   -0.81 [  -2.68,  +0.13]  [  -4.41,  +0.33]  |   -1.74 [  -3.36,  -1.00]  [  -4.91,  -1.00]  |     0 | 0
KXSILVERD 3-12h      134     1     10     1      1     1   +0.00 |   +1.00 [  +1.00,  +1.00]  [  +1.00,  +1.00]  |   +0.00 [  +0.00,  +0.00]  [  +0.00,  +0.00]  |     0 | 0
KXSILVERD <3h          8     2     20     1      1     1   +0.00 |   +1.75 [  +1.75,  +1.75]  [  +1.75,  +1.75]  |   +1.00 [  +1.00,  +1.00]  [  +1.00,  +1.00]  |     0 | 0
KXCOPPERD >12h       824     2     11     2      1     1   +0.05 |  -14.09 [ -14.50, -10.00]  [ -14.50, -10.00]  |  -15.64 [ -16.00, -12.00]  [ -16.00, -12.00]  |     0 | 2/11/-30.64
KXCOPPERD 3-12h      216    14     86     7      1     1   +0.53 |   -2.84 [  -7.21,  +0.27]  [  -9.57,  +1.35]  |   -4.27 [  -8.74,  -1.10]  [ -11.14,  -0.05]  |     0 | 13/76/-21.32
KXCOPPERD <3h         20     7     48     3      1     1   +0.46 |  -13.00 [ -13.19, -12.86]  [ -13.19, -12.86]  |  -12.44 [ -14.50,  -6.10]  [ -14.50,  -6.10]  |     1 | 4/34/-30.65
KXNATGASD >12h      1838     0      0     0      0     0   (no fills)
KXNATGASD 3-12h      722     1      2     1      1     1   +1.00 |   +9.00 [  +9.00,  +9.00]  [  +9.00,  +9.00]  |   +7.00 [  +7.00,  +7.00]  [  +7.00,  +7.00]  |     0 | 0
KXNATGASD <3h         90    14    101     6      1     1   +0.39 |   -8.10 [ -13.04,  -3.52]  [ -17.61,  -0.47]  |   -9.56 [ -14.13,  -4.79]  [ -18.21,  -1.68]  |     2 | 0
```
  cells with fills: 16 of 18
  raw-95% lower bound on M_mid > 0: [('KXSILVERD', '3-12h'), ('KXSILVERD', '<3h'), ('KXNATGASD', '3-12h')]
  raw-95% lower bound on M_bid > 0: [('KXSILVERD', '<3h'), ('KXNATGASD', '3-12h')]
  ADJUSTED (99.72%) lower bound on M_mid > 0: [('KXSILVERD', '3-12h', 1), ('KXSILVERD', '<3h', 1), ('KXNATGASD', '3-12h', 1)]
  ADJUSTED lower bound on both M_mid and M_bid > 0 (bankable): [('KXSILVERD', '<3h', 1), ('KXNATGASD', '3-12h', 1)]

Pooled rows (descriptive; not part of the 18-cell test):
```
  row                    fills ctrcts clust events dates | M_mid                      | M_bid                      | settled n/ctrcts/mean
  KXGOLDD                   85    596    51      2     4 |   -2.22 [  -5.30,  -0.28]  |   -3.30 [  -6.35,  -1.42]  | 8/71/-14.25
  KXWTI                     39    272    18      2     2 |   -3.26 [  -7.56,  +0.65]  |   -4.28 [  -8.63,  -0.29]  | 33/229/+0.37
  KXBRENTD                  38    293    30      2     3 |   -1.51 [  -3.14,  +0.22]  |   -2.82 [  -4.35,  -1.23]  | 15/109/-17.54
  KXSILVERD                  8     65     7      1     2 |   +0.25 [  -1.42,  +1.16]  |   -0.63 [  -2.26,  +0.33]  | 0
  KXCOPPERD                 23    145    12      1     1 |   -6.62 [ -10.75,  -2.40]  |   -7.83 [ -11.67,  -3.92]  | 19/121/-24.79
  KXNATGASD                 15    103     7      1     1 |   -7.69 [ -12.52,  -2.75]  |   -9.16 [ -13.38,  -4.16]  | 0
  >12h                     110    745    73      8     4 |   -0.54 [  -1.30,  +0.10]  |   -1.79 [  -2.54,  -1.18]  | 18/122/-16.10
  3-12h                     70    510    37      6     1 |   -3.09 [  -5.64,  -0.78]  |   -4.14 [  -6.73,  -1.86]  | 49/334/-4.20
  <3h                       28    219    15      5     1 |  -11.59 [ -20.76,  -5.41]  |  -12.32 [ -20.83,  -6.46]  | 8/74/-33.41
  ALL                      208   1474   125      9     4 |   -2.88 [  -4.48,  -1.49]  |   -4.05 [  -5.61,  -2.70]  | 75/530/-11.02

```
Flat vs moving underlying (top tercile of |perp move| over the interval, per series), all cells pooled, variant A:
```
  flat         fills  146 ctrcts   1086 clusters   80 events   8 | M_mid   -3.24 [  -5.25,  -1.54] | M_bid   -4.40 [  -6.43,  -2.73]
  moving       fills   51 ctrcts    311 clusters   35 events   8 | M_mid   -2.56 [  -5.11,  +0.08] | M_bid   -3.48 [  -6.06,  -0.91]
  perp closed  fills   11 ctrcts     77 clusters   10 events   3 | M_mid   +0.62 [  -0.27,  +1.47] | M_bid   -1.56 [  -3.16,  -0.22]
```
Per-cell flat / moving / perp-closed splits are in the .out.txt (descriptive, raw CIs, mostly 1-6 clusters). INFERENCE: the moving-underlying fills are not worse than the flat ones at the mid (-2.56c vs -3.24c; the CI of the moving group touches 0); earlier P8 work found the opposite for gold at the reopen. With 51 moving fills in 35 clusters I do not read a difference either way. Perp-closed intervals (copper, WTI, Brent whose perps are open about half the time) show +0.62c at the mid and -1.56c at the bid mark.

## 4. Variants B and C (all printed; no others were run)
B (fill only on a print strictly through our price):
```
series    hours   quotes fills ctrcts clust events dates  static | M_mid c/ctr [raw95 CI]     adj99.7 CI         | M_bid [raw95 CI]           adj99.7 CI         |  unmk | settled n/ctrcts/mean
KXGOLDD   >12h      1302    69    473    43      2     4   +0.26 |   -0.10 [  -0.70,  +0.43]  [  -1.07,  +0.72]  |   -1.29 [  -1.83,  -0.78]  [  -2.17,  -0.46]  |     0 | 3/27/-2.89
KXGOLDD   3-12h       86     9     61     6      1     1   +0.00 |   -4.04 [  -6.71,  -1.40]  [  -8.11,  -0.24]  |   -4.67 [  -7.27,  -1.90]  [  -8.66,  -0.67]  |     0 | 3/24/+14.00
KXGOLDD   <3h          4     2     20     2      1     1   +0.75 |  -49.75 [ -69.00, -30.50]  [ -69.00, -30.50]  |  -50.00 [ -69.00, -31.00]  [ -69.00, -31.00]  |     0 | 2/20/-63.50
KXWTI     >12h      1974    11     63     7      2     2   +0.37 |   -2.41 [  -5.83,  +0.92]  [  -7.11,  +1.41]  |   -3.27 [  -6.47,  +0.00]  [  -7.70,  +0.60]  |     0 | 8/47/-16.87
KXWTI     3-12h       72    20    158    11      1     1   +0.21 |   -5.90 [ -11.58,  +0.92]  [ -14.03,  +3.94]  |   -6.96 [ -12.72,  -0.23]  [ -15.18,  +2.52]  |     0 | 19/148/+7.67
KXWTI     <3h          0     0      0     0      0     0   (no fills)
KXBRENTD  >12h       972    14     85    13      2     3   +0.29 |   -0.74 [  -2.39,  +0.94]  [  -3.30,  +1.86]  |   -2.89 [  -4.45,  -1.07]  [  -5.11,  +0.00]  |     0 | 3/21/-13.05
KXBRENTD  3-12h      124    16    143    11      1     1   +0.25 |   -2.52 [  -5.74,  +0.76]  [  -7.65,  +3.21]  |   -3.48 [  -6.55,  -0.38]  [  -8.35,  +1.72]  |     0 | 7/53/-17.09
KXBRENTD  <3h         10     3     30     3      1     1   +0.67 |   -2.67 [  -5.50,  -0.50]  [  -5.50,  -0.50]  |   -3.33 [  -6.00,  -1.00]  [  -6.00,  -1.00]  |     0 | 2/20/-8.00
KXSILVERD >12h       784     5     35     5      1     2   +0.54 |   -0.81 [  -2.68,  +0.13]  [  -4.41,  +0.33]  |   -1.74 [  -3.36,  -1.00]  [  -4.91,  -1.00]  |     0 | 0
KXSILVERD 3-12h      134     1     10     1      1     1   +0.00 |   +1.00 [  +1.00,  +1.00]  [  +1.00,  +1.00]  |   +0.00 [  +0.00,  +0.00]  [  +0.00,  +0.00]  |     0 | 0
KXSILVERD <3h          8     1     10     1      1     1   +0.00 |   -2.00 [  -2.00,  -2.00]  [  -2.00,  -2.00]  |   -3.00 [  -3.00,  -3.00]  [  -3.00,  -3.00]  |     0 | 0
KXCOPPERD >12h       824     2     11     2      1     1   +0.05 |  -14.09 [ -14.50, -10.00]  [ -14.50, -10.00]  |  -15.64 [ -16.00, -12.00]  [ -16.00, -12.00]  |     0 | 2/11/-30.64
KXCOPPERD 3-12h      216    14     86     7      1     1   +0.53 |   -2.84 [  -7.22,  +0.26]  [ -10.01,  +1.35]  |   -4.27 [  -8.78,  -1.11]  [ -11.39,  +0.01]  |     0 | 13/76/-21.32
KXCOPPERD <3h         20     7     48     3      1     1   +0.46 |  -13.00 [ -13.19, -12.86]  [ -13.19, -12.86]  |  -12.44 [ -14.50,  -6.10]  [ -14.50,  -6.10]  |     1 | 4/34/-30.65
KXNATGASD >12h      1838     0      0     0      0     0   (no fills)
KXNATGASD 3-12h      722     1      2     1      1     1   +1.00 |   +9.00 [  +9.00,  +9.00]  [  +9.00,  +9.00]  |   +7.00 [  +7.00,  +7.00]  [  +7.00,  +7.00]  |     0 | 0
KXNATGASD <3h         90    13     88     6      1     1   +0.39 |   -8.32 [ -13.43,  -3.81]  [ -17.61,  -0.47]  |   -9.81 [ -14.33,  -4.87]  [ -18.21,  -1.68]  |     1 | 0
```
  cells with fills: 16 of 18
  raw-95% lower bound on M_mid > 0: [('KXSILVERD', '3-12h'), ('KXNATGASD', '3-12h')]
  raw-95% lower bound on M_bid > 0: [('KXNATGASD', '3-12h')]
  ADJUSTED (99.72%) lower bound on M_mid > 0: [('KXSILVERD', '3-12h', 1), ('KXNATGASD', '3-12h', 1)]
  ADJUSTED lower bound on both M_mid and M_bid > 0 (bankable): [('KXNATGASD', '3-12h', 1)]
```
  flat         fills  134 ctrcts    993 clusters   80 events   8 | M_mid   -3.77 [  -6.04,  -1.92] | M_bid   -4.94 [  -7.10,  -3.14]
  moving       fills   46 ctrcts    283 clusters   35 events   8 | M_mid   -2.73 [  -5.25,  -0.04] | M_bid   -3.68 [  -6.18,  -1.07]
  perp closed  fills    8 ctrcts     47 clusters    7 events   3 | M_mid   +0.16 [  -0.84,  +1.15] | M_bid   -2.55 [  -4.41,  -0.76]
```
C (offset 2, spread >= 3 ticks):
```
series    hours   quotes fills ctrcts clust events dates  static | M_mid c/ctr [raw95 CI]     adj99.7 CI         | M_bid [raw95 CI]           adj99.7 CI         |  unmk | settled n/ctrcts/mean
KXGOLDD   >12h       770    40    258    26      1     3   -0.41 |   -0.33 [  -0.62,  +0.02]  [  -0.79,  +0.23]  |   -1.73 [  -2.07,  -1.39]  [  -2.27,  -1.19]  |     0 | 3/27/-3.89
KXGOLDD   3-12h        8     0      0     0      0     0   (no fills)
KXGOLDD   <3h          4     2     20     2      1     1   -0.25 |  -50.75 [ -70.00, -31.50]  [ -70.00, -31.50]  |  -51.00 [ -70.00, -32.00]  [ -70.00, -32.00]  |     0 | 2/20/-64.50
KXWTI     >12h      1706     5     37     4      2     2   -0.23 |   -1.09 [  -3.58,  +0.10]  [  -9.00,  +0.50]  |   -2.16 [  -5.00,  -0.80]  [ -10.00,  -0.67]  |     0 | 3/22/+2.73
KXWTI     3-12h       14     8     73     5      1     1   -0.43 |   -8.01 [ -18.17,  +2.18]  [ -23.44,  +6.90]  |   -9.19 [ -20.37,  +1.17]  [ -24.89,  +6.02]  |     0 | 8/73/+7.22
KXWTI     <3h          0     0      0     0      0     0   (no fills)
KXBRENTD  >12h       552    12     76    11      2     2   -0.32 |   -0.66 [  -1.62,  +0.27]  [  -2.09,  +0.75]  |   -2.32 [  -3.73,  -1.14]  [  -4.62,  -0.65]  |     0 | 3/21/-49.76
KXBRENTD  3-12h       52     7     52     6      1     1   -0.30 |   -3.65 [  -9.46,  +1.93]  [ -11.67,  +4.13]  |   -4.25 [  -9.96,  +1.25]  [ -12.31,  +3.25]  |     0 | 5/32/-23.19
KXBRENTD  <3h         10     6     60     3      1     1   -0.33 |   -0.33 [  -0.50,  +0.00]  [  -0.50,  +0.00]  |   -1.00 [  -1.50,  -0.50]  [  -1.50,  -0.50]  |     0 | 4/40/-0.50
KXSILVERD >12h       478     3     19     3      1     2   -0.00 |   -2.03 [  -6.50,  -0.50]  [  -6.50,  -0.50]  |   -3.05 [  -7.00,  -2.00]  [  -7.00,  -2.00]  |     0 | 0
KXSILVERD 3-12h       52     0      0     0      0     0   (no fills)
KXSILVERD <3h          2     0      0     0      0     0   (no fills)
KXCOPPERD >12h       670     1      1     1      1     1   -0.50 |  -11.00 [ -11.00, -11.00]  [ -11.00, -11.00]  |  -13.00 [ -13.00, -13.00]  [ -13.00, -13.00]  |     0 | 1/1/+22.00
KXCOPPERD 3-12h      136    11     65     7      1     1   -0.28 |   -2.46 [  -6.27,  +0.78]  [  -8.37,  +2.36]  |   -3.86 [  -7.72,  -0.51]  [ -10.10,  +0.88]  |     0 | 10/55/-20.56
KXCOPPERD <3h         16     5     37     3      1     1   -0.36 |  -22.08 [ -30.50, -16.07]  [ -30.50, -16.07]  |  -16.92 [ -32.00,  -4.77]  [ -32.00,  -4.77]  |     2 | 5/37/-28.51
KXNATGASD >12h      1550     0      0     0      0     0   (no fills)
KXNATGASD 3-12h      480     1      2     1      1     1   +0.00 |   +8.00 [  +8.00,  +8.00]  [  +8.00,  +8.00]  |   +6.00 [  +6.00,  +6.00]  [  +6.00,  +6.00]  |     0 | 0
KXNATGASD <3h         62     9     63     6      1     1   -0.38 |  -11.83 [ -17.31,  -4.70]  [ -18.91,  -1.07]  |  -13.65 [ -19.65,  -6.40]  [ -22.45,  -2.56]  |     2 | 0
```
  cells with fills: 13 of 18
  raw-95% lower bound on M_mid > 0: [('KXNATGASD', '3-12h')]
  raw-95% lower bound on M_bid > 0: [('KXNATGASD', '3-12h')]
  ADJUSTED (99.72%) lower bound on M_mid > 0: [('KXNATGASD', '3-12h', 1)]
  ADJUSTED lower bound on both M_mid and M_bid > 0 (bankable): [('KXNATGASD', '3-12h', 1)]
```
  flat         fills   89 ctrcts    630 clusters   58 events   8 | M_mid   -4.89 [  -8.51,  -2.08] | M_bid   -6.11 [  -9.59,  -3.37]
  moving       fills   11 ctrcts     66 clusters   11 events   6 | M_mid   -4.10 [ -10.11,  +2.12] | M_bid   -5.26 [ -11.09,  +0.80]
  perp closed  fills   10 ctrcts     67 clusters    9 events   3 | M_mid   -0.39 [  -1.41,  +0.63] | M_bid   -1.84 [  -2.88,  -0.89]
```

## 5. Caveats and what I did NOT verify
- **Tiny n, one regime.** The ledger holds 101 frames from 2026-12-19 23:36Z to 2026-12-22 02:55Z (about 2.5 days, 99 usable 30-minute intervals), 4 UTC dates, 9 distinct events with fills. Many cells have 1 event and 1-6 clusters; their CIs are not reliable and adjacent frames of one event are not independent. The bootstrap resamples (event, frame) clusters; it does not resample days, because there are not enough.
- **Pre-registration gap (my own).** I did not pre-register a minimum cluster count. The literal bar passes three 1-cluster cells; I report that and label them untestable (post-hoc label, disclosed in the script output). No design choice, number or variant was changed after the first run; the script was edited once, only to add that label line.
- **Fills are replay fills, not real fills.** Rule used: the paper broker's (`engine/broker.py` `_hits`, `process_resting`, `_queue_ahead`): post-only, print at or through our limit, taker on the other side, 50% of each print counts (`config/fund.json` maker_print_fraction 0.5 [read]), an improving quote has 0 queue ahead. Variant B drops the at-the-level prints. Quantity per quote is a hypothetical 10 contracts; I did not model other bots competing for the same print (`print_left`), nor cancellations, ttl or order-count limits.
- **Look-ahead handling.** Prints used have ts in (frame, next frame]. The recorder lists 916 of 7,951 unique prints in a step whose own ts precedes the print; `engine/replay.py` would drop those. They are in my fills (the live broker would see them). Diagnostic, variant A: 29 of 208 fills (159 of 1,474 contracts) depend only on such prints; without them 1,290 contracts fill. It does not change the sign.
- **Same-price bid and ask.** At exactly 2 ticks spread, the bid (best bid + 1) and ask (best ask - 1) are the same price; I posted both as independent quotes (108 of 208 filled quotes in A). A real two-sided maker could not rest both at once. Variant C avoids this (0 such fills).
- **Mark conventions.** Mid at the next frame needs a two-sided book there; the bid mark falls back to 0.9 x last, as `Broker.mark` does. A rung that closed before the next frame is marked at its settlement only if it is in `data/meta/settled.json` (17 rungs, all 12-21 events); otherwise unmarked (unmk column: at most 2 per cell). Settlement markouts exist only for the 12-21 events (copper, Brent, gold, WTI), and carry no exit fee.
- **Regime label** is the perp's mid move over the same 30-minute interval, i.e. contemporaneous information a maker would not have at posting. It is a diagnostic split, not a tradable filter. Perps for copper, WTI, Brent, natgas are closed in about half the intervals; those fall in `perp closed`. Natgas uses KXHHGASFUTURE as its perp (mapping assumed from the name, not verified against the settlement source; earlier P8 notes found a natgas ladder-to-perp offset of about -344 bps [read: pods/P8/NOTES.md], so the move, not the level, is what is used).
- **Not verified / not done:** (1) fee: maker fee 0 on all six series from `data/cache/kalshi_series.json`; I did not re-derive it from `engine/fees.py` or live Kalshi. (2) Taker-side or perp-hedged versions of the quote (the hedge would change the P&L, not the question asked). (3) Depth books: I posted off the summary best bid/ask in the snaps, not the episode depth books, and I did not check queue ahead at the improved price beyond the broker's rule (0 ahead). (4) Thin weekday sample: the ledger is a Saturday and Sunday (2026-12-19/20, with the Sunday 23:00Z reopen), one full weekday (Monday 2026-12-21) and the first three hours of 2026-12-22; earlier P8 work found gold's weekday hourly vol is 4.4x the weekend's [read: maker-replay-2026-12-21.md section 4]. (5) No external data, no connector call, no Kalshi account tool. (6) The 36 flat/moving sub-cells were not adjusted for multiplicity and I do not use them for the verdict. (7) I did not re-run or audit the earlier gold/WTI scripts; counts differ from them because the quote universe, interval windows and fill rule here are the pre-registered ones above.
- **Re-open test.** A null on 2.5 days is not a proof that no cell is positive: with these clusters the adjusted CIs are wide (several are more than 5c wide). Re-run the script unchanged when the ledger holds more weekday sessions and at least 5 clusters per cell; the bar and variants stay frozen.

## 6. Pre-registration (written before the first run; unchanged)

Question: does a passive quote one tick inside the best bid (and the mirror on the ask) on KXGOLDD, KXWTI, KXBRENTD,
KXSILVERD, KXCOPPERD, KXNATGASD have a positive markout after queue realism, in any series x hours-to-close cell?

- Frames: the 101 snapshot frames in `data/snaps` (identical timestamps to `data/episodes` steps). An interval is a pair
  of consecutive frames with gap <= 2,700 s (the one 47-minute gap is dropped).
- Quote universe at frame k: every market of the six series with status active, not stale, close > frame ts, two-sided
  (yb and ya present), spread >= 2 ticks (tick 0.01), mid in [0.05, 0.95]. Bid: YES bid at yb + 1 tick. Mirror: YES ask
  at ya - 1 tick (a NO bid at nb + 1 tick). Hypothetical size 10 contracts per quote-side. Offset-2 variant: price 2 ticks
  inside and spread >= 3 ticks.
- Fill rule (engine/broker.py `_hits`, `process_resting`, `_queue_ahead`): the order rests from frame k to frame k+1; a
  bid on the YES token is hit by a print with side 'no' and yes-price <= L; the ask mirror by side 'yes' and yes-price >= S.
  Prints are the de-duplicated union over all steps, with ts in (frame k, frame k+1]. Each print counts 50%
  (`maker_print_fraction`); an improving quote has 0 queue ahead, so a print at the level fills it; filled quantity is
  floor(min(10, 0.5 x sum of eligible print sizes)). Fill needs >= 1 whole contract.
- Cells: series x hours-to-close at the frame (> 12 h, 3-12 h inclusive, < 3 h) = 18 cells. Hours-to-close uses the
  market's `close`.
- Markout, cents per contract, contract-weighted, maker fee 0 (`data/cache/kalshi_series.json`: quadratic, m 1.0, maker fee 0 on all six):
  M_mid = (mid at frame k+1) - fill price for a bid, the sign-flipped version for an ask;
  M_bid = ledger-style mark: best bid of the token held at frame k+1 minus fill price (no bid: 0.9 x last of the token; none: unmarked);
  M_settle = settlement payout (data/meta/settled.json) minus fill price, only where the rung is in settled.json.
  If a rung is gone at frame k+1 (closed) and in settled.json, the settlement value is its mark; if gone and not in
  settled.json, the fill is counted but unmarked. Unmarked counts are printed.
- Primary statistic: M_mid. Reported alongside: M_bid and M_settle, plus the static edge at posting (mid at k minus fill price).
- Inference: cluster bootstrap over clusters = (event, frame k), resampling clusters with replacement, ratio estimator
  sum(qty x M) / sum(qty), seed fixed, 20,000 draws. Report the raw 95% percentile CI and the 18-cell Bonferroni CI
  (99.72%, alpha = 0.05 / 18).
- Pass bar for "a cell has a positive markout": the adjusted CI lower bound on M_mid is > 0. A cell is "bankable" only if
  the adjusted lower bound on M_bid is also > 0 (the ledger marks longs at the best bid). Raw-only passes are listed as
  "not surviving".
- Counts per cell: quote-sides posted, fills, filled contracts, clusters (event, frame), distinct events, distinct UTC dates.
- Flat vs moving: per series, |ln(perp mid at k+1 / perp mid at k)| over all valid intervals of that series (perp open at
  both ends, mid = (bid+ask)/2); moving = top tercile (>= the 2/3 quantile of that series' intervals), flat = the rest;
  perp closed at either end = 'perp closed', its own bucket. Perp per series: GOLD KXGOLDPERP, WTI KXWTIFUTURE,
  BRENT KXBRENTFUTURE, SILVER KXSILVERPERP, COPPER KXCOPPERPERP, NATGAS KXHHGASFUTURE. Splits get raw CIs only and are descriptive.
- Variants (all printed, no others): A = base (fill at or through L, offset 1); B = strictly through only (offset 1);
  C = at or through, offset 2 (spread >= 3 ticks). The verdict is read on A; B and C are robustness only.
- Nothing is tuned after looking. The ledger holds about 2.5 days: n is tiny, one UTC trading day is one observation, and quotes at adjacent frames of the same event are not independent.
