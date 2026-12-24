# CROSSTENOR-616 forward-record refresh, 2026-12-24 (P4, quant)

**This is a forward-record update on ONE expiry (KXAAAGASW-26DEC28 vs KXAAAGASM-26DEC31). NO edge is claimed.** The idea file is unchanged; K1/K2/K3 are not yet due (first K1 checkpoint is 12-28). Script `research/notes/crosstenor-616-refresh-2026-12-24.py` (python3 -I) is a copy of the 614 script with the same method, bridge, sig3 = 2.94c (history to 12-21, no look-ahead), fee rule and P1-P5. Only the frame range changed (read only frames after 12-23 23:54:16Z, up to the last synced 12-24 08:05:31Z) and a descriptive block was appended (reference frame, per-frame table, RBOB). With the original range the logic reproduced the stored 614 `.out.txt` byte for byte (cmp). Two runs of the refresh are byte-identical (cmp, sha256 starts dae5f5f669d3fb10). All numbers below are from `crosstenor-616-refresh-2026-12-24.out.txt`.

**1. New frames.** 16 frames, 12-24 00:24Z to 08:05Z, 30-minute cadence, all on UTC day 12-24. All have the weekly and month-end ladders.

**2. Last frame (12-24 08:05Z) vs reference (12-23 23:54Z).**

| | 12-23 23:54Z | 12-24 08:05Z |
|---|---|---|
| weekly fit median / sd | 3.3348 / 1.63c | 3.3330 / 1.56c |
| M 3.30 rung bid/ask, mid | 0.78/0.79, 0.785 | 0.74/0.78, 0.760 |
| M 3.40 rung bid/ask, mid | 0.03/0.04, 0.035 | 0.03/0.05, 0.040 |
| M two-rung fit median / sd | 3.3303 / 3.84c | 3.3287 / 4.07c |

Implied forward sd W to M: 3.48c (reference) vs 3.76c (now). The 3.30 mid fell 2.5c and the 3.40 mid rose 0.5c; the weekly median moved -0.18c.

**3. Signs vs what the idea reported (hist bridge, 16 frames, one day).**
- 3.30 rung: bridge above the M mid by +6.51c (day median), buy-side executable edge +4.69c, 100% of frames at or above 1c. Same sign as the idea (3.30 cheap). With drift mu -1.5c the bridge sits below the mid (-6.43c), the buy side is -8.69c and the sell side +4.70c: the drift flip the idea reported is still there.
- 3.40 rung: bridge below the M mid, -1.81c; sell-side edge +0.74c, 44% of frames at or above 1c. **The sign is kept but the size shrank to below the +1.0c P2 bar and inside fit error** (3.40 gap at the last frame -1.8c vs -0.9c in the reference frame, weekly fit rms 0.028-0.035). Drift variant: sell +2.15c.
- Package net edge (C = 30 fees, both legs at the touch), last frame vs reference: hist +5.27c vs +5.00c; drift -6.58c vs -6.01c; sig3 1.5c +17.04c vs +16.63c; sig3 4.0c -4.52c vs -4.98c. Day medians (16 frames): +5.81c, -6.24c, +17.83c, -4.14c. **All four signs are unchanged.** The package still turns on one unknown (weekly tail width and AAA drift): positive under hist and sig3 1.5c, negative under drift and sig3 4.0c.
- P2 (three UTC days) cannot be evaluated on one partial day. P3/P4 on two 6-hour blocks are degenerate (corr n = 1 prints nan) and are not interpreted.

**4. RBOB (descriptive only).** `P:KXRBOBFUTURE` ref went 2.4730 (23:54Z) to 2.4594 (08:05Z), -1.36c/gal, range 2.4534-2.4775. The weekly fitted median moved -0.18c, range 3.3316-3.3348. Over the 16 frame-to-frame changes the two moved the same way 8 times, opposite 7 times, zero once; corr of changes -0.19, corr of levels +0.63 (serially correlated, 17 overlapping frames). Direction is loosely consistent (both lower), but the ladder centre moved about 0.13x the RBOB move and the data cannot say more. No pass-through claim.

**5. Caveats.**
- The 16 frames overlap heavily (about 8 hours of quotes). The 12-24 00:24Z frame repeats the 23:54Z quotes exactly, so some are stale rather than new information.
- One expiry (12-31), one regime. K3 applies: the Dec-31 outcome neither confirms nor kills.
- Holiday week (Dec 24-28); the 51-day history contains no holiday week, so sig3 may not apply.
- The reference-frame weekly fit used 6 rungs (rms 0.035) and the M fit uses two rungs; gaps under about 3c (the 3.40 gap, 1-2c) are inside fit error. M quotes are wider now (3.30: 0.74/0.78, 4c).
- The package net is a bridge-based estimate with P_in = 0.82; it is only a function of the assumed sig3 and drift. A wide gap says the two ladders disagree, not which one is right.
