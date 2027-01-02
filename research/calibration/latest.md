# Calibration and hold-to-settlement edge scan

Generated 2027-01-02 00:50Z. Frames 612 [0 from the permanent panel] (2026-12-19 23:36Z to 2027-01-02 00:35Z). Settled markets 30318 (5596 observed). Observations 8337, events 1004.
Dropped: one_sided_or_missing_quote 5967, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 6155 closed recorded markets have a result.
Multiple comparisons: m = 294 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.76 (Bonferroni, alpha 0.05).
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

## Top 40 of 1146 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXHORMUZWEEKLY | 6-24h | 50-75 | 3 | 2 | 66.3 | 1.00 | +33.67 (+20.38) | 7.3 | +28.53 / +28.53 (+11413.00) | -38.92 / -37.83 (-11.55) | insufficient ! | insufficient |
| KXHORMUZWEEKLY | 2-6h | 90-100 | 4 | 2 | 95.0 | 1.00 | +5.00 (+14.50) | 2.0 | +3.73 / +3.73 (+2239.00) | -6.39 / -6.04 (-8.63) | insufficient ! | insufficient |
| KXSILVERW | 24-72h | 25-50 | 2 | 2 | 25.8 | 1.00 | +74.25 (+99.00) | 1.5 | +72.13 / +72.13 (+140.07) | -76.31 / -76.31 (-79.08) | insufficient ! | insufficient |
| KXEIACRUDEW | 72h+ | 50-75 | 4 | 2 | 61.6 | 1.00 | +38.38 (+51.67) | 3.8 | +34.91 / +35.06 (+116.87) | -41.90 / -42.50 (-35.22) | insufficient ! | insufficient |
| KXNATGASW | 72h+ | 10-25 | 6 | 2 | 15.0 | 0.00 | -15.00 (-) | 2.3 | -17.11 / -17.11 (-96.85) | +13.01 / +13.00 (+80.44) | insufficient | insufficient ! |
| KXSILVERW | 24-72h | 50-75 | 2 | 2 | 57.5 | 1.00 | +42.50 (+42.50) | 2.0 | +39.80 / +39.80 (+80.39) | -45.23 / -45.23 (-29.85) | insufficient ! | insufficient |
| KXGOLDW | 24-72h | 75-90 | 5 | 2 | 82.5 | 1.00 | +17.50 (+84.20) | 2.6 | +15.26 / +15.31 (+65.38) | -19.86 / -19.89 (-113.69) | insufficient ! | insufficient |
| KXGOLDW | 6-24h | 0-10 | 7 | 2 | 3.4 | 0.00 | -3.43 (-6.44) | 2.3 | -4.88 / -4.71 (-4.10) | +2.13 / +2.13 (+54.49) | insufficient | insufficient ! |
| KXHORMUZPEAK | 2-6h | 25-50 | 3 | 2 | 37.8 | 0.00 | -37.83 (-7.05) | 14.3 | -46.67 / -43.39 (-4.40) | +29.27 / +29.08 (+52.64) | insufficient | insufficient ! |
| KXNATGASD | 2-6h | 75-90 | 37 | 7 | 82.7 | 1.00 | +17.34 (+50.48) | 3.2 | +14.84 / +14.75 (+46.77) | -19.98 / -19.94 (-49.89) | insufficient ! | insufficient |
| KXEIACRUDEW | 24-72h | 50-75 | 4 | 2 | 64.8 | 1.00 | +35.25 (+23.50) | 5.0 | +31.22 / +31.22 (+42.91) | -39.38 / -39.38 (-17.14) | insufficient ! | insufficient |
| KXGOLDW | 72h+ | 25-50 | 6 | 2 | 37.1 | 0.00 | -37.08 (-29.67) | 1.8 | -39.62 / -39.62 (-23.58) | +34.58 / +34.58 (+41.58) | insufficient | insufficient ! |
| KXHORMUZPEAK | 24-72h | 0-10 | 5 | 2 | 5.9 | 0.00 | -5.90 (-95.00) | 1.4 | -7.03 / -7.19 (-26.76) | +4.85 / +4.78 (+39.43) | insufficient | insufficient ! |
| KXWTI | 72h+ | 25-50 | 5 | 2 | 36.5 | 0.00 | -36.50 (-34.84) | 3.8 | -40.02 / -39.78 (-33.59) | +33.06 / +32.88 (+36.84) | insufficient | insufficient ! |
| KXNATGASD | 6-24h | 0-10 | 67 | 4 | 4.8 | 0.00 | -4.83 (-54.89) | 3.7 | -7.09 / -7.08 (-36.69) | +2.80 / +2.82 (+27.82) | insufficient | insufficient ! |
| KXTTFD | 2-6h | 10-25 | 3 | 3 | 13.3 | 0.00 | -13.33 (-30.24) | 8.0 | -18.34 / -18.34 (-26.33) | +8.74 / +8.74 (+27.59) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 0-10 | 10 | 2 | 4.0 | 0.00 | -4.00 (-13.33) | 2.6 | -5.65 / -5.65 (-10.66) | +2.52 / +2.52 (+26.79) | insufficient | insufficient ! |
| KXAAAGASD | 0-2h | 10-25 | 2 | 2 | 15.0 | 0.00 | -15.00 (-30.00) | 3.0 | -17.47 / -17.47 (-11.13) | +12.68 / +12.68 (+26.68) | insufficient | insufficient ! |
| KXHORMUZPEAK | 2-6h | 10-25 | 4 | 2 | 13.0 | 0.00 | -13.00 (-6.00) | 9.0 | -18.50 / -16.23 (-3.58) | +7.95 / +8.11 (+26.02) | insufficient | insufficient ! |
| KXGOLDW | 24-72h | 50-75 | 4 | 2 | 61.9 | 1.00 | +38.12 (+27.73) | 2.2 | +35.39 / +35.39 (+24.03) | -40.90 / -40.90 (-32.20) | insufficient ! | insufficient |
| KXWTIW | 6-24h | 0-10 | 10 | 2 | 3.8 | 0.00 | -3.75 (-20.60) | 3.1 | -5.65 / -5.46 (-11.40) | +2.05 / +2.08 (+23.70) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 10-25 | 16 | 8 | 16.7 | 0.00 | -16.66 (-32.67) | 2.4 | -18.89 / -18.48 (-25.99) | +14.54 / +14.53 (+22.71) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 0-10 | 54 | 8 | 3.5 | 0.00 | -3.54 (-23.75) | 1.5 | -4.57 / -4.64 (-24.58) | +2.61 / +2.65 (+22.36) | insufficient | insufficient ! |
| KXCOPPERW | 6-24h | 75-90 | 4 | 2 | 82.2 | 1.00 | +17.75 (+14.71) | 7.5 | +13.16 / +13.48 (+21.62) | -22.67 / -21.11 (-6.76) | insufficient ! | insufficient |
| KXHORMUZPEAK | 0-2h | 50-75 | 2 | 2 | 63.5 | 1.00 | +36.50 (+12.17) | 52.0 | +9.84 / +9.84 (+20.94) | -64.12 / -64.12 (-10.04) | insufficient ! | insufficient |
| KXWTI | 72h+ | 50-75 | 4 | 2 | 61.4 | 0.00 | -61.38 (-21.35) | 3.8 | -64.87 / -64.87 (-23.96) | +57.83 / +57.83 (+19.10) | insufficient | insufficient ! |
| KXHORMUZWEEKLY | 24-72h | 0-10 | 5 | 2 | 2.3 | 0.00 | -2.30 (-55.00) | 1.4 | -3.21 / -3.21 (-3847.00) | +1.49 / +1.47 (+19.00) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 25-50 | 2 | 2 | 40.5 | 0.00 | -40.50 (-20.25) | 3.0 | -43.70 / -43.70 (-21.58) | +37.33 / +37.33 (+18.95) | insufficient | insufficient ! |
| KXSILVERW | 6-24h | 90-100 | 6 | 2 | 96.9 | 1.00 | +3.08 (+49.00) | 1.5 | +2.17 / +2.21 (+18.83) | -4.09 / -4.00 (-15.11) | insufficient ! | insufficient |
| KXCOPPERW | 2-6h | 10-25 | 2 | 2 | 14.0 | 0.00 | -14.00 (-4.67) | 9.0 | -19.53 / -19.53 (-2.88) | +8.89 / +8.89 (+18.73) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 55 | 8 | 3.4 | 0.00 | -3.39 (-24.24) | 2.7 | -5.08 / -5.14 (-21.11) | +1.88 / +1.95 (+18.03) | insufficient | insufficient ! |
| KXCOPPERW | 24-72h | 50-75 | 4 | 2 | 62.0 | 1.00 | +38.00 (+19.00) | 3.0 | +34.90 / +34.90 (+17.76) | -41.15 / -41.15 (-20.32) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 0-10 | 38 | 8 | 3.0 | 0.00 | -2.97 (-23.72) | 1.1 | -3.76 / -3.81 (-32.41) | +2.26 / +2.28 (+16.46) | insufficient | insufficient ! |
| KXSILVERW | 24-72h | 75-90 | 2 | 2 | 83.2 | 1.00 | +16.75 (+13.40) | 1.5 | +15.06 / +15.06 (+15.76) | -18.52 / -18.52 (-11.83) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 90-100 | 12 | 5 | 93.8 | 1.00 | +6.25 (+14.47) | 3.0 | +4.43 / +4.38 (+15.62) | -8.25 / -8.25 (-13.41) | insufficient ! | insufficient |
| KXGOLDD | 2-6h | 90-100 | 28 | 8 | 96.4 | 1.00 | +3.55 (+19.35) | 1.5 | +2.63 / +2.64 (+14.74) | -4.57 / -4.56 (-20.55) | insufficient ! | insufficient |
| KXAAAGASCDAZ | 72h+ | 50-75 | 7 | 7 | 61.1 | 1.00 | +38.93 (+20.65) | 68.1 | +4.53 / +4.53 (+14.22) | -74.33 / -74.33 (-20.64) | insufficient ! | insufficient |
| KXGOLDW | 72h+ | 75-90 | 5 | 2 | 83.4 | 1.00 | +16.60 (+23.24) | 1.6 | +14.88 / +14.67 (+14.16) | -18.40 / -18.33 (-53.91) | insufficient ! | insufficient |
| KXHORMUZPEAK | 0-2h | 0-10 | 6 | 2 | 6.8 | 0.00 | -6.75 (-7.10) | 8.2 | -11.51 / -12.84 (-6.40) | +2.48 / +2.61 (+14.08) | insufficient | insufficient ! |
| KXHORMUZMAX | 6-24h | 10-25 | 2 | 2 | 15.8 | 0.00 | -15.75 (-21.00) | 3.5 | -18.52 / -18.52 (-35.27) | +13.15 / +13.15 (+13.84) | insufficient | insufficient ! |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 8337 | 1004 | 42.6 | 0.41 | -1.86 (-4.42) | 13.2 | -9.18 / -15.05 (-22.47) | -5.38 / -9.94 (-15.65) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 60 | 13 | 26.1 | 0.22 | -4.41 (-2.68) | 36.7 | -23.79 / -24.67 (-5.85) | -14.33 / -14.82 (-7.59) | no edge | no edge |
| KXAAAGASCDAL | ALL | ALL | 46 | 13 | 31.3 | 0.28 | -3.01 (-2.46) | 29.6 | -18.52 / -18.63 (-6.19) | -12.34 / -13.00 (-8.58) | no edge | no edge |
| KXAAAGASCDAR | ALL | ALL | 52 | 13 | 27.3 | 0.25 | -2.31 (-0.23) | 26.5 | -16.27 / -15.25 (-5.62) | -11.52 / -14.17 (-4.09) | no edge | no edge |
| KXAAAGASCDAZ | ALL | ALL | 52 | 13 | 32.5 | 0.25 | -7.47 (-3.82) | 38.7 | -27.58 / -26.24 (-7.18) | -12.35 / -13.18 (-5.94) | no edge | no edge |
| KXAAAGASCDCA | ALL | ALL | 53 | 13 | 27.6 | 0.25 | -3.03 (-1.61) | 31.2 | -19.24 / -18.54 (-6.93) | -13.03 / -13.99 (-6.87) | no edge | no edge |
| KXAAAGASCDCO | ALL | ALL | 56 | 13 | 25.8 | 0.23 | -2.63 (-2.38) | 31.4 | -19.06 / -19.58 (-6.73) | -13.45 / -14.42 (-6.44) | no edge | no edge |
| KXAAAGASCDCT | ALL | ALL | 40 | 13 | 36.1 | 0.33 | -3.60 (-0.76) | 42.9 | -25.79 / -25.16 (-6.54) | -18.42 / -21.72 (-6.77) | no edge | no edge |
| KXAAAGASCDDE | ALL | ALL | 62 | 13 | 26.6 | 0.21 | -5.62 (-3.35) | 34.3 | -23.61 / -23.46 (-7.41) | -11.99 / -12.37 (-6.74) | no edge | no edge |
| KXAAAGASCDFL | ALL | ALL | 51 | 13 | 27.2 | 0.25 | -1.74 (-0.77) | 31.7 | -18.26 / -19.39 (-4.72) | -14.49 / -16.43 (-4.02) | no edge | no edge |
| KXAAAGASCDGA | ALL | ALL | 45 | 13 | 31.2 | 0.29 | -2.33 (-0.27) | 34.7 | -20.27 / -19.43 (-5.16) | -15.51 / -18.36 (-5.32) | no edge | no edge |
| KXAAAGASCDHI | ALL | ALL | 61 | 13 | 28.0 | 0.21 | -6.66 (-3.47) | 40.2 | -27.66 / -27.53 (-6.98) | -13.81 / -14.29 (-8.51) | no edge | no edge |
| KXAAAGASCDIA | ALL | ALL | 50 | 13 | 32.4 | 0.26 | -6.37 (-4.14) | 36.0 | -25.19 / -26.23 (-5.19) | -12.12 / -13.06 (-5.04) | no edge | no edge |
| KXAAAGASCDID | ALL | ALL | 53 | 13 | 28.6 | 0.25 | -4.03 (-3.53) | 31.3 | -20.47 / -20.18 (-7.90) | -12.16 / -12.29 (-7.73) | no edge | no edge |
| KXAAAGASCDIL | ALL | ALL | 49 | 13 | 31.1 | 0.27 | -4.57 (-1.16) | 34.8 | -22.64 / -22.16 (-5.19) | -13.37 / -16.49 (-5.55) | no edge | no edge |
| KXAAAGASCDIN | ALL | ALL | 41 | 11 | 28.9 | 0.27 | -2.05 (-2.31) | 25.1 | -15.32 / -16.79 (-5.35) | -10.94 / -12.55 (-3.84) | no edge | no edge |
| KXAAAGASCDKS | ALL | ALL | 50 | 13 | 27.3 | 0.26 | -1.28 (-0.10) | 30.0 | -16.90 / -16.34 (-4.98) | -14.15 / -15.87 (-6.45) | no edge | no edge |
| KXAAAGASCDKY | ALL | ALL | 50 | 13 | 30.8 | 0.26 | -4.75 (-0.98) | 31.9 | -21.33 / -19.15 (-3.79) | -11.68 / -13.65 (-4.47) | no edge | no edge |
| KXAAAGASCDLA | ALL | ALL | 44 | 13 | 31.3 | 0.30 | -1.74 (-0.25) | 37.7 | -21.27 / -20.59 (-5.92) | -17.60 / -19.48 (-8.95) | no edge | no edge |
| KXAAAGASCDMA | ALL | ALL | 42 | 13 | 34.0 | 0.31 | -3.10 (-0.67) | 36.8 | -22.24 / -20.95 (-5.89) | -15.91 / -18.14 (-5.97) | no edge | no edge |
| KXAAAGASCDMD | ALL | ALL | 50 | 13 | 30.0 | 0.26 | -3.96 (-2.40) | 31.6 | -20.59 / -21.06 (-4.76) | -12.41 / -13.15 (-5.86) | no edge | no edge |
| KXAAAGASCDME | ALL | ALL | 46 | 13 | 30.6 | 0.28 | -2.30 (-0.50) | 35.0 | -20.48 / -20.25 (-4.87) | -15.64 / -17.99 (-5.91) | no edge | no edge |
| KXAAAGASCDMI | ALL | ALL | 43 | 13 | 32.0 | 0.30 | -1.72 (+0.31) | 26.9 | -15.76 / -14.01 (-3.56) | -12.10 / -16.09 (-2.73) | no edge | no edge |
| KXAAAGASCDMN | ALL | ALL | 45 | 13 | 31.0 | 0.29 | -2.07 (-0.66) | 31.5 | -18.53 / -18.80 (-5.76) | -14.15 / -16.31 (-5.63) | no edge | no edge |
| KXAAAGASCDMO | ALL | ALL | 43 | 13 | 33.3 | 0.30 | -3.07 (-1.30) | 33.6 | -20.72 / -21.86 (-6.86) | -14.34 / -16.91 (-4.95) | no edge | no edge |
| KXAAAGASCDMS | ALL | ALL | 42 | 13 | 34.5 | 0.31 | -3.52 (-1.07) | 41.9 | -25.28 / -23.62 (-5.96) | -17.96 / -19.24 (-7.18) | no edge | no edge |
| KXAAAGASCDMT | ALL | ALL | 52 | 13 | 27.2 | 0.25 | -2.25 (-1.55) | 33.2 | -19.54 / -21.49 (-7.25) | -14.81 / -17.06 (-5.10) | no edge | no edge |
| KXAAAGASCDNC | ALL | ALL | 54 | 13 | 29.0 | 0.24 | -4.97 (-3.01) | 28.8 | -20.08 / -21.76 (-4.83) | -9.95 / -10.86 (-5.74) | no edge | no edge |
| KXAAAGASCDND | ALL | ALL | 54 | 13 | 29.2 | 0.24 | -5.16 (-2.22) | 40.2 | -26.15 / -24.95 (-5.65) | -15.35 / -15.67 (-10.01) | no edge | no edge |
| KXAAAGASCDNE | ALL | ALL | 56 | 13 | 27.7 | 0.23 | -4.44 (-1.79) | 32.8 | -21.67 / -20.65 (-5.22) | -12.39 / -13.35 (-6.43) | no edge | no edge |
| KXAAAGASCDNH | ALL | ALL | 42 | 13 | 32.7 | 0.31 | -1.76 (-0.17) | 38.4 | -21.75 / -22.00 (-5.86) | -17.99 / -21.00 (-6.75) | no edge | no edge |
| KXAAAGASCDNJ | ALL | ALL | 42 | 13 | 33.7 | 0.31 | -2.77 (-1.39) | 35.0 | -20.97 / -21.74 (-6.48) | -15.22 / -16.47 (-5.75) | no edge | no edge |
| KXAAAGASCDNM | ALL | ALL | 49 | 13 | 31.6 | 0.27 | -5.04 (-1.90) | 30.1 | -20.70 / -20.09 (-3.51) | -10.46 / -11.06 (-4.87) | no edge | no edge |
| KXAAAGASCDNV | ALL | ALL | 56 | 13 | 29.1 | 0.23 | -5.86 (-2.76) | 36.9 | -25.20 / -23.90 (-4.85) | -13.10 / -13.02 (-7.27) | no edge | no edge |
| KXAAAGASCDNY | ALL | ALL | 40 | 13 | 33.5 | 0.33 | -0.99 (-0.57) | 35.7 | -19.53 / -21.26 (-6.05) | -17.43 / -19.37 (-6.73) | no edge | no edge |
| KXAAAGASCDOH | ALL | ALL | 36 | 12 | 37.2 | 0.33 | -3.90 (-0.03) | 34.1 | -21.61 / -17.94 (-3.29) | -13.59 / -17.70 (-3.81) | no edge | no edge |
| KXAAAGASCDOK | ALL | ALL | 60 | 13 | 27.0 | 0.22 | -5.33 (-3.69) | 33.3 | -22.68 / -22.42 (-6.61) | -11.69 / -11.72 (-8.37) | no edge | no edge |
| KXAAAGASCDOR | ALL | ALL | 50 | 13 | 28.3 | 0.26 | -2.31 (-0.61) | 36.7 | -21.39 / -20.92 (-5.97) | -16.48 / -17.96 (-6.18) | no edge | no edge |
| KXAAAGASCDPA | ALL | ALL | 41 | 13 | 34.9 | 0.32 | -3.17 (-0.66) | 34.5 | -21.17 / -20.22 (-6.52) | -14.67 / -17.14 (-5.40) | no edge | no edge |
| KXAAAGASCDRI | ALL | ALL | 45 | 13 | 31.4 | 0.29 | -2.52 (-1.35) | 40.6 | -23.56 / -24.05 (-6.95) | -18.29 / -19.58 (-8.19) | no edge | no edge |
| KXAAAGASCDSC | ALL | ALL | 49 | 13 | 28.4 | 0.27 | -1.90 (-0.26) | 31.3 | -18.17 / -18.94 (-5.17) | -14.15 / -17.71 (-4.76) | no edge | no edge |
| KXAAAGASCDSD | ALL | ALL | 59 | 13 | 27.6 | 0.22 | -5.58 (-5.69) | 35.0 | -23.86 / -23.82 (-7.88) | -12.30 / -12.49 (-8.38) | no edge | no edge |
| KXAAAGASCDTN | ALL | ALL | 48 | 13 | 30.4 | 0.27 | -3.31 (-2.13) | 32.0 | -19.95 / -18.92 (-5.91) | -13.09 / -13.47 (-6.12) | no edge | no edge |
| KXAAAGASCDTX | ALL | ALL | 47 | 13 | 29.1 | 0.28 | -1.44 (-0.12) | 33.0 | -18.67 / -18.71 (-6.07) | -15.54 / -17.99 (-5.53) | no edge | no edge |
| KXAAAGASCDUT | ALL | ALL | 49 | 13 | 29.3 | 0.27 | -2.81 (-0.59) | 30.3 | -18.64 / -18.04 (-4.45) | -12.84 / -15.26 (-4.97) | no edge | no edge |
| KXAAAGASCDVA | ALL | ALL | 48 | 13 | 29.4 | 0.27 | -2.28 (-1.03) | 30.0 | -18.00 / -18.24 (-5.78) | -13.23 / -14.89 (-5.53) | no edge | no edge |
| KXAAAGASCDVT | ALL | ALL | 4 | 2 | 45.1 | 0.50 | +4.87 (+1.56) | 56.8 | -24.39 / -24.39 (-6.95) | -33.98 / -33.98 (-3.59) | insufficient | insufficient |
| KXAAAGASCDWA | ALL | ALL | 6 | 2 | 29.7 | 0.33 | +3.67 (+15.00) | 22.0 | -8.31 / -6.89 (-1.62) | -15.51 / -14.28 (-3.86) | insufficient | insufficient |
| KXAAAGASCDWI | ALL | ALL | 2 | 1 | 47.5 | 0.50 | +2.50 (-) | 10.0 | -4.18 / -4.18 (-) | -9.15 / -9.15 (-) | insufficient | insufficient |
| KXAAAGASCDWV | ALL | ALL | 2 | 1 | 35.2 | 0.50 | +14.75 (-) | 57.5 | -14.80 / -14.80 (-) | -43.92 / -43.92 (-) | insufficient | insufficient |
| KXAAAGASCDWY | ALL | ALL | 3 | 1 | 32.7 | 0.33 | +0.67 (-) | 56.0 | -28.27 / -28.27 (-) | -28.97 / -28.97 (-) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 151 | 13 | 42.5 | 0.43 | +0.50 (+0.40) | 1.6 | -0.73 / +0.52 (+0.12) | -1.71 / -2.89 (-0.68) | no edge | no edge |
| KXAAAGASEOYNJ | ALL | ALL | 10 | 1 | 17.2 | 0.10 | -7.25 (-) | 9.7 | -12.77 / -12.77 (-) | +2.12 / +2.12 (-) | insufficient | insufficient ! |
| KXAAAGASM | ALL | ALL | 31 | 1 | 42.6 | 0.42 | -0.71 (-) | 1.5 | -1.96 / -1.96 (-) | -0.53 / -0.53 (-) | insufficient | insufficient |
| KXAAAGASMAX | ALL | ALL | 1 | 1 | 2.0 | 0.00 | -2.00 (-) | 2.0 | -3.21 / -3.21 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMAXCA | ALL | ALL | 3 | 1 | 1.7 | 0.00 | -1.67 (-) | 1.3 | -2.50 / -2.50 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMAXFL | ALL | ALL | 2 | 1 | 2.5 | 0.00 | -2.50 (-) | 2.0 | -3.74 / -3.74 (-) | +1.40 / +1.40 (-) | insufficient | insufficient ! |
| KXAAAGASMAXM | ALL | ALL | 8 | 1 | 1.5 | 0.00 | -1.50 (-) | 1.0 | -2.14 / -2.14 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMAXNY | ALL | ALL | 14 | 1 | 1.3 | 0.00 | -1.33 (-) | 1.8 | -2.39 / -2.39 (-) | +0.40 / +0.40 (-) | insufficient | insufficient ! |
| KXAAAGASMAXTX | ALL | ALL | 3 | 1 | 1.5 | 0.00 | -1.50 (-) | 1.0 | -2.14 / -2.14 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMIN | ALL | ALL | 5 | 1 | 2.6 | 0.00 | -2.60 (-) | 3.2 | -4.49 / -4.49 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMINM | ALL | ALL | 13 | 1 | 2.5 | 0.00 | -2.54 (-) | 1.5 | -3.53 / -3.53 (-) | +1.65 / +1.65 (-) | insufficient | insufficient ! |
| KXAAAGASMINNY | ALL | ALL | 2 | 1 | 2.2 | 0.00 | -2.25 (-) | 2.5 | -3.74 / -3.74 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMINTX | ALL | ALL | 1 | 1 | 2.0 | 0.00 | -2.00 (-) | 2.0 | -3.21 / -3.21 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXAAAGASMTX | ALL | ALL | 18 | 1 | 25.8 | 0.22 | -3.53 (-) | 18.1 | -13.33 / -13.33 (-) | -6.00 / -6.00 (-) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 36 | 2 | 43.4 | 0.47 | +3.82 (+0.67) | 1.3 | +2.71 / +13.99 (+0.62) | -4.91 / -16.22 (-0.72) | insufficient | insufficient |
| KXAAAGASWNJ | ALL | ALL | 18 | 1 | 66.8 | 0.78 | +11.03 (-) | 26.3 | -2.51 / -2.51 (-) | -24.92 / -24.92 (-) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 320 | 8 | 51.4 | 0.53 | +1.68 (+0.15) | 2.0 | -0.11 / -0.77 (-0.12) | -3.48 / -2.79 (-0.42) | insufficient | insufficient |
| KXBRENTHIGHM | ALL | ALL | 18 | 1 | 27.3 | 0.17 | -10.64 (-) | 38.7 | -30.82 / -30.82 (-) | -9.00 / -9.00 (-) | insufficient | insufficient |
| KXBRENTLOWM | ALL | ALL | 7 | 1 | 63.0 | 0.57 | -5.86 (-) | 20.0 | -16.06 / -16.06 (-) | -4.43 / -4.43 (-) | insufficient | insufficient |
| KXBRENTMON | ALL | ALL | 33 | 1 | 50.7 | 0.67 | +16.00 (-) | 3.0 | +13.89 / +13.89 (-) | -18.10 / -18.10 (-) | insufficient ! | insufficient |
| KXBRENTW | ALL | ALL | 48 | 2 | 48.8 | 0.56 | +7.50 (+0.49) | 2.6 | +5.50 / +4.91 (+0.34) | -9.51 / -8.94 (-0.64) | insufficient | insufficient |
| KXCOPPERD | ALL | ALL | 352 | 8 | 54.7 | 0.57 | +2.43 (+0.88) | 6.5 | -1.55 / +1.00 (+0.21) | -6.43 / -6.79 (-1.61) | insufficient | insufficient |
| KXCOPPERHIGHM | ALL | ALL | 9 | 1 | 40.8 | 1.00 | +59.17 (-) | 23.2 | +46.95 / +46.95 (-) | -71.54 / -71.54 (-) | insufficient ! | insufficient |
| KXCOPPERLOWM | ALL | ALL | 4 | 1 | 6.5 | 0.00 | -6.50 (-) | 9.5 | -11.95 / -11.95 (-) | +1.63 / +1.63 (-) | insufficient | insufficient ! |
| KXCOPPERMON | ALL | ALL | 53 | 1 | 51.6 | 0.66 | +14.45 (-) | 9.0 | +9.20 / +9.20 (-) | -19.66 / -19.66 (-) | insufficient ! | insufficient |
| KXCOPPERW | ALL | ALL | 108 | 2 | 56.9 | 0.64 | +7.04 (+2.31) | 7.7 | +2.33 / +3.82 (+0.85) | -11.71 / -12.62 (-4.63) | insufficient | insufficient |
| KXDIESELD | ALL | ALL | 180 | 13 | 46.4 | 0.47 | +0.27 (+0.31) | 2.9 | -1.62 / -0.92 (-0.32) | -2.18 / -2.77 (-0.89) | no edge | no edge |
| KXDIESELMAXY | ALL | ALL | 2 | 1 | 1.5 | 0.00 | -1.50 (-) | 1.0 | -2.14 / -2.14 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXDIESELMINY | ALL | ALL | 10 | 1 | 39.5 | 0.40 | +0.50 (-) | 1.6 | -0.45 / -0.45 (-) | -1.46 / -1.46 (-) | insufficient | insufficient |
| KXDIESELMON | ALL | ALL | 17 | 1 | 25.4 | 0.24 | -1.85 (-) | 1.2 | -2.69 / -2.69 (-) | +1.06 / +1.06 (-) | insufficient | insufficient ! |
| KXDIESELMONAK | ALL | ALL | 6 | 1 | 44.4 | 0.17 | -27.75 (-) | 14.8 | -36.58 / -36.58 (-) | +19.16 / +19.16 (-) | insufficient | insufficient ! |
| KXDIESELW | ALL | ALL | 33 | 2 | 46.3 | 0.45 | -0.89 (+0.47) | 2.3 | -2.49 / +0.76 (+0.15) | -0.72 / -4.36 (-0.76) | insufficient | insufficient |
| KXDIESELYE | ALL | ALL | 13 | 1 | 31.1 | 0.31 | -0.31 (-) | 1.1 | -0.98 / -0.98 (-) | -0.34 / -0.34 (-) | insufficient | insufficient |
| KXEIACRUDEW | ALL | ALL | 93 | 2 | 64.5 | 0.78 | +14.02 (+2.23) | 14.8 | +5.73 / +5.39 (+0.52) | -22.42 / -22.35 (-10.76) | insufficient | insufficient |
| KXERCOTHOUM | ALL | ALL | 6 | 1 | 19.6 | 0.17 | -2.92 (-) | 4.2 | -5.35 / -5.35 (-) | +0.68 / +0.68 (-) | insufficient | insufficient ! |
| KXERCOTNORTHM | ALL | ALL | 9 | 1 | 28.9 | 0.33 | +4.44 (-) | 6.7 | +0.53 / +0.53 (-) | -8.30 / -8.30 (-) | insufficient ! | insufficient |
| KXGOLDD | ALL | ALL | 457 | 8 | 50.7 | 0.46 | -4.57 (-0.96) | 1.7 | -6.11 / -5.92 (-1.30) | +3.03 / +2.84 (+0.62) | insufficient | insufficient |
| KXGOLDDIRY | ALL | ALL | 31 | 1 | 33.7 | 0.29 | -4.65 (-) | 2.6 | -6.34 / -6.34 (-) | +2.98 / +2.98 (-) | insufficient | insufficient ! |
| KXGOLDHIGHM | ALL | ALL | 4 | 1 | 8.1 | 0.00 | -8.12 (-) | 7.8 | -12.73 / -12.73 (-) | +3.97 / +3.97 (-) | insufficient | insufficient ! |
| KXGOLDHIT | ALL | ALL | 2 | 2 | 97.8 | 1.00 | +2.25 (+9.00) | 1.5 | +1.40 / +1.40 (+3.00) | -3.21 / -3.21 (-) | insufficient ! | insufficient |
| KXGOLDLOWM | ALL | ALL | 10 | 1 | 17.6 | 0.10 | -7.65 (-) | 10.1 | -13.41 / -13.41 (-) | +2.15 / +2.15 (-) | insufficient | insufficient ! |
| KXGOLDMON | ALL | ALL | 45 | 1 | 47.8 | 0.49 | +1.04 (-) | 2.8 | -0.96 / -0.96 (-) | -3.05 / -3.05 (-) | insufficient | insufficient |
| KXGOLDVSSILVER | ALL | ALL | 2 | 1 | 50.5 | 0.50 | -0.50 (-) | 1.0 | -1.14 / -1.14 (-) | -0.14 / -0.14 (-) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 115 | 2 | 50.0 | 0.48 | -2.14 (-1.00) | 1.7 | -3.73 / -3.37 (-2.01) | +0.56 / +0.16 (+0.08) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 59 | 2 | 15.5 | 0.15 | -0.29 (-1.26) | 5.2 | -3.60 / -3.89 (-2.53) | -2.91 / -3.09 (-3.16) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 74 | 2 | 35.9 | 0.28 | -7.54 (-1.06) | 7.1 | -11.94 / -11.05 (-2.01) | +3.24 / +2.12 (+0.31) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 128 | 2 | 51.5 | 0.51 | -0.71 (+0.05) | 11.2 | -7.18 / -6.18 (-0.87) | -5.74 / -6.99 (-0.79) | insufficient | insufficient |
| KXHORMUZZERO | ALL | ALL | 3 | 1 | 3.7 | 0.00 | -3.67 (-) | 4.7 | -6.40 / -6.40 (-) | +1.24 / +1.24 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 1090 | 8 | 47.9 | 0.44 | -4.08 (-0.55) | 3.6 | -6.80 / -4.90 (-1.18) | +1.36 / -0.42 (-0.11) | insufficient | insufficient |
| KXNATGASHIGHM | ALL | ALL | 9 | 1 | 37.5 | 0.33 | -4.17 (-) | 6.6 | -7.94 / -7.94 (-) | +0.65 / +0.65 (-) | insufficient | insufficient ! |
| KXNATGASLOWM | ALL | ALL | 8 | 1 | 20.8 | 0.25 | +4.19 (-) | 29.4 | -11.29 / -11.29 (-) | -19.26 / -19.26 (-) | insufficient | insufficient |
| KXNATGASMON | ALL | ALL | 46 | 1 | 41.5 | 0.26 | -15.41 (-) | 3.9 | -17.97 / -17.97 (-) | +12.91 / +12.91 (-) | insufficient | insufficient ! |
| KXNATGASW | ALL | ALL | 79 | 2 | 41.4 | 0.34 | -7.25 (-0.65) | 2.9 | -9.42 / -8.37 (-0.91) | +5.10 / +3.98 (+0.41) | insufficient | insufficient |
| KXOILRIGS | ALL | ALL | 13 | 1 | 52.8 | 0.46 | -6.62 (-) | 8.8 | -11.58 / -11.58 (-) | +1.68 / +1.68 (-) | insufficient | insufficient ! |
| KXPALLADIUM15M | ALL | ALL | 59 | 59 | 51.0 | 0.42 | -8.59 (-1.72) | 1.6 | -10.45 / -10.45 (-2.08) | +6.74 / +6.74 (+1.36) | no edge | no edge |
| KXPALLADIUMH | ALL | ALL | 562 | 63 | 48.1 | 0.45 | -3.26 (-1.87) | 12.3 | -10.27 / -14.97 (-4.01) | -3.74 / -0.98 (-0.26) | no edge | no edge |
| KXPALLADIUMHIGHM | ALL | ALL | 3 | 1 | 58.3 | 0.67 | +8.33 (-) | 16.7 | -0.64 / -0.64 (-) | -17.50 / -17.50 (-) | insufficient | insufficient |
| KXPALLADIUMLOWM | ALL | ALL | 5 | 1 | 8.8 | 0.00 | -8.80 (-) | 10.0 | -14.64 / -14.64 (-) | +3.54 / +3.54 (-) | insufficient | insufficient ! |
| KXPLATINUM15M | ALL | ALL | 57 | 57 | 54.3 | 0.51 | -3.45 (-0.77) | 1.5 | -5.06 / -5.06 (-1.12) | +1.82 / +1.82 (+0.41) | no edge | no edge |
| KXPLATINUMH | ALL | ALL | 578 | 69 | 51.6 | 0.52 | +0.33 (+0.42) | 11.9 | -6.37 / -6.09 (-1.86) | -7.05 / -8.82 (-2.60) | no edge | no edge |
| KXPLATINUMLOWM | ALL | ALL | 1 | 1 | 6.0 | 0.00 | -6.00 (-) | 10.0 | -11.69 / -11.69 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXSILVERD | ALL | ALL | 369 | 8 | 50.7 | 0.50 | -1.12 (-0.33) | 1.9 | -2.78 / -3.59 (-0.62) | -0.54 / +0.27 (+0.05) | insufficient | insufficient |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERHIGHM | ALL | ALL | 6 | 1 | 7.2 | 0.00 | -7.17 (-) | 10.0 | -12.92 / -12.92 (-) | +2.02 / +2.02 (-) | insufficient | insufficient ! |
| KXSILVERHIT | ALL | ALL | 2 | 2 | 67.8 | 0.50 | -17.75 (-0.88) | 37.5 | -37.23 / -37.23 (-0.95) | -1.14 / -1.14 (-0.55) | insufficient | insufficient |
| KXSILVERLOWM | ALL | ALL | 4 | 1 | 18.0 | 0.25 | +7.00 (-) | 31.5 | -9.32 / -9.32 (-) | -22.91 / -22.91 (-) | insufficient | insufficient |
| KXSILVERMON | ALL | ALL | 32 | 1 | 48.4 | 0.53 | +4.77 (-) | 3.0 | +2.63 / +2.63 (-) | -6.91 / -6.91 (-) | insufficient ! | insufficient |
| KXSILVERW | ALL | ALL | 47 | 2 | 51.4 | 0.57 | +6.07 (+9.31) | 1.6 | +4.62 / +4.76 (+6.72) | -7.52 / -7.64 (-12.26) | insufficient ! | insufficient |
| KXSPRLVL | ALL | ALL | 7 | 2 | 57.9 | 0.57 | -0.79 (-0.26) | 20.4 | -11.68 / -13.79 (-0.93) | -10.08 / -10.29 (-6.85) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 42 | 7 | 40.8 | 0.40 | -0.33 (+0.54) | 6.1 | -4.18 / -0.27 (-0.04) | -3.50 / -8.11 (-1.10) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 5 | 2 | 39.5 | 0.60 | +20.50 (+0.66) | 7.4 | +15.65 / +11.10 (+0.49) | -25.28 / -20.29 (-0.81) | insufficient | insufficient |
| KXWHENWTIHIT | ALL | ALL | 2 | 1 | 4.8 | 0.00 | -4.75 (-) | 5.5 | -7.99 / -7.99 (-) | +1.86 / +1.86 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 355 | 8 | 48.6 | 0.43 | -5.21 (-1.03) | 2.3 | -7.07 / -7.50 (-1.37) | +3.36 / +3.79 (+0.70) | insufficient | insufficient |
| KXWTIDIRY | ALL | ALL | 19 | 1 | 38.9 | 0.47 | +8.50 (-) | 5.7 | +5.08 / +5.08 (-) | -11.89 / -11.89 (-) | insufficient ! | insufficient |
| KXWTIHIGHM | ALL | ALL | 16 | 1 | 11.7 | 0.06 | -5.44 (-) | 5.9 | -8.93 / -8.93 (-) | +2.30 / +2.30 (-) | insufficient | insufficient ! |
| KXWTIHIT | ALL | ALL | 3 | 3 | 34.5 | 0.33 | -1.17 (-0.73) | 2.3 | -2.54 / -2.54 (-1.38) | -0.14 / -0.14 (-0.09) | insufficient | insufficient |
| KXWTILOWM | ALL | ALL | 7 | 1 | 17.0 | 0.14 | -2.71 (-) | 4.6 | -5.35 / -5.35 (-) | +0.30 / +0.30 (-) | insufficient | insufficient ! |
| KXWTIMAX | ALL | ALL | 38 | 1 | 0.2 | 0.00 | -0.24 (-) | 0.2 | -0.37 / -0.37 (-) | +0.12 / +0.12 (-) | insufficient | insufficient ! |
| KXWTIMIN | ALL | ALL | 6 | 1 | 1.7 | 0.00 | -1.67 (-) | 1.3 | -2.50 / -2.50 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIVSBRENT | ALL | ALL | 5 | 1 | 59.2 | 0.60 | +0.80 (-) | 3.2 | -1.05 / -1.05 (-) | -2.67 / -2.67 (-) | insufficient | insufficient |
| KXWTIW | ALL | ALL | 74 | 2 | 13.0 | 0.14 | +0.55 (+0.74) | 2.9 | -1.59 / -1.42 (-1.14) | -2.55 / -2.63 (-4.30) | insufficient | insufficient |
