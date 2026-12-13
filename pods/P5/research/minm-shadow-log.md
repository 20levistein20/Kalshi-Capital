# KXAAAGASMINM vs KXAAAGASM shadow log, Dec 2026 (census §4 lead 1; no orders)

The rule is pre-declared in `2026-12-13-macro-series-census.md` §4. The floor for MINM-x YES is 1 - M-x mid: if gas is at or
below x on Dec 31, it was below x at some point. Gap = MINM mid - floor. Kill test 3 checks whether a closing gap closes
because M moves toward MINM rather than MINM moving toward the fair. KXAAAGASMINM is not in P5's series_by_pod, so the
engine snapshots only show it occasionally. Until it is added, the PM records a row by hand with public `get_market`.

| fetched_at (UTC) | MINM-3.30 bid/ask (sizes) | M-3.30 bid/ask (sizes) | MINM mid | floor | gap | moved since last row |
|---|---|---|---|---|---|---|
| 2026-12-13T08:15:41Z (census) | 76/83 (102/45) | 34/37 (2038/3085) | 0.795 | 0.645 | +15.0c | (first row) |
| 2026-12-13T11:37:33Z (PM) | 78/82 (117/5) | 29/32 (2037/2625) | 0.800 | 0.695 | +10.5c | M -5.0c (toward MINM), MINM +0.5c (away from the fair) |

Running tally for kill test 3: 1 of 1 closing intervals closed through M. This is one 3-hour interval and only an
observation; the verdict is at Dec 31.
