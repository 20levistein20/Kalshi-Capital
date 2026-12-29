# P8 ladders: maker adverse selection on the two-minute books (print markout)

Generated 2026-12-29 02:54Z by `research/notes/p8-ladder-printmarkout-2026-12-29.py` (paper only, read-only on data/, a measurement, not a bot).

Reproduce: `bash scripts/sync_data.sh && python3 research/notes/p8-ladder-printmarkout-2026-12-29.py --md research/notes/p8-ladder-printmarkout-2026-12-29.md > research/notes/p8-ladder-printmarkout-2026-12-29.out.txt`

```
P8 ladder print-markout  (frames 259, 2026-12-28 19:01Z .. 2026-12-29 02:50Z; markets 404)
markout = from the fill price (half-spread INCLUDED); move = markout - half-spread (signed mid drift since t-1: the adverse-selection part); net = markout - maker fee.  t_day: close-day clusters; t_evt: event clusters (rungs nested).

=== SECTION 0: step census per series (vol steps -> usable) ===
    series  steps_all   gap>200s   >3h/post       2min   onesided      ambig     ambig%        buy       sell    lastAgr    lastCfl    lastOth
  KXBRENTD        143         19          0        124          8         16       13.8         55         45         37         13         50
     KXWTI        118         59          0         59         59          0        n/a          0          0          0          0          0
   KXGOLDD        294         94          0        200         20         13        7.2         93         74         47         20        100
 KXNATGASD        342         10          0        332          4         84       25.6        117        127         68         14        162
 KXSILVERD        138         35          0        103         13         15       16.7         45         30         23         10         42
 KXAAAGASD        107         60          0         47          1         11       23.9         27          8         22          1         12
 KXAAAGASW         74         74          0          0          0          0        n/a          0          0          0          0          0
 KXDIESELD         75         42          0         33          5         13       46.4          5         10          7          1          7
 KXDIESELW         28         28          0          0          0          0        n/a          0          0          0          0          0
ALL: steps_all 1319  2-min steps 898  classified 636  ambiguous 152 (19.3% of two-sided 2-min steps)  onesided 110  last-print agreement 204/263 where last sat on a touch

=== SECTION 1: maker markout per series x bucket x horizon (cents; per-contract; 1c = 0.01) ===
-- KXBRENTD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2       23        3        1        1    -1.37     0.63    -2.00    +0.24     0.00     0.17    -1.37    -1.37      nan      nan
    0-1h        6       17        9        1        1    -0.71     0.65    -1.35    +1.24     0.00     0.18    -0.71    -0.71      nan      nan
    0-1h       10       14       12        1        1    -3.39     0.57    -3.96    -1.29     0.00     0.18    -3.39    -3.39      nan      nan
    0-1h       20        3       23        1        1    +5.83     0.50    +5.33    +7.67     0.00     0.16    +5.83    +5.83      nan      nan
    1-3h        2       71        3        1        1    -2.36     1.04    -3.39    -0.49     0.00     0.23    -2.36    -2.36      nan      nan
    1-3h        6       68        6        1        1    -2.82     1.02    -3.85    -1.04     0.00     0.22    -2.82    -2.82      nan      nan
    1-3h       10       57       17        1        1    -1.90     1.06    -2.96    -0.20     0.00     0.24    -1.90    -1.90      nan      nan
    1-3h       20       41       33        1        1    -1.22     1.02    -2.24    +0.57     0.00     0.25    -1.22    -1.22      nan      nan
  all<3h        2       94        6        1        1    -2.12     0.94    -3.05    -0.31     0.00     0.21    -2.12    -2.12      nan      nan
  all<3h        6       85       15        1        1    -2.40     0.95    -3.35    -0.59     0.00     0.22    -2.40    -2.40      nan      nan
  all<3h       10       71       29        1        1    -2.20     0.96    -3.16    -0.42     0.00     0.23    -2.20    -2.20      nan      nan
  all<3h       20       44       56        1        1    -0.74     0.99    -1.73    +1.06     0.00     0.25    -0.74    -0.74      nan      nan
-- KXWTI
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
-- KXGOLDD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2       45        7        1        1    -1.31     0.64    -1.96    +0.04     0.00     0.12    -1.31    -1.31      nan      nan
    0-1h        6       34       18        1        1    -1.37     0.65    -2.01    +0.12     0.00     0.12    -1.37    -1.37      nan      nan
    0-1h       10       26       26        1        1    -1.40     0.62    -2.02    +0.10     0.00     0.12    -1.40    -1.40      nan      nan
    0-1h       20        8       44        1        1    -1.69     0.50    -2.19    -0.69     0.00     0.15    -1.69    -1.69      nan      nan
    1-3h        2      109        6        1        1    -1.62     0.54    -2.16    +1.14     0.00     0.26    -1.62    -1.62      nan      nan
    1-3h        6      104       11        1        1    -1.83     0.53    -2.36    +1.01     0.00     0.26    -1.83    -1.83      nan      nan
    1-3h       10       91       24        1        1    -0.39     0.54    -0.93    +2.50     0.00     0.27    -0.39    -0.39      nan      nan
    1-3h       20       60       55        1        1    -0.83     0.52    -1.36    +2.22     0.00     0.28    -0.83    -0.83      nan      nan
  all<3h        2      154       13        1        1    -1.53     0.57    -2.10    +0.82     0.00     0.22    -1.53    -1.53      nan      nan
  all<3h        6      138       29        1        1    -1.71     0.56    -2.28    +0.79     0.00     0.23    -1.71    -1.71      nan      nan
  all<3h       10      117       50        1        1    -0.62     0.56    -1.17    +1.97     0.00     0.24    -0.62    -0.62      nan      nan
  all<3h       20       68       99        1        1    -0.93     0.52    -1.46    +1.87     0.00     0.27    -0.93    -0.93      nan      nan
-- KXNATGASD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2       70       13        1        1    -4.97     2.11    -7.09    +1.01     0.00     0.24    -4.97    -4.97      nan      nan
    0-1h        6       50       33        1        1    -8.17     2.37   -10.54    -1.06     0.00     0.26    -8.17    -8.17      nan      nan
    0-1h       10       29       54        1        1   -10.86     2.53   -13.40    -2.57     0.00     0.28   -10.86   -10.86      nan      nan
    0-1h       20       10       73        1        1   -16.05     4.50   -20.55    -8.35     0.00     0.31   -16.05   -16.05      nan      nan
    1-3h        2      153        8        1        1    -2.65     1.70    -4.35    +1.20     0.00     0.29    -2.65    -2.65      nan      nan
    1-3h        6      143       18        1        1    -1.47     1.70    -3.16    +2.63     0.00     0.29    -1.47    -1.47      nan      nan
    1-3h       10      129       32        1        1    -1.90     1.58    -3.48    +2.12     0.00     0.30    -1.90    -1.90      nan      nan
    1-3h       20       76       85        1        1    +0.99     1.55    -0.56    +4.24     0.00     0.33    +0.99    +0.99      nan      nan
  all<3h        2      223       21        1        1    -3.38     1.83    -5.21    +1.14     0.00     0.27    -3.38    -3.38      nan      nan
  all<3h        6      193       51        1        1    -3.20     1.87    -5.08    +1.70     0.00     0.28    -3.20    -3.20      nan      nan
  all<3h       10      158       86        1        1    -3.54     1.76    -5.30    +1.28     0.00     0.30    -3.54    -3.54      nan      nan
  all<3h       20       86      158        1        1    -0.99     1.89    -2.88    +2.78     0.00     0.32    -0.99    -0.99      nan      nan
-- KXSILVERD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2       18        5        1        1    -2.06     0.67    -2.72    -0.19     0.00     0.11    -2.06    -2.06      nan      nan
    0-1h        6       12       11        1        1    -2.54     0.71    -3.25    -0.92     0.00     0.11    -2.54    -2.54      nan      nan
    0-1h       10        7       16        1        1    -0.14     0.79    -0.93    +2.29     0.00     0.12    -0.14    -0.14      nan      nan
    0-1h       20        1       22        1        1    -5.50     0.50    -6.00    -6.00     0.00     0.13    -5.50    -5.50      nan      nan
    1-3h        2       51        1        1        1    -1.42     0.60    -2.02    +1.33     0.00     0.24    -1.42    -1.42      nan      nan
    1-3h        6       49        3        1        1    -2.23     0.60    -2.84    +0.48     0.00     0.24    -2.23    -2.23      nan      nan
    1-3h       10       42       10        1        1    -0.21     0.60    -0.81    +2.50     0.00     0.25    -0.21    -0.21      nan      nan
    1-3h       20       30       22        1        1    -0.38     0.58    -0.97    +2.17     0.00     0.25    -0.38    -0.38      nan      nan
  all<3h        2       69        6        1        1    -1.59     0.62    -2.20    +0.95     0.00     0.21    -1.59    -1.59      nan      nan
  all<3h        6       61       14        1        1    -2.30     0.62    -2.92    +0.19     0.00     0.22    -2.30    -2.30      nan      nan
  all<3h       10       49       26        1        1    -0.20     0.62    -0.83    +2.47     0.00     0.23    -0.20    -0.20      nan      nan
  all<3h       20       31       44        1        1    -0.55     0.58    -1.13    +1.90     0.00     0.25    -0.55    -0.55      nan      nan
-- KXAAAGASD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        2       33        2        1        1    -2.05     0.59    -2.64    -0.59     0.00     0.20    -2.05    -2.05      nan      nan
    1-3h        6       30        5        1        1    -3.70     0.60    -4.30    -2.12     0.00     0.21    -3.70    -3.70      nan      nan
    1-3h       10       28        7        1        1    -5.79     0.61    -6.39    -4.73     0.00     0.20    -5.79    -5.79      nan      nan
    1-3h       20       19       16        1        1   -11.55     0.66   -12.21    -9.87     0.00     0.22   -11.55   -11.55      nan      nan
  all<3h        2       33        2        1        1    -2.05     0.59    -2.64    -0.59     0.00     0.20    -2.05    -2.05      nan      nan
  all<3h        6       30        5        1        1    -3.70     0.60    -4.30    -2.12     0.00     0.21    -3.70    -3.70      nan      nan
  all<3h       10       28        7        1        1    -5.79     0.61    -6.39    -4.73     0.00     0.20    -5.79    -5.79      nan      nan
  all<3h       20       19       16        1        1   -11.55     0.66   -12.21    -9.87     0.00     0.22   -11.55   -11.55      nan      nan
-- KXAAAGASW
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
-- KXDIESELD
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        2       14        1        1        1    +0.36     3.96    -3.61    -0.43     0.00     0.21    +0.36    +0.36      nan      nan
    1-3h        6       13        2        1        1    +0.19     3.81    -3.62    -0.88     0.00     0.21    +0.19    +0.19      nan      nan
    1-3h       10       11        4        1        1    +1.68     3.95    -2.27    -0.18     0.00     0.21    +1.68    +1.68      nan      nan
    1-3h       20        8        7        1        1    -2.12     2.56    -4.69    -3.06     0.00     0.15    -2.12    -2.12      nan      nan
  all<3h        2       14        1        1        1    +0.36     3.96    -3.61    -0.43     0.00     0.21    +0.36    +0.36      nan      nan
  all<3h        6       13        2        1        1    +0.19     3.81    -3.62    -0.88     0.00     0.21    +0.19    +0.19      nan      nan
  all<3h       10       11        4        1        1    +1.68     3.95    -2.27    -0.18     0.00     0.21    +1.68    +1.68      nan      nan
  all<3h       20        8        7        1        1    -2.12     2.56    -4.69    -3.06     0.00     0.15    -2.12    -2.12      nan      nan
-- KXDIESELW
  bucket        h    steps     cens    n_evt    n_day  markout  half_sp     move   post_t      fee   fee_if net_step  net_evt    t_evt    t_day
    0-1h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    0-1h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
    1-3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        2        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h        6        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       10        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan
  all<3h       20        0        0        0        0      nan      nan      nan      nan      nan      nan      nan      nan      nan      nan

=== SECTION 2: hold-to-settlement outcome of the same fills (separate; settle result used, binary markets only) ===
   series    bucket     steps     n_evt     n_day    hold_c  hold_net   net_evt     t_evt     t_day
 KXBRENTD      0-1h        26         1         1     -1.77     -1.77     -1.77       nan       nan
 KXBRENTD      1-3h        74         1         1     -3.15     -3.15     -3.15       nan       nan
 KXBRENTD    all<3h       100         1         1     -2.79     -2.79     -2.79       nan       nan
    KXWTI      0-1h         0         0         0       nan       nan       nan       nan       nan
    KXWTI      1-3h         0         0         0       nan       nan       nan       nan       nan
    KXWTI    all<3h         0         0         0       nan       nan       nan       nan       nan
  KXGOLDD      0-1h        52         1         1     -1.92     -1.92     -1.92       nan       nan
  KXGOLDD      1-3h       115         1         1     -3.37     -3.37     -3.37       nan       nan
  KXGOLDD    all<3h       167         1         1     -2.92     -2.92     -2.92       nan       nan
KXNATGASD      0-1h        83         1         1     -7.45     -7.45     -7.45       nan       nan
KXNATGASD      1-3h       161         1         1     -1.37     -1.37     -1.37       nan       nan
KXNATGASD    all<3h       244         1         1     -3.44     -3.44     -3.44       nan       nan
KXSILVERD      0-1h        23         1         1     -3.09     -3.09     -3.09       nan       nan
KXSILVERD      1-3h        52         1         1     +1.23     +1.23     +1.23       nan       nan
KXSILVERD    all<3h        75         1         1     -0.09     -0.09     -0.09       nan       nan
KXAAAGASD      0-1h         0         0         0       nan       nan       nan       nan       nan
KXAAAGASD      1-3h         0         0         0       nan       nan       nan       nan       nan
KXAAAGASD    all<3h         0         0         0       nan       nan       nan       nan       nan
KXAAAGASW      0-1h         0         0         0       nan       nan       nan       nan       nan
KXAAAGASW      1-3h         0         0         0       nan       nan       nan       nan       nan
KXAAAGASW    all<3h         0         0         0       nan       nan       nan       nan       nan
KXDIESELD      0-1h         0         0         0       nan       nan       nan       nan       nan
KXDIESELD      1-3h         0         0         0       nan       nan       nan       nan       nan
KXDIESELD    all<3h         0         0         0       nan       nan       nan       nan       nan
KXDIESELW      0-1h         0         0         0       nan       nan       nan       nan       nan
KXDIESELW      1-3h         0         0         0       nan       nan       nan       nan       nan
KXDIESELW    all<3h         0         0         0       nan       nan       nan       nan       nan

looks=135  (markout cells 108 = 9 series x 4 horizons x 3 buckets, 64 non-empty; hold-to-settle cells 27).  Independent close days with any usable step: 2 (2026-12-28, 2026-12-29); independent events: 6.
cells with |t_day| >= 3 on >= 10 close days: 0 of 108

=== VERDICTS (one fixed cell per series; rule: |t_day| >= 3 on >= 10 independent close days, else NOT TOLD APART FROM ZERO) ===
KXBRENTD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -2.20 c, t_day nan, n_day=1, n_evt=1, steps=71)
KXWTI: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt nan c, t_day nan, n_day=0, n_evt=0, steps=0)
KXGOLDD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -0.62 c, t_day nan, n_day=1, n_evt=1, steps=117)
KXNATGASD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -3.54 c, t_day nan, n_day=1, n_evt=1, steps=158)
KXSILVERD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -0.20 c, t_day nan, n_day=1, n_evt=1, steps=49)
KXAAAGASD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt -5.79 c, t_day nan, n_day=1, n_evt=1, steps=28)
KXAAAGASW: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt nan c, t_day nan, n_day=0, n_evt=0, steps=0)
KXDIESELD: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt +1.68 c, t_day nan, n_day=1, n_evt=1, steps=11)
KXDIESELW: NOT TOLD APART FROM ZERO  (primary cell h=10 min, all<3h: net_evt nan c, t_day nan, n_day=0, n_evt=0, steps=0)

CAVEATS
- Aggressor inference is checked only against the frame's own `last`: where last sat on a touch of the previous book it agreed on 204 of 263 steps where last sat on a touch (78%); a wrong side flips the sign of that step's markout.  152 two-sided steps were ambiguous and dropped; 110 had a one-sided book at t-1 (no half-spread defined; KXWTI has 59 of its 59 2-min steps there: its traded rung is deep in the money with no ask) and are excluded.
- BY CONSTRUCTION the h=2 `move` is biased against the maker: a step is classed as an ask lift / bid hit because the touch at t moved or shrank, which itself moves the mid toward the aggressor.  `post_t` (drift after t) is free of that and is the part a quote placed after seeing the print would face; the `move` column is what a resting quote at the touch actually experiences.
- Every series has n_evt = 1 and n_day = 1 in the recorded window (2 close days overall, 6 events), so every cell is a single bet per series: the steps within it are serially dependent and t_evt / t_day are undefined (nan), not zero.
- Frames are every ~2 minutes: a volume step may hide several prints, at different prices and sides, and the quote at t is already AFTER the print(s). The fill price (prev touch) and the aggressor are inferred, not observed; a size drop can be a cancel, a refill can hide a lift (ambiguous steps are dropped, so the kept steps are the clean ones).
- `vol` is cumulative contracts as recorded; a step is >0.005 contracts.  The step size n is ignored in the means (one step = one observation); the touch size shown is not the maker's queue.
- Coverage is 2-3 days (near-close frames from 2026-12-27, commodity ladders from 2026-12-28 19:00Z).  n_day counts independent close days; with n_day < 10 nothing can be called.  t on 2-3 clusters is not a test.
- A markout is NOT a P&L: no queue position (the maker is assumed to sit at the touch, first in line, and to be filled by every step), no inventory, no cancel/replace, no latency, no repeated fills of the same order.
- Horizons run from the frame that SHOWS the print; markout is censored when the market has no frame/two-sided mid at t+h before its close (typically deep ITM/OTM rungs go one-sided near settlement), so long horizons in the 0-1h bucket are a selected subsample.
- Weekly series (KXAAAGASW, KXDIESELW) and the daily AAA/diesel ladders close days later; they only have 30-minute frames outside their last 3 h, so they have no usable 2-minute steps until their closes enter the recorded window.
- Maker fee is the market's own fee tuple (maker01 = 0 on every series studied, as P8 notes say); if Kalshi charged it, `fee_if` (up to 0.44c at 50c) would come off every cell.
- Hold-to-settlement outcomes are dominated by the direction of one event per day and by nested rungs, not by spread capture; read them only as an outcome of holding, never as maker edge.
- Cells are correlated (same steps at four horizons, buckets overlap with the pooled one); the count `looks` is the number of cells looked at, not independent tests.
```
