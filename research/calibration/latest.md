# Calibration and hold-to-settlement edge scan

Generated 2026-12-25 07:27Z. Frames 250 (2026-12-19 23:36Z to 2026-12-25 07:02Z). Settled markets 1253 (1008 observed). Observations 2076, events 121.
Dropped: one_sided_or_missing_quote 1279, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 97% of 948 closed recorded markets have a result.
Multiple comparisons: m = 60 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.34 (Bonferroni, alpha 0.05).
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

## Top 40 of 541 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2-6h | 25-50 | 2 | 2 | 26.2 | 1.00 | +73.75 (+98.33) | 3.5 | +70.58 / +70.58 (+68.20) | -76.80 / -76.80 (-160.00) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 75-90 | 23 | 4 | 82.5 | 1.00 | +17.50 (+40.99) | 3.0 | +15.07 / +15.03 (+46.78) | -20.07 / -20.08 (-34.78) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 25-50 | 7 | 4 | 39.1 | 0.00 | -39.07 (-30.22) | 2.1 | -41.80 / -41.91 (-28.44) | +36.38 / +36.25 (+30.78) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 10-25 | 8 | 4 | 18.2 | 0.00 | -18.19 (-25.62) | 1.9 | -20.20 / -20.20 (-25.06) | +16.26 / +16.26 (+25.72) | insufficient | insufficient ! |
| KXCOPPERD | 2-6h | 10-25 | 3 | 2 | 18.2 | 0.00 | -18.17 (-18.50) | 2.3 | -20.40 / -20.84 (-15.73) | +16.03 / +16.26 (+23.32) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.58 (-25.49) | 2.8 | -5.29 / -5.24 (-16.56) | +2.05 / +2.09 (+21.66) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.60 (-21.89) | 1.5 | -4.65 / -4.77 (-23.80) | +2.65 / +2.71 (+19.44) | insufficient | insufficient ! |
| KXWTI | 6-24h | 75-90 | 7 | 4 | 82.6 | 1.00 | +17.43 (+22.94) | 1.1 | +15.89 / +15.55 (+18.73) | -19.02 / -18.76 (-28.75) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 10-25 | 7 | 4 | 16.4 | 0.00 | -16.43 (-22.90) | 1.1 | -17.98 / -17.68 (-29.32) | +14.93 / +14.55 (+18.44) | insufficient | insufficient ! |
| ALL | 2-6h | 75-90 | 50 | 27 | 83.3 | 1.00 | +16.69 (+20.74) | 3.9 | +13.86 / +13.89 (+16.84) | -19.71 / -19.07 (-20.01) | unproven ! | no edge |
| KXNATGASD | 24-72h | 75-90 | 10 | 4 | 83.6 | 1.00 | +16.40 (+16.35) | 3.2 | +13.92 / +14.32 (+16.81) | -19.03 / -19.89 (-15.86) | insufficient ! | insufficient |
| KXBRENTD | 6-24h | 50-75 | 6 | 4 | 64.2 | 1.00 | +35.75 (+17.28) | 2.5 | +32.94 / +32.57 (+16.21) | -38.60 / -38.23 (-18.37) | insufficient ! | insufficient |
| KXBRENTD | 2-6h | 75-90 | 4 | 4 | 88.2 | 1.00 | +11.75 (+17.76) | 1.5 | +10.31 / +10.31 (+15.46) | -13.27 / -13.27 (-19.50) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 10-25 | 10 | 3 | 20.9 | 0.00 | -20.90 (-16.56) | 3.6 | -23.93 / -25.47 (-18.30) | +18.02 / +19.47 (+14.73) | insufficient | insufficient ! |
| ALL | 6-24h | 90-100 | 208 | 41 | 95.9 | 1.00 | +4.10 (+17.70) | 2.5 | +2.67 / +2.65 (+14.49) | -5.68 / -5.15 (-17.52) | unproven ! | no edge |
| KXGOLDD | 0-2h | 90-100 | 10 | 4 | 96.2 | 1.00 | +3.80 (+16.26) | 1.0 | +3.08 / +3.11 (+14.16) | -4.59 / -4.62 (-18.42) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 10-25 | 22 | 4 | 16.9 | 0.00 | -16.89 (-13.89) | 3.4 | -19.64 / -19.19 (-13.05) | +14.29 / +14.35 (+14.15) | insufficient | insufficient ! |
| KXCOPPERD | 24-72h | 90-100 | 4 | 3 | 93.6 | 1.00 | +6.38 (+9.93) | 3.2 | +4.43 / +4.35 (+14.00) | -8.52 / -8.34 (-8.49) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 75-90 | 35 | 4 | 83.9 | 1.00 | +16.14 (+43.30) | 3.3 | +13.63 / +13.27 (+13.54) | -18.82 / -19.11 (-37.05) | insufficient ! | insufficient |
| KXCOPPERD | 6-24h | 75-90 | 9 | 4 | 83.4 | 1.00 | +16.56 (+12.01) | 1.8 | +14.75 / +15.03 (+11.82) | -18.44 / -18.76 (-12.17) | insufficient ! | insufficient |
| ALL | 2-6h | 90-100 | 166 | 44 | 96.3 | 1.00 | +3.72 (+14.77) | 2.4 | +2.35 / +2.36 (+11.79) | -5.24 / -5.07 (-14.47) | unproven ! | no edge |
| KXGOLDD | 2-6h | 90-100 | 14 | 4 | 96.7 | 1.00 | +3.32 (+11.95) | 1.6 | +2.33 / +2.33 (+11.62) | -4.42 / -4.40 (-10.86) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 90-100 | 73 | 4 | 96.1 | 1.00 | +3.88 (+11.26) | 2.9 | +2.26 / +2.37 (+11.61) | -5.70 / -6.01 (-10.80) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 50-75 | 7 | 4 | 60.9 | 1.00 | +39.14 (+12.17) | 3.4 | +35.82 / +37.12 (+11.25) | -42.52 / -43.80 (-13.13) | insufficient ! | insufficient |
| KXBRENTD | 2-6h | 90-100 | 9 | 4 | 97.3 | 1.00 | +2.67 (+11.19) | 1.8 | +1.65 / +1.71 (+11.00) | -3.80 / -3.87 (-9.71) | insufficient ! | insufficient |
| KXAAAGASCDAZ | 72h+ | 50-75 | 2 | 2 | 54.8 | 1.00 | +45.25 (+20.11) | 79.5 | +5.13 / +5.13 (+10.91) | -85.88 / -85.88 (-18.06) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 0-10 | 20 | 4 | 3.0 | 0.00 | -2.95 (-15.95) | 1.1 | -3.74 / -3.77 (-21.70) | +2.24 / +2.20 (+10.66) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 6 | 4 | 14.2 | 0.00 | -14.17 (-10.36) | 2.3 | -16.24 / -16.42 (-10.46) | +12.21 / +12.33 (+10.28) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 25-50 | 3 | 3 | 41.2 | 1.00 | +58.83 (+10.78) | 1.0 | +56.67 / +56.67 (+10.23) | -60.98 / -60.98 (-11.36) | insufficient ! | insufficient |
| KXSILVERD | 2-6h | 75-90 | 4 | 4 | 81.4 | 1.00 | +18.62 (+10.73) | 1.3 | +16.96 / +16.96 (+9.99) | -20.34 / -20.34 (-11.45) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 10-25 | 5 | 4 | 15.6 | 0.00 | -15.60 (-11.92) | 3.2 | -18.20 / -17.47 (-14.07) | +13.16 / +12.45 (+9.95) | insufficient | insufficient ! |
| KXBRENTD | 6-24h | 75-90 | 6 | 4 | 83.0 | 1.00 | +17.00 (+9.69) | 1.3 | +15.39 / +16.02 (+9.71) | -18.68 / -19.55 (-9.65) | insufficient ! | insufficient |
| KXCOPPERD | 2-6h | 75-90 | 5 | 4 | 84.5 | 1.00 | +15.50 (+11.19) | 2.2 | +13.55 / +12.81 (+9.36) | -17.56 / -17.07 (-12.61) | insufficient ! | insufficient |
| KXCOPPERD | 0-2h | 50-75 | 2 | 2 | 66.5 | 1.00 | +33.50 (+8.38) | 2.0 | +30.97 / +30.97 (+9.07) | -36.07 / -36.07 (-7.84) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 90-100 | 30 | 4 | 96.3 | 1.00 | +3.67 (+12.07) | 1.6 | +2.67 / +2.70 (+8.90) | -4.77 / -4.91 (-13.29) | insufficient ! | insufficient |
| KXNATGASD | 24-72h | 50-75 | 11 | 4 | 59.0 | 1.00 | +41.00 (+9.25) | 2.7 | +38.00 / +37.57 (+8.87) | -44.03 / -42.87 (-9.59) | insufficient ! | insufficient |
| KXSILVERD | 2-6h | 50-75 | 2 | 2 | 58.5 | 1.00 | +41.50 (+10.38) | 2.0 | +38.82 / +38.82 (+8.74) | -44.20 / -44.20 (-12.50) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 75-90 | 4 | 3 | 82.6 | 1.00 | +17.38 (+9.86) | 2.7 | +15.07 / +14.75 (+8.36) | -19.81 / -19.90 (-10.96) | insufficient ! | insufficient |
| KXSILVERD | 2-6h | 90-100 | 14 | 4 | 96.0 | 1.00 | +3.96 (+8.37) | 1.5 | +3.00 / +2.84 (+8.29) | -5.03 / -4.78 (-8.32) | insufficient ! | insufficient |
| KXSILVERD | 0-2h | 25-50 | 2 | 2 | 39.2 | 1.00 | +60.75 (+8.38) | 1.5 | +58.35 / +58.35 (+8.22) | -63.12 / -63.12 (-8.55) | insufficient ! | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 2076 | 121 | 50.8 | 0.54 | +2.88 (+0.23) | 8.6 | -2.14 / -14.91 (-8.44) | -7.87 / -15.17 (-11.97) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 8 | 2 | 32.8 | 0.25 | -7.81 (-9.82) | 58.9 | -38.21 / -40.47 (-4.47) | -21.85 / -23.71 (-3.18) | insufficient | insufficient |
| KXAAAGASCDAL | ALL | ALL | 7 | 2 | 30.4 | 0.29 | -1.86 (-7.18) | 25.1 | -15.01 / -17.83 (-2.71) | -11.27 / -13.86 (-2.29) | insufficient | insufficient |
| KXAAAGASCDAR | ALL | ALL | 4 | 2 | 45.2 | 0.50 | +4.75 (+0.86) | 34.0 | -12.77 / -8.21 (-0.90) | -22.69 / -31.71 (-1.76) | insufficient | insufficient |
| KXAAAGASCDAZ | ALL | ALL | 10 | 2 | 25.6 | 0.20 | -5.60 (-3.29) | 43.0 | -27.66 / -27.66 (-10.94) | -16.15 / -16.15 (-18.83) | insufficient | insufficient |
| KXAAAGASCDCA | ALL | ALL | 10 | 2 | 21.1 | 0.20 | -1.05 (-21.00) | 36.5 | -19.51 / -19.51 (-209.77) | -17.39 / -17.39 (-) | insufficient | insufficient |
| KXAAAGASCDCO | ALL | ALL | 8 | 2 | 29.6 | 0.25 | -4.62 (-3.63) | 47.2 | -29.42 / -31.50 (-3.79) | -19.38 / -20.80 (-3.67) | insufficient | insufficient |
| KXAAAGASCDCT | ALL | ALL | 4 | 2 | 44.1 | 0.50 | +5.87 (+1.27) | 64.2 | -27.18 / -27.18 (-10.06) | -38.60 / -38.60 (-6.17) | insufficient | insufficient |
| KXAAAGASCDDE | ALL | ALL | 10 | 2 | 22.9 | 0.20 | -2.95 (-0.42) | 36.5 | -21.85 / -21.85 (-1.66) | -15.59 / -15.59 (-18.17) | insufficient | insufficient |
| KXAAAGASCDFL | ALL | ALL | 4 | 2 | 44.8 | 0.50 | +5.25 (+1.05) | 77.5 | -34.28 / -34.28 (-3.39) | -44.39 / -44.39 (-93.94) | insufficient | insufficient |
| KXAAAGASCDGA | ALL | ALL | 7 | 2 | 31.7 | 0.29 | -3.14 (+0.13) | 41.7 | -24.56 / -20.07 (-1.91) | -18.23 / -22.76 (-2.15) | insufficient | insufficient |
| KXAAAGASCDHI | ALL | ALL | 9 | 2 | 34.5 | 0.22 | -12.28 (-49.00) | 62.3 | -44.73 / -44.97 (-21.26) | -19.11 / -19.40 (-7.55) | insufficient | insufficient |
| KXAAAGASCDIA | ALL | ALL | 7 | 2 | 37.4 | 0.29 | -8.79 (-3.95) | 64.7 | -42.50 / -42.39 (-53.23) | -23.90 / -24.42 (-6.74) | insufficient | insufficient |
| KXAAAGASCDID | ALL | ALL | 8 | 2 | 31.0 | 0.25 | -6.00 (-3.21) | 50.5 | -32.00 / -32.62 (-13.13) | -19.60 / -21.10 (-3.52) | insufficient | insufficient |
| KXAAAGASCDIL | ALL | ALL | 7 | 2 | 42.2 | 0.29 | -13.64 (-50.23) | 55.6 | -42.20 / -42.92 (-8.54) | -14.70 / -15.48 (-2.83) | insufficient | insufficient |
| KXAAAGASCDIN | ALL | ALL | 9 | 2 | 23.3 | 0.22 | -1.11 (-0.66) | 36.0 | -19.99 / -20.21 (-10.04) | -17.19 / -17.71 (-3.75) | insufficient | insufficient |
| KXAAAGASCDKS | ALL | ALL | 7 | 2 | 30.4 | 0.29 | -1.79 (-0.41) | 45.0 | -24.88 / -26.38 (-7.53) | -21.13 / -24.49 (-3.12) | insufficient | insufficient |
| KXAAAGASCDKY | ALL | ALL | 10 | 2 | 25.4 | 0.20 | -5.40 (-4.15) | 33.0 | -22.56 / -22.56 (-3.86) | -11.47 / -11.47 (-3.51) | insufficient | insufficient |
| KXAAAGASCDLA | ALL | ALL | 6 | 2 | 29.6 | 0.33 | +3.75 (+1.36) | 37.5 | -15.64 / -15.64 (-9.31) | -22.94 / -22.94 (-3.29) | insufficient | insufficient |
| KXAAAGASCDMA | ALL | ALL | 5 | 2 | 37.1 | 0.40 | +2.90 (+0.71) | 59.0 | -27.21 / -26.91 (-17.90) | -32.86 / -34.78 (-3.62) | insufficient | insufficient |
| KXAAAGASCDMD | ALL | ALL | 8 | 2 | 26.1 | 0.25 | -1.12 (-0.46) | 44.2 | -23.86 / -27.92 (-1.72) | -21.26 / -22.61 (-4.18) | insufficient | insufficient |
| KXAAAGASCDME | ALL | ALL | 8 | 2 | 29.7 | 0.25 | -4.69 (-8.27) | 45.9 | -28.43 / -28.64 (-33.65) | -18.60 / -19.07 (-10.18) | insufficient | insufficient |
| KXAAAGASCDMI | ALL | ALL | 8 | 2 | 19.9 | 0.12 | -7.38 (-1.07) | 35.0 | -25.81 / -28.09 (-3.08) | -10.29 / -7.98 (-0.87) | insufficient | insufficient |
| KXAAAGASCDMN | ALL | ALL | 3 | 1 | 38.0 | 0.33 | -4.67 (-) | 34.7 | -22.98 / -22.98 (-) | -13.30 / -13.30 (-) | insufficient | insufficient |
| KXAAAGASCDMO | ALL | ALL | 2 | 1 | 38.2 | 0.50 | +11.75 (-) | 64.5 | -21.39 / -21.39 (-) | -44.38 / -44.38 (-) | insufficient | insufficient |
| KXAAAGASCDMS | ALL | ALL | 2 | 1 | 52.0 | 0.50 | -2.00 (-) | 43.0 | -24.41 / -24.41 (-) | -20.38 / -20.38 (-) | insufficient | insufficient |
| KXAAAGASCDMT | ALL | ALL | 2 | 1 | 50.2 | 0.50 | -0.25 (-) | 89.5 | -45.34 / -45.34 (-) | -44.87 / -44.87 (-) | insufficient | insufficient |
| KXAAAGASCDNC | ALL | ALL | 5 | 1 | 19.5 | 0.20 | +0.50 (-) | 22.6 | -11.26 / -11.26 (-) | -12.19 / -12.19 (-) | insufficient | insufficient |
| KXAAAGASCDND | ALL | ALL | 3 | 1 | 29.0 | 0.33 | +4.33 (-) | 38.0 | -15.51 / -15.51 (-) | -23.86 / -23.86 (-) | insufficient | insufficient |
| KXAAAGASCDNE | ALL | ALL | 5 | 1 | 40.1 | 0.20 | -20.10 (-) | 73.4 | -57.81 / -57.81 (-) | -16.83 / -16.83 (-) | insufficient | insufficient |
| KXAAAGASCDNH | ALL | ALL | 5 | 1 | 25.0 | 0.20 | -5.00 (-) | 34.0 | -22.76 / -22.76 (-) | -12.38 / -12.38 (-) | insufficient | insufficient |
| KXAAAGASCDNJ | ALL | ALL | 2 | 1 | 52.2 | 0.50 | -2.25 (-) | 45.5 | -25.91 / -25.91 (-) | -21.39 / -21.39 (-) | insufficient | insufficient |
| KXAAAGASCDNM | ALL | ALL | 3 | 1 | 45.0 | 0.33 | -11.67 (-) | 50.0 | -37.80 / -37.80 (-) | -13.98 / -13.98 (-) | insufficient | insufficient |
| KXAAAGASCDNV | ALL | ALL | 5 | 1 | 34.4 | 0.20 | -14.40 (-) | 63.2 | -47.25 / -47.25 (-) | -17.39 / -17.39 (-) | insufficient | insufficient |
| KXAAAGASCDNY | ALL | ALL | 3 | 1 | 27.0 | 0.33 | +6.33 (-) | 45.3 | -16.99 / -16.99 (-) | -29.28 / -29.28 (-) | insufficient | insufficient |
| KXAAAGASCDOH | ALL | ALL | 5 | 1 | 26.7 | 0.20 | -6.70 (-) | 46.2 | -30.38 / -30.38 (-) | -16.63 / -16.63 (-) | insufficient | insufficient |
| KXAAAGASCDOK | ALL | ALL | 5 | 1 | 26.1 | 0.20 | -6.10 (-) | 41.4 | -27.41 / -27.41 (-) | -14.92 / -14.92 (-) | insufficient | insufficient |
| KXAAAGASCDOR | ALL | ALL | 5 | 1 | 21.9 | 0.20 | -1.90 (-) | 37.8 | -21.68 / -21.68 (-) | -17.20 / -17.20 (-) | insufficient | insufficient |
| KXAAAGASCDPA | ALL | ALL | 2 | 1 | 48.0 | 0.50 | +2.00 (-) | 43.0 | -20.38 / -20.38 (-) | -24.44 / -24.44 (-) | insufficient | insufficient |
| KXAAAGASCDRI | ALL | ALL | 3 | 1 | 34.0 | 0.33 | -0.67 (-) | 60.0 | -30.94 / -30.94 (-) | -29.60 / -29.60 (-) | insufficient | insufficient |
| KXAAAGASCDSC | ALL | ALL | 5 | 1 | 23.0 | 0.20 | -3.00 (-) | 30.0 | -18.76 / -18.76 (-) | -12.38 / -12.38 (-) | insufficient | insufficient |
| KXAAAGASCDSD | ALL | ALL | 5 | 1 | 28.1 | 0.20 | -8.10 (-) | 45.8 | -31.75 / -31.75 (-) | -15.10 / -15.10 (-) | insufficient | insufficient |
| KXAAAGASCDTN | ALL | ALL | 3 | 1 | 37.2 | 0.33 | -3.83 (-) | 50.3 | -30.17 / -30.17 (-) | -21.92 / -21.92 (-) | insufficient | insufficient |
| KXAAAGASCDTX | ALL | ALL | 5 | 1 | 26.3 | 0.20 | -6.30 (-) | 35.8 | -24.95 / -24.95 (-) | -12.00 / -12.00 (-) | insufficient | insufficient |
| KXAAAGASCDUT | ALL | ALL | 2 | 1 | 52.2 | 0.50 | -2.25 (-) | 52.5 | -29.39 / -29.39 (-) | -24.91 / -24.91 (-) | insufficient | insufficient |
| KXAAAGASCDVA | ALL | ALL | 2 | 1 | 47.2 | 0.50 | +2.75 (-) | 42.5 | -19.36 / -19.36 (-) | -24.91 / -24.91 (-) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 54 | 5 | 41.1 | 0.46 | +5.20 (+0.84) | 1.4 | +4.09 / +7.62 (+0.74) | -6.29 / -9.60 (-0.93) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 9 | 1 | 28.9 | 0.67 | +37.72 (-) | 1.4 | +36.57 / +36.57 (-) | -38.83 / -38.83 (-) | insufficient ! | insufficient |
| KXBRENTD | ALL | ALL | 151 | 4 | 49.3 | 0.56 | +6.28 (+0.53) | 1.9 | +4.57 / +3.44 (+0.35) | -7.99 / -6.82 (-0.70) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 142 | 4 | 58.2 | 0.67 | +8.70 (+1.70) | 2.4 | +6.76 / +6.66 (+1.31) | -10.67 / -10.56 (-2.11) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 55 | 5 | 45.2 | 0.49 | +3.94 (+0.91) | 2.5 | +2.27 / +2.31 (+0.56) | -5.60 / -5.41 (-1.23) | insufficient | insufficient |
| KXDIESELW | ALL | ALL | 6 | 1 | 58.8 | 0.67 | +7.92 (-) | 3.2 | +5.86 / +5.86 (-) | -10.10 / -10.10 (-) | insufficient ! | insufficient |
| KXEIACRUDEW | ALL | ALL | 45 | 1 | 54.6 | 0.62 | +7.62 (-) | 23.5 | -5.05 / -5.05 (-) | -20.27 / -20.27 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 219 | 4 | 50.0 | 0.52 | +1.55 (+0.54) | 1.7 | +0.07 / +0.62 (+0.16) | -3.04 / -3.58 (-0.93) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 45 | 1 | 51.1 | 0.51 | -0.00 (-) | 1.8 | -1.70 / -1.70 (-) | -1.70 / -1.70 (-) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 24 | 1 | 17.3 | 0.17 | -0.60 (-) | 8.1 | -5.43 / -5.43 (-) | -4.07 / -4.07 (-) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 31 | 1 | 48.7 | 0.48 | -0.35 (-) | 8.5 | -5.56 / -5.56 (-) | -4.79 / -4.79 (-) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 55 | 1 | 59.0 | 0.67 | +8.32 (-) | 13.4 | +0.91 / +0.91 (-) | -15.82 / -15.82 (-) | insufficient ! | insufficient |
| KXHORMUZZERO | ALL | ALL | 2 | 1 | 3.2 | 0.00 | -3.25 (-) | 4.5 | -5.87 / -5.87 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 476 | 4 | 66.7 | 0.68 | +1.33 (+0.29) | 3.1 | -1.09 / -1.10 (-0.24) | -3.83 / -3.83 (-0.81) | insufficient | insufficient |
| KXNATGASW | ALL | ALL | 35 | 1 | 36.6 | 0.40 | +3.36 (-) | 3.5 | +0.83 / +0.83 (-) | -5.84 / -5.84 (-) | insufficient ! | insufficient |
| KXSILVERD | ALL | ALL | 188 | 4 | 49.9 | 0.56 | +6.52 (+0.95) | 1.8 | +4.95 / +4.68 (+0.72) | -8.08 / -7.80 (-1.18) | insufficient | insufficient |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 19 | 1 | 51.0 | 0.58 | +6.87 (-) | 1.4 | +5.47 / +5.47 (-) | -8.26 / -8.26 (-) | insufficient ! | insufficient |
| KXSPRLVL | ALL | ALL | 3 | 1 | 41.5 | 0.33 | -8.17 (-) | 38.3 | -28.62 / -28.62 (-) | -11.80 / -11.80 (-) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 22 | 4 | 47.4 | 0.45 | -1.91 (+0.34) | 6.9 | -6.24 / +0.02 (+0.00) | -2.39 / -8.68 (-0.67) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 155 | 4 | 47.8 | 0.51 | +3.13 (+0.18) | 2.2 | +1.32 / -0.58 (-0.08) | -4.94 / -3.05 (-0.43) | insufficient | insufficient |
| KXWTIW | ALL | ALL | 32 | 1 | 14.0 | 0.16 | +1.59 (-) | 2.2 | -0.17 / -0.17 (-) | -3.24 / -3.24 (-) | insufficient | insufficient |
