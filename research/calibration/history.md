# Calibration and hold-to-settlement edge scan

Generated 2026-12-26 14:49Z. Frames 3175 [0 from the permanent panel, 2863 hourly candle frames from Kalshi's history] (2026-08-21 22:00Z to 2026-12-26 14:44Z). Settled markets 30198 (19363 observed). Observations 48625, events 1131.
Dropped: one_sided_or_missing_quote 30032, non_binary_outcomes 0, markets_without_pre_close_frame 10, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 20160 closed recorded markets have a result.
Multiple comparisons: m = 812 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 4.01 (Bonferroni, alpha 0.05).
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
- 45560 of 48625 observations are HOURLY CANDLE CLOSES from Kalshi's history (the best bid and ask at the end of an hour, no size, no depth, traded markets only): the ask was there, the size behind it is unknown. A cell that passes here is a lead to test forward on recorded frames, never a seat on its own.

## Top 40 of 803 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASW | 0-2h | 10-25 | 3 | 3 | 16.8 | 0.00 | -16.83 (-28.01) | 3.0 | -19.38 / -19.38 (-21.08) | +14.42 / +14.42 (+45.53) | insufficient | insufficient ! |
| KXAAAGASCDAZ | 72h+ | 50-75 | 6 | 6 | 61.1 | 1.00 | +38.92 (+17.45) | 67.5 | +4.82 / +4.82 (+30.74) | -73.99 / -73.99 (-17.44) | insufficient ! | insufficient |
| KXCOPPERW | 0-2h | 50-75 | 5 | 5 | 62.3 | 1.00 | +37.70 (+26.89) | 2.6 | +34.78 / +34.78 (+29.32) | -40.66 / -40.66 (-24.37) | insufficient ! | insufficient |
| KXBRENTW | 0-2h | 75-90 | 4 | 4 | 79.1 | 1.00 | +20.88 (+23.23) | 1.7 | +18.88 / +18.88 (+24.15) | -22.94 / -22.94 (-19.91) | insufficient ! | insufficient |
| KXAAAGASCDOK | 72h+ | 0-10 | 13 | 5 | 2.7 | 0.00 | -2.65 (-6.09) | 3.2 | -4.52 / -4.24 (-4.93) | +1.00 / +0.98 (+21.00) | insufficient | insufficient ! |
| KXDIESELW | 0-2h | 50-75 | 3 | 3 | 65.3 | 1.00 | +34.67 (+5.16) | 20.0 | +23.36 / +23.36 (+18.16) | -46.09 / -46.09 (-3.13) | insufficient ! | insufficient |
| KXBRENTW | 2-6h | 50-75 | 10 | 10 | 59.7 | 1.00 | +40.30 (+17.98) | 2.8 | +37.26 / +37.26 (+17.80) | -43.37 / -43.37 (-18.15) | unproven ! | no edge |
| KXGOLDW | 0-2h | 75-90 | 3 | 3 | 86.2 | 1.00 | +13.83 (+23.02) | 5.0 | +10.63 / +10.63 (+16.87) | -17.29 / -17.29 (-8.92) | insufficient ! | insufficient |
| KXAAAGASCDMT | 72h+ | 0-10 | 12 | 5 | 3.4 | 0.00 | -3.42 (-4.87) | 4.7 | -6.12 / -6.39 (-4.16) | +1.01 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXAAAGASCDNJ | 72h+ | 0-10 | 8 | 5 | 3.0 | 0.00 | -3.00 (-7.46) | 3.8 | -5.20 / -5.09 (-6.06) | +1.05 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 0-10 | 91 | 17 | 3.6 | 0.00 | -3.60 (-12.84) | 3.4 | -5.66 / -5.82 (-10.22) | +1.77 / +1.86 (+15.04) | no edge | unproven ! |
| KXGOLDW | 0-2h | 25-50 | 3 | 3 | 37.5 | 1.00 | +62.50 (+15.46) | 1.0 | +60.37 / +60.37 (+14.69) | -64.61 / -64.61 (-16.29) | insufficient ! | insufficient |
| KXSILVERW | 2-6h | 10-25 | 4 | 4 | 14.2 | 0.00 | -14.25 (-16.69) | 2.5 | -16.42 / -16.42 (-18.11) | +12.21 / +12.21 (+14.12) | insufficient | insufficient ! |
| KXSILVERD | 72h+ | 0-10 | 53 | 12 | 5.5 | 0.00 | -5.52 (-17.12) | 3.8 | -7.92 / -8.10 (-17.94) | +3.36 / +3.49 (+13.66) | no edge | unproven ! |
| KXCOPPERD | 0-2h | 90-100 | 123 | 60 | 96.7 | 1.00 | +3.28 (+19.77) | 2.4 | +1.92 / +1.92 (+13.36) | -4.80 / -4.87 (-21.59) | unproven ! | no edge |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDND | 72h+ | 0-10 | 6 | 4 | 3.9 | 0.00 | -3.92 (-5.21) | 5.5 | -7.10 / -6.92 (-4.53) | +1.09 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 11 | 4 | 3.5 | 0.00 | -3.45 (-5.12) | 4.7 | -6.20 / -6.06 (-4.14) | +1.01 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXCOPPERW | 2-6h | 0-10 | 55 | 17 | 3.7 | 0.00 | -3.75 (-18.06) | 2.3 | -5.22 / -5.40 (-20.05) | +2.42 / +2.46 (+12.23) | no edge | unproven ! |
| KXSILVERW | 6-24h | 10-25 | 13 | 13 | 17.7 | 0.00 | -17.73 (-12.91) | 2.2 | -19.90 / -19.90 (-13.57) | +15.66 / +15.66 (+12.06) | no edge | unproven ! |
| KXGOLDD | 0-2h | 0-10 | 121 | 64 | 2.9 | 0.00 | -2.93 (-14.60) | 1.4 | -3.89 / -4.24 (-17.44) | +2.06 / +2.32 (+11.11) | no edge | unproven ! |
| KXAAAGASCDIN | 72h+ | 0-10 | 12 | 5 | 3.0 | 0.00 | -3.04 (-4.75) | 3.9 | -5.33 / -5.13 (-4.21) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXAAAGASCDKS | 72h+ | 0-10 | 11 | 5 | 3.1 | 0.00 | -3.09 (-5.12) | 4.0 | -5.43 / -5.44 (-4.56) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXAAAGASCDMD | 72h+ | 0-10 | 11 | 5 | 2.8 | 0.00 | -2.77 (-7.48) | 3.4 | -4.75 / -4.84 (-6.08) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXBRENTD | 0-2h | 0-10 | 93 | 58 | 4.0 | 0.00 | -4.01 (-15.95) | 2.5 | -5.62 / -5.74 (-19.29) | +2.57 / +2.64 (+10.77) | no edge | unproven ! |
| KXBRENTD | 72h+ | 0-10 | 14 | 6 | 6.8 | 0.00 | -6.75 (-12.58) | 3.5 | -9.05 / -9.44 (-13.85) | +4.67 / +4.99 (+10.72) | insufficient | insufficient ! |
| KXCOPPERW | 2-6h | 75-90 | 10 | 10 | 82.5 | 1.00 | +17.55 (+11.09) | 2.3 | +15.45 / +15.45 (+10.69) | -19.75 / -19.75 (-11.27) | unproven ! | no edge |
| KXBRENTW | 6-24h | 75-90 | 9 | 9 | 82.1 | 1.00 | +17.89 (+11.51) | 2.7 | +15.60 / +15.60 (+10.59) | -20.30 / -20.30 (-12.30) | insufficient ! | insufficient |
| KXNATGASW | 2-6h | 75-90 | 4 | 4 | 83.0 | 1.00 | +17.00 (+11.66) | 3.5 | +14.35 / +14.35 (+10.52) | -19.82 / -19.82 (-11.51) | insufficient ! | insufficient |
| KXCOPPERW | 72h+ | 0-10 | 103 | 13 | 4.4 | 0.00 | -4.42 (-13.88) | 4.4 | -7.04 / -7.71 (-13.45) | +2.07 / +2.44 (+10.19) | no edge | unproven ! |
| KXBRENTW | 6-24h | 90-100 | 50 | 18 | 96.4 | 1.00 | +3.64 (+14.79) | 1.8 | +2.54 / +2.64 (+9.98) | -4.87 / -5.01 (-19.14) | unproven ! | no edge |
| KXWTIW | 0-2h | 0-10 | 49 | 17 | 3.9 | 0.00 | -3.86 (-13.30) | 2.2 | -5.31 / -5.15 (-15.35) | +2.55 / +2.44 (+9.95) | no edge | unproven ! |
| KXAAAGASCDMN | 72h+ | 50-75 | 3 | 3 | 73.0 | 1.00 | +27.00 (+35.35) | 47.3 | +3.10 / +3.10 (+9.90) | -52.41 / -52.41 (-31.51) | insufficient ! | insufficient |
| KXAAAGASCDCA | 72h+ | 25-50 | 6 | 5 | 42.2 | 0.00 | -42.25 (-24.65) | 79.8 | -83.09 / -84.10 (-24.24) | +2.17 / +2.23 (+9.80) | insufficient | insufficient ! |
| KXSILVERD | 0-2h | 0-10 | 97 | 62 | 3.2 | 0.00 | -3.22 (-12.65) | 1.7 | -4.34 / -4.47 (-14.93) | +2.22 / +2.34 (+9.72) | no edge | unproven ! |
| KXCOPPERW | 2-6h | 90-100 | 47 | 18 | 96.2 | 1.00 | +3.76 (+13.33) | 2.6 | +2.30 / +2.46 (+9.37) | -5.38 / -5.57 (-15.78) | unproven ! | no edge |
| KXSILVERW | 72h+ | 0-10 | 65 | 16 | 3.8 | 0.00 | -3.78 (-14.63) | 2.8 | -5.55 / -6.05 (-17.89) | +2.21 / +2.34 (+9.17) | no edge | unproven ! |
| KXAAAGASCDOH | 72h+ | 50-75 | 2 | 2 | 55.2 | 1.00 | +44.75 (+35.80) | 80.5 | +4.20 / +4.20 (+9.02) | -85.89 / -85.89 (-45.09) | insufficient ! | insufficient |
| KXAAAGASCDAL | 72h+ | 25-50 | 5 | 4 | 35.3 | 0.00 | -35.30 (-5.99) | 66.2 | -69.62 / -67.99 (-6.20) | +2.05 / +2.09 (+9.00) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 90-100 | 52 | 17 | 96.7 | 1.00 | +3.30 (+15.55) | 2.5 | +1.90 / +1.95 (+8.94) | -4.86 / -5.00 (-19.81) | unproven ! | no edge |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 48625 | 1131 | 48.1 | 0.47 | -0.99 (-3.54) | 7.1 | -5.29 / -9.27 (-18.37) | -3.30 / -6.53 (-15.13) | no edge | no edge |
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
| KXAAAGASCDID | ALL | ALL | 25 | 6 | 29.8 | 0.24 | -5.82 (-3.04) | 37.6 | -25.45 / -24.71 (-5.88) | -13.51 / -14.28 (-4.98) | insufficient | insufficient |
| KXAAAGASCDIL | ALL | ALL | 32 | 7 | 29.6 | 0.22 | -7.73 (-4.63) | 32.7 | -24.79 / -26.49 (-4.76) | -9.14 / -9.84 (-4.28) | insufficient | insufficient |
| KXAAAGASCDIN | ALL | ALL | 26 | 7 | 28.3 | 0.27 | -1.38 (-1.62) | 23.6 | -13.84 / -15.19 (-4.37) | -10.78 / -11.50 (-3.28) | insufficient | insufficient |
| KXAAAGASCDKS | ALL | ALL | 29 | 7 | 27.6 | 0.24 | -3.50 (-0.82) | 30.2 | -19.29 / -18.45 (-3.40) | -12.03 / -14.16 (-3.67) | insufficient | insufficient |
| KXAAAGASCDKY | ALL | ALL | 29 | 7 | 31.0 | 0.24 | -6.90 (-1.28) | 33.9 | -24.43 / -22.40 (-2.65) | -10.48 / -11.91 (-4.29) | insufficient | insufficient |
| KXAAAGASCDLA | ALL | ALL | 23 | 6 | 31.7 | 0.26 | -5.59 (-0.94) | 44.6 | -28.60 / -26.56 (-4.50) | -17.11 / -19.31 (-5.11) | insufficient | insufficient |
| KXAAAGASCDMA | ALL | ALL | 25 | 7 | 32.9 | 0.28 | -4.88 (-0.69) | 39.2 | -25.24 / -23.17 (-4.22) | -15.30 / -18.39 (-3.59) | insufficient | insufficient |
| KXAAAGASCDMD | ALL | ALL | 27 | 7 | 28.2 | 0.26 | -2.30 (-1.63) | 28.1 | -17.02 / -20.61 (-3.17) | -12.27 / -14.11 (-3.88) | insufficient | insufficient |
| KXAAAGASCDME | ALL | ALL | 26 | 6 | 27.4 | 0.23 | -4.33 (-2.33) | 35.0 | -22.58 / -23.67 (-5.25) | -13.56 / -15.23 (-3.79) | insufficient | insufficient |
| KXAAAGASCDMI | ALL | ALL | 30 | 7 | 26.6 | 0.23 | -3.25 (-3.04) | 23.5 | -15.62 / -15.57 (-4.30) | -8.83 / -8.89 (-3.64) | insufficient | insufficient |
| KXAAAGASCDMN | ALL | ALL | 26 | 7 | 32.2 | 0.27 | -5.27 (-2.97) | 30.8 | -21.45 / -22.29 (-5.43) | -10.64 / -11.92 (-5.60) | insufficient | insufficient |
| KXAAAGASCDMO | ALL | ALL | 22 | 7 | 35.4 | 0.32 | -3.55 (-0.68) | 43.3 | -26.10 / -26.05 (-5.69) | -18.66 / -21.36 (-4.98) | insufficient | insufficient |
| KXAAAGASCDMS | ALL | ALL | 23 | 7 | 35.6 | 0.30 | -5.17 (-1.66) | 43.8 | -28.03 / -27.36 (-4.11) | -17.29 / -18.34 (-4.76) | insufficient | insufficient |
| KXAAAGASCDMT | ALL | ALL | 28 | 7 | 27.1 | 0.25 | -2.12 (-2.40) | 33.2 | -19.45 / -22.68 (-4.63) | -14.92 / -18.38 (-3.30) | insufficient | insufficient |
| KXAAAGASCDNC | ALL | ALL | 31 | 7 | 27.2 | 0.23 | -4.58 (-2.00) | 25.7 | -18.11 / -17.84 (-3.81) | -8.75 / -8.94 (-8.45) | insufficient | insufficient |
| KXAAAGASCDND | ALL | ALL | 28 | 7 | 33.2 | 0.25 | -8.16 (-1.81) | 48.7 | -33.50 / -30.03 (-3.99) | -16.53 / -16.96 (-6.98) | insufficient | insufficient |
| KXAAAGASCDNE | ALL | ALL | 29 | 6 | 28.3 | 0.21 | -7.57 (-2.55) | 40.0 | -28.38 / -28.29 (-3.81) | -12.77 / -12.73 (-6.49) | insufficient | insufficient |
| KXAAAGASCDNH | ALL | ALL | 23 | 7 | 34.0 | 0.30 | -3.61 (-2.32) | 37.3 | -23.16 / -25.42 (-4.84) | -15.61 / -17.67 (-5.68) | insufficient | insufficient |
| KXAAAGASCDNJ | ALL | ALL | 25 | 7 | 31.7 | 0.28 | -3.70 (-1.51) | 36.0 | -22.46 / -22.84 (-5.67) | -14.81 / -17.50 (-4.30) | insufficient | insufficient |
| KXAAAGASCDNM | ALL | ALL | 31 | 7 | 29.9 | 0.23 | -7.27 (-2.15) | 33.6 | -24.82 / -25.56 (-3.25) | -9.99 / -10.55 (-4.84) | insufficient | insufficient |
| KXAAAGASCDNV | ALL | ALL | 31 | 7 | 29.5 | 0.23 | -6.89 (-2.32) | 40.9 | -28.18 / -27.38 (-3.76) | -13.97 / -14.35 (-4.77) | insufficient | insufficient |
| KXAAAGASCDNY | ALL | ALL | 21 | 7 | 35.6 | 0.33 | -2.29 (-0.82) | 38.7 | -22.43 / -23.69 (-5.74) | -17.65 / -19.91 (-7.35) | insufficient | insufficient |
| KXAAAGASCDOH | ALL | ALL | 24 | 7 | 35.8 | 0.29 | -6.62 (-0.55) | 38.0 | -26.28 / -22.55 (-3.13) | -12.78 / -17.11 (-3.21) | insufficient | insufficient |
| KXAAAGASCDOK | ALL | ALL | 29 | 6 | 27.1 | 0.21 | -6.36 (-3.05) | 34.7 | -24.32 / -25.06 (-4.18) | -11.30 / -11.42 (-4.87) | insufficient | insufficient |
| KXAAAGASCDOR | ALL | ALL | 29 | 7 | 29.9 | 0.24 | -5.79 (-2.23) | 35.0 | -24.09 / -23.58 (-3.91) | -12.24 / -12.16 (-5.98) | insufficient | insufficient |
| KXAAAGASCDPA | ALL | ALL | 21 | 7 | 40.2 | 0.33 | -6.83 (-1.72) | 39.8 | -27.56 / -24.97 (-6.29) | -13.68 / -15.83 (-6.85) | insufficient | insufficient |
| KXAAAGASCDRI | ALL | ALL | 23 | 6 | 29.4 | 0.26 | -3.30 (-2.28) | 37.5 | -22.65 / -23.38 (-7.36) | -15.92 / -17.85 (-3.97) | insufficient | insufficient |
| KXAAAGASCDSC | ALL | ALL | 25 | 7 | 29.5 | 0.28 | -1.48 (+0.03) | 31.2 | -17.69 / -18.64 (-4.06) | -14.59 / -18.71 (-3.57) | insufficient | insufficient |
| KXAAAGASCDSD | ALL | ALL | 31 | 7 | 29.2 | 0.23 | -6.63 (-4.16) | 36.2 | -25.58 / -25.67 (-4.81) | -11.83 / -12.33 (-4.43) | insufficient | insufficient |
| KXAAAGASCDTN | ALL | ALL | 27 | 7 | 29.6 | 0.26 | -3.63 (-1.82) | 32.8 | -20.72 / -20.38 (-3.99) | -13.13 / -14.22 (-3.82) | insufficient | insufficient |
| KXAAAGASCDTX | ALL | ALL | 28 | 7 | 29.8 | 0.25 | -4.77 (-2.48) | 35.3 | -23.17 / -23.44 (-4.92) | -13.33 / -13.74 (-8.40) | insufficient | insufficient |
| KXAAAGASCDUT | ALL | ALL | 22 | 7 | 32.3 | 0.32 | -0.50 (+0.50) | 28.3 | -15.08 / -13.46 (-2.50) | -14.13 / -17.30 (-3.59) | insufficient | insufficient |
| KXAAAGASCDVA | ALL | ALL | 25 | 7 | 28.5 | 0.28 | -0.46 (+0.36) | 28.8 | -15.62 / -15.64 (-10.31) | -14.47 / -16.62 (-5.44) | insufficient | insufficient |
| KXAAAGASD | ALL | ALL | 2143 | 122 | 46.8 | 0.46 | -0.38 (+0.62) | 2.1 | -1.95 / -0.74 (-0.69) | -1.19 / -2.06 (-1.91) | no edge | no edge |
| KXAAAGASW | ALL | ALL | 778 | 17 | 41.6 | 0.44 | +2.53 (+1.36) | 4.2 | -0.04 / +1.89 (+0.68) | -5.07 / -5.95 (-1.91) | no edge | no edge |
| KXBRENTD | ALL | ALL | 4011 | 67 | 51.2 | 0.51 | -0.65 (+0.24) | 5.6 | -4.30 / -3.12 (-1.45) | -3.00 / -4.18 (-1.82) | no edge | no edge |
| KXBRENTW | ALL | ALL | 755 | 18 | 47.5 | 0.50 | +2.05 (+0.80) | 2.7 | +0.07 / +0.10 (+0.04) | -4.02 / -4.09 (-1.55) | no edge | no edge |
| KXCOPPERD | ALL | ALL | 4411 | 70 | 42.4 | 0.41 | -1.78 (-1.10) | 6.7 | -5.81 / -5.92 (-3.47) | -2.20 / -2.32 (-1.46) | no edge | no edge |
| KXCOPPERW | ALL | ALL | 1365 | 18 | 44.2 | 0.42 | -2.27 (-0.52) | 3.6 | -4.80 / -4.09 (-1.39) | -0.23 / -1.00 (-0.34) | no edge | no edge |
| KXDIESELD | ALL | ALL | 2797 | 122 | 52.5 | 0.54 | +1.03 (+1.24) | 11.8 | -5.39 / -4.14 (-3.18) | -7.52 / -6.98 (-5.39) | no edge | no edge |
| KXDIESELW | ALL | ALL | 707 | 17 | 50.2 | 0.49 | -1.15 (-1.02) | 8.6 | -6.03 / -5.49 (-4.54) | -3.74 / -2.56 (-1.21) | no edge | no edge |
| KXEIACRUDEW | ALL | ALL | 45 | 1 | 54.6 | 0.62 | +7.62 (-) | 23.5 | -5.05 / -5.05 (-) | -20.27 / -20.27 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 5554 | 70 | 50.9 | 0.48 | -3.22 (-1.80) | 5.5 | -6.67 / -6.61 (-3.62) | -0.22 / -0.36 (-0.21) | no edge | no edge |
| KXGOLDW | ALL | ALL | 1438 | 18 | 50.6 | 0.46 | -4.86 (-1.30) | 2.7 | -6.88 / -6.97 (-1.83) | +2.85 / +2.95 (+0.78) | no edge | no edge |
| KXHORMUZMAX | ALL | ALL | 24 | 1 | 17.3 | 0.17 | -0.60 (-) | 8.1 | -5.43 / -5.43 (-) | -4.07 / -4.07 (-) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 31 | 1 | 48.7 | 0.48 | -0.35 (-) | 8.5 | -5.56 / -5.56 (-) | -4.79 / -4.79 (-) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 55 | 1 | 59.0 | 0.67 | +8.32 (-) | 13.4 | +0.91 / +0.91 (-) | -15.82 / -15.82 (-) | insufficient ! | insufficient |
| KXHORMUZZERO | ALL | ALL | 2 | 1 | 3.2 | 0.00 | -3.25 (-) | 4.5 | -5.87 / -5.87 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 8427 | 63 | 50.2 | 0.52 | +2.13 (+0.85) | 12.0 | -4.82 / -4.80 (-2.11) | -9.07 / -8.46 (-3.91) | no edge | no edge |
| KXNATGASW | ALL | ALL | 714 | 18 | 43.5 | 0.44 | +0.52 (+0.17) | 5.2 | -2.71 / -2.48 (-0.97) | -3.72 / -3.32 (-1.23) | no edge | no edge |
| KXSILVERD | ALL | ALL | 4963 | 69 | 50.0 | 0.46 | -3.80 (-1.94) | 6.3 | -7.72 / -7.54 (-3.74) | -0.10 / -0.19 (-0.10) | no edge | no edge |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 742 | 18 | 49.3 | 0.43 | -6.32 (-1.87) | 2.6 | -8.25 / -7.93 (-2.47) | +4.39 / +4.06 (+1.26) | no edge | no edge |
| KXSPRLVL | ALL | ALL | 3 | 1 | 41.5 | 0.33 | -8.17 (-) | 38.3 | -28.62 / -28.62 (-) | -11.80 / -11.80 (-) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 22 | 4 | 47.4 | 0.45 | -1.91 (+0.34) | 6.9 | -6.24 / +0.02 (+0.00) | -2.39 / -8.68 (-0.67) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 7234 | 84 | 53.4 | 0.53 | -0.49 (+0.21) | 2.7 | -2.58 / -1.68 (-0.94) | -1.61 / -2.44 (-1.39) | no edge | no edge |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 1189 | 18 | 7.9 | 0.08 | -0.37 (-2.12) | 2.5 | -2.11 / -2.02 (-11.82) | -1.22 / -1.31 (-9.95) | no edge | no edge |
