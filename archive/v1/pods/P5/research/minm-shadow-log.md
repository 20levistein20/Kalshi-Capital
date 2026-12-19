# KXAAAGASMINM vs KXAAAGASM shadow log, Dec 2026 (census §4 lead 1; no orders)

The rule is pre-declared in `2026-12-13-macro-series-census.md` §4. The floor for MINM-x YES is 1 - M-x mid: if gas is at or
below x on Dec 31, it was below x at some point. Gap = MINM mid - floor. Kill test 3 checks whether a closing gap closes
because M moves toward MINM rather than MINM moving toward the fair. KXAAAGASMINM is not in P5's series_by_pod, so the
engine snapshots only show it occasionally. Until it is added, the PM records a row by hand with public `get_market`.

| fetched_at (UTC) | MINM-3.30 bid/ask (sizes) | M-3.30 bid/ask (sizes) | MINM mid | floor | gap | moved since last row |
|---|---|---|---|---|---|---|
| 2026-12-13T08:15:41Z (census) | 76/83 (102/45) | 34/37 (2038/3085) | 0.795 | 0.645 | +15.0c | (first row) |
| 2026-12-13T11:37:33Z (PM) | 78/82 (117/5) | 29/32 (2037/2625) | 0.800 | 0.695 | +10.5c | M -5.0c (toward MINM), MINM +0.5c (away from the fair) |
| 2026-12-13T15:17:42Z (PM) | 78/81 (137.77/27) | 32/35 (2031/2000) | 0.795 | 0.665 | +13.0c | M +3.0c (away from MINM), MINM -0.5c (toward the fair) |
| 2026-12-13T18:28:45Z (PM) | 75/82 (5/5000) | 32/35 (2019/2000) | 0.785 | 0.665 | +12.0c | M flat, MINM -1.0c (toward the fair; bid size 5, so the move is a thin top) |
| 2026-12-13T22:24:01Z (PM) | 75/82 (1/4287) | 29/33 (4087/4038) | 0.785 | 0.690 | +9.5c | M -2.5c (toward MINM), MINM flat (bid size 1) |
| 2026-12-14T21:28:53Z (PM) | 84/93 (5/30.75) | 26/27 (2038/2000) | 0.885 | 0.735 | +15.0c | M -4.5c (toward MINM), MINM +10.0c (away from the fair; bid size 5, 9c wide) |

Running tally for kill test 3: 2 of 3 closing intervals closed through M (18:28-22:24Z: -2.5c, all through M) (the 11:37-15:17Z interval widened the gap, also through M,
so it is not a closing interval; 15:17-18:28Z closed 1.0c, all through MINM, on a 5-lot bid). Observations only; the verdict is at Dec 31.
2026-12-14 21:28Z: the gap widened 9.5c -> 15.0c, so not a closing interval; the move was M down 4.5c and MINM up 10.0c on a 5-lot bid (9c wide top). Tally unchanged: 2 of 3 closing intervals through M. 23 h between rows (57 bell slots ran nothing).
