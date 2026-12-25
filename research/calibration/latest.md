# Calibration and hold-to-settlement edge scan

Generated 2026-12-25 06:55Z. Frames 249 (2026-12-19 23:36Z to 2026-12-25 06:32Z). Settled markets 78 (77 observed). Observations 210, events 18.
Dropped: one_sided_or_missing_quote 75, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 8% of 948 closed recorded markets have a result. BELOW 80%: THE SAMPLE IS SELECTED (results exist mostly for markets bots held), so no cell is a candidate; wait for the engine's outcome backfill.
Multiple comparisons: m = 12 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 2.87 (Bonferroni, alpha 0.05).
Money is in cents per contract, net of the taker entry fee on a 100 lot; no exit fee.

## Caveats

- Errors are clustered by event: nested ladder rungs of one event are ONE bet, not many.
- Events that share a day or an underlying (daily vs weekly, WTI vs Brent) are still correlated, so t-stats are optimistic.
- Binary payouts are skewed: a cell where no event has lost yet (or none has won) can show a huge t-stat from a handful of events. A side with no losing event ('!') is 'unproven', never 'candidate'.
- Buckets with no two-sided quote are dropped, and they are the most lopsided markets (no ask on rungs that resolved YES, no bid on rungs that resolved NO): the extreme price cells are a selected sample.
- The critical value is a normal one; with few events a Student-t value would be stricter.
- Only markets listed in settled.json are measured. If that list is not the whole recorded universe, the sample is selected and the cells are not representative.
- Fills are assumed at the recorded best ask for 100 contracts: no depth, latency or slippage.
- A candidate is a lead to test out of sample, not a proven edge.

## Top 40 of 124 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | 6-24h | 75-90 | 3 | 2 | 86.3 | 1.00 | +13.67 (+109.00) | 1.3 | +12.21 / +12.21 (+2441.00) | -15.19 / -15.11 (-58.67) | insufficient ! | insufficient |
| ALL | 6-24h | 50-75 | 7 | 5 | 61.1 | 1.00 | +38.93 (+48.54) | 2.7 | +35.96 / +35.29 (+35.31) | -41.94 / -41.66 (-63.71) | insufficient ! | insufficient |
| KXBRENTD | 6-24h | 25-50 | 2 | 2 | 31.2 | 1.00 | +68.75 (+39.29) | 1.5 | +66.47 / +66.47 (+32.35) | -70.99 / -70.99 (-48.62) | insufficient ! | insufficient |
| ALL | 72h+ | 75-90 | 3 | 2 | 80.5 | 1.00 | +19.50 (+12.67) | 8.3 | +14.42 / +14.58 (+30.68) | -24.90 / -23.70 (-6.55) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 50-75 | 2 | 2 | 73.0 | 1.00 | +27.00 (+18.00) | 1.0 | +25.13 / +25.13 (+17.33) | -28.90 / -28.90 (-18.65) | insufficient ! | insufficient |
| ALL | 24-72h | 50-75 | 13 | 8 | 62.5 | 1.00 | +37.50 (+13.84) | 3.6 | +34.12 / +33.39 (+13.01) | -40.94 / -40.18 (-14.70) | insufficient ! | insufficient |
| KXCOPPERD | 2-6h | 75-90 | 2 | 2 | 85.2 | 1.00 | +14.75 (+11.80) | 3.5 | +12.21 / +12.21 (+12.92) | -17.47 / -17.47 (-11.13) | insufficient ! | insufficient |
| KXAAAGASD | 2-6h | 90-100 | 4 | 3 | 97.8 | 1.00 | +2.25 (+14.00) | 1.0 | +1.63 / +1.71 (+11.00) | -2.94 / -3.03 (-17.00) | insufficient ! | insufficient |
| ALL | 2-6h | 50-75 | 6 | 6 | 62.7 | 1.00 | +37.33 (+10.53) | 2.0 | +34.75 / +34.75 (+10.49) | -39.94 / -39.94 (-10.52) | insufficient ! | insufficient |
| KXCOPPERD | 2-6h | 50-75 | 2 | 2 | 56.5 | 1.00 | +43.50 (+9.67) | 4.0 | +39.81 / +39.81 (+8.95) | -47.22 / -47.22 (-10.44) | insufficient ! | insufficient |
| ALL | 2-6h | 10-25 | 2 | 2 | 14.0 | 0.00 | -14.00 (-5.60) | 5.0 | -17.46 / -17.46 (-4.77) | +10.78 / +10.78 (+7.62) | insufficient | insufficient ! |
| KXAAAGASD | 2-6h | 10-25 | 2 | 2 | 14.0 | 0.00 | -14.00 (-5.60) | 5.0 | -17.46 / -17.46 (-4.77) | +10.78 / +10.78 (+7.62) | insufficient | insufficient ! |
| ALL | 2-6h | 75-90 | 4 | 4 | 84.0 | 1.00 | +16.00 (+5.93) | 4.5 | +12.92 / +12.92 (+7.04) | -19.27 / -19.27 (-5.33) | insufficient ! | insufficient |
| KXBRENTD | 24-72h | 50-75 | 3 | 2 | 59.8 | 1.00 | +40.17 (+7.17) | 3.7 | +36.70 / +38.59 (+6.80) | -43.68 / -45.70 (-7.55) | insufficient ! | insufficient |
| ALL | 2-6h | 90-100 | 21 | 13 | 97.0 | 1.00 | +2.98 (+9.82) | 2.0 | +1.86 / +1.74 (+6.61) | -4.22 / -4.23 (-8.79) | unproven ! | no edge |
| ALL | 2-6h | 0-10 | 14 | 10 | 3.3 | 0.00 | -3.32 (-7.73) | 1.5 | -4.35 / -4.41 (-8.59) | +2.39 / +2.55 (+6.53) | no edge | unproven ! |
| ALL | 6-24h | 90-100 | 23 | 12 | 95.7 | 1.00 | +4.28 (+7.32) | 1.6 | +3.24 / +3.52 (+6.38) | -5.42 / -5.86 (-7.69) | unproven ! | no edge |
| ALL | 0-2h | 90-100 | 18 | 14 | 96.8 | 1.00 | +3.22 (+8.45) | 1.6 | +2.28 / +2.17 (+5.78) | -4.27 / -4.13 (-11.15) | unproven ! | no edge |
| ALL | 72h+ | 50-75 | 3 | 2 | 62.3 | 1.00 | +37.67 (+151.00) | 18.0 | +27.25 / +29.03 (+5.43) | -48.37 / -46.69 (-9.31) | insufficient ! | insufficient |
| ALL | 0-2h | 0-10 | 11 | 8 | 3.4 | 0.00 | -3.36 (-5.88) | 1.5 | -4.37 / -4.34 (-6.20) | +2.46 / +2.33 (+5.28) | insufficient | insufficient ! |
| ALL | 0-2h | 75-90 | 2 | 2 | 83.2 | 1.00 | +16.75 (+9.57) | 3.5 | +14.11 / +14.11 (+4.95) | -19.56 / -19.56 (-37.62) | insufficient ! | insufficient |
| KXDIESELD | 0-2h | 0-10 | 5 | 4 | 2.9 | 0.00 | -2.90 (-6.35) | 1.4 | -3.85 / -3.74 (-7.02) | +2.05 / +1.86 (+4.89) | insufficient | insufficient ! |
| KXGOLDD | 0-2h | 90-100 | 2 | 2 | 95.5 | 1.00 | +4.50 (+4.50) | 1.0 | +3.73 / +3.73 (+3.98) | -5.34 / -5.34 (-5.01) | insufficient ! | insufficient |
| KXDIESELD | 2-6h | 0-10 | 5 | 4 | 3.2 | 0.00 | -3.20 (-4.91) | 1.6 | -4.27 / -4.27 (-5.67) | +2.23 / +2.33 (+3.86) | insufficient | insufficient ! |
| KXWTI | 24-72h | 50-75 | 3 | 2 | 63.0 | 1.00 | +37.00 (+4.15) | 4.0 | +33.47 / +30.78 (+3.82) | -40.60 / -37.81 (-4.51) | insufficient ! | insufficient |
| KXDIESELD | 6-24h | 90-100 | 6 | 4 | 95.4 | 1.00 | +4.58 (+4.20) | 1.2 | +3.73 / +3.73 (+3.70) | -5.51 / -5.42 (-4.70) | insufficient ! | insufficient |
| KXDIESELD | 0-2h | 90-100 | 4 | 4 | 97.5 | 1.00 | +2.50 (+4.63) | 1.5 | +1.63 / +1.63 (+3.66) | -3.47 / -3.47 (-5.18) | insufficient ! | insufficient |
| KXCOPPERD | 0-2h | 90-100 | 5 | 2 | 96.9 | 1.00 | +3.10 (+5.92) | 1.8 | +2.05 / +2.17 (+3.49) | -4.27 / -4.36 (-9.86) | insufficient ! | insufficient |
| KXAAAGASD | 2-6h | 0-10 | 4 | 3 | 2.5 | 0.00 | -2.50 (-4.33) | 1.0 | -3.21 / -3.21 (-5.21) | +1.86 / +1.86 (+3.46) | insufficient | insufficient ! |
| KXAAAGASD | 0-2h | 0-10 | 5 | 3 | 3.2 | 0.00 | -3.20 (-3.94) | 1.2 | -4.06 / -3.74 (-4.60) | +2.42 / +2.18 (+3.21) | insufficient | insufficient ! |
| KXAAAGASD | 6-24h | 90-100 | 3 | 2 | 96.8 | 1.00 | +3.17 (+3.50) | 1.0 | +2.48 / +2.80 (+2.99) | -3.92 / -4.27 (-4.00) | insufficient ! | insufficient |
| KXAAAGASD | 0-2h | 90-100 | 4 | 3 | 95.8 | 1.00 | +4.25 (+3.19) | 1.0 | +3.50 / +3.11 (+2.77) | -5.06 / -4.62 (-3.62) | insufficient ! | insufficient |
| KXDIESELD | 2-6h | 90-100 | 5 | 4 | 96.3 | 1.00 | +3.70 (+4.09) | 2.2 | +2.43 / +1.98 (+2.56) | -5.12 / -4.93 (-3.45) | insufficient ! | insufficient |
| ALL | 6-24h | 25-50 | 9 | 8 | 33.4 | 0.78 | +44.39 (+2.48) | 2.6 | +41.55 / +39.51 (+2.34) | -47.17 / -45.05 (-2.62) | insufficient | insufficient |
| KXAAAGASD | 6-24h | 0-10 | 4 | 2 | 2.2 | 0.00 | -2.25 (-3.00) | 1.0 | -2.94 / -2.94 (-3.68) | +1.63 / +1.63 (+2.33) | insufficient | insufficient ! |
| ALL | 24-72h | 90-100 | 4 | 2 | 95.5 | 1.00 | +4.50 (+2.19) | 2.5 | +3.03 / +4.51 (+1.52) | -6.13 / -7.28 (-3.17) | insufficient ! | insufficient |
| ALL | 24-72h | 25-50 | 7 | 5 | 31.9 | 0.71 | +39.57 (+1.19) | 2.3 | +36.92 / +23.73 (+1.07) | -42.17 / -29.42 (-1.31) | insufficient | insufficient |
| ALL | 24-72h | 10-25 | 6 | 4 | 18.2 | 0.50 | +31.83 (+1.03) | 1.7 | +29.93 / +28.76 (+0.96) | -33.66 / -32.91 (-1.10) | insufficient | insufficient |
| ALL | 6-24h | 10-25 | 10 | 10 | 15.4 | 0.30 | +14.60 (+0.98) | 3.6 | +11.82 / +11.82 (+0.80) | -17.22 / -17.22 (-1.13) | no edge | no edge |
| KXDIESELD | 6-24h | 0-10 | 7 | 3 | 3.1 | 0.14 | +11.14 (+0.81) | 1.4 | +10.17 / +12.75 (+0.75) | -12.02 / -14.60 (-0.86) | insufficient | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 210 | 18 | 58.0 | 0.71 | +12.92 (+3.64) | 2.6 | +10.87 / +10.30 (+3.08) | -15.00 / -14.43 (-4.18) | unproven | no edge |
| KXAAAGASD | ALL | ALL | 36 | 3 | 41.5 | 0.42 | +0.17 (-0.14) | 1.6 | -1.14 / -2.58 (-0.29) | -1.44 / +0.00 (+0.00) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 42 | 2 | 54.9 | 0.76 | +21.31 (+1.36) | 1.8 | +19.58 / +15.39 (+1.23) | -23.06 / -18.86 (-1.50) | insufficient ! | insufficient |
| KXBRENTW | ALL | ALL | 16 | 1 | 66.9 | 0.62 | -4.41 (-) | 3.2 | -6.66 / -6.66 (-) | +2.05 / +2.05 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 27 | 2 | 72.3 | 1.00 | +27.67 (+4.67) | 2.8 | +25.20 / +25.86 (+4.31) | -30.21 / -30.89 (-5.05) | insufficient ! | insufficient |
| KXCOPPERW | ALL | ALL | 15 | 1 | 83.6 | 1.00 | +16.43 (-) | 6.3 | +12.56 / +12.56 (-) | -20.49 / -20.49 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 43 | 4 | 46.2 | 0.51 | +4.94 (+0.77) | 2.9 | +3.01 / +2.66 (+0.46) | -6.86 / -6.49 (-1.07) | insufficient | insufficient |
| KXDIESELW | ALL | ALL | 4 | 1 | 87.1 | 1.00 | +12.88 (-) | 4.3 | +10.13 / +10.13 (-) | -15.84 / -15.84 (-) | insufficient ! | insufficient |
| KXGOLDD | ALL | ALL | 12 | 2 | 72.3 | 1.00 | +27.67 (+12.30) | 1.8 | +25.74 / +26.59 (+10.47) | -29.64 / -30.32 (-14.77) | insufficient ! | insufficient |
| KXWTI | ALL | ALL | 15 | 2 | 60.5 | 0.80 | +19.53 (+6.34) | 2.4 | +17.37 / +15.42 (+5.79) | -21.73 / -19.67 (-6.97) | insufficient ! | insufficient |
