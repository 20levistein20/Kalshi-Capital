# P3: KXNATGASD ladder calibration on Kalshi history (A, 2026-12-25) - measurement only, NO EDGE

Files: `.prereg.txt` (first), `.py`, `.out.txt` (every number is a line of it). Idea LADDERFAIR-318.

**Sample: 35 days, not 64+4.** Candles exist only for 31 history events (10-21..12-17) plus 4 recorded days. 33 settled events have a print but no quotes (32 still in the engine's candle queue; 1 had no traded rung). Six of the 35 have a ladder that never spans the print. No rung result contradicts a print.

| lead | n | mean z (SE) | error, cents [90%] | rms z [90% chi2] |
|---|---|---|---|---|
| 24h | 16 | +0.034 (0.226) | -0.663 [-4.730, +3.404] | 0.875 [0.683, 1.241] |
| 12h | 14 | +0.271 (0.227) | +2.888 [-1.020, +6.796] | 0.862 [0.663, 1.259] |
| 6h | 28 | +0.186 (0.148) | +1.504 [-0.162, +3.171] | 0.793 [0.653, 1.020] |
| 3h | 28 | -0.010 (0.142) | +0.118 [-0.757, +0.992] | 0.738 [0.608, 0.950] |
| 1h | 27 | -0.106 (0.117) | -0.137 [-0.428, +0.153] | 0.607 [0.498, 0.785] |

**Centre:** no p(t) below 0.22; within about 1 cent at 3h and 1h.

**Width, first/second half:** 24h 1.000/0.257, 12h 1.047/0.327, 6h 0.843/0.709, 3h 0.770/0.694, 1h 0.610/0.602.

**Pre-registered width rule** (n >= 20, interval excludes 1, p < 0.005, same side in both halves) is met only at 1h (p 0.0023): ladder sd wider than the realised miss. At 3h p is 0.0491, not established.

**LADDERFAIR-318:** promote NOT met (n 28 and 27, not 60; edge untested, candle sizes are 0). Kill NOT met (3h interval excludes 1).

**Against the 4-day hint:** 3h and 1h agree in direction (0.70 to 0.738; 0.83 to 0.607). The 24h and 6h values (0.37, 0.39) did not replicate (0.875, 0.793), nor did the 1h centre -0.57 (now -0.106).

**Defects**
1. History frames: one closing quote an hour, sizes 0, no perps.
2. Selected sample: one-sided rungs dropped (1154 rows at 1h), under-5-rung cells lost, fit-rms cap removed 5 cells.
3. One regime, 10-21 to 12-24; 4 days are the earlier ones.
4. Pyth NATGAS differs from HHGAS1M.
5. Whole-cent quotes against a 1h sd of 1.1-2.3c may inflate sd (untested).
6. Six events close 21:00Z; leads follow each close.
7. Candle ts convention is from engine docs.
8. The prereg called all 33 events queued; one is not.

Filing the queue might give 50-55 days at 3h (unverified guess), under 60.
