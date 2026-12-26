# Calibration and hold-to-settlement edge scan

Generated 2026-12-26 00:09Z. Frames 283 [0 from the permanent panel] (2026-12-19 23:36Z to 2026-12-25 23:53Z). Settled markets 2290 (1879 observed). Observations 2957, events 327.
Dropped: one_sided_or_missing_quote 1474, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 948 closed recorded markets have a result.
Multiple comparisons: m = 62 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.35 (Bonferroni, alpha 0.05).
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

## Top 40 of 628 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2-6h | 25-50 | 2 | 2 | 26.2 | 1.00 | +73.75 (+98.33) | 3.5 | +70.58 / +70.58 (+68.20) | -76.80 / -76.80 (-160.00) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 75-90 | 23 | 4 | 82.5 | 1.00 | +17.50 (+40.99) | 3.0 | +15.07 / +15.03 (+46.78) | -20.07 / -20.08 (-34.78) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 25-50 | 7 | 4 | 39.1 | 0.00 | -39.07 (-30.22) | 2.1 | -41.80 / -41.91 (-28.44) | +36.38 / +36.25 (+30.78) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 5 | 5 | 61.2 | 1.00 | +38.80 (+14.22) | 67.2 | +4.85 / +4.85 (+25.79) | -73.72 / -73.72 (-14.22) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 10-25 | 8 | 4 | 18.2 | 0.00 | -18.19 (-25.62) | 1.9 | -20.20 / -20.20 (-25.06) | +16.26 / +16.26 (+25.72) | insufficient | insufficient ! |
| KXCOPPERD | 2-6h | 10-25 | 3 | 2 | 18.2 | 0.00 | -18.17 (-18.50) | 2.3 | -20.40 / -20.84 (-15.73) | +16.03 / +16.26 (+23.32) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.58 (-25.49) | 2.8 | -5.29 / -5.24 (-16.56) | +2.05 / +2.09 (+21.66) | insufficient | insufficient ! |
| KXAAAGASCDOK | 72h+ | 0-10 | 13 | 5 | 2.7 | 0.00 | -2.65 (-6.09) | 3.2 | -4.52 / -4.24 (-4.93) | +1.00 / +0.98 (+21.00) | insufficient | insufficient ! |
| KXAAAGASCDMS | 72h+ | 50-75 | 4 | 4 | 57.1 | 1.00 | +42.88 (+11.34) | 75.2 | +4.90 / +4.90 (+20.83) | -81.49 / -81.49 (-11.47) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.60 (-21.89) | 1.5 | -4.65 / -4.77 (-23.80) | +2.65 / +2.71 (+19.44) | insufficient | insufficient ! |
| KXWTI | 6-24h | 75-90 | 7 | 4 | 82.6 | 1.00 | +17.43 (+22.94) | 1.1 | +15.89 / +15.55 (+18.73) | -19.02 / -18.76 (-28.75) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 10-25 | 7 | 4 | 16.4 | 0.00 | -16.43 (-22.90) | 1.1 | -17.98 / -17.68 (-29.32) | +14.93 / +14.55 (+18.44) | insufficient | insufficient ! |
| ALL | 2-6h | 75-90 | 50 | 27 | 83.3 | 1.00 | +16.69 (+20.74) | 3.9 | +13.86 / +13.89 (+16.84) | -19.71 / -19.07 (-20.01) | unproven ! | no edge |
| KXNATGASD | 24-72h | 75-90 | 10 | 4 | 83.6 | 1.00 | +16.40 (+16.35) | 3.2 | +13.92 / +14.32 (+16.81) | -19.03 / -19.89 (-15.86) | insufficient ! | insufficient |
| KXBRENTD | 6-24h | 50-75 | 6 | 4 | 64.2 | 1.00 | +35.75 (+17.28) | 2.5 | +32.94 / +32.57 (+16.21) | -38.60 / -38.23 (-18.37) | insufficient ! | insufficient |
| KXAAAGASCDNC | 72h+ | 0-10 | 13 | 5 | 3.2 | 0.00 | -3.15 (-6.86) | 4.2 | -5.58 / -5.69 (-5.99) | +1.00 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXAAAGASCDNJ | 72h+ | 0-10 | 8 | 5 | 3.0 | 0.00 | -3.00 (-7.46) | 3.8 | -5.20 / -5.09 (-6.06) | +1.05 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXBRENTD | 2-6h | 75-90 | 4 | 4 | 88.2 | 1.00 | +11.75 (+17.76) | 1.5 | +10.31 / +10.31 (+15.46) | -13.27 / -13.27 (-19.50) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 10-25 | 10 | 3 | 20.9 | 0.00 | -20.90 (-16.56) | 3.6 | -23.93 / -25.47 (-18.30) | +18.02 / +19.47 (+14.73) | insufficient | insufficient ! |
| KXGOLDD | 0-2h | 90-100 | 10 | 4 | 96.2 | 1.00 | +3.80 (+16.26) | 1.0 | +3.08 / +3.11 (+14.16) | -4.59 / -4.62 (-18.42) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 10-25 | 22 | 4 | 16.9 | 0.00 | -16.89 (-13.89) | 3.4 | -19.64 / -19.19 (-13.05) | +14.29 / +14.35 (+14.15) | insufficient | insufficient ! |
| ALL | 6-24h | 90-100 | 211 | 43 | 95.9 | 1.00 | +4.06 (+16.94) | 2.4 | +2.65 / +2.57 (+14.04) | -5.63 / -5.01 (-16.89) | unproven ! | no edge |
| KXCOPPERD | 24-72h | 90-100 | 4 | 3 | 93.6 | 1.00 | +6.38 (+9.93) | 3.2 | +4.43 / +4.35 (+14.00) | -8.52 / -8.34 (-8.49) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 75-90 | 35 | 4 | 83.9 | 1.00 | +16.14 (+43.30) | 3.3 | +13.63 / +13.27 (+13.54) | -18.82 / -19.11 (-37.05) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDMT | 72h+ | 0-10 | 9 | 4 | 3.3 | 0.00 | -3.33 (-3.74) | 4.4 | -5.91 / -6.30 (-3.18) | +1.03 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 11 | 4 | 3.5 | 0.00 | -3.45 (-5.12) | 4.7 | -6.20 / -6.06 (-4.14) | +1.01 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 75-90 | 9 | 4 | 83.4 | 1.00 | +16.56 (+12.01) | 1.8 | +14.75 / +15.03 (+11.82) | -18.44 / -18.76 (-12.17) | insufficient ! | insufficient |
| ALL | 2-6h | 90-100 | 167 | 45 | 96.3 | 1.00 | +3.70 (+14.63) | 2.4 | +2.34 / +2.33 (+11.74) | -5.22 / -5.00 (-14.35) | unproven ! | no edge |
| KXGOLDD | 2-6h | 90-100 | 14 | 4 | 96.7 | 1.00 | +3.32 (+11.95) | 1.6 | +2.33 / +2.33 (+11.62) | -4.42 / -4.40 (-10.86) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 90-100 | 73 | 4 | 96.1 | 1.00 | +3.88 (+11.26) | 2.9 | +2.26 / +2.37 (+11.61) | -5.70 / -6.01 (-10.80) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 50-75 | 7 | 4 | 60.9 | 1.00 | +39.14 (+12.17) | 3.4 | +35.82 / +37.12 (+11.25) | -42.52 / -43.80 (-13.13) | insufficient ! | insufficient |
| KXAAAGASCDKS | 72h+ | 0-10 | 11 | 5 | 3.1 | 0.00 | -3.09 (-5.12) | 4.0 | -5.43 / -5.44 (-4.56) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXBRENTD | 2-6h | 90-100 | 9 | 4 | 97.3 | 1.00 | +2.67 (+11.19) | 1.8 | +1.65 / +1.71 (+11.00) | -3.80 / -3.87 (-9.71) | insufficient ! | insufficient |
| KXAAAGASCDMI | 72h+ | 25-50 | 4 | 3 | 29.0 | 0.00 | -29.00 (-15.94) | 54.5 | -57.96 / -57.05 (-15.63) | +1.63 / +1.71 (+11.00) | insufficient | insufficient ! |
| KXGOLDD | 2-6h | 0-10 | 20 | 4 | 3.0 | 0.00 | -2.95 (-15.95) | 1.1 | -3.74 / -3.77 (-21.70) | +2.24 / +2.20 (+10.66) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 6 | 4 | 14.2 | 0.00 | -14.17 (-10.36) | 2.3 | -16.24 / -16.42 (-10.46) | +12.21 / +12.33 (+10.28) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 25-50 | 3 | 3 | 41.2 | 1.00 | +58.83 (+10.78) | 1.0 | +56.67 / +56.67 (+10.23) | -60.98 / -60.98 (-11.36) | insufficient ! | insufficient |
| KXAAAGASCDND | 72h+ | 0-10 | 5 | 3 | 4.0 | 0.00 | -4.00 (-3.81) | 5.6 | -7.24 / -7.10 (-3.30) | +1.12 / +1.03 (+10.00) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 75-90 | 4 | 4 | 81.4 | 1.00 | +18.62 (+10.73) | 1.3 | +16.96 / +16.96 (+9.99) | -20.34 / -20.34 (-11.45) | insufficient ! | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 2957 | 327 | 44.6 | 0.45 | +0.37 (-6.55) | 16.0 | -8.37 / -20.50 (-21.72) | -9.00 / -13.85 (-22.99) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 28 | 6 | 26.2 | 0.21 | -4.75 (-2.12) | 45.3 | -28.50 / -29.90 (-4.89) | -18.13 / -18.99 (-7.62) | insufficient | insufficient |
| KXAAAGASCDAL | ALL | ALL | 21 | 6 | 32.6 | 0.29 | -4.05 (-1.54) | 33.6 | -21.52 / -20.27 (-3.88) | -13.25 / -14.14 (-5.36) | insufficient | insufficient |
| KXAAAGASCDAR | ALL | ALL | 24 | 6 | 27.2 | 0.25 | -2.21 (+0.27) | 24.3 | -15.09 / -13.11 (-2.82) | -10.55 / -15.99 (-2.23) | insufficient | insufficient |
| KXAAAGASCDAZ | ALL | ALL | 29 | 6 | 30.1 | 0.21 | -9.45 (-5.29) | 42.3 | -31.37 / -31.93 (-7.01) | -12.05 / -12.17 (-5.23) | insufficient | insufficient |
| KXAAAGASCDCA | ALL | ALL | 28 | 6 | 26.5 | 0.21 | -5.07 (-2.22) | 32.9 | -22.01 / -20.89 (-5.36) | -11.71 / -11.44 (-5.93) | insufficient | insufficient |
| KXAAAGASCDCO | ALL | ALL | 26 | 6 | 27.4 | 0.23 | -4.31 (-2.61) | 33.8 | -21.94 / -22.59 (-3.70) | -12.97 / -13.89 (-3.93) | insufficient | insufficient |
| KXAAAGASCDCT | ALL | ALL | 17 | 6 | 40.4 | 0.35 | -5.12 (-0.62) | 52.7 | -32.30 / -31.71 (-7.82) | -21.84 / -26.89 (-4.70) | insufficient | insufficient |
| KXAAAGASCDDE | ALL | ALL | 29 | 6 | 25.9 | 0.21 | -5.22 (-2.55) | 34.9 | -23.43 / -23.26 (-5.68) | -12.64 / -12.60 (-5.98) | insufficient | insufficient |
| KXAAAGASCDFL | ALL | ALL | 24 | 6 | 29.4 | 0.25 | -4.40 (-0.72) | 41.2 | -25.77 / -27.47 (-3.96) | -16.55 / -22.11 (-3.03) | insufficient | insufficient |
| KXAAAGASCDGA | ALL | ALL | 24 | 6 | 30.5 | 0.25 | -5.50 (-0.89) | 39.2 | -25.70 / -25.91 (-4.54) | -14.56 / -19.51 (-2.99) | insufficient | insufficient |
| KXAAAGASCDHI | ALL | ALL | 29 | 6 | 32.6 | 0.21 | -11.86 (-5.98) | 52.6 | -39.10 / -39.36 (-10.11) | -14.75 / -14.99 (-7.18) | insufficient | insufficient |
| KXAAAGASCDIA | ALL | ALL | 24 | 6 | 33.2 | 0.25 | -8.21 (-4.41) | 46.1 | -32.16 / -34.55 (-5.61) | -15.26 / -16.59 (-5.10) | insufficient | insufficient |
| KXAAAGASCDID | ALL | ALL | 25 | 6 | 29.8 | 0.24 | -5.82 (-3.04) | 37.6 | -25.45 / -24.71 (-5.88) | -13.51 / -14.28 (-4.98) | insufficient | insufficient |
| KXAAAGASCDIL | ALL | ALL | 27 | 6 | 30.8 | 0.22 | -8.61 (-4.96) | 35.2 | -26.92 / -28.69 (-4.75) | -9.52 / -10.30 (-3.86) | insufficient | insufficient |
| KXAAAGASCDIN | ALL | ALL | 23 | 6 | 27.9 | 0.26 | -1.80 (-2.22) | 24.9 | -14.94 / -16.82 (-4.63) | -10.99 / -11.88 (-2.88) | insufficient | insufficient |
| KXAAAGASCDKS | ALL | ALL | 27 | 6 | 26.6 | 0.22 | -4.43 (-1.98) | 31.5 | -20.81 / -21.71 (-4.24) | -11.70 / -13.76 (-3.03) | insufficient | insufficient |
| KXAAAGASCDKY | ALL | ALL | 27 | 6 | 30.0 | 0.22 | -7.76 (-1.56) | 35.4 | -26.07 / -25.77 (-2.80) | -10.36 / -11.87 (-3.62) | insufficient | insufficient |
| KXAAAGASCDLA | ALL | ALL | 23 | 6 | 31.7 | 0.26 | -5.59 (-0.94) | 44.6 | -28.60 / -26.56 (-4.50) | -17.11 / -19.31 (-5.11) | insufficient | insufficient |
| KXAAAGASCDMA | ALL | ALL | 22 | 6 | 32.8 | 0.27 | -5.50 (-0.67) | 38.9 | -25.67 / -23.36 (-3.59) | -14.53 / -17.96 (-2.97) | insufficient | insufficient |
| KXAAAGASCDMD | ALL | ALL | 24 | 6 | 27.9 | 0.25 | -2.85 (-1.98) | 29.1 | -18.07 / -22.61 (-3.09) | -12.18 / -14.31 (-3.33) | insufficient | insufficient |
| KXAAAGASCDME | ALL | ALL | 26 | 6 | 27.4 | 0.23 | -4.33 (-2.33) | 35.0 | -22.58 / -23.67 (-5.25) | -13.56 / -15.23 (-3.79) | insufficient | insufficient |
| KXAAAGASCDMI | ALL | ALL | 27 | 6 | 25.4 | 0.22 | -3.17 (-2.49) | 21.9 | -14.72 / -14.21 (-3.58) | -8.07 / -7.76 (-3.03) | insufficient | insufficient |
| KXAAAGASCDMN | ALL | ALL | 22 | 6 | 33.3 | 0.27 | -6.02 (-3.07) | 31.7 | -22.63 / -23.52 (-5.08) | -10.30 / -11.82 (-4.70) | insufficient | insufficient |
| KXAAAGASCDMO | ALL | ALL | 19 | 6 | 35.9 | 0.32 | -4.34 (-0.75) | 43.2 | -26.90 / -26.88 (-5.05) | -17.83 / -20.94 (-4.15) | insufficient | insufficient |
| KXAAAGASCDMS | ALL | ALL | 21 | 6 | 34.4 | 0.29 | -5.86 (-1.91) | 47.9 | -30.68 / -31.89 (-5.52) | -18.54 / -20.70 (-5.74) | insufficient | insufficient |
| KXAAAGASCDMT | ALL | ALL | 23 | 6 | 28.1 | 0.26 | -2.02 (-1.94) | 35.7 | -20.59 / -24.09 (-4.34) | -16.25 / -19.97 (-3.17) | insufficient | insufficient |
| KXAAAGASCDNC | ALL | ALL | 28 | 6 | 26.9 | 0.21 | -5.46 (-2.80) | 27.9 | -20.01 / -20.76 (-4.79) | -8.89 / -9.18 (-7.53) | insufficient | insufficient |
| KXAAAGASCDND | ALL | ALL | 26 | 6 | 32.1 | 0.23 | -9.06 (-2.18) | 51.5 | -35.86 / -34.58 (-4.87) | -17.02 / -18.11 (-7.14) | insufficient | insufficient |
| KXAAAGASCDNE | ALL | ALL | 29 | 6 | 28.3 | 0.21 | -7.57 (-2.55) | 40.0 | -28.38 / -28.29 (-3.81) | -12.77 / -12.73 (-6.49) | insufficient | insufficient |
| KXAAAGASCDNH | ALL | ALL | 21 | 6 | 32.8 | 0.29 | -4.21 (-3.40) | 38.3 | -24.29 / -27.78 (-5.01) | -15.49 / -17.80 (-4.84) | insufficient | insufficient |
| KXAAAGASCDNJ | ALL | ALL | 23 | 6 | 30.4 | 0.26 | -4.35 (-2.29) | 36.6 | -23.38 / -24.67 (-5.81) | -14.42 / -17.18 (-3.58) | insufficient | insufficient |
| KXAAAGASCDNM | ALL | ALL | 27 | 6 | 30.7 | 0.22 | -8.50 (-2.37) | 34.3 | -26.35 / -27.41 (-3.03) | -9.07 / -9.61 (-4.13) | insufficient | insufficient |
| KXAAAGASCDNV | ALL | ALL | 28 | 6 | 29.3 | 0.21 | -7.88 (-2.83) | 41.7 | -29.57 / -29.40 (-3.56) | -13.36 / -13.47 (-3.96) | insufficient | insufficient |
| KXAAAGASCDNY | ALL | ALL | 19 | 6 | 34.6 | 0.32 | -3.05 (-1.30) | 39.5 | -23.61 / -25.75 (-6.09) | -17.25 / -19.67 (-6.16) | insufficient | insufficient |
| KXAAAGASCDOH | ALL | ALL | 22 | 6 | 34.6 | 0.27 | -7.32 (-0.57) | 38.3 | -27.09 / -23.42 (-2.77) | -12.18 / -16.73 (-2.66) | insufficient | insufficient |
| KXAAAGASCDOK | ALL | ALL | 29 | 6 | 27.1 | 0.21 | -6.36 (-3.05) | 34.7 | -24.32 / -25.06 (-4.18) | -11.30 / -11.42 (-4.87) | insufficient | insufficient |
| KXAAAGASCDOR | ALL | ALL | 25 | 6 | 30.4 | 0.24 | -6.44 (-2.17) | 37.1 | -25.75 / -25.22 (-3.67) | -12.61 / -12.53 (-5.30) | insufficient | insufficient |
| KXAAAGASCDPA | ALL | ALL | 19 | 6 | 39.4 | 0.32 | -7.79 (-2.01) | 40.8 | -29.07 / -26.93 (-6.58) | -13.24 / -15.49 (-5.73) | insufficient | insufficient |
| KXAAAGASCDRI | ALL | ALL | 23 | 6 | 29.4 | 0.26 | -3.30 (-2.28) | 37.5 | -22.65 / -23.38 (-7.36) | -15.92 / -17.85 (-3.97) | insufficient | insufficient |
| KXAAAGASCDSC | ALL | ALL | 23 | 6 | 28.6 | 0.26 | -2.50 (-1.03) | 31.6 | -18.94 / -21.20 (-4.70) | -13.74 / -17.76 (-2.91) | insufficient | insufficient |
| KXAAAGASCDSD | ALL | ALL | 28 | 6 | 28.3 | 0.21 | -6.91 (-3.87) | 34.6 | -25.02 / -24.80 (-3.98) | -10.71 / -10.67 (-4.03) | insufficient | insufficient |
| KXAAAGASCDTN | ALL | ALL | 25 | 6 | 28.2 | 0.24 | -4.18 (-2.70) | 34.7 | -22.25 / -23.49 (-4.91) | -13.50 / -15.17 (-3.56) | insufficient | insufficient |
| KXAAAGASCDTX | ALL | ALL | 26 | 6 | 28.2 | 0.23 | -5.17 (-2.79) | 36.1 | -23.98 / -25.24 (-4.83) | -13.30 / -13.74 (-7.10) | insufficient | insufficient |
| KXAAAGASCDUT | ALL | ALL | 21 | 6 | 30.1 | 0.29 | -1.55 (-0.90) | 27.9 | -15.93 / -16.16 (-2.93) | -12.82 / -13.24 (-4.33) | insufficient | insufficient |
| KXAAAGASCDVA | ALL | ALL | 22 | 6 | 28.0 | 0.27 | -0.75 (+0.21) | 30.0 | -16.48 / -16.70 (-12.94) | -14.71 / -17.27 (-4.89) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 65 | 6 | 42.2 | 0.46 | +3.97 (+0.79) | 1.4 | +2.85 / +5.81 (+0.67) | -5.07 / -7.84 (-0.91) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 9 | 1 | 28.9 | 0.67 | +37.72 (-) | 1.4 | +36.57 / +36.57 (-) | -38.83 / -38.83 (-) | insufficient ! | insufficient |
| KXBRENTD | ALL | ALL | 151 | 4 | 49.3 | 0.56 | +6.28 (+0.53) | 1.9 | +4.57 / +3.44 (+0.35) | -7.99 / -6.82 (-0.70) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 142 | 4 | 58.2 | 0.67 | +8.70 (+1.70) | 2.4 | +6.76 / +6.66 (+1.31) | -10.67 / -10.56 (-2.11) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 67 | 6 | 41.7 | 0.48 | +6.03 (+1.46) | 3.1 | +4.04 / +3.95 (+1.06) | -8.01 / -7.69 (-1.80) | insufficient | insufficient |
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
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 32 | 1 | 14.0 | 0.16 | +1.59 (-) | 2.2 | -0.17 / -0.17 (-) | -3.24 / -3.24 (-) | insufficient | insufficient |
