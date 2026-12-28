# Calibration and hold-to-settlement edge scan

Generated 2026-12-28 20:09Z. Frames 415 [0 from the permanent panel] (2026-12-19 23:36Z to 2026-12-28 19:36Z). Settled markets 5648 (2772 observed). Observations 3928, events 525.
Dropped: one_sided_or_missing_quote 2171, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 2004 closed recorded markets have a result.
Multiple comparisons: m = 78 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.41 (Bonferroni, alpha 0.05).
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

## Top 40 of 703 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2-6h | 25-50 | 2 | 2 | 26.2 | 1.00 | +73.75 (+98.33) | 3.5 | +70.58 / +70.58 (+68.20) | -76.80 / -76.80 (-160.00) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 75-90 | 23 | 4 | 82.5 | 1.00 | +17.50 (+40.99) | 3.0 | +15.07 / +15.03 (+46.78) | -20.07 / -20.08 (-34.78) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 25-50 | 7 | 4 | 39.1 | 0.00 | -39.07 (-30.22) | 2.1 | -41.80 / -41.91 (-28.44) | +36.38 / +36.25 (+30.78) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 10-25 | 8 | 4 | 18.2 | 0.00 | -18.19 (-25.62) | 1.9 | -20.20 / -20.20 (-25.06) | +16.26 / +16.26 (+25.72) | insufficient | insufficient ! |
| KXCOPPERD | 2-6h | 10-25 | 3 | 2 | 18.2 | 0.00 | -18.17 (-18.50) | 2.3 | -20.40 / -20.84 (-15.73) | +16.03 / +16.26 (+23.32) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.58 (-25.49) | 2.8 | -5.29 / -5.24 (-16.56) | +2.05 / +2.09 (+21.66) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 0-10 | 25 | 4 | 3.6 | 0.00 | -3.60 (-21.89) | 1.5 | -4.65 / -4.77 (-23.80) | +2.65 / +2.71 (+19.44) | insufficient | insufficient ! |
| KXAAAGASCDND | 72h+ | 0-10 | 9 | 6 | 4.2 | 0.00 | -4.17 (-5.99) | 6.1 | -7.69 / -7.98 (-5.27) | +1.03 / +0.98 (+19.00) | insufficient | insufficient ! |
| KXWTI | 6-24h | 75-90 | 7 | 4 | 82.6 | 1.00 | +17.43 (+22.94) | 1.1 | +15.89 / +15.55 (+18.73) | -19.02 / -18.76 (-28.75) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 10-25 | 7 | 4 | 16.4 | 0.00 | -16.43 (-22.90) | 1.1 | -17.98 / -17.68 (-29.32) | +14.93 / +14.55 (+18.44) | insufficient | insufficient ! |
| ALL | 2-6h | 75-90 | 51 | 28 | 83.4 | 1.00 | +16.65 (+21.35) | 3.9 | +13.84 / +13.86 (+17.44) | -19.64 / -18.96 (-20.49) | unproven ! | no edge |
| KXNATGASD | 24-72h | 75-90 | 10 | 4 | 83.6 | 1.00 | +16.40 (+16.35) | 3.2 | +13.92 / +14.32 (+16.81) | -19.03 / -19.89 (-15.86) | insufficient ! | insufficient |
| KXBRENTD | 6-24h | 50-75 | 6 | 4 | 64.2 | 1.00 | +35.75 (+17.28) | 2.5 | +32.94 / +32.57 (+16.21) | -38.60 / -38.23 (-18.37) | insufficient ! | insufficient |
| KXAAAGASCDNJ | 72h+ | 0-10 | 8 | 5 | 3.0 | 0.00 | -3.00 (-7.46) | 3.8 | -5.20 / -5.09 (-6.06) | +1.05 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 13 | 5 | 3.5 | 0.00 | -3.50 (-6.69) | 4.8 | -6.31 / -6.23 (-5.43) | +1.00 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXBRENTD | 2-6h | 75-90 | 4 | 4 | 88.2 | 1.00 | +11.75 (+17.76) | 1.5 | +10.31 / +10.31 (+15.46) | -13.27 / -13.27 (-19.50) | insufficient ! | insufficient |
| KXAAAGASCDHI | 72h+ | 0-10 | 12 | 7 | 5.2 | 0.00 | -5.25 (-10.83) | 8.3 | -10.01 / -9.64 (-9.69) | +1.01 / +1.00 (+15.00) | insufficient | insufficient ! |
| KXAAAGASCDKS | 72h+ | 0-10 | 15 | 7 | 3.0 | 0.00 | -3.03 (-6.61) | 3.9 | -5.34 / -5.16 (-5.82) | +0.99 / +1.00 (+15.00) | insufficient | insufficient ! |
| KXNATGASD | 6-24h | 10-25 | 10 | 3 | 20.9 | 0.00 | -20.90 (-16.56) | 3.6 | -23.93 / -25.47 (-18.30) | +18.02 / +19.47 (+14.73) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 7 | 7 | 61.1 | 1.00 | +38.93 (+20.65) | 68.1 | +4.53 / +4.53 (+14.22) | -74.33 / -74.33 (-20.64) | insufficient ! | insufficient |
| KXGOLDD | 0-2h | 90-100 | 10 | 4 | 96.2 | 1.00 | +3.80 (+16.26) | 1.0 | +3.08 / +3.11 (+14.16) | -4.59 / -4.62 (-18.42) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 10-25 | 22 | 4 | 16.9 | 0.00 | -16.89 (-13.89) | 3.4 | -19.64 / -19.19 (-13.05) | +14.29 / +14.35 (+14.15) | insufficient | insufficient ! |
| KXCOPPERD | 24-72h | 90-100 | 4 | 3 | 93.6 | 1.00 | +6.38 (+9.93) | 3.2 | +4.43 / +4.35 (+14.00) | -8.52 / -8.34 (-8.49) | insufficient ! | insufficient |
| KXPALLADIUM15M | 0-2h | 50-75 | 3 | 3 | 70.5 | 1.00 | +29.50 (+14.17) | 1.0 | +27.56 / +27.56 (+13.65) | -31.47 / -31.47 (-14.69) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 75-90 | 35 | 4 | 83.9 | 1.00 | +16.14 (+43.30) | 3.3 | +13.63 / +13.27 (+13.54) | -18.82 / -19.11 (-37.05) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDIN | 72h+ | 0-10 | 15 | 6 | 3.2 | 0.00 | -3.23 (-5.83) | 4.3 | -5.75 / -5.52 (-5.16) | +0.99 / +1.01 (+13.00) | insufficient | insufficient ! |
| ALL | 6-24h | 90-100 | 229 | 52 | 96.0 | 1.00 | +4.03 (+15.20) | 2.5 | +2.60 / +2.53 (+12.69) | -5.62 / -5.05 (-14.40) | unproven ! | no edge |
| KXAAAGASCDMD | 72h+ | 0-10 | 14 | 7 | 2.8 | 0.00 | -2.82 (-10.94) | 3.4 | -4.80 / -4.91 (-8.86) | +1.06 / +1.06 (+12.39) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 75-90 | 9 | 4 | 83.4 | 1.00 | +16.56 (+12.01) | 1.8 | +14.75 / +15.03 (+11.82) | -18.44 / -18.76 (-12.17) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 90-100 | 14 | 4 | 96.7 | 1.00 | +3.32 (+11.95) | 1.6 | +2.33 / +2.33 (+11.62) | -4.42 / -4.40 (-10.86) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 90-100 | 73 | 4 | 96.1 | 1.00 | +3.88 (+11.26) | 2.9 | +2.26 / +2.37 (+11.61) | -5.70 / -6.01 (-10.80) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 50-75 | 7 | 4 | 60.9 | 1.00 | +39.14 (+12.17) | 3.4 | +35.82 / +37.12 (+11.25) | -42.52 / -43.80 (-13.13) | insufficient ! | insufficient |
| KXBRENTD | 2-6h | 90-100 | 9 | 4 | 97.3 | 1.00 | +2.67 (+11.19) | 1.8 | +1.65 / +1.71 (+11.00) | -3.80 / -3.87 (-9.71) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 0-10 | 20 | 4 | 3.0 | 0.00 | -2.95 (-15.95) | 1.1 | -3.74 / -3.77 (-21.70) | +2.24 / +2.20 (+10.66) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 6 | 4 | 14.2 | 0.00 | -14.17 (-10.36) | 2.3 | -16.24 / -16.42 (-10.46) | +12.21 / +12.33 (+10.28) | insufficient | insufficient ! |
| KXAAAGASCDGA | 72h+ | 25-50 | 8 | 6 | 40.1 | 0.00 | -40.06 (-16.15) | 76.6 | -79.42 / -80.02 (-16.40) | +1.63 / +1.63 (+10.25) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 25-50 | 3 | 3 | 41.2 | 1.00 | +58.83 (+10.78) | 1.0 | +56.67 / +56.67 (+10.23) | -60.98 / -60.98 (-11.36) | insufficient ! | insufficient |
| KXAAAGASCDMS | 72h+ | 0-10 | 7 | 3 | 3.4 | 0.00 | -3.43 (-10.00) | 4.6 | -6.08 / -5.92 (-10.21) | +1.06 / +1.03 (+10.00) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 75-90 | 4 | 4 | 81.4 | 1.00 | +18.62 (+10.73) | 1.3 | +16.96 / +16.96 (+9.99) | -20.34 / -20.34 (-11.45) | insufficient ! | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 3928 | 525 | 43.7 | 0.43 | -0.33 (-4.72) | 17.9 | -10.00 / -19.00 (-23.91) | -9.23 / -14.20 (-24.52) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 41 | 9 | 28.1 | 0.22 | -6.12 (-3.20) | 44.0 | -29.12 / -30.05 (-6.27) | -16.19 / -16.86 (-6.94) | insufficient | insufficient |
| KXAAAGASCDAL | ALL | ALL | 31 | 9 | 33.0 | 0.29 | -3.98 (-2.47) | 35.4 | -22.34 / -22.21 (-5.91) | -14.20 / -14.68 (-8.36) | insufficient | insufficient |
| KXAAAGASCDAR | ALL | ALL | 35 | 9 | 27.7 | 0.26 | -2.01 (+0.17) | 27.9 | -16.72 / -15.12 (-3.87) | -12.52 / -16.26 (-3.36) | insufficient | insufficient |
| KXAAAGASCDAZ | ALL | ALL | 39 | 9 | 32.4 | 0.23 | -9.33 (-4.08) | 44.9 | -32.57 / -32.30 (-8.62) | -13.51 / -15.01 (-4.99) | insufficient | insufficient |
| KXAAAGASCDCA | ALL | ALL | 40 | 9 | 26.8 | 0.23 | -4.29 (-2.12) | 31.6 | -20.68 / -19.85 (-7.60) | -11.93 / -12.54 (-6.17) | insufficient | insufficient |
| KXAAAGASCDCO | ALL | ALL | 38 | 9 | 26.3 | 0.24 | -2.66 (-1.62) | 33.3 | -19.99 / -20.59 (-4.94) | -14.32 / -15.46 (-5.07) | insufficient | insufficient |
| KXAAAGASCDCT | ALL | ALL | 28 | 9 | 37.1 | 0.32 | -4.96 (-0.95) | 46.9 | -29.18 / -28.98 (-6.78) | -19.05 / -23.54 (-5.41) | insufficient | insufficient |
| KXAAAGASCDDE | ALL | ALL | 42 | 9 | 27.2 | 0.21 | -5.80 (-2.59) | 37.8 | -25.44 / -25.10 (-5.71) | -13.49 / -13.94 (-6.71) | insufficient | insufficient |
| KXAAAGASCDFL | ALL | ALL | 36 | 9 | 27.3 | 0.25 | -2.29 (-0.50) | 37.1 | -21.49 / -23.32 (-4.26) | -16.58 / -20.63 (-4.03) | insufficient | insufficient |
| KXAAAGASCDGA | ALL | ALL | 32 | 9 | 32.2 | 0.28 | -4.08 (-0.80) | 40.3 | -24.89 / -24.96 (-6.22) | -16.61 / -21.00 (-4.54) | insufficient | insufficient |
| KXAAAGASCDHI | ALL | ALL | 44 | 9 | 29.2 | 0.20 | -8.78 (-4.35) | 42.5 | -30.96 / -31.32 (-6.23) | -12.82 / -13.02 (-6.22) | insufficient | insufficient |
| KXAAAGASCDIA | ALL | ALL | 32 | 9 | 35.8 | 0.28 | -7.66 (-3.54) | 46.2 | -31.56 / -31.92 (-4.96) | -15.88 / -16.65 (-6.11) | insufficient | insufficient |
| KXAAAGASCDID | ALL | ALL | 38 | 9 | 27.9 | 0.24 | -4.21 (-2.81) | 32.4 | -21.17 / -21.24 (-6.10) | -12.45 / -13.03 (-6.45) | insufficient | insufficient |
| KXAAAGASCDIL | ALL | ALL | 38 | 9 | 30.8 | 0.24 | -7.14 (-4.87) | 37.6 | -26.63 / -28.70 (-6.38) | -12.15 / -13.92 (-4.31) | insufficient | insufficient |
| KXAAAGASCDIN | ALL | ALL | 33 | 9 | 28.7 | 0.27 | -1.38 (-1.89) | 25.8 | -14.92 / -17.21 (-4.75) | -11.91 / -13.86 (-3.56) | insufficient | insufficient |
| KXAAAGASCDKS | ALL | ALL | 37 | 9 | 27.5 | 0.24 | -3.20 (-1.05) | 31.3 | -19.47 / -19.30 (-4.36) | -12.83 / -15.11 (-4.30) | insufficient | insufficient |
| KXAAAGASCDKY | ALL | ALL | 37 | 9 | 29.8 | 0.24 | -5.47 (-1.32) | 34.9 | -23.52 / -22.53 (-3.35) | -12.39 / -14.00 (-4.90) | insufficient | insufficient |
| KXAAAGASCDLA | ALL | ALL | 31 | 9 | 32.1 | 0.29 | -3.10 (-0.50) | 42.1 | -24.89 / -23.22 (-5.14) | -18.42 / -20.25 (-8.10) | insufficient | insufficient |
| KXAAAGASCDMA | ALL | ALL | 32 | 9 | 31.7 | 0.28 | -3.61 (-0.63) | 38.0 | -23.37 / -21.94 (-5.11) | -15.95 / -18.50 (-4.71) | insufficient | insufficient |
| KXAAAGASCDMD | ALL | ALL | 37 | 9 | 29.0 | 0.24 | -4.70 (-2.38) | 35.1 | -22.94 / -24.68 (-4.23) | -13.26 / -14.52 (-5.19) | insufficient | insufficient |
| KXAAAGASCDME | ALL | ALL | 34 | 9 | 30.9 | 0.26 | -4.44 (-1.67) | 39.1 | -24.67 / -25.25 (-4.91) | -15.51 / -17.52 (-5.56) | insufficient | insufficient |
| KXAAAGASCDMI | ALL | ALL | 36 | 9 | 28.5 | 0.25 | -3.46 (-2.88) | 28.1 | -18.15 / -18.96 (-3.94) | -10.93 / -11.68 (-3.92) | insufficient | insufficient |
| KXAAAGASCDMN | ALL | ALL | 30 | 9 | 33.8 | 0.30 | -3.80 (-1.28) | 33.7 | -21.36 / -21.96 (-5.34) | -13.54 / -16.46 (-4.12) | insufficient | insufficient |
| KXAAAGASCDMO | ALL | ALL | 29 | 9 | 33.6 | 0.31 | -2.52 (-0.61) | 39.8 | -23.24 / -24.73 (-5.80) | -17.93 / -21.43 (-5.32) | insufficient | insufficient |
| KXAAAGASCDMS | ALL | ALL | 30 | 9 | 35.4 | 0.30 | -5.35 (-1.87) | 43.8 | -28.15 / -26.74 (-5.02) | -17.10 / -18.16 (-6.11) | insufficient | insufficient |
| KXAAAGASCDMT | ALL | ALL | 35 | 9 | 28.5 | 0.26 | -2.79 (-1.99) | 35.1 | -21.00 / -23.64 (-6.22) | -15.21 / -18.29 (-3.94) | insufficient | insufficient |
| KXAAAGASCDNC | ALL | ALL | 37 | 9 | 30.5 | 0.24 | -6.19 (-2.92) | 32.4 | -23.07 / -24.70 (-4.22) | -10.50 / -11.30 (-4.73) | insufficient | insufficient |
| KXAAAGASCDND | ALL | ALL | 35 | 9 | 33.2 | 0.26 | -7.49 (-2.22) | 47.7 | -32.22 / -29.43 (-5.10) | -16.71 / -16.88 (-8.06) | insufficient | insufficient |
| KXAAAGASCDNE | ALL | ALL | 41 | 9 | 27.8 | 0.22 | -5.80 (-1.78) | 37.6 | -25.43 / -24.67 (-4.76) | -13.38 / -14.67 (-5.37) | insufficient | insufficient |
| KXAAAGASCDNH | ALL | ALL | 31 | 9 | 33.9 | 0.29 | -4.90 (-3.20) | 40.9 | -26.19 / -27.51 (-6.49) | -16.08 / -17.91 (-7.04) | insufficient | insufficient |
| KXAAAGASCDNJ | ALL | ALL | 29 | 9 | 36.0 | 0.31 | -4.98 (-2.18) | 36.4 | -23.88 / -25.05 (-6.01) | -13.75 / -15.19 (-4.33) | insufficient | insufficient |
| KXAAAGASCDNM | ALL | ALL | 39 | 9 | 29.5 | 0.23 | -6.44 (-2.36) | 34.3 | -24.25 / -26.19 (-3.56) | -11.14 / -12.27 (-4.56) | insufficient | insufficient |
| KXAAAGASCDNV | ALL | ALL | 41 | 9 | 29.8 | 0.22 | -7.80 (-2.99) | 43.5 | -30.37 / -29.54 (-4.73) | -14.32 / -14.58 (-6.29) | insufficient | insufficient |
| KXAAAGASCDNY | ALL | ALL | 28 | 9 | 33.3 | 0.32 | -1.20 (-0.63) | 40.3 | -22.09 / -24.72 (-5.76) | -19.48 / -22.36 (-6.38) | insufficient | insufficient |
| KXAAAGASCDOH | ALL | ALL | 28 | 9 | 36.6 | 0.32 | -4.41 (-0.03) | 41.4 | -25.80 / -22.63 (-3.47) | -16.71 / -22.26 (-4.13) | insufficient | insufficient |
| KXAAAGASCDOK | ALL | ALL | 44 | 9 | 27.1 | 0.20 | -6.63 (-4.56) | 36.9 | -25.73 / -26.19 (-6.61) | -12.14 / -12.20 (-6.68) | insufficient | insufficient |
| KXAAAGASCDOR | ALL | ALL | 37 | 9 | 28.5 | 0.24 | -4.16 (-1.47) | 36.4 | -23.10 / -22.38 (-4.71) | -14.47 / -14.80 (-5.84) | insufficient | insufficient |
| KXAAAGASCDPA | ALL | ALL | 28 | 9 | 38.3 | 0.32 | -6.16 (-2.14) | 40.0 | -26.99 / -25.24 (-7.82) | -14.45 / -16.38 (-6.39) | insufficient | insufficient |
| KXAAAGASCDRI | ALL | ALL | 32 | 9 | 30.7 | 0.28 | -2.53 (-1.14) | 40.9 | -23.65 / -24.33 (-6.00) | -18.36 / -20.10 (-5.83) | insufficient | insufficient |
| KXAAAGASCDSC | ALL | ALL | 30 | 9 | 31.2 | 0.30 | -1.25 (+0.22) | 36.4 | -20.09 / -20.66 (-3.95) | -17.44 / -21.75 (-4.82) | insufficient | insufficient |
| KXAAAGASCDSD | ALL | ALL | 40 | 9 | 29.0 | 0.23 | -6.50 (-4.85) | 35.8 | -25.20 / -25.08 (-5.82) | -11.74 / -12.08 (-5.61) | insufficient | insufficient |
| KXAAAGASCDTN | ALL | ALL | 35 | 9 | 29.2 | 0.26 | -3.46 (-2.28) | 33.7 | -20.96 / -20.95 (-5.24) | -13.75 / -14.47 (-5.04) | insufficient | insufficient |
| KXAAAGASCDTX | ALL | ALL | 32 | 9 | 30.9 | 0.28 | -2.78 (-0.43) | 38.5 | -22.80 / -22.71 (-6.16) | -16.91 / -20.02 (-4.59) | insufficient | insufficient |
| KXAAAGASCDUT | ALL | ALL | 30 | 9 | 32.4 | 0.30 | -2.42 (-0.18) | 34.4 | -20.17 / -18.83 (-3.19) | -15.26 / -17.77 (-4.73) | insufficient | insufficient |
| KXAAAGASCDVA | ALL | ALL | 32 | 9 | 29.0 | 0.28 | -0.84 (-0.15) | 34.8 | -19.01 / -19.69 (-4.54) | -17.00 / -18.85 (-6.59) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 97 | 9 | 41.3 | 0.44 | +2.98 (+0.77) | 1.6 | +1.78 / +3.39 (+0.57) | -4.16 / -5.67 (-0.97) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 36 | 2 | 43.4 | 0.47 | +3.82 (+0.67) | 1.3 | +2.71 / +13.99 (+0.62) | -4.91 / -16.22 (-0.72) | insufficient | insufficient |
| KXAAAGASWNJ | ALL | ALL | 18 | 1 | 66.8 | 0.78 | +11.03 (-) | 26.3 | -2.51 / -2.51 (-) | -24.92 / -24.92 (-) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 151 | 4 | 49.3 | 0.56 | +6.28 (+0.53) | 1.9 | +4.57 / +3.44 (+0.35) | -7.99 / -6.82 (-0.70) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 142 | 4 | 58.2 | 0.67 | +8.70 (+1.70) | 2.4 | +6.76 / +6.66 (+1.31) | -10.67 / -10.56 (-2.11) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 121 | 9 | 45.4 | 0.47 | +1.71 (+0.64) | 3.4 | -0.42 / +0.58 (+0.15) | -3.87 / -4.64 (-1.10) | insufficient | insufficient |
| KXDIESELW | ALL | ALL | 33 | 2 | 46.3 | 0.45 | -0.89 (+0.47) | 2.3 | -2.49 / +0.76 (+0.15) | -0.72 / -4.36 (-0.76) | insufficient | insufficient |
| KXEIACRUDEW | ALL | ALL | 45 | 1 | 54.6 | 0.62 | +7.62 (-) | 23.5 | -5.05 / -5.05 (-) | -20.27 / -20.27 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 219 | 4 | 50.0 | 0.52 | +1.55 (+0.54) | 1.7 | +0.07 / +0.62 (+0.16) | -3.04 / -3.58 (-0.93) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 45 | 1 | 51.1 | 0.51 | -0.00 (-) | 1.8 | -1.70 / -1.70 (-) | -1.70 / -1.70 (-) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 24 | 1 | 17.3 | 0.17 | -0.60 (-) | 8.1 | -5.43 / -5.43 (-) | -4.07 / -4.07 (-) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 31 | 1 | 48.7 | 0.48 | -0.35 (-) | 8.5 | -5.56 / -5.56 (-) | -4.79 / -4.79 (-) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 55 | 1 | 59.0 | 0.67 | +8.32 (-) | 13.4 | +0.91 / +0.91 (-) | -15.82 / -15.82 (-) | insufficient ! | insufficient |
| KXHORMUZZERO | ALL | ALL | 2 | 1 | 3.2 | 0.00 | -3.25 (-) | 4.5 | -5.87 / -5.87 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 476 | 4 | 66.7 | 0.68 | +1.33 (+0.29) | 3.1 | -1.09 / -1.10 (-0.24) | -3.83 / -3.83 (-0.81) | insufficient | insufficient |
| KXNATGASW | ALL | ALL | 35 | 1 | 36.6 | 0.40 | +3.36 (-) | 3.5 | +0.83 / +0.83 (-) | -5.84 / -5.84 (-) | insufficient ! | insufficient |
| KXPALLADIUM15M | ALL | ALL | 12 | 12 | 58.3 | 0.67 | +8.38 (+1.20) | 1.1 | +6.86 / +6.86 (+0.99) | -9.90 / -9.90 (-1.40) | no edge | no edge |
| KXPALLADIUMH | ALL | ALL | 151 | 13 | 44.4 | 0.39 | -5.29 (-1.39) | 14.6 | -13.60 / -15.87 (-2.89) | -2.99 / -0.73 (-0.14) | no edge | no edge |
| KXPLATINUM15M | ALL | ALL | 13 | 13 | 49.8 | 0.54 | +4.04 (+0.55) | 1.3 | +2.48 / +2.48 (+0.34) | -5.59 / -5.59 (-0.76) | no edge | no edge |
| KXPLATINUMH | ALL | ALL | 176 | 16 | 52.7 | 0.51 | -1.54 (+0.19) | 11.4 | -8.03 / -7.51 (-1.21) | -5.02 / -9.99 (-1.45) | no edge | no edge |
| KXSILVERD | ALL | ALL | 188 | 4 | 49.9 | 0.56 | +6.52 (+0.95) | 1.8 | +4.95 / +4.68 (+0.72) | -8.08 / -7.80 (-1.18) | insufficient | insufficient |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 19 | 1 | 51.0 | 0.58 | +6.87 (-) | 1.4 | +5.47 / +5.47 (-) | -8.26 / -8.26 (-) | insufficient ! | insufficient |
| KXSPRLVL | ALL | ALL | 3 | 1 | 41.5 | 0.33 | -8.17 (-) | 38.3 | -28.62 / -28.62 (-) | -11.80 / -11.80 (-) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 22 | 4 | 47.4 | 0.45 | -1.91 (+0.34) | 6.9 | -6.24 / +0.02 (+0.00) | -2.39 / -8.68 (-0.67) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 155 | 4 | 47.8 | 0.51 | +3.13 (+0.18) | 2.2 | +1.32 / -0.58 (-0.08) | -4.94 / -3.05 (-0.43) | insufficient | insufficient |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 32 | 1 | 14.0 | 0.16 | +1.59 (-) | 2.2 | -0.17 / -0.17 (-) | -3.24 / -3.24 (-) | insufficient | insufficient |
