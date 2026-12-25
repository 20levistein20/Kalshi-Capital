# Calibration and hold-to-settlement edge scan

Generated 2026-12-25 20:38Z. Frames 1627 [0 from the permanent panel, 1351 hourly candle frames from Kalshi's history] (2026-10-23 22:00Z to 2026-12-25 20:17Z). Settled markets 30003 (8978 observed). Observations 21432, events 664.
Dropped: one_sided_or_missing_quote 14092, non_binary_outcomes 0, markets_without_pre_close_frame 7, frames_not_ok_or_unreadable 0.
Outcome coverage: 100% of 8914 closed recorded markets have a result.
Multiple comparisons: m = 424 tests (cells with >= 10 events, totals and ALL rows included, x 2 sides), t threshold 3.85 (Bonferroni, alpha 0.05).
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
- 18475 of 21432 observations are HOURLY CANDLE CLOSES from Kalshi's history (the best bid and ask at the end of an hour, no size, no depth, traded markets only): the ask was there, the size behind it is unknown. A cell that passes here is a lead to test forward on recorded frames, never a seat on its own.

## Top 40 of 784 cells (by the larger YES/NO event-mean net t)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTD | 72h+ | 25-50 | 32 | 7 | 36.0 | 0.00 | -36.00 (-90.71) | 3.4 | -39.30 / -39.40 (-96.14) | +32.77 / +32.77 (+78.60) | insufficient | insufficient ! |
| KXDIESELW | 24-72h | 10-25 | 3 | 3 | 19.5 | 0.00 | -19.50 (-25.53) | 2.3 | -21.81 / -21.81 (-17.45) | +17.28 / +17.28 (+54.00) | insufficient | insufficient ! |
| KXNATGASW | 0-2h | 10-25 | 3 | 3 | 16.8 | 0.00 | -16.83 (-28.01) | 3.0 | -19.38 / -19.38 (-21.08) | +14.42 / +14.42 (+45.53) | insufficient | insufficient ! |
| KXCOPPERW | 0-2h | 50-75 | 2 | 2 | 64.8 | 1.00 | +35.25 (+20.14) | 2.5 | +32.42 / +32.42 (+33.26) | -38.12 / -38.12 (-14.98) | insufficient ! | insufficient |
| KXAAAGASCDAZ | 72h+ | 50-75 | 5 | 5 | 61.2 | 1.00 | +38.80 (+14.22) | 67.2 | +4.85 / +4.85 (+25.79) | -73.72 / -73.72 (-14.22) | insufficient ! | insufficient |
| KXNATGASW | 2-6h | 10-25 | 2 | 2 | 12.5 | 0.00 | -12.50 (-12.50) | 2.0 | -14.32 / -14.32 (-9.06) | +10.79 / +10.79 (+22.71) | insufficient | insufficient ! |
| KXAAAGASCDOK | 72h+ | 0-10 | 13 | 5 | 2.7 | 0.00 | -2.65 (-6.09) | 3.2 | -4.52 / -4.24 (-4.93) | +1.00 / +0.98 (+21.00) | insufficient | insufficient ! |
| KXAAAGASCDMS | 72h+ | 50-75 | 4 | 4 | 57.1 | 1.00 | +42.88 (+11.34) | 75.2 | +4.90 / +4.90 (+20.83) | -81.49 / -81.49 (-11.47) | insufficient ! | insufficient |
| KXBRENTD | 72h+ | 10-25 | 24 | 7 | 17.4 | 0.00 | -17.35 (-24.12) | 3.5 | -20.16 / -20.53 (-26.74) | +14.71 / +15.04 (+20.71) | insufficient | insufficient ! |
| KXAAAGASW | 24-72h | 90-100 | 24 | 8 | 98.3 | 1.00 | +1.67 (+22.18) | 1.1 | +1.05 / +1.01 (+19.64) | -2.36 / -2.29 (-23.70) | insufficient ! | insufficient |
| KXNATGASD | 0-2h | 0-10 | 108 | 22 | 4.2 | 0.00 | -4.20 (-32.62) | 3.6 | -6.39 / -6.49 (-33.94) | +2.25 / +2.32 (+19.62) | no edge | unproven ! |
| KXCOPPERW | 0-2h | 25-50 | 3 | 3 | 36.7 | 1.00 | +63.33 (+35.91) | 9.3 | +56.98 / +56.98 (+19.37) | -69.51 / -69.51 (-20.58) | insufficient ! | insufficient |
| KXBRENTW | 2-6h | 50-75 | 4 | 4 | 56.1 | 1.00 | +43.88 (+19.51) | 3.2 | +40.55 / +40.55 (+18.20) | -47.23 / -47.23 (-20.82) | insufficient ! | insufficient |
| KXGOLDW | 0-2h | 25-50 | 2 | 2 | 34.0 | 1.00 | +66.00 (+18.86) | 1.0 | +63.92 / +63.92 (+17.88) | -68.06 / -68.06 (-19.93) | insufficient ! | insufficient |
| KXDIESELD | 2-6h | 10-25 | 21 | 21 | 16.7 | 0.00 | -16.67 (-18.81) | 2.4 | -18.88 / -18.88 (-19.04) | +14.57 / +14.57 (+17.32) | no edge | unproven ! |
| KXAAAGASCDNC | 72h+ | 0-10 | 13 | 5 | 3.2 | 0.00 | -3.15 (-6.86) | 4.2 | -5.58 / -5.69 (-5.99) | +1.00 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXAAAGASCDNJ | 72h+ | 0-10 | 8 | 5 | 3.0 | 0.00 | -3.00 (-7.46) | 3.8 | -5.20 / -5.09 (-6.06) | +1.05 / +0.99 (+16.00) | insufficient | insufficient ! |
| KXDIESELD | 2-6h | 50-75 | 8 | 8 | 66.7 | 1.00 | +33.31 (+14.79) | 3.1 | +30.25 / +30.25 (+15.05) | -36.44 / -36.44 (-14.48) | insufficient ! | insufficient |
| KXSILVERD | 6-24h | 0-10 | 216 | 32 | 3.4 | 0.00 | -3.39 (-21.67) | 1.9 | -4.62 / -4.83 (-22.24) | +2.28 / +2.32 (+14.51) | no edge | unproven ! |
| KXCOPPERD | 24-72h | 0-10 | 91 | 20 | 4.6 | 0.00 | -4.61 (-21.27) | 3.8 | -6.96 / -7.11 (-28.40) | +2.51 / +2.67 (+13.18) | no edge | unproven ! |
| KXBRENTW | 6-24h | 10-25 | 6 | 6 | 16.2 | 0.00 | -16.25 (-13.07) | 2.5 | -18.51 / -18.51 (-12.35) | +14.11 / +14.11 (+13.17) | insufficient | insufficient ! |
| KXGOLDD | 72h+ | 90-100 | 53 | 6 | 94.6 | 1.00 | +5.42 (+20.65) | 3.6 | +3.36 / +3.49 (+13.04) | -7.72 / -7.87 (-28.44) | insufficient ! | insufficient |
| KXAAAGASCDVA | 72h+ | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+5.91) | 63.7 | +4.04 / +4.04 (+13.03) | -69.32 / -69.32 (-5.81) | insufficient ! | insufficient |
| KXAAAGASCDMT | 72h+ | 0-10 | 9 | 4 | 3.3 | 0.00 | -3.33 (-3.74) | 4.4 | -5.91 / -6.30 (-3.18) | +1.03 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXAAAGASCDUT | 72h+ | 0-10 | 11 | 4 | 3.5 | 0.00 | -3.45 (-5.12) | 4.7 | -6.20 / -6.06 (-4.14) | +1.01 / +1.01 (+13.00) | insufficient | insufficient ! |
| KXDIESELD | 2-6h | 75-90 | 13 | 13 | 82.3 | 1.00 | +17.73 (+15.65) | 4.2 | +14.70 / +14.70 (+12.76) | -20.95 / -20.95 (-16.29) | unproven ! | no edge |
| KXSILVERW | 6-24h | 90-100 | 21 | 9 | 96.8 | 1.00 | +3.21 (+17.35) | 1.5 | +2.31 / +2.35 (+12.48) | -4.22 / -4.27 (-19.45) | insufficient ! | insufficient |
| KXAAAGASW | 72h+ | 10-25 | 9 | 7 | 15.0 | 0.00 | -15.00 (-12.32) | 2.0 | -16.94 / -16.86 (-12.21) | +13.16 / +13.30 (+12.23) | insufficient | insufficient ! |
| KXNATGASW | 24-72h | 0-10 | 48 | 9 | 3.2 | 0.00 | -3.23 (-19.42) | 2.7 | -4.87 / -5.02 (-23.44) | +1.77 / +1.81 (+12.08) | insufficient | insufficient ! |
| KXBRENTW | 6-24h | 75-90 | 5 | 5 | 80.6 | 1.00 | +19.40 (+14.62) | 2.8 | +16.97 / +16.97 (+11.96) | -21.96 / -21.96 (-17.59) | insufficient ! | insufficient |
| KXDIESELW | 72h+ | 10-25 | 11 | 7 | 14.9 | 0.00 | -14.91 (-13.60) | 1.8 | -16.74 / -16.86 (-15.03) | +13.17 / +13.34 (+11.93) | insufficient | insufficient ! |
| KXDIESELW | 6-24h | 25-50 | 3 | 3 | 29.7 | 0.00 | -29.67 (-11.12) | 2.7 | -32.49 / -32.49 (-10.57) | +26.92 / +26.92 (+11.88) | insufficient | insufficient ! |
| KXAAAGASCDKS | 72h+ | 0-10 | 11 | 5 | 3.1 | 0.00 | -3.09 (-5.12) | 4.0 | -5.43 / -5.44 (-4.56) | +1.01 / +1.02 (+11.00) | insufficient | insufficient ! |
| KXAAAGASCDMI | 72h+ | 25-50 | 4 | 3 | 29.0 | 0.00 | -29.00 (-15.94) | 54.5 | -57.96 / -57.05 (-15.63) | +1.63 / +1.71 (+11.00) | insufficient | insufficient ! |
| KXGOLDW | 2-6h | 50-75 | 3 | 3 | 57.2 | 1.00 | +42.83 (+11.79) | 1.7 | +40.31 / +40.31 (+10.75) | -45.37 / -45.37 (-12.93) | insufficient ! | insufficient |
| KXNATGASD | 2-6h | 90-100 | 250 | 18 | 95.6 | 1.00 | +4.39 (+16.00) | 3.7 | +2.39 / +2.68 (+10.67) | -6.63 / -7.15 (-18.06) | unproven ! | no edge |
| KXAAAGASD | 2-6h | 50-75 | 3 | 3 | 63.8 | 1.00 | +36.17 (+9.41) | 3.7 | +32.76 / +32.76 (+10.22) | -39.62 / -39.62 (-8.23) | insufficient ! | insufficient |
| KXDIESELD | 2-6h | 90-100 | 96 | 52 | 97.1 | 1.00 | +2.90 (+12.55) | 1.2 | +2.16 / +2.34 (+10.15) | -3.73 / -4.01 (-14.13) | unproven ! | no edge |
| KXBRENTD | 72h+ | 0-10 | 8 | 4 | 6.9 | 0.00 | -6.94 (-11.06) | 3.4 | -9.18 / -9.44 (-11.54) | +4.90 / +5.10 (+10.06) | insufficient | insufficient ! |
| KXAAAGASCDND | 72h+ | 0-10 | 5 | 3 | 4.0 | 0.00 | -4.00 (-3.81) | 5.6 | -7.24 / -7.10 (-3.30) | +1.12 / +1.03 (+10.00) | insufficient | insufficient ! |

## Per-series totals (all horizons and prices)

| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) | NO net obs / event (t) | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | ALL | 21432 | 664 | 47.5 | 0.45 | -2.35 (-5.24) | 6.5 | -6.33 / -12.33 (-17.62) | -1.60 / -7.24 (-12.89) | no edge | no edge |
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
| KXAAAGASD | ALL | ALL | 581 | 57 | 43.0 | 0.45 | +1.97 (+1.37) | 1.4 | +0.83 / +1.36 (+0.75) | -3.09 / -3.61 (-1.98) | no edge | no edge |
| KXAAAGASW | ALL | ALL | 274 | 8 | 37.4 | 0.36 | -1.22 (+0.56) | 1.2 | -2.17 / +2.03 (+0.38) | +0.29 / -3.93 (-0.73) | insufficient | insufficient |
| KXBRENTD | ALL | ALL | 1795 | 31 | 49.7 | 0.45 | -5.20 (-0.64) | 5.2 | -8.63 / -5.71 (-1.61) | +1.78 / -1.14 (-0.32) | no edge | no edge |
| KXBRENTW | ALL | ALL | 354 | 9 | 47.1 | 0.45 | -2.49 (-0.41) | 2.7 | -4.49 / -3.80 (-0.89) | +0.50 / -0.26 (-0.06) | insufficient | insufficient |
| KXCOPPERD | ALL | ALL | 1843 | 33 | 49.9 | 0.46 | -3.68 (-1.25) | 6.8 | -7.82 / -7.52 (-2.75) | -0.44 / -1.02 (-0.40) | no edge | no edge |
| KXCOPPERW | ALL | ALL | 611 | 9 | 53.4 | 0.46 | -7.78 (-0.99) | 3.3 | -10.18 / -7.57 (-1.52) | +5.39 / +2.49 (+0.49) | insufficient | insufficient |
| KXDIESELD | ALL | ALL | 832 | 57 | 49.3 | 0.51 | +1.46 (+1.57) | 2.0 | +0.03 / +0.81 (+0.57) | -2.89 / -3.68 (-2.57) | no edge | no edge |
| KXDIESELW | ALL | ALL | 221 | 8 | 40.9 | 0.37 | -4.22 (-1.52) | 1.5 | -5.47 / -4.56 (-2.19) | +2.98 / +1.88 (+0.86) | insufficient | insufficient |
| KXEIACRUDEW | ALL | ALL | 45 | 1 | 54.6 | 0.62 | +7.62 (-) | 23.5 | -5.05 / -5.05 (-) | -20.27 / -20.27 (-) | insufficient | insufficient |
| KXGOLDD | ALL | ALL | 2626 | 33 | 51.7 | 0.50 | -1.73 (-0.99) | 5.1 | -5.03 / -6.12 (-2.00) | -1.57 / -0.51 (-0.19) | no edge | no edge |
| KXGOLDW | ALL | ALL | 731 | 9 | 50.2 | 0.46 | -3.86 (-0.70) | 2.7 | -5.88 / -6.69 (-1.00) | +1.84 / +2.66 (+0.40) | insufficient | insufficient |
| KXHORMUZMAX | ALL | ALL | 24 | 1 | 17.3 | 0.17 | -0.60 (-) | 8.1 | -5.43 / -5.43 (-) | -4.07 / -4.07 (-) | insufficient | insufficient |
| KXHORMUZPEAK | ALL | ALL | 31 | 1 | 48.7 | 0.48 | -0.35 (-) | 8.5 | -5.56 / -5.56 (-) | -4.79 / -4.79 (-) | insufficient | insufficient |
| KXHORMUZWEEKLY | ALL | ALL | 55 | 1 | 59.0 | 0.67 | +8.32 (-) | 13.4 | +0.91 / +0.91 (-) | -15.82 / -15.82 (-) | insufficient ! | insufficient |
| KXHORMUZZERO | ALL | ALL | 2 | 1 | 3.2 | 0.00 | -3.25 (-) | 4.5 | -5.87 / -5.87 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXNATGASD | ALL | ALL | 3736 | 29 | 47.6 | 0.51 | +3.27 (+1.09) | 7.5 | -1.48 / -1.82 (-0.70) | -7.95 / -7.51 (-2.72) | no edge | no edge |
| KXNATGASW | ALL | ALL | 385 | 9 | 39.8 | 0.40 | -0.03 (-0.09) | 3.0 | -2.21 / -2.61 (-0.66) | -2.10 / -1.87 (-0.49) | insufficient | insufficient |
| KXSILVERD | ALL | ALL | 2273 | 32 | 51.0 | 0.48 | -2.88 (-1.11) | 4.9 | -6.07 / -6.46 (-2.07) | -0.30 / -0.04 (-0.02) | no edge | no edge |
| KXSILVEREVENT | ALL | ALL | 1 | 1 | 22.0 | 0.00 | -22.00 (-) | 38.0 | -42.70 / -42.70 (-) | +2.79 / +2.79 (-) | insufficient | insufficient ! |
| KXSILVERW | ALL | ALL | 363 | 9 | 48.0 | 0.41 | -6.72 (-1.16) | 2.6 | -8.64 / -8.06 (-1.51) | +4.80 / +4.22 (+0.80) | insufficient | insufficient |
| KXSPRLVL | ALL | ALL | 3 | 1 | 41.5 | 0.33 | -8.17 (-) | 38.3 | -28.62 / -28.62 (-) | -11.80 / -11.80 (-) | insufficient | insufficient |
| KXTTFD | ALL | ALL | 22 | 4 | 47.4 | 0.45 | -1.91 (+0.34) | 6.9 | -6.24 / +0.02 (+0.00) | -2.39 / -8.68 (-0.67) | insufficient | insufficient |
| KXTTFW | ALL | ALL | 2 | 1 | 8.0 | 0.00 | -8.00 (-) | 6.0 | -11.68 / -11.68 (-) | +4.67 / +4.67 (-) | insufficient | insufficient ! |
| KXWTI | ALL | ALL | 2997 | 39 | 52.2 | 0.46 | -6.67 (-1.85) | 3.1 | -8.92 / -6.77 (-2.69) | +4.41 / +2.40 (+0.97) | no edge | no edge |
| KXWTIHIT | ALL | ALL | 1 | 1 | 3.0 | 0.00 | -3.00 (-) | 4.0 | -5.34 / -5.34 (-) | +0.93 / +0.93 (-) | insufficient | insufficient ! |
| KXWTIW | ALL | ALL | 521 | 9 | 8.9 | 0.09 | -0.24 (-0.51) | 2.6 | -2.06 / -1.94 (-8.20) | -1.44 / -1.56 (-6.60) | insufficient | insufficient |
