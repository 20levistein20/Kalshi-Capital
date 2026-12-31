# Calibration and hold-to-settlement edge scan

Generated 2026-12-31 01:01Z. Frames 3518 [0 from the permanent panel, 3000 hourly candle frames from Kalshi's history] (2026-08-14 23:00Z to 2026-12-31 00:25Z). Settled markets 52208 (23941 observed). Observations 58140, events 1707.
Dropped: one_sided_or_missing_quote 36518, non_binary_outcomes 0, markets_without_pre_close_frame 10, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 26016 closed recorded markets have a result.
Multiple comparisons: m = 1140 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 4.09 (Bonferroni, alpha 0.05).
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
- 51778 of 58140 observations are HOURLY CANDLE CLOSES from Kalshi's history (the best bid and ask at the end of an hour, no size, no depth, traded markets only): the ask was there, the size behind it is unknown. A cell that passes here is a lead to test forward on recorded frames, never a seat on its own.

## Top 40 of 1276 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXTTFD | 72h+ | 50-75 | 6 | 2 | 61.6 | 0.00 | -61.58 (-246.00) | 8.2 | -67.22 / -67.18 (-571.77) | +55.81 / +55.69 (+144.64) | insufficient | insufficient ! |
| KXNATGASW | 0-2h | 10-25 | 3 | 3 | 16.8 | 0.00 | -16.83 (-28.01) | 3.0 | -19.38 / -19.38 (-21.08) | +14.42 / +14.42 (+45.53) | insufficient | insufficient ! |
| KXAAAGASM | 72h+ | 50-75 | 3 | 2 | 62.0 | 0.00 | -62.00 (-23.29) | 4.0 | -65.61 / -64.38 (-17.48) | +58.32 / +57.81 (+38.03) | insufficient | insufficient ! |
| KXNATGASMON | 24-72h | 50-75 | 2 | 2 | 58.2 | 0.00 | -58.25 (-25.89) | 5.5 | -62.66 / -62.66 (-21.21) | +53.77 / +53.77 (+35.61) | insufficient | insufficient ! |
| KXAAAGASM | 24-72h | 50-75 | 2 | 2 | 67.8 | 0.00 | -67.75 (-10.84) | 9.5 | -73.82 / -73.82 (-7.26) | +61.36 / +61.36 (+30.15) | insufficient | insufficient ! |
| KXCOPPERW | 0-2h | 50-75 | 5 | 5 | 62.3 | 1.00 | +37.70 (+26.89) | 2.6 | +34.78 / +34.78 (+29.32) | -40.66 / -40.66 (-24.37) | insufficient ! | insufficient |
| KXBRENTW | 0-2h | 75-90 | 4 | 4 | 79.1 | 1.00 | +20.88 (+23.23) | 1.7 | +18.88 / +18.88 (+24.15) | -22.94 / -22.94 (-19.91) | insufficient ! | insufficient |
| KXSILVERMON | 6-24h | 25-50 | 3 | 3 | 46.8 | 0.00 | -46.83 (-21.62) | 7.0 | -52.08 / -52.08 (-19.08) | +41.62 / +41.62 (+23.84) | insufficient | insufficient ! |
| KXAAAGASCDND | 72h+ | 0-10 | 11 | 7 | 4.1 | 0.00 | -4.09 (-6.91) | 6.0 | -7.55 / -7.83 (-6.07) | +1.01 / +0.97 (+22.00) | insufficient | insufficient ! |
| KXEIACRUDEW | 24-72h | 10-25 | 22 | 11 | 18.6 | 0.00 | -18.59 (-21.39) | 2.1 | -20.73 / -21.62 (-21.80) | +16.54 / +17.13 (+19.84) | no edge | unproven ! |
| KXDIESELMON | 72h+ | 10-25 | 5 | 2 | 14.1 | 0.00 | -14.10 (-3.00) | 19.0 | -24.80 / -31.89 (-2.70) | +4.30 / +4.44 (+19.83) | insufficient | insufficient ! |
| KXSILVERMON | 72h+ | 10-25 | 6 | 3 | 17.4 | 0.00 | -17.42 (-19.86) | 5.2 | -21.11 / -20.94 (-14.75) | +13.96 / +14.33 (+19.50) | insufficient | insufficient ! |
| KXBRENTW | 2-6h | 50-75 | 10 | 10 | 59.7 | 1.00 | +40.30 (+17.98) | 2.8 | +37.26 / +37.26 (+17.80) | -43.37 / -43.37 (-18.15) | unproven ! | no edge |
| KXSPRLVL | 6-24h | 10-25 | 2 | 2 | 11.2 | 0.00 | -11.25 (-9.00) | 5.5 | -14.84 / -14.84 (-4.71) | +7.95 / +7.95 (+16.91) | insufficient | insufficient ! |
| KXGOLDW | 0-2h | 75-90 | 3 | 3 | 86.2 | 1.00 | +13.83 (+23.02) | 5.0 | +10.63 / +10.63 (+16.87) | -17.29 / -17.29 (-8.92) | insufficient ! | insufficient |
| KXEIACRUDEW | 72h+ | 10-25 | 20 | 9 | 17.9 | 0.00 | -17.93 (-22.19) | 4.5 | -21.27 / -21.71 (-20.31) | +14.78 / +15.25 (+16.65) | insufficient | insufficient ! |
| KXAAAGASM | 6-24h | 75-90 | 2 | 2 | 82.2 | 1.00 | +17.75 (+71.00) | 3.5 | +15.06 / +15.06 (+15.76) | -20.60 / -20.60 (-13.17) | insufficient ! | insufficient |
| KXSILVERMON | 24-72h | 25-50 | 5 | 4 | 41.6 | 0.00 | -41.60 (-20.33) | 6.8 | -46.69 / -47.71 (-25.05) | +36.60 / +37.74 (+15.09) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 0-10 | 91 | 17 | 3.6 | 0.00 | -3.60 (-12.84) | 3.4 | -5.66 / -5.82 (-10.22) | +1.77 / +1.86 (+15.04) | no edge | unproven ! |
| KXAAAGASCDIA | 72h+ | 0-10 | 13 | 7 | 4.2 | 0.00 | -4.23 (-5.21) | 6.3 | -7.86 / -7.40 (-4.75) | +1.00 / +1.00 (+15.00) | insufficient | insufficient ! |
| KXUSGASCPI | 24-72h | 10-25 | 3 | 2 | 16.3 | 0.00 | -16.33 (-7.35) | 25.3 | -30.39 / -28.86 (-6.25) | +3.42 / +3.50 (+14.87) | insufficient | insufficient ! |
| KXBRENTMON | 72h+ | 75-90 | 4 | 3 | 84.2 | 1.00 | +15.75 (+16.08) | 2.0 | +13.87 / +14.26 (+14.78) | -17.73 / -18.34 (-14.58) | insufficient ! | insufficient |
| KXGOLDW | 0-2h | 25-50 | 3 | 3 | 37.5 | 1.00 | +62.50 (+15.46) | 1.0 | +60.37 / +60.37 (+14.69) | -64.61 / -64.61 (-16.29) | insufficient ! | insufficient |
| KXMAXSHIPSHORMUZ | 72h+ | 50-75 | 2 | 2 | 62.8 | 1.00 | +37.25 (+8.76) | 14.5 | +28.53 / +28.53 (+14.67) | -46.16 / -46.16 (-4.36) | insufficient ! | insufficient |
| KXBRENTD | 72h+ | 0-10 | 19 | 8 | 6.7 | 0.00 | -6.68 (-14.94) | 3.3 | -8.85 / -8.98 (-14.35) | +4.72 / +4.94 (+14.38) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 7 | 7 | 61.1 | 1.00 | +38.93 (+20.65) | 68.1 | +4.53 / +4.53 (+14.22) | -74.33 / -74.33 (-20.64) | insufficient ! | insufficient |
| KXNATGASMON | 72h+ | 0-10 | 22 | 4 | 4.4 | 0.00 | -4.43 (-24.30) | 5.1 | -7.46 / -7.33 (-15.81) | +1.74 / +1.74 (+14.20) | insufficient | insufficient ! |
| KXSILVERW | 2-6h | 10-25 | 4 | 4 | 14.2 | 0.00 | -14.25 (-16.69) | 2.5 | -16.42 / -16.42 (-18.11) | +12.21 / +12.21 (+14.12) | insufficient | insufficient ! |
| KXGOLDMON | 72h+ | 0-10 | 35 | 4 | 3.6 | 0.00 | -3.60 (-16.49) | 3.1 | -5.49 / -5.59 (-14.00) | +1.92 / +1.96 (+14.01) | insufficient | insufficient ! |
| KXCOPPERD | 0-2h | 90-100 | 131 | 64 | 96.7 | 1.00 | +3.26 (+20.55) | 2.4 | +1.91 / +1.90 (+13.95) | -4.76 / -4.83 (-22.47) | unproven ! | no edge |
| KXHORMUZMAX | 6-24h | 10-25 | 2 | 2 | 15.8 | 0.00 | -15.75 (-21.00) | 3.5 | -18.52 / -18.52 (-35.27) | +13.15 / +13.15 (+13.84) | insufficient | insufficient ! |
| KXSILVERD | 72h+ | 0-10 | 56 | 13 | 5.5 | 0.00 | -5.54 (-18.63) | 4.0 | -8.00 / -8.22 (-19.09) | +3.31 / +3.41 (+13.79) | no edge | unproven ! |
| KXWTIMAX | 6-24h | 75-90 | 8 | 2 | 83.1 | 1.00 | +16.88 (+46.27) | 21.0 | +5.96 / +6.08 (+13.06) | -28.73 / -28.79 (-121.12) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDIN | 72h+ | 0-10 | 15 | 6 | 3.2 | 0.00 | -3.23 (-5.83) | 4.3 | -5.75 / -5.52 (-5.16) | +0.99 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDMS | 72h+ | 0-10 | 10 | 4 | 3.4 | 0.00 | -3.35 (-13.75) | 4.5 | -5.96 / -5.86 (-14.15) | +1.02 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXHORMUZMAX | 2-6h | 50-75 | 2 | 2 | 58.2 | 1.00 | +41.75 (+167.00) | 20.5 | +29.98 / +29.98 (+12.31) | -53.74 / -53.74 (-26.94) | insufficient ! | insufficient |
| KXCOPPERW | 2-6h | 0-10 | 55 | 17 | 3.7 | 0.00 | -3.75 (-18.06) | 2.3 | -5.22 / -5.40 (-20.05) | +2.42 / +2.46 (+12.23) | no edge | unproven ! |
| KXSILVERW | 6-24h | 10-25 | 13 | 13 | 17.7 | 0.00 | -17.73 (-12.91) | 2.2 | -19.90 / -19.90 (-13.57) | +15.66 / +15.66 (+12.06) | no edge | unproven ! |
| KXCOPPERMON | 72h+ | 0-10 | 45 | 4 | 3.8 | 0.00 | -3.76 (-12.63) | 3.8 | -6.04 / -6.06 (-9.79) | +1.72 / +1.77 (+11.83) | insufficient | insufficient ! |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 58140 | 1707 | 47.2 | 0.46 | -1.02 (-3.51) | 7.7 | -5.60 / -9.89 (-21.11) | -3.53 / -7.10 (-16.49) | no edge | no edge |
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
| KXAAAGASD | ALL | ALL | 2262 | 131 | 46.7 | 0.46 | -0.52 (+0.41) | 2.2 | -2.11 / -1.01 (-0.99) | -1.07 / -1.84 (-1.81) | no edge | no edge |
| KXAAAGASM | ALL | ALL | 136 | 4 | 39.8 | 0.37 | -2.99 (-0.34) | 4.8 | -5.87 / -4.20 (-0.77) | +0.10 / -0.51 (-0.09) | insufficient | insufficient |
| KXAAAGASMAXM | ALL | ALL | 72 | 3 | 23.1 | 0.28 | +4.65 (+0.48) | 3.1 | +2.66 / +0.18 (+0.07) | -6.58 / -2.78 (-0.73) | insufficient | insufficient |
| KXAAAGASMINM | ALL | ALL | 83 | 4 | 50.2 | 0.55 | +5.17 (+1.56) | 2.5 | +3.57 / +2.51 (+1.14) | -6.82 / -5.16 (-1.90) | insufficient | insufficient |
| KXAAAGASW | ALL | ALL | 869 | 19 | 42.3 | 0.45 | +2.32 (+1.26) | 4.6 | -0.46 / +1.12 (+0.44) | -5.06 / -5.50 (-1.93) | no edge | no edge |
| KXAAAGASWNJ | ALL | ALL | 18 | 1 | 66.8 | 0.78 | +11.03 (-) | 26.3 | -2.51 / -2.51 (-) | -24.92 / -24.92 (-) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 4209 | 71 | 50.8 | 0.50 | -1.23 (-0.12) | 5.4 | -4.80 / -3.80 (-1.83) | -2.34 / -3.31 (-1.49) | no edge | no edge |
| KXBRENTMON | ALL | ALL | 231 | 4 | 48.1 | 0.47 | -1.38 (-0.84) | 3.8 | -3.85 / -3.63 (-2.27) | -1.05 / -1.17 (-0.89) | insufficient | insufficient |
| KXBRENTW | ALL | ALL | 755 | 18 | 47.5 | 0.50 | +2.05 (+0.80) | 2.7 | +0.07 / +0.10 (+0.04) | -4.02 / -4.09 (-1.55) | no edge | no edge |
| KXCOPPERD | ALL | ALL | 4629 | 74 | 42.4 | 0.41 | -1.53 (-1.01) | 6.5 | -5.48 / -5.62 (-3.40) | -2.36 / -2.41 (-1.57) | no edge | no edge |
| KXCOPPERMON | ALL | ALL | 284 | 4 | 41.9 | 0.42 | -0.39 (-0.26) | 6.8 | -4.35 / -4.30 (-2.53) | -3.55 / -3.18 (-1.13) | insufficient | insufficient |
| KXCOPPERW | ALL | ALL | 1365 | 18 | 44.2 | 0.42 | -2.27 (-0.52) | 3.6 | -4.80 / -4.09 (-1.39) | -0.23 / -1.00 (-0.34) | no edge | no edge |
| KXDIESELD | ALL | ALL | 2987 | 131 | 52.7 | 0.53 | +0.72 (+0.99) | 12.5 | -6.04 / -4.82 (-3.78) | -7.56 / -7.00 (-5.62) | no edge | no edge |
| KXDIESELMON | ALL | ALL | 111 | 4 | 45.7 | 0.45 | -0.69 (-0.04) | 20.2 | -11.30 / -8.85 (-1.54) | -9.95 / -8.78 (-2.72) | insufficient | insufficient |
| KXDIESELW | ALL | ALL | 788 | 19 | 51.6 | 0.51 | -0.29 (-0.55) | 10.5 | -6.07 / -5.54 (-5.10) | -5.52 / -3.91 (-1.59) | no edge | no edge |
| KXEIACRUDEW | ALL | ALL | 742 | 15 | 51.5 | 0.53 | +1.48 (+0.39) | 10.9 | -5.10 / -6.35 (-1.15) | -8.03 / -11.09 (-1.50) | no edge | no edge |
| KXERCOTHOUM | ALL | ALL | 18 | 1 | 29.7 | 0.28 | -1.92 (-) | 6.2 | -5.40 / -5.40 (-) | -1.35 / -1.35 (-) | insufficient | insufficient |
| KXERCOTNORTHM | ALL | ALL | 20 | 1 | 13.8 | 0.05 | -8.82 (-) | 5.8 | -12.27 / -12.27 (-) | +5.68 / +5.68 (-) | insufficient | insufficient ! |
| KXERCOTWESTM | ALL | ALL | 3 | 1 | 35.7 | 0.33 | -2.33 (-) | 6.7 | -6.07 / -6.07 (-) | -1.25 / -1.25 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 5893 | 74 | 50.7 | 0.47 | -3.27 (-2.06) | 5.3 | -6.62 / -6.89 (-3.89) | -0.08 / +0.11 (+0.06) | no edge | no edge |
| KXGOLDMON | ALL | ALL | 219 | 4 | 49.2 | 0.40 | -9.46 (-2.62) | 3.6 | -11.85 / -12.14 (-3.17) | +7.09 / +7.36 (+2.03) | insufficient | insufficient |
| KXGOLDW | ALL | ALL | 1438 | 18 | 50.6 | 0.46 | -4.86 (-1.30) | 2.7 | -6.88 / -6.97 (-1.83) | +2.85 / +2.95 (+0.78) | no edge | no edge |
| KXHORMUZMAX | ALL | ALL | 59 | 2 | 15.5 | 0.15 | -0.29 (-1.26) | 5.2 | -3.60 / -3.89 (-2.53) | -2.91 / -3.09 (-3.16) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 573 | 18 | 33.4 | 0.36 | +3.06 (+0.27) | 3.8 | +0.53 / -1.15 (-0.24) | -5.55 / -3.71 (-0.75) | no edge | no edge |
| KXHORMUZWEEKLY | ALL | ALL | 937 | 19 | 40.4 | 0.45 | +4.62 (+0.89) | 4.5 | +1.69 / +0.61 (+0.15) | -7.52 / -6.24 (-1.62) | no edge | no edge |
| KXHORMUZZERO | ALL | ALL | 3 | 1 | 3.7 | 0.00 | -3.67 (-) | 4.7 | -6.40 / -6.40 (-) | +1.24 / +1.24 (-) | insufficient | insufficient ! |
| KXMAXSHIPSHORMUZ | ALL | ALL | 96 | 5 | 22.8 | 0.36 | +13.65 (+1.34) | 10.0 | +8.10 / +8.02 (+1.06) | -19.12 / -17.74 (-1.49) | insufficient | insufficient |
| KXNATGASD | ALL | ALL | 9147 | 68 | 49.0 | 0.50 | +1.44 (+0.73) | 11.4 | -5.23 / -4.88 (-2.26) | -8.08 / -7.86 (-3.80) | no edge | no edge |
| KXNATGASMON | ALL | ALL | 159 | 4 | 54.0 | 0.51 | -3.08 (-0.42) | 6.3 | -6.83 / -5.87 (-1.09) | -0.74 / -1.54 (-0.31) | insufficient | insufficient |
| KXNATGASW | ALL | ALL | 714 | 18 | 43.5 | 0.44 | +0.52 (+0.17) | 5.2 | -2.71 / -2.48 (-0.97) | -3.72 / -3.32 (-1.23) | no edge | no edge |
| KXPALLADIUM15M | ALL | ALL | 46 | 46 | 51.3 | 0.48 | -3.49 (-0.66) | 1.4 | -5.15 / -5.15 (-0.97) | +1.83 / +1.83 (+0.34) | no edge | no edge |
| KXPALLADIUMH | ALL | ALL | 418 | 50 | 44.6 | 0.40 | -4.17 (-2.14) | 13.6 | -11.94 / -16.88 (-4.29) | -3.55 / +0.01 (+0.00) | no edge | no edge |
| KXPLATINUM15M | ALL | ALL | 43 | 43 | 52.6 | 0.53 | +0.91 (+0.18) | 1.3 | -0.66 / -0.66 (-0.13) | -2.47 / -2.47 (-0.49) | no edge | no edge |
| KXPLATINUMH | ALL | ALL | 490 | 54 | 49.9 | 0.49 | -0.73 (+0.51) | 12.0 | -7.51 / -5.88 (-1.62) | -6.06 / -9.49 (-2.57) | no edge | no edge |
| KXSILVERD | ALL | ALL | 5254 | 74 | 49.9 | 0.46 | -4.04 (-2.30) | 6.1 | -7.84 / -7.88 (-4.13) | +0.25 / +0.42 (+0.24) | no edge | no edge |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERMON | ALL | ALL | 199 | 4 | 44.6 | 0.34 | -10.39 (-2.33) | 4.6 | -13.26 / -14.23 (-2.81) | +7.53 / +8.43 (+1.81) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 742 | 18 | 49.3 | 0.43 | -6.32 (-1.87) | 2.6 | -8.25 / -7.93 (-2.47) | +4.39 / +4.06 (+1.26) | no edge | no edge |
| KXSPRLVL | ALL | ALL | 242 | 18 | 47.9 | 0.52 | +4.56 (+1.71) | 20.5 | -6.30 / -6.51 (-1.77) | -15.41 / -16.60 (-5.55) | no edge | no edge |
| KXTTFD | ALL | ALL | 425 | 24 | 50.9 | 0.54 | +2.96 (+0.74) | 21.0 | -8.50 / -4.81 (-0.72) | -14.45 / -13.78 (-2.38) | no edge | no edge |
| KXTTFMON | ALL | ALL | 22 | 1 | 41.6 | 0.45 | +3.84 (-) | 10.7 | -2.47 / -2.47 (-) | -10.04 / -10.04 (-) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 126 | 5 | 47.6 | 0.44 | -3.13 (-0.33) | 14.9 | -11.50 / -11.89 (-0.82) | -5.23 / -1.73 (-0.11) | insufficient | insufficient |
| KXUSGASCPI | ALL | ALL | 124 | 4 | 57.0 | 0.51 | -6.21 (-1.34) | 23.4 | -18.51 / -18.41 (-5.42) | -6.37 / -5.44 (-0.70) | insufficient | insufficient |
| KXWTI | ALL | ALL | 7597 | 89 | 53.2 | 0.52 | -1.20 (-0.35) | 2.7 | -3.27 / -2.65 (-1.52) | -0.89 / -1.45 (-0.85) | no edge | no edge |
| KXWTIHIGHM | ALL | ALL | 4 | 1 | 68.4 | 1.00 | +31.63 (-) | 29.2 | +16.18 / +16.18 (-) | -47.10 / -47.10 (-) | insufficient ! | insufficient |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIMAX | ALL | ALL | 365 | 4 | 33.4 | 0.41 | +7.74 (+0.52) | 17.3 | -1.59 / -6.27 (-0.83) | -16.92 / -13.26 (-1.79) | insufficient | insufficient |
| KXWTIMIN | ALL | ALL | 107 | 4 | 32.1 | 0.49 | +16.48 (+0.47) | 9.9 | +10.77 / +0.05 (+0.00) | -22.05 / -10.36 (-0.85) | insufficient | insufficient |
| KXWTIW | ALL | ALL | 1189 | 18 | 7.9 | 0.08 | -0.37 (-2.12) | 2.5 | -2.11 / -2.02 (-11.82) | -1.22 / -1.31 (-9.95) | no edge | no edge |
