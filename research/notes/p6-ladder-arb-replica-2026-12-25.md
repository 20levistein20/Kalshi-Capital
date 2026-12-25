# P6 ladder-arbitrage blind replication (2026-12-25)

Script: `research/notes/code/p6_ladder_arb_replica.py` (run with `python3 -I`). Read-only on `data/snaps`.

## Data used
- frames found: 249; frames with ok=true used: 249; span 2026-12-19 23:36Z .. 2026-12-25 06:32Z
- distinct markets in at least one evaluable combination (both legs quoted with ask>0 size): 243
- evaluable (frame, combination) observations: 131641
- families: KXGOLDMON, KXGOLDDIRY, KXSILVERMON, KXGOLDD, KXGOLDW, KXSILVERD, KXSILVERW (type greater, active) grouped by (und, close epoch); KXGOLDHIGHM/LOWM, KXSILVERHIGHM/LOWM (path). KXGOLDEVENT/KXSILVEREVENT have und=None and no shared close: excluded.
- NO-ask size = ybs (frames have no nbs/nas); YES-ask size = yas. Top of book only; depth beyond the best ask is not recorded.
- Rules read via connector get_market: MON and DIRY both "close price of the 1-minute candlestick ... is above K" (strict). DIRY subtitle says "or above" but rules text is strict. HIGHM rule text (get_market KXGOLDHIGHM-...-T3850): any one-minute close from Pyth Gold (feed 3712) strictly above K after 5:20 PM ET Dec 9 2026 and before 12 AM ET Jan 1 2027; LOWM rules were not fetched and are assumed symmetric (strictly below). MON/DIRY strikes that coincide in any frame: none.
- LOWM(K) with an above-market at S==K (not rule-certain, excluded): 439 (frame,pair) observations.

## Fee-surviving risk-free combinations (net edge > 0 after both taker fees)
Fee = ceil-to-cent(0.07*C*P*(1-P)) per leg per order. "pos" = guaranteed floor payoff 1 per set exceeds cost; "pos&size" additionally needs min(yas, NO-ask size) >= C.

| category | C | obs evaluated | frames with pos | obs pos | frames pos&size | obs pos&size | gross (pre-fee) obs cost<1 | gross frames |
|---|---|---|---|---|---|---|---|---|
| A_same_series | 1 | 89250 | 0 | 0 | 0 | 0 | 0 | 0 |
| A_same_series | 10 | 89250 | 0 | 0 | 0 | 0 | 0 | 0 |
| A_same_series | 100 | 89250 | 0 | 0 | 0 | 0 | 0 | 0 |
| A_cross_series | 1 | 32568 | 38 | 44 | 36 | 42 | 284 | 170 |
| A_cross_series | 10 | 32568 | 110 | 142 | 54 | 68 | 284 | 170 |
| A_cross_series | 100 | 32568 | 120 | 156 | 20 | 21 | 284 | 170 |
| B_cross_MON_DIRY_nearest | 1 | 6143 | 38 | 44 | 36 | 42 | 261 | 165 |
| B_cross_MON_DIRY_nearest | 10 | 6143 | 109 | 141 | 54 | 68 | 261 | 165 |
| B_cross_MON_DIRY_nearest | 100 | 6143 | 118 | 153 | 19 | 20 | 261 | 165 |
| C_HIGHM | 1 | 1230 | 0 | 0 | 0 | 0 | 0 | 0 |
| C_HIGHM | 10 | 1230 | 0 | 0 | 0 | 0 | 0 | 0 |
| C_HIGHM | 100 | 1230 | 0 | 0 | 0 | 0 | 0 | 0 |
| C_LOWM | 1 | 2450 | 0 | 0 | 0 | 0 | 0 | 0 |
| C_LOWM | 10 | 2450 | 0 | 0 | 0 | 0 | 0 | 0 |
| C_LOWM | 100 | 2450 | 0 | 0 | 0 | 0 | 0 | 0 |

Best (smallest) cost/C - 1 in cents per set over all frames and pairs, per category (negative = profit):
- A_same_series: C=1: 2.00, C=10: 0.20, C=100: 0.14
- A_cross_series: C=1: -3.00, C=10: -3.50, C=100: -3.57
- B_cross_MON_DIRY_nearest: C=1: -3.00, C=10: -3.50, C=100: -3.57
- C_HIGHM: C=1: 7.00, C=10: 5.50, C=100: 5.47
- C_LOWM: C=1: 7.00, C=10: 5.50, C=100: 5.47

Frames (of 249) with at least one net-positive combination, any category: C=1: 38, C=10: 110, C=100: 120

## Median bid-ask spread (cents, YES side) of markets involved, per (market, frame) observation
- A_same_series: median 2.0 (n obs 16754, distinct markets 233)
- A_cross_series: median 2 (n obs 7025, distinct markets 88)
- B_cross_MON_DIRY_nearest: median 2 (n obs 4879, distinct markets 31)
- C_HIGHM: median 2 (n obs 1197, distinct markets 13)
- C_LOWM: median 2 (n obs 2605, distinct markets 59)
- all categories pooled (obs counted per category): median 2.0 (n 32460)

## Top 10 closest misses, C=1 (distinct pairs, best frame each; miss = cost/C - 1 in cents per set, positive = loss locked in)
| miss c | category | YES leg (ask c, size) | 2nd leg (kind ask c, size) | frame ts | spreads c (leg1/leg2) |
|---|---|---|---|---|---|
| -3.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3686.99 (43, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3700 (50, 1.11) | 2026-12-20 00:37Z | 2/1 |
| -3.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3886.99 (9, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3900 (86, 1.2) | 2026-12-20 20:26Z | 3/1 |
| -2.00 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T3800 (7, 0.56) | NO K:KXGOLDMON-26DEC3117-T3806.99 (89, 77.0) | 2026-12-22 17:46Z | 1/1 |
| -2.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3966.99 (6, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T4000 (90, 1.51) | 2026-12-20 19:56Z | 2/1 |
| 0.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3566.99 (68, 200.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3600 (28, 1.0) | 2026-12-21 21:47Z | 1/2 |
| 0.00 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 40.26) | NO K:KXGOLDMON-26DEC3117-T4086.99 (96, 750.0) | 2026-12-21 14:05Z | 1/1 |
| 0.00 | A_cross_series | K:KXGOLDD-26DEC2413-T3574 (83, 0.01) | NO K:KXGOLDW-26DEC2413-T3582.99 (15, 5.0) | 2026-12-23 21:52Z | 1/1 |
| 1.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3766.99 (26, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3800 (71, 0.5) | 2026-12-20 04:40Z | 2/8 |
| 1.00 | A_cross_series | K:KXGOLDMON-26DEC3117-T3886.99 (9, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T4000 (90, 1.95) | 2026-12-20 20:26Z | 3/2 |
| 1.00 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 60.93) | NO K:KXGOLDMON-26DEC3117-T4046.99 (97, 200.0) | 2026-12-21 15:37Z | 1/1 |

Median spread of the legs of these 10: 1.0c

## Top 10 closest misses, C=10 (distinct pairs, best frame each; miss = cost/C - 1 in cents per set, positive = loss locked in)
| miss c | category | YES leg (ask c, size) | 2nd leg (kind ask c, size) | frame ts | spreads c (leg1/leg2) |
|---|---|---|---|---|---|
| -3.50 | A_cross_series | K:KXGOLDMON-26DEC3117-T3886.99 (9, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3900 (86, 1.2) | 2026-12-20 20:26Z | 3/1 |
| -3.40 | A_cross_series | K:KXGOLDMON-26DEC3117-T3686.99 (43, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3700 (50, 1.11) | 2026-12-20 00:37Z | 2/1 |
| -2.90 | A_cross_series | K:KXGOLDMON-26DEC3117-T3966.99 (6, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T4000 (90, 1.51) | 2026-12-20 19:56Z | 2/1 |
| -2.80 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T3800 (7, 0.56) | NO K:KXGOLDMON-26DEC3117-T3806.99 (89, 77.0) | 2026-12-22 17:46Z | 1/1 |
| -1.50 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 40.26) | NO K:KXGOLDMON-26DEC3117-T4086.99 (96, 750.0) | 2026-12-21 14:05Z | 1/1 |
| -0.90 | A_cross_series | K:KXGOLDMON-26DEC3117-T3566.99 (68, 200.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3600 (28, 1.0) | 2026-12-21 21:47Z | 1/2 |
| -0.50 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 60.93) | NO K:KXGOLDMON-26DEC3117-T4046.99 (97, 200.0) | 2026-12-21 15:37Z | 1/1 |
| -0.30 | A_cross_series | K:KXGOLDMON-26DEC3117-T3486.99 (75, 200.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3500 (22, 0.61) | 2026-12-22 12:07Z | 1/1 |
| -0.10 | A_cross_series | K:KXGOLDMON-26DEC3117-T3766.99 (26, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3800 (71, 0.5) | 2026-12-20 04:40Z | 2/8 |
| -0.10 | A_cross_series | K:KXGOLDD-26DEC2413-T3574 (83, 0.01) | NO K:KXGOLDW-26DEC2413-T3582.99 (15, 5.0) | 2026-12-23 21:52Z | 1/1 |

Median spread of the legs of these 10: 1.0c

## Top 10 closest misses, C=100 (distinct pairs, best frame each; miss = cost/C - 1 in cents per set, positive = loss locked in)
| miss c | category | YES leg (ask c, size) | 2nd leg (kind ask c, size) | frame ts | spreads c (leg1/leg2) |
|---|---|---|---|---|---|
| -3.57 | A_cross_series | K:KXGOLDMON-26DEC3117-T3886.99 (9, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3900 (86, 1.2) | 2026-12-20 20:26Z | 3/1 |
| -3.53 | A_cross_series | K:KXGOLDMON-26DEC3117-T3686.99 (43, 1.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3700 (50, 1.11) | 2026-12-20 00:37Z | 2/1 |
| -2.97 | A_cross_series | K:KXGOLDMON-26DEC3117-T3966.99 (6, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T4000 (90, 1.51) | 2026-12-20 19:56Z | 2/1 |
| -2.85 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T3800 (7, 0.56) | NO K:KXGOLDMON-26DEC3117-T3806.99 (89, 77.0) | 2026-12-22 17:46Z | 1/1 |
| -1.59 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 40.26) | NO K:KXGOLDMON-26DEC3117-T4086.99 (96, 750.0) | 2026-12-21 14:05Z | 1/1 |
| -1.05 | A_cross_series | K:KXGOLDMON-26DEC3117-T3566.99 (68, 200.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3600 (28, 1.0) | 2026-12-21 21:47Z | 1/2 |
| -0.65 | A_cross_series | K:KXGOLDDIRY-26DEC31H1700-T4000 (2, 60.93) | NO K:KXGOLDMON-26DEC3117-T4046.99 (97, 200.0) | 2026-12-21 15:37Z | 1/1 |
| -0.47 | A_cross_series | K:KXGOLDMON-26DEC3117-T3486.99 (75, 200.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3500 (22, 0.61) | 2026-12-22 12:07Z | 1/1 |
| -0.20 | A_cross_series | K:KXGOLDMON-26DEC3117-T3766.99 (26, 5.0) | NO K:KXGOLDDIRY-26DEC31H1700-T3800 (71, 0.5) | 2026-12-20 04:40Z | 2/8 |
| -0.11 | A_cross_series | K:KXGOLDD-26DEC2413-T3574 (83, 0.01) | NO K:KXGOLDW-26DEC2413-T3582.99 (15, 5.0) | 2026-12-23 21:52Z | 1/1 |

Median spread of the legs of these 10: 1.0c

## Centre gap, KXGOLDMON vs KXGOLDDIRY (mid crosses 0.5, linear interpolation between adjacent strikes; first crossing)
- frames with MON centre: 249, DIRY centre: 249 (all quotes); with spread<=10c filter: MON 246, DIRY 249
- gap MON-DIRY ($/oz), all two-sided quotes: mean -15.775, sd 10.697, min -43.428, max 17.571, n frames 249
  - restricted to frames with gold perp open=1: mean -15.775, sd 10.697, min -43.428, max 17.571, n 249
  - MON centre - perp ref*1000: mean 6.62, sd 6.54, min -29.21, max 36.17, n 249
  - DIRY centre - perp ref*1000: mean 22.39, sd 12.41, min -22.14, max 44.05, n 249
  - Pearson corr(gap, perp ref): -0.405
  - mean gap by day (n): 2026-12-19: -38.09 (1), 2026-12-20: -25.47 (47), 2026-12-21: -19.21 (47), 2026-12-22: -10.56 (47), 2026-12-23: -9.87 (47), 2026-12-24: -14.97 (47), 2026-12-25: -9.70 (13)
- gap MON-DIRY ($/oz), quotes with spread <= 10c: mean -14.436, sd 11.547, min -39.677, max 17.571, n frames 246
  - restricted to frames with gold perp open=1: mean -14.436, sd 11.547, min -39.677, max 17.571, n 246
  - MON centre - perp ref*1000: mean 6.89, sd 6.02, min -5.21, max 36.17, n 246
  - DIRY centre - perp ref*1000: mean 21.20, sd 13.60, min -22.14, max 44.05, n 249
  - Pearson corr(gap, perp ref): -0.383
  - mean gap by day (n): 2026-12-19: -38.09 (1), 2026-12-20: -25.29 (47), 2026-12-21: -19.21 (47), 2026-12-22: -10.56 (47), 2026-12-23: -4.82 (47), 2026-12-24: -13.02 (44), 2026-12-25: -9.70 (13)
- perp key: `P:KXGOLDPERP`, field `ref` (index reference; also `mark`, `last`, `bid`, `ask`). Scale check: median(MON centre / ref) = 1001.7; ref*1000 used as $/oz. Frames with perp open=1: 249.

## Caveats
- Top of book only, quotes are snapshots minutes apart (no latency/queue model); sizes shown are what the snapshot displayed at the best ask.
- Same-print equivalence across series (MON, DIRY, D, W) is taken from identical close epochs and the rule text of MON/DIRY; D/W same-close pairing is by close epoch only.
- Any state where payoff is 2 (strike in between) is ignored: edge is measured on the certain floor of 1.

## Quant P6 reconciliation (bell F, claim quant:P6:2026122506)
- My own scan (research/notes/code/p6_ladder_arb_scan.py) first printed 0 violations: BUG, it read `nas`, a field the frames do not carry (NO-ask size = YES-bid size `ybs`). Fixed; it now finds 141 (frame, pair) violations, all MONO cross-ladder (KXGOLDMON vs KXGOLDDIRY, same close), 0 HIGH/LOW, 0 same-series. Direction and counts agree with the blind replica above (its counts differ by fee-rounding and size rules).
- Typical pair: T3800/T3806.99 (47 frames, median net 0.1c, size 5.5), T3566.99/T3600 (27, 0.6c, 12), T4000/T4086.99 (21, 1.6c, 61). Upper bound if every frame filled at 50% of displayed size, net of both fees, repeated quotes double counted: about $21 over 6 days. Not a bot: it needs two taker legs on quotes that mostly persist for one or two frames at 1-60 contracts.
- Standing fact for the desk: DIRY centre sits about $16 above MON and about $22 above the perp ref (MON +$6.6), so crossed MON/DIRY strikes recur; they are bounded by the 2c spreads, not mispricing worth a seat.
