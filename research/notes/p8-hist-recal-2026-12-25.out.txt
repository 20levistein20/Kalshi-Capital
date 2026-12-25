# P8 - does a train-learned price recalibration beat the market mid on TEST, net of the taker fee?

Desk P8 quant, 2026-12-25. Code: `research/notes/p8-hist-recal-2026-12-25.py` (read-only on data/, seed 20261225, 10000 bootstrap draws). Full output: `research/notes/p8-hist-recal-2026-12-25.out.txt`. Every number below is printed by that script.

## Verdict

**NULL (no edge; out of sample the recalibration is not better than the mid and the rule loses money).** Reading rule (mine; the brief fixed none): EDGE needs a Brier difference whose event-bootstrap 95% CI is wholly below zero for A or B on TEST AND a positive TEST event-mean net with t >= 2. Neither holds, for any of the four variants.

- Brier on TEST (42694 obs, 181 events): mid 0.11154, A 0.11748, B 0.11772. A - mid +0.00594 (event-bootstrap 95% CI [-0.00050, +0.01223]), B - mid +0.00618 ([-0.00049, +0.01295]); positive = worse than the mid. Mean-of-event-means weighting: A - mid +0.00651 ([+0.00274, +0.01027]), B - mid +0.00664 ([+0.00282, +0.01047]): worse than the mid with the interval above zero. B vs A is a wash (+0.00024, [-0.00037, +0.00088]).
- TEST trade rule (net cents per contract, per-event mean of per-trade P&L, equal-weight over events that traded; trades / events traded of 181; events with NO trade): A 2c -3.20c (se 1.73, t -1.84, 23991 trades / 176 events, 5 without a trade, event-bootstrap CI [-6.5, +0.2], day-bootstrap CI [-8.1, +2.3]); A 4c -4.54c (se 2.14, t -2.12, 18502 trades / 175 events, 6 without a trade, event-bootstrap CI [-8.8, -0.4], day-bootstrap CI [-10.8, +2.0]); B 2c -3.08c (se 1.71, t -1.81, 23938 trades / 176 events, 5 without a trade, event-bootstrap CI [-6.3, +0.2], day-bootstrap CI [-8.3, +2.3]); B 4c -4.01c (se 2.21, t -1.82, 17589 trades / 172 events, 9 without a trade, event-bootstrap CI [-8.3, +0.2], day-bootstrap CI [-10.4, +2.9]).
- The same rule on TRAIN, where the maps were fitted (in-sample, shown only for contrast): A 2c +5.04c (t +2.84); A 4c +6.16c (t +2.92); B 2c +5.62c (t +3.16); B 4c +7.71c (t +3.55).
- One observation per (market, horizon bucket), maps refitted: TEST Brier mid 0.08583, A 0.08767, B 0.08953 (A - mid +0.00184 [-0.00300, +0.00662], B - mid +0.00370 [-0.00257, +0.01004]); trade net A 2c -2.02c (t -1.05, 2132 trades / 172 events); A 4c -1.06c (t -0.47, 1517 trades / 168 events); B 2c -3.28c (t -1.73, 2042 trades / 173 events); B 4c -2.94c (t -1.28, 1454 trades / 162 events). Same sign and size: nothing there either.
- Capacity: of 181 TEST events with a two-sided quote in their last 24h, 5 to 9 had no qualifying trade depending on the variant (per variant in the tables), so a lack of trades does not explain the result; the trades are many (see counts) because one rung can qualify at several hours.
- Power: the upper ends of the 95% CIs of the TEST event-mean net are at most +0.2c (event bootstrap) and +2.9c (day bootstrap), so a mean edge of that size or larger per contract per event is excluded; a small positive edge is not excluded. The TEST events close on 25 distinct days. This is a null, not 'not enough events'.
- Robustness to dropping: over all four variants, in both sets, re-estimating the TEST event-mean net after dropping any one of its five largest cells, or any one series, gives at most -0.32c (still negative).
- Claimed vs realised on TEST: the models claim +7.1c to +8.9c per trade (fair - ask - fee) and realise -2.14c, -2.24c, -1.90c, -1.83c per trade (A2, A4, B2, B4).
- Largest drag, full hourly set: KXDIESELD 6-24h NO is the top cell in 4 of 4 variants (24% to 36% of the TEST total, 132 to 239 trades); removing it leaves the TEST mean negative (dominance tables).
- Largest drag, thinned set: KXDIESELD 6-24h NO is the top cell in 4 of 4 variants (28% to 48% of the TEST total, 11 to 33 trades); removing it leaves the TEST mean negative (dominance tables).

## Design (pre-registered in the task brief; nothing below was changed after seeing a result)

- Observations: every (market, hourly frame) with a two-sided quote (0 < yes bid < yes ask < 1), 0 < hours to the market's close < 24, a 0/1 result, ts < close and ts < settle ts. Hourly frames are Kalshi's hourly candle closes (history) plus the engine's recorded frames thinned to the last frame of each clock hour. Fills at the recorded best ask (YES) or 1 - best bid (NO ask), taker fee of a 100 lot per contract (`engine.fees`), hold to settlement, no exit fee.
- Split by the event's close (earliest rung close): TRAIN before 2026-12-01 00:00Z, TEST on/after. Series groups: metal (gold, silver, copper), crude (WTI, Brent, EIA crude, Hormuz, SPR level), natgas (Henry Hub, TTF), products (diesel, AAA gasoline incl. the state series).
- Model A: outcome ~ logistic(a + b*logit(mid)) per group, fitted on TRAIN observations only (unweighted over observations; Newton with a negligible ridge 0.001 toward the identity map). Model B adds horizon-bucket intercepts (2-6h, 6-24h vs 0-2h). Mid is clipped to [0.005, 0.995] before the logit.
- Brier comparison on TEST with a percentile bootstrap (events resampled with replacement; one event = one cluster). Primary = pooled over observations; also the mean of event means. An extra day-cluster bootstrap (events of one close day move together) is shown because events on a common day or underlying are correlated.
- Trade rule: YES at the ask if fair - ask - fee >= thr; NO at the NO ask if (1 - fair) - NO ask - fee >= thr; thr in {2c, 4c}; fair = Model A or B. Statistic chosen: **per-event mean of the per-trade P&L** (cents per contract), then the equal-weight mean over events that traded; t = mean / se across those events. Events with no trade are listed separately (they do not enter the mean). Every qualifying hourly frame is a trade, so one rung can trade several hours in a row; the per-event mean keeps that from weighting events by how often they re-trade. 'Claimed edge' is the model's own fair - ask - fee.
- Variants: Model A, Model B x 2c, 4c = 4 combinations, all reported. The sensitivity re-runs all four on one observation per (market, horizon bucket) with the models refitted on the thinned TRAIN. The day-cluster bootstrap is an extra view of the same four variants, not a new variant.

## Sample

Frames read 1627; hourly observations 98441 over 6861 markets and 391 events (candle frames: 88184, recorded: 10257). Events whose rungs disagree on the close time: 0. Series outside the four groups (dropped, frames): none.

| split | group | obs | markets | events | candle obs | hit rate | mean mid | mean spread c |
|---|---|---|---|---|---|---|---|---|
| train | metal | 23918 | 1572 | 68 | 23918 | 0.439 | 0.508 | 3.2 |
| train | crude | 16550 | 1031 | 47 | 16550 | 0.421 | 0.463 | 2.5 |
| train | natgas | 11289 | 803 | 21 | 11289 | 0.442 | 0.399 | 7.5 |
| train | products | 3990 | 464 | 74 | 3990 | 0.444 | 0.456 | 1.9 |
| train | ALL | 55747 | 3870 | 210 | 55747 | 0.435 | 0.469 | 3.8 |
| test | metal | 19114 | 1206 | 57 | 15158 | 0.524 | 0.509 | 2.9 |
| test | crude | 11122 | 683 | 46 | 8198 | 0.489 | 0.489 | 2.9 |
| test | natgas | 9687 | 756 | 22 | 6996 | 0.582 | 0.541 | 5.1 |
| test | products | 2771 | 346 | 56 | 2085 | 0.520 | 0.471 | 2.5 |
| test | ALL | 42694 | 2991 | 181 | 32437 | 0.528 | 0.509 | 3.4 |

- TRAIN: events close 2026-10-29 to 2026-11-30 on 33 distinct UTC days; 210 events, of which 0 have at least one recorded-frame observation (the rest are candle-only); hit rate 0.435 against mean mid 0.469.
- TEST: events close 2026-12-01 to 2026-12-25 on 25 distinct UTC days; 181 events, of which 54 have at least one recorded-frame observation (the rest are candle-only); hit rate 0.528 against mean mid 0.509.

Selection: frames in the 0-24h window that were one-sided or had no usable two-sided quote (dropped; 70102 in all): no ask and result NO: 140; no ask and result YES: 31098; no bid and result NO: 38745; no bid and result YES: 119.
Train events whose settle time is on/after the split: 2 of 210 (the fit uses their results although a live desk would not have had them on 12-01 by a few hours at most; max train settle 2026-12-03 20:00Z).

## Fitted maps (TRAIN)

| model | group | train obs | train events | a | b | h 2-6h | h 6-24h | fit |
|---|---|---|---|---|---|---|---|---|
| A | metal | 23918 | 68 | -0.587 | 0.951 |  |  | ok (5) |
| A | crude | 16550 | 47 | -0.337 | 0.847 |  |  | ok (5) |
| A | natgas | 11289 | 21 | +0.511 | 1.404 |  |  | ok (5) |
| A | products | 3990 | 74 | -0.109 | 1.439 |  |  | ok (6) |
| B | metal | 23918 | 68 | +0.041 | 0.954 | -0.241 | -0.670 | ok (5) |
| B | crude | 16550 | 47 | +0.027 | 0.848 | -0.060 | -0.411 | ok (5) |
| B | natgas | 11289 | 21 | -0.020 | 1.421 | +0.148 | +0.599 | ok (5) |
| B | products | 3990 | 74 | +0.218 | 1.451 | -0.031 | -0.416 | ok (6) |

## Brier: mid vs A vs B

**TEST** (42694 obs, 181 events)

|  | mid | A | B |
|---|---|---|---|
| Brier, pooled over observations | 0.11154 | 0.11748 | 0.11772 |
| Brier, mean of event means | 0.09745 | 0.10395 | 0.10408 |

| difference (negative = first is better) | pooled | event-bootstrap 95% CI | event-weighted | event-bootstrap 95% CI | extra: day-cluster CI of pooled | P(diff<=0), event |
|---|---|---|---|---|---|---|
| A-mid | +0.00594 | [-0.00050, +0.01223] | +0.00651 | [+0.00274, +0.01027] | [-0.00437, +0.01637] | 0.034 |
| B-mid | +0.00618 | [-0.00049, +0.01295] | +0.00664 | [+0.00282, +0.01047] | [-0.00453, +0.01669] | 0.035 |
| B-A | +0.00024 | [-0.00037, +0.00088] | +0.00013 | [-0.00053, +0.00080] | [-0.00053, +0.00112] | 0.230 |

**TRAIN** (55747 obs, 210 events) - in-sample for A and B

|  | mid | A | B |
|---|---|---|---|
| Brier, pooled over observations | 0.12509 | 0.11973 | 0.11937 |
| Brier, mean of event means | 0.09979 | 0.09568 | 0.09536 |

| difference (negative = first is better) | pooled | event-bootstrap 95% CI | event-weighted | event-bootstrap 95% CI | extra: day-cluster CI of pooled | P(diff<=0), event |
|---|---|---|---|---|---|---|
| A-mid | -0.00536 | [-0.01126, +0.00049] | -0.00411 | [-0.00778, -0.00028] | [-0.01094, +0.00058] | 0.965 |
| B-mid | -0.00572 | [-0.01182, +0.00050] | -0.00443 | [-0.00832, -0.00049] | [-0.01194, +0.00064] | 0.964 |
| B-A | -0.00036 | [-0.00091, +0.00017] | -0.00032 | [-0.00065, +0.00003] | [-0.00111, +0.00040] | 0.904 |

**TEST by series group** (pooled Brier; CI = event bootstrap of the difference)

| group | obs | events | mid | A | B | A-mid | B-mid |
|---|---|---|---|---|---|---|---|
| metal | 19114 | 57 | 0.10459 | 0.11572 | 0.11566 | +0.01113 [+0.00045, +0.02101] | +0.01107 [+0.00036, +0.02113] |
| crude | 11122 | 46 | 0.11823 | 0.12167 | 0.12193 | +0.00344 [-0.00433, +0.01084] | +0.00370 [-0.00456, +0.01148] |
| natgas | 9687 | 22 | 0.12588 | 0.12521 | 0.12603 | -0.00067 [-0.01787, +0.01692] | +0.00015 [-0.01888, +0.01974] |
| products | 2771 | 56 | 0.08249 | 0.08575 | 0.08602 | +0.00326 [-0.00031, +0.00736] | +0.00353 [-0.00029, +0.00765] |

## Trade rule, net of taker fee

**TEST**

| model | thr | trades | events traded | events with obs | events with NO trade | net c/contract per event (mean of per-event means) | se | t (event) | 95% CI event bootstrap | extra: 95% CI day bootstrap | mean per trade | claimed edge per trade | win rate | YES/NO trades |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2c | 23991 | 176 | 181 | 5 | -3.20 | 1.73 | -1.84 | [-6.5, +0.2] | [-8.1, +2.3] | -2.14 | +7.13 | 0.44 | 5564/18427 |
| A | 4c | 18502 | 175 | 181 | 6 | -4.54 | 2.14 | -2.12 | [-8.8, -0.4] | [-10.8, +2.0] | -2.24 | +8.36 | 0.44 | 4491/14011 |
| B | 2c | 23938 | 176 | 181 | 5 | -3.08 | 1.71 | -1.81 | [-6.3, +0.2] | [-8.3, +2.3] | -1.90 | +7.36 | 0.45 | 5506/18432 |
| B | 4c | 17589 | 172 | 181 | 9 | -4.01 | 2.21 | -1.82 | [-8.3, +0.2] | [-10.4, +2.9] | -1.83 | +8.95 | 0.45 | 4334/13255 |

**TRAIN** (in-sample: the maps were fitted here)

| model | thr | trades | events traded | events with obs | events with NO trade | net c/contract per event (mean of per-event means) | se | t (event) | 95% CI event bootstrap | extra: 95% CI day bootstrap | mean per trade | claimed edge per trade | win rate | YES/NO trades |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2c | 28627 | 206 | 210 | 4 | +5.04 | 1.78 | +2.84 | [+1.6, +8.5] | [+1.9, +7.9] | +7.27 | +6.82 | 0.51 | 5178/23449 |
| A | 4c | 21611 | 205 | 210 | 5 | +6.16 | 2.11 | +2.92 | [+2.0, +10.2] | [+2.2, +9.8] | +8.73 | +8.09 | 0.52 | 3891/17720 |
| B | 2c | 28517 | 206 | 210 | 4 | +5.62 | 1.78 | +3.16 | [+2.1, +9.2] | [+2.4, +8.6] | +7.59 | +7.07 | 0.52 | 5206/23311 |
| B | 4c | 20486 | 200 | 210 | 10 | +7.71 | 2.17 | +3.55 | [+3.4, +11.9] | [+3.9, +11.4] | +9.35 | +8.70 | 0.54 | 3853/16633 |

## What dominates the TEST result

**Model A, 2c** - TEST event-mean net -3.20c over 176 events, 69 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -0.78 | 24% | 231 | 23 | -2.00 (t -1.18, 176 ev) |
| KXDIESELD 6-24h YES | +0.51 | -16% | 178 | 23 | -4.16 (t -2.25, 176 ev) |
| KXAAAGASD 6-24h NO | -0.42 | 13% | 296 | 24 | -2.94 (t -1.76, 176 ev) |
| KXGOLDW 6-24h NO | -0.38 | 12% | 577 | 4 | -3.28 (t -1.89, 176 ev) |
| KXCOPPERW 6-24h NO | -0.36 | 11% | 479 | 4 | -3.30 (t -1.90, 176 ev) |

- Leave-one-series-out event-mean net ranges -3.75 (without KXNATGASD) to -2.85 (without KXGOLDW) across 21 series.
- By group (contribution c): crude -0.79, metal -1.99, natgas +0.31, products -0.73.
- By price band and side (contribution c): body (10-90) NO -3.42, body (10-90) YES +0.78, tail (mid<=10 or >=90) NO -0.96, tail (mid<=10 or >=90) YES +0.40.
- Largest single-event contributions (c): K:KXAAAGASW-26DEC21 -0.45, K:KXTTFD-23DEC261659 -0.34, K:KXDIESELD-26DEC18 -0.33.

**Model A, 4c** - TEST event-mean net -4.54c over 175 events, 61 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -1.36 | 30% | 132 | 23 | -3.26 (t -1.54, 173 ev) |
| KXCOPPERW 6-24h NO | -0.43 | 9% | 395 | 4 | -4.75 (t -2.20, 175 ev) |
| KXGOLDW 6-24h NO | -0.42 | 9% | 451 | 4 | -4.67 (t -2.17, 175 ev) |
| KXCOPPERD 6-24h NO | -0.40 | 9% | 1966 | 15 | -4.80 (t -2.25, 175 ev) |
| KXAAAGASD 6-24h NO | -0.40 | 9% | 184 | 23 | -4.66 (t -2.18, 174 ev) |

- Leave-one-series-out event-mean net ranges -5.23 (without KXNATGASD) to -4.07 (without KXDIESELD) across 21 series.
- By group (contribution c): crude -0.98, metal -2.33, natgas +0.43, products -1.67.
- By price band and side (contribution c): body (10-90) NO -5.16, body (10-90) YES +1.00, tail (mid<=10 or >=90) NO -0.51, tail (mid<=10 or >=90) YES +0.14.
- Largest single-event contributions (c): K:KXDIESELD-26DEC22 -0.49, K:KXAAAGASW-26DEC21 -0.45, K:KXAAAGASD-26DEC21 -0.43.

**Model B, 2c** - TEST event-mean net -3.08c over 176 events, 61 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -0.73 | 24% | 239 | 23 | -1.95 (t -1.17, 176 ev) |
| KXAAAGASD 6-24h NO | -0.43 | 14% | 309 | 24 | -2.79 (t -1.70, 176 ev) |
| KXDIESELD 6-24h YES | +0.42 | -14% | 166 | 23 | -3.75 (t -2.10, 176 ev) |
| KXGOLDW 6-24h NO | -0.38 | 12% | 618 | 4 | -3.30 (t -1.90, 176 ev) |
| KXCOPPERD 6-24h NO | -0.38 | 12% | 2602 | 15 | -3.31 (t -1.81, 176 ev) |

- Leave-one-series-out event-mean net ranges -3.64 (without KXNATGASD) to -2.74 (without KXGOLDW) across 21 series.
- By group (contribution c): crude -0.84, metal -1.94, natgas +0.33, products -0.63.
- By price band and side (contribution c): body (10-90) NO -3.47, body (10-90) YES +0.92, tail (mid<=10 or >=90) NO -0.94, tail (mid<=10 or >=90) YES +0.41.
- Largest single-event contributions (c): K:KXAAAGASW-26DEC21 -0.45, K:KXWTIW-26DEC1814 -0.40, K:KXDIESELD-26DEC18 -0.33.

**Model B, 4c** - TEST event-mean net -4.01c over 172 events, 40 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -1.43 | 36% | 146 | 23 | -2.48 (t -1.11, 168 ev) |
| KXCOPPERD 6-24h NO | -0.49 | 12% | 2043 | 15 | -3.86 (t -1.65, 157 ev) |
| KXCOPPERW 6-24h NO | -0.47 | 12% | 405 | 4 | -3.63 (t -1.61, 168 ev) |
| KXGOLDW 6-24h NO | -0.46 | 12% | 458 | 4 | -3.64 (t -1.62, 168 ev) |
| KXAAAGASD 6-24h NO | -0.42 | 10% | 211 | 23 | -3.48 (t -1.60, 170 ev) |

- Leave-one-series-out event-mean net ranges -4.71 (without KXNATGASD) to -3.58 (without KXDIESELD) across 21 series.
- By group (contribution c): crude -0.94, metal -2.31, natgas +0.53, products -1.29.
- By price band and side (contribution c): body (10-90) NO -4.89, body (10-90) YES +1.03, tail (mid<=10 or >=90) NO -0.28, tail (mid<=10 or >=90) YES +0.13.
- Largest single-event contributions (c): K:KXAAAGASD-26DEC21 -0.50, K:KXDIESELD-26DEC18 -0.48, K:KXAAAGASW-26DEC21 -0.44.

## Sensitivity: one observation per (market, horizon bucket), models refitted on the thinned TRAIN

| split | group | obs | markets | events | candle obs | hit rate | mean mid | mean spread c |
|---|---|---|---|---|---|---|---|---|
| train | metal | 2580 | 1572 | 68 | 2580 | 0.449 | 0.489 | 5.3 |
| train | crude | 1916 | 1031 | 47 | 1916 | 0.444 | 0.477 | 3.1 |
| train | natgas | 1505 | 803 | 21 | 1505 | 0.476 | 0.439 | 8.1 |
| train | products | 887 | 464 | 74 | 887 | 0.458 | 0.460 | 1.7 |
| train | ALL | 6888 | 3870 | 210 | 6888 | 0.455 | 0.471 | 4.8 |
| test | metal | 2054 | 1206 | 57 | 1582 | 0.533 | 0.516 | 6.4 |
| test | crude | 1251 | 683 | 46 | 915 | 0.480 | 0.483 | 4.8 |
| test | natgas | 1459 | 756 | 22 | 975 | 0.599 | 0.546 | 6.6 |
| test | products | 622 | 346 | 56 | 481 | 0.508 | 0.465 | 1.8 |
| test | ALL | 5386 | 2991 | 181 | 3953 | 0.535 | 0.511 | 5.6 |

| model | group | train obs | train events | a | b | h 2-6h | h 6-24h | fit |
|---|---|---|---|---|---|---|---|---|
| A | metal | 2580 | 68 | -0.484 | 1.126 |  |  | ok (5) |
| A | crude | 1916 | 47 | -0.324 | 0.914 |  |  | ok (5) |
| A | natgas | 1505 | 21 | +0.663 | 1.781 |  |  | ok (6) |
| A | products | 887 | 74 | +0.093 | 1.470 |  |  | ok (6) |
| B | metal | 2580 | 68 | +0.038 | 1.135 | -0.242 | -0.715 | ok (5) |
| B | crude | 1916 | 47 | +0.005 | 0.916 | -0.175 | -0.504 | ok (5) |
| B | natgas | 1505 | 21 | +0.004 | 1.942 | -0.023 | +1.255 | ok (7) |
| B | products | 887 | 74 | +0.237 | 1.491 | +0.155 | -0.318 | ok (6) |

**TEST** (5386 obs, 181 events)

|  | mid | A | B |
|---|---|---|---|
| Brier, pooled over observations | 0.08583 | 0.08767 | 0.08953 |
| Brier, mean of event means | 0.07510 | 0.07818 | 0.07881 |

| difference (negative = first is better) | pooled | event-bootstrap 95% CI | event-weighted | event-bootstrap 95% CI | extra: day-cluster CI of pooled | P(diff<=0), event |
|---|---|---|---|---|---|---|
| A-mid | +0.00184 | [-0.00300, +0.00662] | +0.00308 | [+0.00039, +0.00584] | [-0.00614, +0.00943] | 0.224 |
| B-mid | +0.00370 | [-0.00257, +0.01004] | +0.00371 | [+0.00086, +0.00667] | [-0.00570, +0.01323] | 0.125 |
| B-A | +0.00185 | [-0.00083, +0.00470] | +0.00063 | [-0.00049, +0.00178] | [-0.00113, +0.00546] | 0.091 |

**TRAIN** (6888 obs, 210 events) - in-sample for A and B

|  | mid | A | B |
|---|---|---|---|
| Brier, pooled over observations | 0.08933 | 0.08496 | 0.08309 |
| Brier, mean of event means | 0.07287 | 0.07021 | 0.06941 |

| difference (negative = first is better) | pooled | event-bootstrap 95% CI | event-weighted | event-bootstrap 95% CI | extra: day-cluster CI of pooled | P(diff<=0), event |
|---|---|---|---|---|---|---|
| A-mid | -0.00437 | [-0.00811, -0.00037] | -0.00266 | [-0.00504, -0.00030] | [-0.00751, -0.00087] | 0.985 |
| B-mid | -0.00624 | [-0.01072, -0.00134] | -0.00346 | [-0.00613, -0.00083] | [-0.01012, -0.00196] | 0.992 |
| B-A | -0.00187 | [-0.00351, -0.00027] | -0.00080 | [-0.00165, +0.00001] | [-0.00374, -0.00011] | 0.992 |

**TEST by series group** (pooled Brier; CI = event bootstrap of the difference)

| group | obs | events | mid | A | B | A-mid | B-mid |
|---|---|---|---|---|---|---|---|
| metal | 2054 | 57 | 0.08052 | 0.08571 | 0.08584 | +0.00519 [-0.00056, +0.01086] | +0.00532 [-0.00104, +0.01154] |
| crude | 1251 | 46 | 0.08523 | 0.08780 | 0.08827 | +0.00257 [-0.00243, +0.00730] | +0.00304 [-0.00292, +0.00869] |
| natgas | 1459 | 22 | 0.10473 | 0.10140 | 0.10751 | -0.00333 [-0.01863, +0.01224] | +0.00278 [-0.01852, +0.02440] |
| products | 622 | 56 | 0.06023 | 0.06168 | 0.06205 | +0.00145 [-0.00095, +0.00420] | +0.00181 [-0.00083, +0.00472] |

**TEST**

| model | thr | trades | events traded | events with obs | events with NO trade | net c/contract per event (mean of per-event means) | se | t (event) | 95% CI event bootstrap | extra: 95% CI day bootstrap | mean per trade | claimed edge per trade | win rate | YES/NO trades |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2c | 2132 | 172 | 181 | 9 | -2.02 | 1.92 | -1.05 | [-5.9, +1.7] | [-8.2, +4.4] | +0.15 | +6.98 | 0.65 | 745/1387 |
| A | 4c | 1517 | 168 | 181 | 13 | -1.06 | 2.27 | -0.47 | [-5.6, +3.2] | [-8.0, +6.5] | +0.86 | +8.60 | 0.64 | 630/887 |
| B | 2c | 2042 | 173 | 181 | 8 | -3.28 | 1.89 | -1.73 | [-7.1, +0.3] | [-9.1, +2.5] | -0.40 | +8.46 | 0.65 | 702/1340 |
| B | 4c | 1454 | 162 | 181 | 19 | -2.94 | 2.30 | -1.28 | [-7.4, +1.5] | [-9.9, +4.2] | +1.02 | +10.71 | 0.65 | 577/877 |

**TRAIN** (in-sample: the maps were fitted here)

| model | thr | trades | events traded | events with obs | events with NO trade | net c/contract per event (mean of per-event means) | se | t (event) | 95% CI event bootstrap | extra: 95% CI day bootstrap | mean per trade | claimed edge per trade | win rate | YES/NO trades |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2c | 2580 | 204 | 210 | 6 | +4.26 | 1.61 | +2.65 | [+1.1, +7.4] | [+0.1, +8.2] | +6.32 | +6.26 | 0.68 | 682/1898 |
| A | 4c | 1766 | 203 | 210 | 7 | +5.62 | 1.95 | +2.88 | [+1.7, +9.4] | [+0.7, +10.3] | +7.46 | +7.76 | 0.67 | 547/1219 |
| B | 2c | 2454 | 203 | 210 | 7 | +5.51 | 1.65 | +3.34 | [+2.2, +8.8] | [+1.4, +9.3] | +7.91 | +7.65 | 0.71 | 675/1779 |
| B | 4c | 1660 | 194 | 210 | 16 | +7.05 | 2.14 | +3.29 | [+2.9, +11.2] | [+2.0, +11.7] | +10.29 | +9.91 | 0.72 | 538/1122 |

**Dominance, thinned set**

**Model A, 2c** - TEST event-mean net -2.02c over 172 events, 67 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -0.96 | 48% | 28 | 20 | -0.66 (t -0.36, 171 ev) |
| KXAAAGASD 6-24h NO | -0.58 | 29% | 33 | 20 | -1.41 (t -0.75, 170 ev) |
| KXDIESELD 6-24h YES | +0.58 | -29% | 27 | 21 | -2.65 (t -1.33, 172 ev) |
| KXDIESELD 2-6h YES | +0.34 | -17% | 17 | 16 | -2.16 (t -1.11, 171 ev) |
| KXHORMUZMAX 6-24h NO | -0.28 | 14% | 1 | 1 | -1.75 (t -0.91, 171 ev) |

- Leave-one-series-out event-mean net ranges -2.58 (without KXNATGASD) to -1.52 (without KXCOPPERW) across 20 series.
- By group (contribution c): crude -0.71, metal -0.86, natgas +0.49, products -0.94.
- By price band and side (contribution c): body (10-90) NO -2.71, body (10-90) YES +1.13, tail (mid<=10 or >=90) NO -0.93, tail (mid<=10 or >=90) YES +0.49.
- Largest single-event contributions (c): K:KXAAAGASW-26DEC21 -0.52, K:KXDIESELD-26DEC25 -0.49, K:KXAAAGASD-26DEC21 -0.48.

**Model A, 4c** - TEST event-mean net -1.06c over 168 events, 60 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h YES | +0.81 | -76% | 18 | 17 | -1.68 (t -0.71, 164 ev) |
| KXDIESELD 2-6h YES | +0.51 | -48% | 11 | 11 | -1.30 (t -0.57, 166 ev) |
| KXDIESELD 6-24h NO | -0.50 | 47% | 11 | 11 | -0.32 (t -0.14, 166 ev) |
| KXAAAGASD 0-2h NO | -0.40 | 37% | 4 | 4 | -0.58 (t -0.26, 167 ev) |
| KXAAAGASW 6-24h NO | -0.38 | 36% | 2 | 2 | -0.69 (t -0.31, 166 ev) |

- Leave-one-series-out event-mean net ranges -2.30 (without KXDIESELD) to -0.41 (without KXCOPPERW) across 20 series.
- By group (contribution c): crude -1.63, metal -0.60, natgas +0.80, products +0.36.
- By price band and side (contribution c): body (10-90) NO -3.51, body (10-90) YES +1.90, tail (mid<=10 or >=90) NO +0.09, tail (mid<=10 or >=90) YES +0.46.
- Largest single-event contributions (c): K:KXDIESELD-26DEC25 -0.50, K:KXAAAGASD-26DEC21 -0.49, K:KXAAAGASW-26DEC21 -0.49.

**Model B, 2c** - TEST event-mean net -3.28c over 173 events, 57 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -0.93 | 28% | 33 | 22 | -2.07 (t -1.12, 172 ev) |
| KXAAAGASD 6-24h NO | -0.68 | 21% | 47 | 24 | -2.64 (t -1.43, 171 ev) |
| KXBRENTD 6-24h NO | -0.52 | 16% | 125 | 15 | -2.83 (t -1.42, 170 ev) |
| KXCOPPERD 2-6h NO | -0.37 | 11% | 25 | 15 | -2.67 (t -1.39, 171 ev) |
| KXDIESELD 6-24h YES | +0.37 | -11% | 24 | 20 | -3.73 (t -1.91, 173 ev) |

- Leave-one-series-out event-mean net ranges -3.82 (without KXNATGASD) to -2.87 (without KXAAAGASW) across 21 series.
- By group (contribution c): crude -1.31, metal -1.12, natgas +0.23, products -1.08.
- By price band and side (contribution c): body (10-90) NO -3.52, body (10-90) YES +0.80, tail (mid<=10 or >=90) NO -1.03, tail (mid<=10 or >=90) YES +0.46.
- Largest single-event contributions (c): K:KXAAAGASW-26DEC21 -0.51, K:KXDIESELD-26DEC25 -0.49, K:KXAAAGASD-26DEC21 -0.48.

**Model B, 4c** - TEST event-mean net -2.94c over 162 events, 43 (series x horizon x side) cells.

| top cells by |contribution| | contribution c | share of total | trades | events | event-mean net without this cell |
|---|---|---|---|---|---|
| KXDIESELD 6-24h NO | -1.09 | 37% | 21 | 20 | -1.49 (t -0.66, 160 ev) |
| KXAAAGASD 6-24h NO | -1.03 | 35% | 22 | 19 | -2.44 (t -1.03, 157 ev) |
| KXBRENTD 6-24h NO | -0.47 | 16% | 90 | 14 | -2.70 (t -1.11, 148 ev) |
| KXCOPPERW 6-24h NO | -0.46 | 16% | 20 | 4 | -2.54 (t -1.09, 158 ev) |
| KXDIESELD 2-6h YES | +0.42 | -14% | 13 | 13 | -3.43 (t -1.47, 161 ev) |

- Leave-one-series-out event-mean net ranges -3.51 (without KXCOPPERD) to -2.29 (without KXAAAGASD) across 20 series.
- By group (contribution c): crude -1.53, metal -0.26, natgas +0.31, products -1.46.
- By price band and side (contribution c): body (10-90) NO -3.79, body (10-90) YES +0.91, tail (mid<=10 or >=90) NO -0.44, tail (mid<=10 or >=90) YES +0.39.
- Largest single-event contributions (c): K:KXDIESELD-26DEC25 -0.52, K:KXAAAGASD-26DEC21 -0.51, K:KXAAAGASW-26DEC21 -0.51.


## Why it fails (read from the tables, not tested further)

- Base-rate drift between the splits (hit rate vs mean mid, Sample table): in TRAIN, YES settled less often than the mids implied in metal (0.439 vs 0.508), crude (0.421 vs 0.463) and products (0.444 vs 0.456), and more often in natgas (0.442 vs 0.399); in TEST, YES settled at or above the mid in every group. The maps learned the TRAIN lean (a NO lean in three groups, a YES lean in natgas), so both models trade mostly NO (YES/NO trade counts) and the NO side carries the TEST losses (by-side contributions), while natgas, whose lean was YES, is the only group with a positive contribution. That the drift is the cause is an inference from these tables, not a separate test.
- The loss is broad, not one cell: see the 'Largest drag' and 'Robustness to dropping' lines in the Verdict and the dominance tables.

## Defects and limitations

- **Hourly closing quotes, unknown depth.** 88k of the 98k observations are Kalshi hourly CANDLE closes: the best bid and ask at the end of an hour, no size. A fill at the ask for 100 contracts is assumed, with no depth, latency, queue or slippage. Net figures here are therefore optimistic for a taker: the negative result stands, and a positive one would have needed a depth check before any use.
- **Selection of traded markets and of two-sided quotes (survivorship).** History contains only settled markets that traded (candles exist only for those); markets that never traded or were delisted do not appear. Within them only two-sided quotes count: 70k frames in the window were dropped, and they are lopsided (no ask with result YES, no bid with result NO, counts in the Sample section), so the extreme price region is thin and the logit maps are fitted on a truncated sample. The selection applies to both splits, so by itself it need not explain a TRAIN-to-TEST difference (not tested), but it limits what the maps mean near 0 and 100.
- **Different data mix.** TRAIN is 100% candle observations; TEST is about three quarters candle and one quarter recorded frames (recorded frames are the last frame of each clock hour, not a closing quote).
- **Regime and sample length.** 210 train events and 181 test events, but they close on only 33 and 25 distinct UTC days (Sample section) and events on a common day or underlying are correlated (e.g. WTI vs Brent, daily vs weekly). The day-cluster bootstrap is wider than the event one; the event t-stats are optimistic. One train period and one test period: a single drift episode, not several.
- **Overlapping rungs and frames.** Nested rungs of one close are one bet, hourly frames of one rung are not independent: pooled Brier and the 20k+ trades are not 20k samples. Only the event (and day) clusters count.
- **Train/test boundary.** The split is by the event's earliest close; 2 train events settle after 12-01 (a live desk would not have had them at the cut). The maps use no TEST information.
- **Fit.** Unweighted over observations (heavily traded or long-lived rungs weigh more); a negligible ridge toward the identity; per-group maps with as few as 21 train events (natgas), whose fitted slope is steep (1.4 to 1.9). Fits converged.
- **Fees.** Taker fee of a 100 lot, using each market's fee multiplier; no exit fee because positions are held to settlement; settlement is free.
- **Variants.** Four (A, B x 2c, 4c), all reported; the thinned-sample run, the day-cluster bootstrap and the mean-of-event-means Brier are extra views of the same four variants, labelled as such. No threshold, group or bucket was tuned after seeing a result.
