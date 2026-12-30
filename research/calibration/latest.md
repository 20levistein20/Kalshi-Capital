# Calibration and hold-to-settlement edge scan

Generated 2026-12-30 00:09Z. Frames 470 [0 from the permanent panel] (2026-12-19 23:36Z to 2026-12-29 23:50Z). Settled markets 12580 (3703 observed). Observations 5474, events 656.
Dropped: one_sided_or_missing_quote 2874, non_binary_outcomes 0, markets_without_pre_close_frame 0, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 3104 closed recorded markets have a result.
Multiple comparisons: m = 198 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.66 (Bonferroni, alpha 0.05).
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

## Top 40 of 758 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXHORMUZWEEKLY | 6-24h | 50-75 | 3 | 2 | 66.3 | 1.00 | +33.67 (+20.38) | 7.3 | +28.53 / +28.53 (+11413.00) | -38.92 / -37.83 (-11.55) | insufficient ! | insufficient |
| KXHORMUZWEEKLY | 2-6h | 90-100 | 4 | 2 | 95.0 | 1.00 | +5.00 (+14.50) | 2.0 | +3.73 / +3.73 (+2239.00) | -6.39 / -6.04 (-8.63) | insufficient ! | insufficient |
| KXNATGASD | 6-24h | 0-10 | 38 | 2 | 4.8 | 0.00 | -4.82 (-38.10) | 3.9 | -7.23 / -7.20 (-23.45) | +2.65 / +2.65 (+76.50) | insufficient | insufficient ! |
| KXNATGASD | 2-6h | 75-90 | 28 | 5 | 82.5 | 1.00 | +17.54 (+52.60) | 3.1 | +15.03 / +15.00 (+59.87) | -20.18 / -20.20 (-43.58) | insufficient ! | insufficient |
| KXHORMUZPEAK | 2-6h | 25-50 | 3 | 2 | 37.8 | 0.00 | -37.83 (-7.05) | 14.3 | -46.67 / -43.39 (-4.40) | +29.27 / +29.08 (+52.64) | insufficient | insufficient ! |
| KXHORMUZPEAK | 24-72h | 0-10 | 5 | 2 | 5.9 | 0.00 | -5.90 (-95.00) | 1.4 | -7.03 / -7.19 (-26.76) | +4.85 / +4.78 (+39.43) | insufficient | insufficient ! |
| KXWTI | 72h+ | 25-50 | 5 | 2 | 36.5 | 0.00 | -36.50 (-34.84) | 3.8 | -40.02 / -39.78 (-33.59) | +33.06 / +32.88 (+36.84) | insufficient | insufficient ! |
| KXHORMUZPEAK | 2-6h | 10-25 | 4 | 2 | 13.0 | 0.00 | -13.00 (-6.00) | 9.0 | -18.50 / -16.23 (-3.58) | +7.95 / +8.11 (+26.02) | insufficient | insufficient ! |
| KXAAAGASCDND | 72h+ | 0-10 | 11 | 7 | 4.1 | 0.00 | -4.09 (-6.91) | 6.0 | -7.55 / -7.83 (-6.07) | +1.01 / +0.97 (+22.00) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 10-25 | 11 | 6 | 16.7 | 0.00 | -16.73 (-24.24) | 1.1 | -18.26 / -18.04 (-27.82) | +15.24 / +14.96 (+21.09) | insufficient | insufficient ! |
| KXHORMUZPEAK | 0-2h | 50-75 | 2 | 2 | 63.5 | 1.00 | +36.50 (+12.17) | 52.0 | +9.84 / +9.84 (+20.94) | -64.12 / -64.12 (-10.04) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 10-25 | 38 | 6 | 16.9 | 0.00 | -16.92 (-21.26) | 4.3 | -20.15 / -19.60 (-18.42) | +13.89 / +14.02 (+20.79) | insufficient | insufficient ! |
| KXWTI | 72h+ | 50-75 | 4 | 2 | 61.4 | 0.00 | -61.38 (-21.35) | 3.8 | -64.87 / -64.87 (-23.96) | +57.83 / +57.83 (+19.10) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 15 | 6 | 3.5 | 0.00 | -3.50 (-8.21) | 4.9 | -6.32 / -6.26 (-6.68) | +0.99 / +0.98 (+19.00) | insufficient | insufficient ! |
| KXHORMUZWEEKLY | 24-72h | 0-10 | 5 | 2 | 2.3 | 0.00 | -2.30 (-55.00) | 1.4 | -3.21 / -3.21 (-3847.00) | +1.49 / +1.47 (+19.00) | insufficient | insufficient ! |
| KXGOLDD | 6-24h | 0-10 | 40 | 6 | 3.5 | 0.00 | -3.52 (-19.64) | 1.4 | -4.54 / -4.61 (-20.07) | +2.61 / +2.65 (+18.89) | insufficient | insufficient ! |
| KXAAAGASCDKS | 72h+ | 0-10 | 18 | 8 | 3.0 | 0.00 | -3.00 (-7.58) | 3.9 | -5.28 / -5.14 (-6.69) | +0.98 / +0.99 (+17.00) | insufficient | insufficient ! |
| KXCOPPERD | 6-24h | 10-25 | 9 | 6 | 14.7 | 0.00 | -14.72 (-15.95) | 2.6 | -16.94 / -17.03 (-15.95) | +12.63 / +12.68 (+15.98) | insufficient | insufficient ! |
| KXGOLDD | 2-6h | 0-10 | 30 | 6 | 3.0 | 0.00 | -2.98 (-23.41) | 1.1 | -3.77 / -3.80 (-32.49) | +2.27 / +2.26 (+15.64) | insufficient | insufficient ! |
| KXCOPPERD | 24-72h | 90-100 | 8 | 4 | 94.1 | 1.00 | +5.88 (+12.17) | 3.0 | +4.08 / +4.20 (+15.57) | -7.86 / -8.05 (-10.71) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 0-10 | 41 | 6 | 3.3 | 0.00 | -3.32 (-19.10) | 2.5 | -4.89 / -4.98 (-17.28) | +1.91 / +2.00 (+15.33) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 7 | 7 | 61.1 | 1.00 | +38.93 (+20.65) | 68.1 | +4.53 / +4.53 (+14.22) | -74.33 / -74.33 (-20.64) | insufficient ! | insufficient |
| KXHORMUZPEAK | 0-2h | 0-10 | 6 | 2 | 6.8 | 0.00 | -6.75 (-7.10) | 8.2 | -11.51 / -12.84 (-6.40) | +2.48 / +2.61 (+14.08) | insufficient | insufficient ! |
| KXHORMUZMAX | 6-24h | 10-25 | 2 | 2 | 15.8 | 0.00 | -15.75 (-21.00) | 3.5 | -18.52 / -18.52 (-35.27) | +13.15 / +13.15 (+13.84) | insufficient | insufficient ! |
| KXAAAGASCDHI | 72h+ | 0-10 | 14 | 8 | 5.4 | 0.00 | -5.39 (-12.09) | 8.5 | -10.25 / -9.90 (-11.01) | +1.06 / +1.05 (+13.75) | insufficient | insufficient ! |
| KXAAAGASCDMD | 72h+ | 0-10 | 15 | 8 | 2.8 | 0.00 | -2.80 (-12.18) | 3.3 | -4.77 / -4.83 (-9.93) | +1.05 / +1.05 (+13.75) | insufficient | insufficient ! |
| KXSILVERD | 2-6h | 25-50 | 4 | 4 | 39.0 | 1.00 | +61.00 (+13.78) | 1.0 | +58.87 / +58.87 (+13.11) | -63.12 / -63.12 (-14.49) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDIN | 72h+ | 0-10 | 15 | 6 | 3.2 | 0.00 | -3.23 (-5.83) | 4.3 | -5.75 / -5.52 (-5.16) | +0.99 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDMS | 72h+ | 0-10 | 10 | 4 | 3.4 | 0.00 | -3.35 (-13.75) | 4.5 | -5.96 / -5.86 (-14.15) | +1.02 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXHORMUZMAX | 2-6h | 50-75 | 2 | 2 | 58.2 | 1.00 | +41.75 (+167.00) | 20.5 | +29.98 / +29.98 (+12.31) | -53.74 / -53.74 (-26.94) | insufficient ! | insufficient |
| KXHORMUZWEEKLY | 24-72h | 25-50 | 4 | 2 | 39.1 | 0.00 | -39.12 (-14.90) | 4.2 | -42.90 / -42.90 (-18.67) | +35.45 / +35.45 (+12.12) | insufficient | insufficient ! |
| KXGOLDD | 2-6h | 90-100 | 21 | 6 | 96.4 | 1.00 | +3.57 (+14.86) | 1.5 | +2.62 / +2.62 (+11.77) | -4.62 / -4.59 (-15.44) | insufficient ! | insufficient |
| KXSILVERD | 2-6h | 75-90 | 5 | 5 | 82.0 | 1.00 | +18.00 (+12.14) | 1.2 | +16.39 / +16.39 (+11.42) | -19.66 / -19.66 (-12.82) | insufficient ! | insufficient |
| KXCOPPERD | 24-72h | 10-25 | 9 | 5 | 17.0 | 0.00 | -17.00 (-12.63) | 3.6 | -19.84 / -18.35 (-14.05) | +14.33 / +13.11 (+11.14) | insufficient | insufficient ! |
| KXNATGASD | 6-24h | 10-25 | 33 | 5 | 17.8 | 0.00 | -17.83 (-12.24) | 3.5 | -20.67 / -22.98 (-13.42) | +15.16 / +17.24 (+11.07) | insufficient | insufficient ! |
| KXHORMUZPEAK | 0-2h | 25-50 | 3 | 2 | 38.3 | 0.00 | -38.33 (-8.43) | 22.0 | -50.99 / -47.14 (-4.08) | +26.16 / +27.00 (+10.78) | insufficient | insufficient ! |
| KXAAAGASCDOK | 72h+ | 0-10 | 22 | 9 | 3.5 | 0.00 | -3.50 (-7.56) | 4.7 | -6.25 / -6.29 (-6.67) | +1.06 / +1.06 (+10.25) | insufficient | insufficient ! |
| KXAAAGASCDGA | 72h+ | 25-50 | 8 | 6 | 40.1 | 0.00 | -40.06 (-16.15) | 76.6 | -79.42 / -80.02 (-16.40) | +1.63 / +1.63 (+10.25) | insufficient | insufficient ! |
| KXHORMUZWEEKLY | 6-24h | 75-90 | 4 | 2 | 81.4 | 1.00 | +18.63 (+10.22) | 7.7 | +13.87 / +14.58 (+10.22) | -23.71 / -24.92 (-10.27) | insufficient ! | insufficient |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 5474 | 656 | 42.9 | 0.40 | -3.18 (-5.03) | 15.0 | -11.45 / -17.93 (-22.36) | -5.00 / -11.54 (-16.31) | no edge | no edge |
| KXAAAGASCDAK | ALL | ALL | 46 | 10 | 26.5 | 0.22 | -4.77 (-2.32) | 41.3 | -26.43 / -27.48 (-5.50) | -16.18 / -16.78 (-7.72) | no edge | no edge |
| KXAAAGASCDAL | ALL | ALL | 35 | 10 | 32.0 | 0.29 | -3.47 (-2.33) | 33.1 | -20.64 / -20.74 (-5.65) | -13.54 / -14.06 (-8.32) | no edge | no edge |
| KXAAAGASCDAR | ALL | ALL | 40 | 10 | 27.0 | 0.25 | -2.03 (+0.10) | 26.3 | -15.90 / -14.63 (-4.15) | -11.69 / -15.22 (-3.42) | no edge | no edge |
| KXAAAGASCDAZ | ALL | ALL | 42 | 10 | 32.7 | 0.24 | -8.85 (-4.03) | 43.0 | -31.12 / -30.30 (-7.76) | -13.08 / -14.25 (-5.10) | no edge | no edge |
| KXAAAGASCDCA | ALL | ALL | 45 | 10 | 25.7 | 0.22 | -3.52 (-1.81) | 30.4 | -19.31 / -18.70 (-7.18) | -12.10 / -12.63 (-6.93) | no edge | no edge |
| KXAAAGASCDCO | ALL | ALL | 43 | 10 | 26.1 | 0.23 | -2.80 (-1.91) | 32.2 | -19.59 / -20.18 (-5.38) | -13.66 / -14.78 (-5.26) | no edge | no edge |
| KXAAAGASCDCT | ALL | ALL | 31 | 10 | 37.6 | 0.32 | -5.37 (-1.28) | 47.5 | -29.86 / -29.71 (-7.63) | -18.92 / -22.96 (-5.83) | no edge | no edge |
| KXAAAGASCDDE | ALL | ALL | 47 | 10 | 26.6 | 0.21 | -5.34 (-2.63) | 37.6 | -24.87 / -24.60 (-6.21) | -13.81 / -14.19 (-7.57) | no edge | no edge |
| KXAAAGASCDFL | ALL | ALL | 41 | 10 | 26.0 | 0.24 | -1.57 (-0.32) | 35.2 | -19.83 / -21.77 (-4.24) | -16.37 / -20.06 (-4.35) | no edge | no edge |
| KXAAAGASCDGA | ALL | ALL | 37 | 10 | 29.8 | 0.27 | -2.80 (-0.53) | 38.0 | -22.42 / -23.13 (-5.74) | -16.69 / -20.62 (-4.96) | no edge | no edge |
| KXAAAGASCDHI | ALL | ALL | 49 | 10 | 28.5 | 0.20 | -8.07 (-4.17) | 40.8 | -29.37 / -29.72 (-6.23) | -12.69 / -12.87 (-6.85) | no edge | no edge |
| KXAAAGASCDIA | ALL | ALL | 37 | 10 | 34.1 | 0.27 | -7.08 (-3.65) | 43.1 | -29.46 / -30.32 (-5.08) | -14.94 / -15.88 (-6.21) | no edge | no edge |
| KXAAAGASCDID | ALL | ALL | 43 | 10 | 27.7 | 0.23 | -4.44 (-3.27) | 33.2 | -21.81 / -21.78 (-6.89) | -12.61 / -13.11 (-7.25) | no edge | no edge |
| KXAAAGASCDIL | ALL | ALL | 43 | 10 | 29.4 | 0.23 | -6.17 (-4.06) | 35.0 | -24.36 / -26.54 (-5.81) | -11.83 / -13.47 (-4.60) | no edge | no edge |
| KXAAAGASCDIN | ALL | ALL | 36 | 10 | 29.1 | 0.28 | -1.31 (-1.95) | 24.5 | -14.25 / -16.18 (-4.76) | -11.36 / -13.02 (-3.64) | no edge | no edge |
| KXAAAGASCDKS | ALL | ALL | 42 | 10 | 26.1 | 0.24 | -2.29 (-0.74) | 30.5 | -18.16 / -18.22 (-4.44) | -13.35 / -15.32 (-4.86) | no edge | no edge |
| KXAAAGASCDKY | ALL | ALL | 42 | 10 | 30.0 | 0.24 | -6.15 (-1.67) | 34.7 | -24.12 / -23.14 (-3.83) | -11.62 / -13.19 (-4.92) | no edge | no edge |
| KXAAAGASCDLA | ALL | ALL | 34 | 10 | 32.1 | 0.29 | -2.68 (-0.43) | 40.5 | -23.63 / -21.96 (-5.18) | -18.03 / -19.62 (-8.45) | no edge | no edge |
| KXAAAGASCDMA | ALL | ALL | 35 | 10 | 31.7 | 0.29 | -3.09 (-0.52) | 35.4 | -21.59 / -20.00 (-4.65) | -15.22 / -17.39 (-4.73) | no edge | no edge |
| KXAAAGASCDMD | ALL | ALL | 41 | 10 | 29.3 | 0.24 | -4.88 (-2.74) | 32.9 | -22.09 / -23.64 (-4.44) | -12.05 / -13.16 (-4.61) | no edge | no edge |
| KXAAAGASCDME | ALL | ALL | 39 | 10 | 29.4 | 0.26 | -3.73 (-1.58) | 35.9 | -22.33 / -23.36 (-4.70) | -14.62 / -16.63 (-5.62) | no edge | no edge |
| KXAAAGASCDMI | ALL | ALL | 38 | 10 | 29.6 | 0.26 | -3.26 (-2.72) | 26.8 | -17.28 / -17.23 (-3.71) | -10.47 / -10.73 (-3.79) | no edge | no edge |
| KXAAAGASCDMN | ALL | ALL | 34 | 10 | 31.8 | 0.29 | -2.38 (-0.73) | 32.8 | -19.50 / -20.31 (-5.04) | -14.50 / -16.99 (-4.70) | no edge | no edge |
| KXAAAGASCDMO | ALL | ALL | 34 | 10 | 32.1 | 0.29 | -2.74 (-0.78) | 37.3 | -22.20 / -23.88 (-6.11) | -16.45 / -20.08 (-5.21) | no edge | no edge |
| KXAAAGASCDMS | ALL | ALL | 35 | 10 | 33.5 | 0.29 | -4.97 (-2.02) | 42.8 | -27.18 / -26.20 (-5.46) | -16.93 / -17.93 (-6.72) | no edge | no edge |
| KXAAAGASCDMT | ALL | ALL | 40 | 10 | 27.2 | 0.25 | -2.19 (-1.70) | 34.4 | -20.06 / -22.63 (-6.38) | -15.44 / -18.16 (-4.37) | no edge | no edge |
| KXAAAGASCDNC | ALL | ALL | 40 | 10 | 31.2 | 0.25 | -6.25 (-3.28) | 33.5 | -23.66 / -25.33 (-4.80) | -11.03 / -11.91 (-5.35) | no edge | no edge |
| KXAAAGASCDND | ALL | ALL | 40 | 10 | 31.5 | 0.25 | -6.54 (-2.16) | 44.0 | -29.43 / -27.48 (-4.98) | -15.86 / -16.19 (-8.09) | no edge | no edge |
| KXAAAGASCDNE | ALL | ALL | 46 | 10 | 27.3 | 0.22 | -5.53 (-1.92) | 35.2 | -23.92 / -23.35 (-4.85) | -12.42 / -13.66 (-5.16) | no edge | no edge |
| KXAAAGASCDNH | ALL | ALL | 36 | 10 | 31.8 | 0.28 | -4.01 (-2.81) | 37.8 | -23.71 / -25.59 (-6.02) | -15.41 / -17.25 (-7.27) | no edge | no edge |
| KXAAAGASCDNJ | ALL | ALL | 34 | 10 | 33.8 | 0.29 | -4.34 (-2.17) | 33.9 | -21.96 / -23.62 (-5.92) | -13.12 / -14.62 (-4.58) | no edge | no edge |
| KXAAAGASCDNM | ALL | ALL | 42 | 10 | 29.8 | 0.24 | -6.01 (-2.33) | 32.1 | -22.70 / -23.83 (-3.40) | -10.46 / -11.19 (-4.25) | no edge | no edge |
| KXAAAGASCDNV | ALL | ALL | 46 | 10 | 28.6 | 0.22 | -6.87 (-2.78) | 41.4 | -28.40 / -27.81 (-4.76) | -14.24 / -14.48 (-6.98) | no edge | no edge |
| KXAAAGASCDNY | ALL | ALL | 33 | 10 | 30.8 | 0.30 | -0.55 (-0.42) | 37.8 | -20.15 / -23.18 (-5.60) | -18.84 / -21.66 (-6.74) | no edge | no edge |
| KXAAAGASCDOH | ALL | ALL | 29 | 10 | 38.6 | 0.34 | -4.14 (+0.05) | 40.1 | -24.88 / -20.27 (-3.22) | -16.36 / -20.68 (-4.08) | no edge | no edge |
| KXAAAGASCDOK | ALL | ALL | 49 | 10 | 26.5 | 0.20 | -6.05 (-4.28) | 34.7 | -24.06 / -24.51 (-6.25) | -11.63 / -11.70 (-6.85) | no edge | no edge |
| KXAAAGASCDOR | ALL | ALL | 42 | 10 | 27.1 | 0.24 | -3.27 (-1.27) | 35.0 | -21.51 / -21.13 (-4.76) | -14.66 / -14.92 (-6.58) | no edge | no edge |
| KXAAAGASCDPA | ALL | ALL | 33 | 10 | 35.5 | 0.30 | -5.21 (-2.09) | 36.2 | -24.06 / -23.49 (-6.95) | -13.44 / -15.52 (-6.34) | no edge | no edge |
| KXAAAGASCDRI | ALL | ALL | 35 | 10 | 30.9 | 0.29 | -2.34 (-1.16) | 40.2 | -23.16 / -23.69 (-6.43) | -18.25 / -19.80 (-6.39) | no edge | no edge |
| KXAAAGASCDSC | ALL | ALL | 35 | 10 | 31.0 | 0.29 | -2.47 (-0.18) | 34.1 | -20.10 / -20.61 (-4.41) | -15.02 / -19.62 (-4.30) | no edge | no edge |
| KXAAAGASCDSD | ALL | ALL | 45 | 10 | 28.5 | 0.22 | -6.26 (-5.18) | 36.1 | -25.10 / -25.00 (-6.49) | -12.15 / -12.42 (-6.35) | no edge | no edge |
| KXAAAGASCDTN | ALL | ALL | 40 | 10 | 29.3 | 0.25 | -4.26 (-2.71) | 33.9 | -21.91 / -21.70 (-5.94) | -13.09 / -13.87 (-5.26) | no edge | no edge |
| KXAAAGASCDTX | ALL | ALL | 37 | 10 | 29.6 | 0.27 | -2.57 (-0.48) | 35.1 | -20.86 / -21.29 (-5.93) | -15.44 / -18.62 (-4.49) | no edge | no edge |
| KXAAAGASCDUT | ALL | ALL | 34 | 10 | 31.3 | 0.29 | -1.90 (-0.11) | 34.7 | -19.79 / -18.64 (-3.52) | -15.89 / -18.05 (-5.36) | no edge | no edge |
| KXAAAGASCDVA | ALL | ALL | 37 | 10 | 28.8 | 0.27 | -1.78 (-0.57) | 34.2 | -19.58 / -20.05 (-5.14) | -15.74 / -17.73 (-6.34) | no edge | no edge |
| KXAAAGASD | ALL | ALL | 112 | 10 | 40.7 | 0.44 | +3.09 (+0.85) | 1.5 | +1.92 / +3.34 (+0.63) | -4.24 / -5.57 (-1.06) | no edge | no edge |
| KXAAAGASW | ALL | ALL | 36 | 2 | 43.4 | 0.47 | +3.82 (+0.67) | 1.3 | +2.71 / +13.99 (+0.62) | -4.91 / -16.22 (-0.72) | insufficient | insufficient |
| KXAAAGASWNJ | ALL | ALL | 18 | 1 | 66.8 | 0.78 | +11.03 (-) | 26.3 | -2.51 / -2.51 (-) | -24.92 / -24.92 (-) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 239 | 6 | 50.3 | 0.51 | +0.33 (-0.06) | 1.9 | -1.40 / -2.20 (-0.28) | -2.07 / -1.24 (-0.16) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 23 | 1 | 50.7 | 0.43 | -7.17 (-) | 3.0 | -9.35 / -9.35 (-) | +4.97 / +4.97 (-) | insufficient | insufficient ! |
| KXCOPPERD | ALL | ALL | 213 | 6 | 55.0 | 0.58 | +2.75 (+0.54) | 2.5 | +0.76 / +0.69 (+0.14) | -4.75 / -4.68 (-0.96) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 36 | 1 | 66.0 | 0.78 | +11.79 (-) | 5.2 | +8.30 / +8.30 (-) | -15.35 / -15.35 (-) | insufficient ! | insufficient |
| KXDIESELD | ALL | ALL | 136 | 10 | 47.0 | 0.49 | +2.22 (+0.82) | 3.3 | +0.11 / +0.97 (+0.28) | -4.35 / -5.00 (-1.32) | no edge | no edge |
| KXDIESELW | ALL | ALL | 33 | 2 | 46.3 | 0.45 | -0.89 (+0.47) | 2.3 | -2.49 / +0.76 (+0.15) | -0.72 / -4.36 (-0.76) | insufficient | insufficient |
| KXEIACRUDEW | ALL | ALL | 45 | 1 | 54.6 | 0.62 | +7.62 (-) | 23.5 | -5.05 / -5.05 (-) | -20.27 / -20.27 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 334 | 6 | 50.0 | 0.44 | -6.00 (-0.97) | 1.6 | -7.48 / -7.11 (-1.23) | +4.52 / +4.15 (+0.72) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 45 | 1 | 51.1 | 0.51 | -0.00 (-) | 1.8 | -1.70 / -1.70 (-) | -1.70 / -1.70 (-) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 59 | 2 | 15.5 | 0.15 | -0.29 (-1.26) | 5.2 | -3.60 / -3.89 (-2.53) | -2.91 / -3.09 (-3.16) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 74 | 2 | 35.9 | 0.28 | -7.54 (-1.06) | 7.1 | -11.94 / -11.05 (-2.01) | +3.24 / +2.12 (+0.31) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 128 | 2 | 51.5 | 0.51 | -0.71 (+0.05) | 11.2 | -7.18 / -6.18 (-0.87) | -5.74 / -6.99 (-0.79) | insufficient | insufficient |
| KXHORMUZZERO | ALL | ALL | 3 | 1 | 3.7 | 0.00 | -3.67 (-) | 4.7 | -6.40 / -6.40 (-) | +1.24 / +1.24 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 821 | 6 | 53.5 | 0.48 | -5.63 (-0.62) | 3.5 | -8.29 / -5.97 (-1.08) | +2.95 / +0.76 (+0.14) | insufficient | insufficient |
| KXNATGASW | ALL | ALL | 35 | 1 | 36.6 | 0.40 | +3.36 (-) | 3.5 | +0.83 / +0.83 (-) | -5.84 / -5.84 (-) | insufficient ! | insufficient |
| KXPALLADIUM15M | ALL | ALL | 28 | 28 | 46.8 | 0.39 | -7.50 (-1.02) | 1.4 | -9.10 / -9.10 (-1.23) | +5.90 / +5.90 (+0.81) | no edge | no edge |
| KXPALLADIUMH | ALL | ALL | 284 | 32 | 45.8 | 0.38 | -8.14 (-2.50) | 13.6 | -15.93 / -21.11 (-4.18) | +0.39 / +4.34 (+0.84) | no edge | no edge |
| KXPLATINUM15M | ALL | ALL | 26 | 26 | 45.2 | 0.46 | +1.00 (+0.17) | 1.2 | -0.49 / -0.49 (-0.08) | -2.48 / -2.48 (-0.41) | no edge | no edge |
| KXPLATINUMH | ALL | ALL | 351 | 36 | 53.0 | 0.50 | -2.81 (+0.43) | 11.9 | -9.59 / -6.35 (-1.24) | -4.02 / -10.58 (-2.09) | no edge | no edge |
| KXSILVERD | ALL | ALL | 278 | 6 | 49.2 | 0.49 | -0.66 (-0.18) | 1.7 | -2.23 / -2.70 (-0.42) | -0.90 / -0.42 (-0.07) | insufficient | insufficient |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 19 | 1 | 51.0 | 0.58 | +6.87 (-) | 1.4 | +5.47 / +5.47 (-) | -8.26 / -8.26 (-) | insufficient ! | insufficient |
| KXSPRLVL | ALL | ALL | 3 | 1 | 41.5 | 0.33 | -8.17 (-) | 38.3 | -28.62 / -28.62 (-) | -11.80 / -11.80 (-) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 33 | 5 | 36.4 | 0.33 | -3.06 (+0.24) | 5.5 | -6.57 / -1.43 (-0.14) | -0.40 / -6.23 (-0.60) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 264 | 6 | 46.9 | 0.42 | -4.81 (-0.80) | 2.3 | -6.68 / -6.56 (-1.10) | +2.96 / +2.85 (+0.48) | insufficient | insufficient |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 32 | 1 | 14.0 | 0.16 | +1.59 (-) | 2.2 | -0.17 / -0.17 (-) | -3.24 / -3.24 (-) | insufficient | insufficient |
