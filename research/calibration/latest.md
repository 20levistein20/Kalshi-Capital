# Calibration and hold-to-settlement edge scan

Generated 2026-12-27 00:09Z. Frames 330 [0 from the permanent panel] (2026-12-19 23:36Z to 2026-12-26 23:58Z). Settled markets 2553 (2018 observed). Observations 3108, events 374.
Dropped: one_sided_or_missing_quote 1629, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 986 closed recorded markets have a result.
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

## Top 40 of 638 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2-6h | 25-50 | 2 | 2 | 26.2 | 1.00 | +73.75 (+98.33) | 3.5 | +70.58 / +70.58 (+68.20) | -76.80 / -76.80 (-160.00) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 75-90 | 23 | 4 | 82.5 | 1.00 | +17.50 (+40.99) | 3.0 | +15.07 / +15.03 (+46.78) | -20.07 / -20.08 (-34.78) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 25-50 | 7 | 4 | 39.1 | 0.00 | -39.07 (-30.22) | 2.1 | -41.80 / -41.91 (-28.44) | +36.38 / +36.25 (+30.78) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 6 | 6 | 61.1 | 1.00 | +38.92 (+17.45) | 67.5 | +4.82 / +4.82 (+30.74) | -73.99 / -73.99 (-17.44) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 10-25 | 8 | 4 | 18.2 | 0.00 | -18.19 (-25.62) | 1.9 | -20.20 / -20.20 (-25.06) | +16.26 / +16.26 (+25.72) | insufficient | insufficient ! |
| KXCOPPERD | 2-6h | 10-25 | 3 | 2 | 18.2 | 0.00 | -18.17 (-18.50) | 2.3 | -20.40 / -20.84 (-15.73) | +16.03 / +16.26 (+23.32) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.58 (-25.49) | 2.8 | -5.29 / -5.24 (-16.56) | +2.05 / +2.09 (+21.66) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.60 (-21.89) | 1.5 | -4.65 / -4.77 (-23.80) | +2.65 / +2.71 (+19.44) | insufficient | insufficient ! |
| KXWTI | 6-24h | 75-90 | 7 | 4 | 82.6 | 1.00 | +17.43 (+22.94) | 1.1 | +15.89 / +15.55 (+18.73) | -19.02 / -18.76 (-28.75) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 10-25 | 7 | 4 | 16.4 | 0.00 | -16.43 (-22.90) | 1.1 | -17.98 / -17.68 (-29.32) | +14.93 / +14.55 (+18.44) | insufficient | insufficient ! |
| ALL | 2-6h | 75-90 | 51 | 28 | 83.4 | 1.00 | +16.65 (+21.35) | 3.9 | +13.84 / +13.86 (+17.44) | -19.64 / -18.96 (-20.49) | unproven ! | no edge |
| KXNATGASD | 24-72h | 75-90 | 10 | 4 | 83.6 | 1.00 | +16.40 (+16.35) | 3.2 | +13.92 / +14.32 (+16.81) | -19.03 / -19.89 (-15.86) | insufficient ! | insufficient |
| KXBRENTD | 6-24h | 50-75 | 6 | 4 | 64.2 | 1.00 | +35.75 (+17.28) | 2.5 | +32.94 / +32.57 (+16.21) | -38.60 / -38.23 (-18.37) | insufficient ! | insufficient |
| KXAAAGASCDMT | 72h+ | 0-10 | 12 | 5 | 3.4 | 0.00 | -3.42 (-4.87) | 4.7 | -6.12 / -6.39 (-4.16) | +1.01 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXAAAGASCDNJ | 72h+ | 0-10 | 8 | 5 | 3.0 | 0.00 | -3.00 (-7.46) | 3.8 | -5.20 / -5.09 (-6.06) | +1.05 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXBRENTD | 2-6h | 75-90 | 4 | 4 | 88.2 | 1.00 | +11.75 (+17.76) | 1.5 | +10.31 / +10.31 (+15.46) | -13.27 / -13.27 (-19.50) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 10-25 | 10 | 3 | 20.9 | 0.00 | -20.90 (-16.56) | 3.6 | -23.93 / -25.47 (-18.30) | +18.02 / +19.47 (+14.73) | insufficient | insufficient ! |
| KXGOLDD | 0-2h | 90-100 | 10 | 4 | 96.2 | 1.00 | +3.80 (+16.26) | 1.0 | +3.08 / +3.11 (+14.16) | -4.59 / -4.62 (-18.42) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 10-25 | 22 | 4 | 16.9 | 0.00 | -16.89 (-13.89) | 3.4 | -19.64 / -19.19 (-13.05) | +14.29 / +14.35 (+14.15) | insufficient | insufficient ! |
| KXCOPPERD | 24-72h | 90-100 | 4 | 3 | 93.6 | 1.00 | +6.38 (+9.93) | 3.2 | +4.43 / +4.35 (+14.00) | -8.52 / -8.34 (-8.49) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 75-90 | 35 | 4 | 83.9 | 1.00 | +16.14 (+43.30) | 3.3 | +13.63 / +13.27 (+13.54) | -18.82 / -19.11 (-37.05) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDND | 72h+ | 0-10 | 6 | 4 | 3.9 | 0.00 | -3.92 (-5.21) | 5.5 | -7.10 / -6.92 (-4.53) | +1.09 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 11 | 4 | 3.5 | 0.00 | -3.45 (-5.12) | 4.7 | -6.20 / -6.06 (-4.14) | +1.01 / +1.01 (+13.00) | insufficient | insufficient ! |
| ALL | 6-24h | 90-100 | 215 | 45 | 95.9 | 1.00 | +4.06 (+15.03) | 2.4 | +2.66 / +2.68 (+12.21) | -5.62 / -5.11 (-15.78) | unproven ! | no edge |
| ALL | 2-6h | 90-100 | 169 | 47 | 96.3 | 1.00 | +3.70 (+14.78) | 2.4 | +2.35 / +2.35 (+11.83) | -5.21 / -4.97 (-14.60) | unproven ! | no edge |
| KXCOPPERD | 6-24h | 75-90 | 9 | 4 | 83.4 | 1.00 | +16.56 (+12.01) | 1.8 | +14.75 / +15.03 (+11.82) | -18.44 / -18.76 (-12.17) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 90-100 | 14 | 4 | 96.7 | 1.00 | +3.32 (+11.95) | 1.6 | +2.33 / +2.33 (+11.62) | -4.42 / -4.40 (-10.86) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 90-100 | 73 | 4 | 96.1 | 1.00 | +3.88 (+11.26) | 2.9 | +2.26 / +2.37 (+11.61) | -5.70 / -6.01 (-10.80) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 50-75 | 7 | 4 | 60.9 | 1.00 | +39.14 (+12.17) | 3.4 | +35.82 / +37.12 (+11.25) | -42.52 / -43.80 (-13.13) | insufficient ! | insufficient |
| KXAAAGASCDIN | 72h+ | 0-10 | 12 | 5 | 3.0 | 0.00 | -3.04 (-4.75) | 3.9 | -5.33 / -5.13 (-4.21) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXAAAGASCDKS | 72h+ | 0-10 | 11 | 5 | 3.1 | 0.00 | -3.09 (-5.12) | 4.0 | -5.43 / -5.44 (-4.56) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXAAAGASCDMD | 72h+ | 0-10 | 11 | 5 | 2.8 | 0.00 | -2.77 (-7.48) | 3.4 | -4.75 / -4.84 (-6.08) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXBRENTD | 2-6h | 90-100 | 9 | 4 | 97.3 | 1.00 | +2.67 (+11.19) | 1.8 | +1.65 / +1.71 (+11.00) | -3.80 / -3.87 (-9.71) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 0-10 | 20 | 4 | 3.0 | 0.00 | -2.95 (-15.95) | 1.1 | -3.74 / -3.77 (-21.70) | +2.24 / +2.20 (+10.66) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 6 | 4 | 14.2 | 0.00 | -14.17 (-10.36) | 2.3 | -16.24 / -16.42 (-10.46) | +12.21 / +12.33 (+10.28) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 25-50 | 3 | 3 | 41.2 | 1.00 | +58.83 (+10.78) | 1.0 | +56.67 / +56.67 (+10.23) | -60.98 / -60.98 (-11.36) | insufficient ! | insufficient |
| KXSILVERD | 2-6h | 75-90 | 4 | 4 | 81.4 | 1.00 | +18.62 (+10.73) | 1.3 | +16.96 / +16.96 (+9.99) | -20.34 / -20.34 (-11.45) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 10-25 | 5 | 4 | 15.6 | 0.00 | -15.60 (-11.92) | 3.2 | -18.20 / -17.47 (-14.07) | +13.16 / +12.45 (+9.95) | insufficient | insufficient ! |
| KXAAAGASCDMN | 72h+ | 50-75 | 3 | 3 | 73.0 | 1.00 | +27.00 (+35.35) | 47.3 | +3.10 / +3.10 (+9.90) | -52.41 / -52.41 (-31.51) | insufficient ! | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 3108 | 374 | 44.2 | 0.45 | +0.37 (-5.77) | 16.4 | -8.56 / -19.55 (-22.90) | -9.19 / -14.19 (-25.58) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 32 | 7 | 26.2 | 0.22 | -4.34 (-2.19) | 42.4 | -26.60 / -27.53 (-4.84) | -17.11 / -17.71 (-7.18) | insufficient | insufficient |
| KXAAAGASCDAL | ALL | ALL | 23 | 7 | 35.0 | 0.30 | -4.57 (-2.08) | 35.0 | -22.72 / -22.43 (-4.57) | -13.45 / -14.34 (-6.40) | insufficient | insufficient |
| KXAAAGASCDAR | ALL | ALL | 27 | 7 | 27.6 | 0.26 | -1.67 (+0.37) | 22.7 | -13.80 / -11.73 (-2.82) | -10.32 / -14.91 (-2.42) | insufficient | insufficient |
| KXAAAGASCDAZ | ALL | ALL | 31 | 7 | 31.3 | 0.23 | -8.71 (-3.52) | 43.9 | -31.41 / -31.93 (-8.30) | -13.58 / -15.55 (-3.98) | insufficient | insufficient |
| KXAAAGASCDCA | ALL | ALL | 30 | 7 | 27.9 | 0.23 | -4.55 (-1.74) | 33.4 | -21.77 / -20.54 (-6.21) | -12.53 / -13.23 (-5.46) | insufficient | insufficient |
| KXAAAGASCDCO | ALL | ALL | 29 | 7 | 27.5 | 0.24 | -3.40 (-1.60) | 35.8 | -22.02 / -22.61 (-4.38) | -14.85 / -16.36 (-4.22) | insufficient | insufficient |
| KXAAAGASCDCT | ALL | ALL | 19 | 7 | 40.9 | 0.37 | -4.08 (-0.39) | 50.8 | -30.29 / -29.08 (-6.73) | -21.95 / -26.32 (-5.40) | insufficient | insufficient |
| KXAAAGASCDDE | ALL | ALL | 32 | 7 | 26.4 | 0.22 | -4.56 (-2.10) | 35.8 | -23.22 / -22.97 (-6.61) | -13.75 / -14.30 (-5.81) | insufficient | insufficient |
| KXAAAGASCDFL | ALL | ALL | 28 | 7 | 28.8 | 0.25 | -3.77 (-0.73) | 37.2 | -23.08 / -24.54 (-3.75) | -15.17 / -19.94 (-3.05) | insufficient | insufficient |
| KXAAAGASCDGA | ALL | ALL | 26 | 7 | 31.8 | 0.27 | -4.85 (-0.73) | 40.8 | -25.88 / -26.21 (-5.42) | -16.04 / -21.56 (-3.66) | insufficient | insufficient |
| KXAAAGASCDHI | ALL | ALL | 34 | 7 | 30.7 | 0.21 | -10.07 (-4.19) | 46.3 | -34.15 / -34.51 (-5.89) | -13.41 / -13.66 (-6.17) | insufficient | insufficient |
| KXAAAGASCDIA | ALL | ALL | 26 | 7 | 34.2 | 0.27 | -7.31 (-2.89) | 43.3 | -29.82 / -29.85 (-4.26) | -14.78 / -15.51 (-5.26) | insufficient | insufficient |
| KXAAAGASCDID | ALL | ALL | 28 | 7 | 30.8 | 0.25 | -5.79 (-3.64) | 37.1 | -25.19 / -24.48 (-6.88) | -13.27 / -13.85 (-5.62) | insufficient | insufficient |
| KXAAAGASCDIL | ALL | ALL | 32 | 7 | 29.6 | 0.22 | -7.73 (-4.63) | 32.7 | -24.79 / -26.49 (-4.76) | -9.14 / -9.84 (-4.28) | insufficient | insufficient |
| KXAAAGASCDIN | ALL | ALL | 26 | 7 | 28.3 | 0.27 | -1.38 (-1.62) | 23.6 | -13.84 / -15.19 (-4.37) | -10.78 / -11.50 (-3.28) | insufficient | insufficient |
| KXAAAGASCDKS | ALL | ALL | 29 | 7 | 27.6 | 0.24 | -3.50 (-0.82) | 30.2 | -19.29 / -18.45 (-3.40) | -12.03 / -14.16 (-3.67) | insufficient | insufficient |
| KXAAAGASCDKY | ALL | ALL | 29 | 7 | 31.0 | 0.24 | -6.90 (-1.28) | 33.9 | -24.43 / -22.40 (-2.65) | -10.48 / -11.91 (-4.29) | insufficient | insufficient |
| KXAAAGASCDLA | ALL | ALL | 25 | 7 | 33.3 | 0.28 | -5.32 (-1.05) | 45.0 | -28.55 / -26.77 (-5.36) | -17.62 / -19.91 (-6.12) | insufficient | insufficient |
| KXAAAGASCDMA | ALL | ALL | 25 | 7 | 32.9 | 0.28 | -4.88 (-0.69) | 39.2 | -25.24 / -23.17 (-4.22) | -15.30 / -18.39 (-3.59) | insufficient | insufficient |
| KXAAAGASCDMD | ALL | ALL | 27 | 7 | 28.2 | 0.26 | -2.30 (-1.63) | 28.1 | -17.02 / -20.61 (-3.17) | -12.27 / -14.11 (-3.88) | insufficient | insufficient |
| KXAAAGASCDME | ALL | ALL | 28 | 7 | 28.3 | 0.25 | -3.30 (-0.82) | 34.5 | -21.24 / -20.84 (-4.39) | -14.34 / -16.54 (-4.54) | insufficient | insufficient |
| KXAAAGASCDMI | ALL | ALL | 30 | 7 | 26.6 | 0.23 | -3.25 (-3.04) | 23.5 | -15.62 / -15.57 (-4.30) | -8.83 / -8.89 (-3.64) | insufficient | insufficient |
| KXAAAGASCDMN | ALL | ALL | 26 | 7 | 32.2 | 0.27 | -5.27 (-2.97) | 30.8 | -21.45 / -22.29 (-5.43) | -10.64 / -11.92 (-5.60) | insufficient | insufficient |
| KXAAAGASCDMO | ALL | ALL | 22 | 7 | 35.4 | 0.32 | -3.55 (-0.68) | 43.3 | -26.10 / -26.05 (-5.69) | -18.66 / -21.36 (-4.98) | insufficient | insufficient |
| KXAAAGASCDMS | ALL | ALL | 23 | 7 | 35.6 | 0.30 | -5.17 (-1.66) | 43.8 | -28.03 / -27.36 (-4.11) | -17.29 / -18.34 (-4.76) | insufficient | insufficient |
| KXAAAGASCDMT | ALL | ALL | 28 | 7 | 27.1 | 0.25 | -2.12 (-2.40) | 33.2 | -19.45 / -22.68 (-4.63) | -14.92 / -18.38 (-3.30) | insufficient | insufficient |
| KXAAAGASCDNC | ALL | ALL | 31 | 7 | 27.2 | 0.23 | -4.58 (-2.00) | 25.7 | -18.11 / -17.84 (-3.81) | -8.75 / -8.94 (-8.45) | insufficient | insufficient |
| KXAAAGASCDND | ALL | ALL | 28 | 7 | 33.2 | 0.25 | -8.16 (-1.81) | 48.7 | -33.50 / -30.03 (-3.99) | -16.53 / -16.96 (-6.98) | insufficient | insufficient |
| KXAAAGASCDNE | ALL | ALL | 31 | 7 | 29.0 | 0.23 | -6.45 (-1.44) | 40.3 | -27.45 / -26.23 (-3.97) | -14.10 / -15.68 (-4.63) | insufficient | insufficient |
| KXAAAGASCDNH | ALL | ALL | 23 | 7 | 34.0 | 0.30 | -3.61 (-2.32) | 37.3 | -23.16 / -25.42 (-4.84) | -15.61 / -17.67 (-5.68) | insufficient | insufficient |
| KXAAAGASCDNJ | ALL | ALL | 25 | 7 | 31.7 | 0.28 | -3.70 (-1.51) | 36.0 | -22.46 / -22.84 (-5.67) | -14.81 / -17.50 (-4.30) | insufficient | insufficient |
| KXAAAGASCDNM | ALL | ALL | 31 | 7 | 29.9 | 0.23 | -7.27 (-2.15) | 33.6 | -24.82 / -25.56 (-3.25) | -9.99 / -10.55 (-4.84) | insufficient | insufficient |
| KXAAAGASCDNV | ALL | ALL | 31 | 7 | 29.5 | 0.23 | -6.89 (-2.32) | 40.9 | -28.18 / -27.38 (-3.76) | -13.97 / -14.35 (-4.77) | insufficient | insufficient |
| KXAAAGASCDNY | ALL | ALL | 21 | 7 | 35.6 | 0.33 | -2.29 (-0.82) | 38.7 | -22.43 / -23.69 (-5.74) | -17.65 / -19.91 (-7.35) | insufficient | insufficient |
| KXAAAGASCDOH | ALL | ALL | 24 | 7 | 35.8 | 0.29 | -6.62 (-0.55) | 38.0 | -26.28 / -22.55 (-3.13) | -12.78 / -17.11 (-3.21) | insufficient | insufficient |
| KXAAAGASCDOK | ALL | ALL | 34 | 7 | 26.6 | 0.21 | -6.03 (-3.34) | 35.6 | -24.45 / -25.08 (-4.95) | -12.09 / -12.17 (-5.75) | insufficient | insufficient |
| KXAAAGASCDOR | ALL | ALL | 29 | 7 | 29.9 | 0.24 | -5.79 (-2.23) | 35.0 | -24.09 / -23.58 (-3.91) | -12.24 / -12.16 (-5.98) | insufficient | insufficient |
| KXAAAGASCDPA | ALL | ALL | 21 | 7 | 40.2 | 0.33 | -6.83 (-1.72) | 39.8 | -27.56 / -24.97 (-6.29) | -13.68 / -15.83 (-6.85) | insufficient | insufficient |
| KXAAAGASCDRI | ALL | ALL | 26 | 7 | 29.8 | 0.27 | -2.90 (-2.12) | 36.3 | -21.68 / -22.07 (-7.39) | -15.73 / -17.34 (-4.52) | insufficient | insufficient |
| KXAAAGASCDSC | ALL | ALL | 25 | 7 | 29.5 | 0.28 | -1.48 (+0.03) | 31.2 | -17.69 / -18.64 (-4.06) | -14.59 / -18.71 (-3.57) | insufficient | insufficient |
| KXAAAGASCDSD | ALL | ALL | 31 | 7 | 29.2 | 0.23 | -6.63 (-4.16) | 36.2 | -25.58 / -25.67 (-4.81) | -11.83 / -12.33 (-4.43) | insufficient | insufficient |
| KXAAAGASCDTN | ALL | ALL | 27 | 7 | 29.6 | 0.26 | -3.63 (-1.82) | 32.8 | -20.72 / -20.38 (-3.99) | -13.13 / -14.22 (-3.82) | insufficient | insufficient |
| KXAAAGASCDTX | ALL | ALL | 28 | 7 | 29.8 | 0.25 | -4.77 (-2.48) | 35.3 | -23.17 / -23.44 (-4.92) | -13.33 / -13.74 (-8.40) | insufficient | insufficient |
| KXAAAGASCDUT | ALL | ALL | 22 | 7 | 32.3 | 0.32 | -0.50 (+0.50) | 28.3 | -15.08 / -13.46 (-2.50) | -14.13 / -17.30 (-3.59) | insufficient | insufficient |
| KXAAAGASCDVA | ALL | ALL | 25 | 7 | 28.5 | 0.28 | -0.46 (+0.36) | 28.8 | -15.62 / -15.64 (-10.31) | -14.47 / -16.62 (-5.44) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 75 | 7 | 44.1 | 0.48 | +3.93 (+0.88) | 1.4 | +2.81 / +5.35 (+0.73) | -5.03 / -7.41 (-1.02) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 9 | 1 | 28.9 | 0.67 | +37.72 (-) | 1.4 | +36.57 / +36.57 (-) | -38.83 / -38.83 (-) | insufficient ! | insufficient |
| KXBRENTD | ALL | ALL | 151 | 4 | 49.3 | 0.56 | +6.28 (+0.53) | 1.9 | +4.57 / +3.44 (+0.35) | -7.99 / -6.82 (-0.70) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 142 | 4 | 58.2 | 0.67 | +8.70 (+1.70) | 2.4 | +6.76 / +6.66 (+1.31) | -10.67 / -10.56 (-2.11) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 83 | 7 | 42.3 | 0.46 | +3.46 (+1.02) | 3.2 | +1.39 / +2.00 (+0.54) | -5.54 / -5.90 (-1.47) | insufficient | insufficient |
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
