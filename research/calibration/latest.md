# Calibration and hold-to-settlement edge scan

Generated 2026-12-31 00:09Z. Frames 517 [0 from the permanent panel] (2026-12-19 23:36Z to 2026-12-30 23:55Z). Settled markets 21151 (4349 observed). Observations 6360, events 780.
Dropped: one_sided_or_missing_quote 3418, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 4103 closed recorded markets have a result.
Multiple comparisons: m = 232 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.70 (Bonferroni, alpha 0.05).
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

## Top 40 of 770 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXHORMUZWEEKLY | 6-24h | 50-75 | 3 | 2 | 66.3 | 1.00 | +33.67 (+20.38) | 7.3 | +28.53 / +28.53 (+11413.00) | -38.92 / -37.83 (-11.55) | insufficient ! | insufficient |
| KXHORMUZWEEKLY | 2-6h | 90-100 | 4 | 2 | 95.0 | 1.00 | +5.00 (+14.50) | 2.0 | +3.73 / +3.73 (+2239.00) | -6.39 / -6.04 (-8.63) | insufficient ! | insufficient |
| KXEIACRUDEW | 72h+ | 50-75 | 4 | 2 | 61.6 | 1.00 | +38.38 (+51.67) | 3.8 | +34.91 / +35.06 (+116.87) | -41.90 / -42.50 (-35.22) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 75-90 | 33 | 6 | 82.5 | 1.00 | +17.53 (+64.39) | 3.1 | +15.04 / +15.01 (+73.27) | -20.16 / -20.18 (-53.23) | insufficient ! | insufficient |
| KXHORMUZPEAK | 2-6h | 25-50 | 3 | 2 | 37.8 | 0.00 | -37.83 (-7.05) | 14.3 | -46.67 / -43.39 (-4.40) | +29.27 / +29.08 (+52.64) | insufficient | insufficient ! |
| KXEIACRUDEW | 24-72h | 50-75 | 4 | 2 | 64.8 | 1.00 | +35.25 (+23.50) | 5.0 | +31.22 / +31.22 (+42.91) | -39.38 / -39.38 (-17.14) | insufficient ! | insufficient |
| KXHORMUZPEAK | 24-72h | 0-10 | 5 | 2 | 5.9 | 0.00 | -5.90 (-95.00) | 1.4 | -7.03 / -7.19 (-26.76) | +4.85 / +4.78 (+39.43) | insufficient | insufficient ! |
| KXWTI | 72h+ | 25-50 | 5 | 2 | 36.5 | 0.00 | -36.50 (-34.84) | 3.8 | -40.02 / -39.78 (-33.59) | +33.06 / +32.88 (+36.84) | insufficient | insufficient ! |
| KXNATGASD | 6-24h | 0-10 | 55 | 3 | 4.8 | 0.00 | -4.78 (-59.94) | 3.7 | -7.05 / -7.02 (-27.36) | +2.75 / +2.76 (+26.13) | insufficient | insufficient ! |
| KXHORMUZPEAK | 2-6h | 10-25 | 4 | 2 | 13.0 | 0.00 | -13.00 (-6.00) | 9.0 | -18.50 / -16.23 (-3.58) | +7.95 / +8.11 (+26.02) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 10-25 | 13 | 7 | 16.6 | 0.00 | -16.62 (-28.37) | 1.1 | -18.14 / -17.96 (-32.40) | +15.14 / +14.91 (+24.77) | insufficient | insufficient ! |
| KXAAAGASCDND | 72h+ | 0-10 | 11 | 7 | 4.1 | 0.00 | -4.09 (-6.91) | 6.0 | -7.55 / -7.83 (-6.07) | +1.01 / +0.97 (+22.00) | insufficient | insufficient ! |
| KXHORMUZPEAK | 0-2h | 50-75 | 2 | 2 | 63.5 | 1.00 | +36.50 (+12.17) | 52.0 | +9.84 / +9.84 (+20.94) | -64.12 / -64.12 (-10.04) | insufficient ! | insufficient |
| KXGOLDD | 6-24h | 0-10 | 48 | 7 | 3.5 | 0.00 | -3.48 (-21.93) | 1.5 | -4.49 / -4.56 (-22.79) | +2.56 / +2.60 (+20.49) | insufficient | insufficient ! |
| KXWTI | 72h+ | 50-75 | 4 | 2 | 61.4 | 0.00 | -61.38 (-21.35) | 3.8 | -64.87 / -64.87 (-23.96) | +57.83 / +57.83 (+19.10) | insufficient | insufficient ! |
| KXHORMUZWEEKLY | 24-72h | 0-10 | 5 | 2 | 2.3 | 0.00 | -2.30 (-55.00) | 1.4 | -3.21 / -3.21 (-3847.00) | +1.49 / +1.47 (+19.00) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 11 | 7 | 14.7 | 0.00 | -14.68 (-18.79) | 2.3 | -16.75 / -16.86 (-18.40) | +12.73 / +12.75 (+18.92) | insufficient | insufficient ! |
| KXNATGASD | 0-2h | 0-10 | 48 | 7 | 3.4 | 0.00 | -3.40 (-21.19) | 2.7 | -5.04 / -5.12 (-18.30) | +1.92 / +2.00 (+18.14) | insufficient | insufficient ! |
| KXGOLDD | 2-6h | 0-10 | 35 | 7 | 2.9 | 0.00 | -2.93 (-24.13) | 1.1 | -3.72 / -3.75 (-33.17) | +2.21 / +2.20 (+16.37) | insufficient | insufficient ! |
| KXCOPPERD | 24-72h | 90-100 | 12 | 5 | 93.8 | 1.00 | +6.25 (+14.47) | 3.0 | +4.43 / +4.38 (+15.62) | -8.25 / -8.25 (-13.41) | insufficient ! | insufficient |
| KXAAAGASCDIA | 72h+ | 0-10 | 13 | 7 | 4.2 | 0.00 | -4.23 (-5.21) | 6.3 | -7.86 / -7.40 (-4.75) | +1.00 / +1.00 (+15.00) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 7 | 7 | 61.1 | 1.00 | +38.93 (+20.65) | 68.1 | +4.53 / +4.53 (+14.22) | -74.33 / -74.33 (-20.64) | insufficient ! | insufficient |
| KXHORMUZPEAK | 0-2h | 0-10 | 6 | 2 | 6.8 | 0.00 | -6.75 (-7.10) | 8.2 | -11.51 / -12.84 (-6.40) | +2.48 / +2.61 (+14.08) | insufficient | insufficient ! |
| KXHORMUZMAX | 6-24h | 10-25 | 2 | 2 | 15.8 | 0.00 | -15.75 (-21.00) | 3.5 | -18.52 / -18.52 (-35.27) | +13.15 / +13.15 (+13.84) | insufficient | insufficient ! |
| KXGOLDD | 2-6h | 90-100 | 24 | 7 | 96.4 | 1.00 | +3.60 (+17.45) | 1.5 | +2.68 / +2.69 (+13.40) | -4.62 / -4.60 (-18.28) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDIN | 72h+ | 0-10 | 15 | 6 | 3.2 | 0.00 | -3.23 (-5.83) | 4.3 | -5.75 / -5.52 (-5.16) | +0.99 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDMS | 72h+ | 0-10 | 10 | 4 | 3.4 | 0.00 | -3.35 (-13.75) | 4.5 | -5.96 / -5.86 (-14.15) | +1.02 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXEIACRUDEW | 6-24h | 50-75 | 4 | 2 | 65.5 | 1.00 | +34.50 (+138.00) | 12.5 | +26.85 / +26.85 (+12.42) | -42.41 / -42.41 (-15.31) | insufficient ! | insufficient |
| KXHORMUZMAX | 2-6h | 50-75 | 2 | 2 | 58.2 | 1.00 | +41.75 (+167.00) | 20.5 | +29.98 / +29.98 (+12.31) | -53.74 / -53.74 (-26.94) | insufficient ! | insufficient |
| KXHORMUZWEEKLY | 24-72h | 25-50 | 4 | 2 | 39.1 | 0.00 | -39.12 (-14.90) | 4.2 | -42.90 / -42.90 (-18.67) | +35.45 / +35.45 (+12.12) | insufficient | insufficient ! |
| KXNATGASD | 6-24h | 10-25 | 46 | 6 | 17.4 | 0.00 | -17.40 (-13.17) | 3.3 | -20.12 / -22.27 (-14.19) | +14.84 / +16.70 (+12.12) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 75-90 | 6 | 6 | 82.8 | 1.00 | +17.25 (+12.11) | 1.2 | +15.69 / +15.69 (+11.50) | -18.86 / -18.86 (-12.68) | insufficient ! | insufficient |
| KXHORMUZPEAK | 0-2h | 25-50 | 3 | 2 | 38.3 | 0.00 | -38.33 (-8.43) | 22.0 | -50.99 / -47.14 (-4.08) | +26.16 / +27.00 (+10.78) | insufficient | insufficient ! |
| KXHORMUZWEEKLY | 6-24h | 75-90 | 4 | 2 | 81.4 | 1.00 | +18.63 (+10.22) | 7.7 | +13.87 / +14.58 (+10.22) | -23.71 / -24.92 (-10.27) | insufficient ! | insufficient |
| ALL | 72h+ | 90-100 | 51 | 35 | 94.8 | 1.00 | +5.19 (+15.84) | 5.6 | +2.21 / +2.17 (+10.18) | -8.51 / -9.88 (-14.31) | unproven ! | no edge |
| KXAAAGASCDHI | 72h+ | 0-10 | 15 | 9 | 5.5 | 0.00 | -5.50 (-12.63) | 8.6 | -10.41 / -10.21 (-11.97) | +1.12 / +1.14 (+10.09) | insufficient | insufficient ! |
| KXAAAGASCDOR | 72h+ | 0-10 | 18 | 9 | 2.9 | 0.00 | -2.89 (-9.28) | 3.7 | -5.04 / -5.02 (-7.74) | +0.98 / +1.03 (+10.00) | insufficient | insufficient ! |
| KXHORMUZPEAK | 24-72h | 25-50 | 3 | 2 | 35.0 | 0.00 | -35.00 (-11.33) | 1.3 | -37.25 / -36.32 (-13.03) | +32.78 / +31.72 (+9.94) | insufficient | insufficient ! |
| KXSILVERD | 6-24h | 0-10 | 42 | 7 | 3.4 | 0.00 | -3.40 (-14.23) | 1.6 | -4.47 / -4.73 (-19.77) | +2.44 / +2.75 (+9.68) | insufficient | insufficient ! |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 6360 | 780 | 42.8 | 0.40 | -2.70 (-4.32) | 14.5 | -10.70 / -16.45 (-21.71) | -5.21 / -11.06 (-16.23) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 51 | 11 | 26.5 | 0.22 | -4.98 (-2.65) | 40.2 | -26.11 / -27.08 (-5.97) | -15.46 / -16.06 (-7.67) | no edge | no edge |
| KXAAAGASCDAL | ALL | ALL | 40 | 11 | 30.8 | 0.28 | -3.29 (-2.48) | 31.6 | -19.75 / -20.08 (-5.94) | -13.03 / -13.64 (-8.61) | no edge | no edge |
| KXAAAGASCDAR | ALL | ALL | 45 | 11 | 26.8 | 0.24 | -2.36 (-0.07) | 26.5 | -16.34 / -15.10 (-4.68) | -11.48 / -14.73 (-3.63) | no edge | no edge |
| KXAAAGASCDAZ | ALL | ALL | 46 | 11 | 32.2 | 0.24 | -8.33 (-4.07) | 40.9 | -29.52 / -28.70 (-7.41) | -12.53 / -13.57 (-5.19) | no edge | no edge |
| KXAAAGASCDCA | ALL | ALL | 48 | 11 | 26.4 | 0.23 | -3.52 (-2.04) | 32.5 | -20.37 / -20.29 (-7.14) | -13.15 / -14.12 (-6.36) | no edge | no edge |
| KXAAAGASCDCO | ALL | ALL | 48 | 11 | 25.6 | 0.23 | -2.69 (-2.05) | 32.6 | -19.73 / -20.25 (-5.97) | -13.99 / -14.96 (-5.87) | no edge | no edge |
| KXAAAGASCDCT | ALL | ALL | 36 | 11 | 35.2 | 0.31 | -4.63 (-1.28) | 44.9 | -27.85 / -28.40 (-7.56) | -18.37 / -22.23 (-6.11) | no edge | no edge |
| KXAAAGASCDDE | ALL | ALL | 52 | 11 | 27.1 | 0.21 | -5.93 (-3.08) | 36.8 | -25.09 / -24.83 (-6.91) | -12.87 / -13.27 (-6.88) | no edge | no edge |
| KXAAAGASCDFL | ALL | ALL | 46 | 11 | 25.2 | 0.24 | -1.33 (-0.29) | 34.0 | -18.95 / -20.86 (-4.41) | -15.99 / -19.40 (-4.60) | no edge | no edge |
| KXAAAGASCDGA | ALL | ALL | 41 | 11 | 30.0 | 0.27 | -3.12 (-0.78) | 36.2 | -21.87 / -22.55 (-6.11) | -15.50 / -19.16 (-4.75) | no edge | no edge |
| KXAAAGASCDHI | ALL | ALL | 53 | 11 | 28.5 | 0.21 | -7.79 (-4.34) | 41.5 | -29.44 / -29.78 (-6.90) | -13.33 / -13.64 (-7.32) | no edge | no edge |
| KXAAAGASCDIA | ALL | ALL | 42 | 11 | 32.9 | 0.26 | -6.74 (-3.85) | 41.1 | -28.14 / -29.23 (-5.31) | -14.27 / -15.28 (-6.39) | no edge | no edge |
| KXAAAGASCDID | ALL | ALL | 47 | 11 | 27.4 | 0.23 | -3.95 (-2.91) | 32.7 | -21.11 / -21.04 (-7.12) | -12.90 / -13.38 (-8.07) | no edge | no edge |
| KXAAAGASCDIL | ALL | ALL | 44 | 11 | 30.6 | 0.25 | -5.61 (-1.56) | 35.0 | -23.78 / -24.04 (-4.98) | -12.42 / -15.66 (-4.56) | no edge | no edge |
| KXAAAGASCDIN | ALL | ALL | 36 | 10 | 29.1 | 0.28 | -1.31 (-1.95) | 24.5 | -14.25 / -16.18 (-4.76) | -11.36 / -13.02 (-3.64) | no edge | no edge |
| KXAAAGASCDKS | ALL | ALL | 45 | 11 | 26.2 | 0.24 | -1.79 (-0.43) | 30.3 | -17.57 / -17.40 (-4.58) | -13.78 / -15.73 (-5.46) | no edge | no edge |
| KXAAAGASCDKY | ALL | ALL | 44 | 11 | 30.9 | 0.25 | -5.85 (-1.63) | 33.5 | -23.20 / -21.38 (-3.72) | -11.32 / -12.44 (-4.90) | no edge | no edge |
| KXAAAGASCDLA | ALL | ALL | 39 | 11 | 30.3 | 0.28 | -2.12 (-0.36) | 37.6 | -21.58 / -20.66 (-5.11) | -17.14 / -18.85 (-8.42) | no edge | no edge |
| KXAAAGASCDMA | ALL | ALL | 38 | 11 | 32.7 | 0.29 | -3.72 (-0.92) | 36.2 | -22.57 / -21.28 (-5.20) | -14.96 / -16.90 (-5.02) | no edge | no edge |
| KXAAAGASCDMD | ALL | ALL | 45 | 11 | 28.8 | 0.24 | -4.34 (-2.55) | 32.4 | -21.31 / -22.70 (-4.63) | -12.35 / -13.35 (-5.16) | no edge | no edge |
| KXAAAGASCDME | ALL | ALL | 41 | 11 | 29.7 | 0.27 | -2.87 (-0.69) | 36.8 | -21.94 / -22.53 (-4.93) | -15.96 / -18.94 (-5.36) | no edge | no edge |
| KXAAAGASCDMI | ALL | ALL | 40 | 11 | 30.3 | 0.28 | -2.84 (-1.83) | 26.6 | -16.77 / -16.29 (-3.79) | -10.84 / -11.38 (-4.31) | no edge | no edge |
| KXAAAGASCDMN | ALL | ALL | 39 | 11 | 30.6 | 0.28 | -2.38 (-0.84) | 33.2 | -19.73 / -20.40 (-5.59) | -14.68 / -16.89 (-5.16) | no edge | no edge |
| KXAAAGASCDMO | ALL | ALL | 37 | 11 | 32.3 | 0.30 | -2.58 (-0.82) | 36.1 | -21.44 / -22.87 (-6.22) | -16.02 / -19.26 (-5.39) | no edge | no edge |
| KXAAAGASCDMS | ALL | ALL | 38 | 11 | 33.5 | 0.29 | -4.58 (-1.99) | 42.5 | -26.66 / -25.69 (-5.88) | -17.20 / -18.16 (-7.49) | no edge | no edge |
| KXAAAGASCDMT | ALL | ALL | 45 | 11 | 26.3 | 0.24 | -1.89 (-1.63) | 33.4 | -19.24 / -21.72 (-6.51) | -15.21 / -17.73 (-4.68) | no edge | no edge |
| KXAAAGASCDNC | ALL | ALL | 45 | 11 | 30.8 | 0.24 | -6.37 (-3.66) | 31.8 | -22.96 / -24.60 (-5.10) | -10.08 / -11.06 (-5.06) | no edge | no edge |
| KXAAAGASCDND | ALL | ALL | 45 | 11 | 30.4 | 0.24 | -5.98 (-2.21) | 42.9 | -28.34 / -26.77 (-5.31) | -15.86 / -16.16 (-8.93) | no edge | no edge |
| KXAAAGASCDNE | ALL | ALL | 49 | 11 | 27.7 | 0.22 | -5.26 (-1.95) | 34.0 | -23.06 / -22.13 (-4.89) | -12.16 / -13.17 (-5.39) | no edge | no edge |
| KXAAAGASCDNH | ALL | ALL | 38 | 11 | 31.9 | 0.29 | -2.99 (-1.03) | 38.7 | -23.10 / -24.37 (-6.04) | -16.86 / -19.59 (-6.17) | no edge | no edge |
| KXAAAGASCDNJ | ALL | ALL | 37 | 11 | 33.4 | 0.30 | -3.64 (-1.81) | 34.9 | -21.82 / -23.32 (-6.43) | -14.36 / -15.86 (-5.05) | no edge | no edge |
| KXAAAGASCDNM | ALL | ALL | 44 | 11 | 30.3 | 0.25 | -5.34 (-1.75) | 31.6 | -21.78 / -21.88 (-3.30) | -10.91 / -12.03 (-4.76) | no edge | no edge |
| KXAAAGASCDNV | ALL | ALL | 49 | 11 | 29.2 | 0.22 | -6.71 (-2.97) | 40.3 | -27.69 / -26.82 (-4.99) | -13.87 / -13.92 (-7.10) | no edge | no edge |
| KXAAAGASCDNY | ALL | ALL | 36 | 11 | 32.0 | 0.31 | -1.44 (-0.93) | 37.1 | -20.72 / -23.52 (-6.26) | -17.66 / -20.11 (-6.11) | no edge | no edge |
| KXAAAGASCDOH | ALL | ALL | 31 | 11 | 39.3 | 0.35 | -3.81 (+0.08) | 37.9 | -23.42 / -18.63 (-3.15) | -15.59 / -19.20 (-3.98) | no edge | no edge |
| KXAAAGASCDOK | ALL | ALL | 53 | 11 | 27.0 | 0.21 | -6.21 (-4.82) | 34.5 | -24.09 / -24.50 (-6.90) | -11.37 / -11.37 (-7.20) | no edge | no edge |
| KXAAAGASCDOR | ALL | ALL | 45 | 11 | 27.7 | 0.24 | -3.21 (-1.38) | 36.3 | -22.07 / -21.91 (-5.36) | -15.36 / -15.86 (-7.04) | no edge | no edge |
| KXAAAGASCDPA | ALL | ALL | 35 | 11 | 35.3 | 0.31 | -3.91 (-0.76) | 37.2 | -23.27 / -22.28 (-6.77) | -15.24 / -18.19 (-5.25) | no edge | no edge |
| KXAAAGASCDRI | ALL | ALL | 38 | 11 | 32.1 | 0.29 | -3.11 (-1.62) | 42.1 | -24.85 / -25.59 (-6.67) | -18.41 / -19.85 (-7.08) | no edge | no edge |
| KXAAAGASCDSC | ALL | ALL | 40 | 11 | 29.5 | 0.28 | -1.98 (-0.12) | 33.0 | -19.08 / -19.82 (-4.60) | -14.97 / -19.17 (-4.61) | no edge | no edge |
| KXAAAGASCDSD | ALL | ALL | 50 | 11 | 28.1 | 0.22 | -6.10 (-5.57) | 36.2 | -24.95 / -24.87 (-7.13) | -12.34 / -12.57 (-7.08) | no edge | no edge |
| KXAAAGASCDTN | ALL | ALL | 43 | 11 | 29.4 | 0.26 | -3.81 (-2.36) | 32.8 | -20.90 / -20.41 (-5.75) | -13.01 / -13.70 (-5.73) | no edge | no edge |
| KXAAAGASCDTX | ALL | ALL | 41 | 11 | 29.1 | 0.27 | -2.23 (-0.45) | 34.6 | -20.25 / -20.68 (-6.26) | -15.50 / -18.38 (-4.89) | no edge | no edge |
| KXAAAGASCDUT | ALL | ALL | 39 | 11 | 29.9 | 0.28 | -1.73 (-0.13) | 33.7 | -19.16 / -18.30 (-3.82) | -15.55 / -17.61 (-5.72) | no edge | no edge |
| KXAAAGASCDVA | ALL | ALL | 41 | 11 | 29.2 | 0.27 | -2.39 (-0.95) | 32.2 | -19.22 / -19.67 (-5.55) | -14.22 / -16.13 (-5.40) | no edge | no edge |
| KXAAAGASD | ALL | ALL | 127 | 11 | 43.0 | 0.46 | +2.64 (+0.83) | 1.6 | +1.45 / +2.85 (+0.59) | -3.81 / -5.12 (-1.08) | no edge | no edge |
| KXAAAGASW | ALL | ALL | 36 | 2 | 43.4 | 0.47 | +3.82 (+0.67) | 1.3 | +2.71 / +13.99 (+0.62) | -4.91 / -16.22 (-0.72) | insufficient | insufficient |
| KXAAAGASWNJ | ALL | ALL | 18 | 1 | 66.8 | 0.78 | +11.03 (-) | 26.3 | -2.51 / -2.51 (-) | -24.92 / -24.92 (-) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 279 | 7 | 48.6 | 0.47 | -1.30 (-0.29) | 2.0 | -3.06 / -3.74 (-0.54) | -0.46 / +0.25 (+0.04) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 252 | 7 | 55.3 | 0.61 | +5.45 (+1.07) | 2.6 | +3.41 / +3.15 (+0.65) | -7.50 / -7.22 (-1.49) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 149 | 11 | 46.8 | 0.48 | +1.56 (+0.66) | 3.2 | -0.48 / +0.28 (+0.09) | -3.61 / -4.17 (-1.18) | no edge | no edge |
| KXDIESELW | ALL | ALL | 33 | 2 | 46.3 | 0.45 | -0.89 (+0.47) | 2.3 | -2.49 / +0.76 (+0.15) | -0.72 / -4.36 (-0.76) | insufficient | insufficient |
| KXEIACRUDEW | ALL | ALL | 93 | 2 | 64.5 | 0.78 | +14.02 (+2.23) | 14.8 | +5.73 / +5.39 (+0.52) | -22.42 / -22.35 (-10.76) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 396 | 7 | 50.1 | 0.44 | -6.39 (-1.23) | 1.6 | -7.89 / -7.53 (-1.53) | +4.90 / +4.55 (+0.93) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 45 | 1 | 51.1 | 0.51 | -0.00 (-) | 1.8 | -1.70 / -1.70 (-) | -1.70 / -1.70 (-) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 59 | 2 | 15.5 | 0.15 | -0.29 (-1.26) | 5.2 | -3.60 / -3.89 (-2.53) | -2.91 / -3.09 (-3.16) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 74 | 2 | 35.9 | 0.28 | -7.54 (-1.06) | 7.1 | -11.94 / -11.05 (-2.01) | +3.24 / +2.12 (+0.31) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 128 | 2 | 51.5 | 0.51 | -0.71 (+0.05) | 11.2 | -7.18 / -6.18 (-0.87) | -5.74 / -6.99 (-0.79) | insufficient | insufficient |
| KXHORMUZZERO | ALL | ALL | 3 | 1 | 3.7 | 0.00 | -3.67 (-) | 4.7 | -6.40 / -6.40 (-) | +1.24 / +1.24 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 933 | 7 | 50.2 | 0.46 | -4.46 (-0.49) | 3.5 | -7.12 / -4.90 (-1.02) | +1.80 / -0.31 (-0.07) | insufficient | insufficient |
| KXNATGASW | ALL | ALL | 35 | 1 | 36.6 | 0.40 | +3.36 (-) | 3.5 | +0.83 / +0.83 (-) | -5.84 / -5.84 (-) | insufficient ! | insufficient |
| KXPALLADIUM15M | ALL | ALL | 45 | 45 | 50.6 | 0.47 | -3.98 (-0.74) | 1.4 | -5.64 / -5.64 (-1.04) | +2.31 / +2.31 (+0.43) | no edge | no edge |
| KXPALLADIUMH | ALL | ALL | 418 | 50 | 44.6 | 0.40 | -4.17 (-2.14) | 13.6 | -11.94 / -16.88 (-4.29) | -3.55 / +0.01 (+0.00) | no edge | no edge |
| KXPLATINUM15M | ALL | ALL | 42 | 42 | 51.7 | 0.52 | +0.65 (+0.13) | 1.4 | -0.92 / -0.92 (-0.18) | -2.23 / -2.23 (-0.44) | no edge | no edge |
| KXPLATINUMH | ALL | ALL | 490 | 54 | 49.9 | 0.49 | -0.73 (+0.51) | 12.0 | -7.51 / -5.88 (-1.62) | -6.06 / -9.49 (-2.57) | no edge | no edge |
| KXSILVERD | ALL | ALL | 319 | 7 | 49.9 | 0.46 | -3.46 (-0.67) | 1.7 | -5.06 / -5.78 (-0.93) | +1.86 / +2.58 (+0.42) | insufficient | insufficient |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 19 | 1 | 51.0 | 0.58 | +6.87 (-) | 1.4 | +5.47 / +5.47 (-) | -8.26 / -8.26 (-) | insufficient ! | insufficient |
| KXSPRLVL | ALL | ALL | 7 | 2 | 57.9 | 0.57 | -0.79 (-0.26) | 20.4 | -11.68 / -13.79 (-0.93) | -10.08 / -10.29 (-6.85) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 36 | 6 | 38.8 | 0.36 | -2.67 (+0.28) | 5.8 | -6.29 / -1.73 (-0.21) | -0.93 / -6.31 (-0.75) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 304 | 7 | 46.7 | 0.39 | -7.56 (-1.32) | 2.3 | -9.41 / -9.56 (-1.63) | +5.72 / +5.86 (+1.01) | insufficient | insufficient |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 32 | 1 | 14.0 | 0.16 | +1.59 (-) | 2.2 | -0.17 / -0.17 (-) | -3.24 / -3.24 (-) | insufficient | insufficient |
