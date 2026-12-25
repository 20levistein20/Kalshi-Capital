# CROSSTENOR-616 forward-record refresh, 2026-12-25 (P4, quant)

**Forward-record update on ONE expiry (KXAAAGASW-26DEC28 vs KXAAAGASM-26DEC31). NO edge is claimed and nothing is seatable.** The idea file is unchanged. K1 checkpoints are still ahead (12-28 first frame after the weekly settles, 12-29 12:00Z, 12-30 12:00Z), K2 starts about 12-30 14:42Z, K3 applies (the Dec-31 outcome neither confirms nor kills). Script `research/notes/crosstenor-616-refresh-2026-12-25.py` (python3 -I) is a copy of the 12-24 refresh script: same method, bridge, sig3 = 2.94c (history to 12-21, no look-ahead), fee rule, variants and P1-P5, no new variant, no tuned parameter. Only the upper frame bound moved (12-24 08:06Z to 12-25 04:31Z, the newest synced frame is 12-25 04:30:59Z); the lower bound is unchanged (every frame after the idea's last frame 12-23 23:54Z), so the record is cumulative. Everything below comes from `crosstenor-616-refresh-2026-12-25.out.txt`. Two consecutive runs are byte-identical (`cmp` checked; sha256 starts 230f442237ee8184).

## 0. The headline: the unchanged W fit stopped existing after 12-24 16:15Z
- **56 frames** are now in range (12-24 00:24Z to 12-25 04:30Z; 16 were in the 12-24 refresh, **40 are new**). Only **28** have a weekly fit under the unchanged rule (at least 4 two-sided rungs, spread at most 4c, mid in [0.04, 0.96]); the other 28 have 1-3 such rungs. The last fit frame is **12-24 16:15Z**. All 28 fit frames are on UTC day 12-24; **UTC day 12-25 has zero fit frames** (b0 block of the output).
- Cause (raw quotes, b4/b5): the weekly's sd has fallen to about 1c, so on its 1c-spaced rungs only 3.33 / 3.34 / 3.35 have a mid between 0.04 and 0.96. I did not loosen the filter or lower the 4-rung minimum: that would be a new variant, and the pre-registered method simply does not apply to the last 28 frames. **The numbers below that are method outputs describe 12-24 only; for 12-24 16:45Z to 12-25 04:30Z I can report raw quotes and nothing more.** The script's old "latest frame" lines (which would have crashed) now use the latest frame with a fit (12-24 16:15Z); the newest frame is shown separately in b5.
- P2 (three UTC days) cannot be evaluated: one UTC day with fits. P3/P4 printed unchanged on 3 six-hour blocks (n = 2 pairs, correlations of +-1.00 are artefacts); not interpreted.

## 1. Requested numbers (28 fit frames, 12-24 00:24Z to 16:15Z; frames overlap heavily)
| | 28 fit frames | last fit frame 12-24 16:15Z | reference 12-23 23:54Z (idea) |
|---|---|---|---|
| W-28 fitted median | median 3.3327 (range 3.3313-3.3348) | 3.3313 | 3.3348 |
| W-28 fitted sd | median 1.42c (range 1.06-1.63c) | 1.08c | 1.63c |
| M 3.30 mid | 0.750-0.785 | 0.775 (0.77/0.78) | 0.785 |
| M 3.40 mid | 0.015-0.045 | 0.015 (0.01/0.02) | 0.035 |
| M two-rung fit | | median 3.3258, sd 3.42c | 3.3303, 3.84c |
| implied forward sd W to M | | 3.24c over 3 days | 3.48c |

Newest frame 12-25 04:30Z (**no W fit**, so no bridge is computed): M 3.30 0.84/0.86 (mid 0.850), M 3.40 0.01/0.02 (mid 0.015), M two-rung fit (unchanged method, needs no W) median 3.3323, sd 3.12c. The month-end now also lists 2c rungs 3.28 to 3.38 (e.g. 3.32 0.65/0.67, 3.34 0.38/0.39). Raw weekly: 3.33 0.92/0.93, 3.34 0.35/0.37, 3.35 0.05/0.06. Between 12-24 16:45Z and 12-25 04:30Z the weekly 3.33 rung mid rose 0.53 to 0.925 and the month-end 3.30 mid rose 0.765 to 0.850: both ladders moved up together. I did not fit either (no W fit exists by the rule).

## 2. The four package signs (net edge, C = 30 fees, both legs at the touch)
| variant | day median, 28 fit frames (12-24) | last fit frame 12-24 16:15Z | 12-24 refresh (16 frames) | sign changed? |
|---|---|---|---|---|
| hist (sig3 2.94c, mu 0) | **+5.54c** (P_in 0.82 vs price 0.75) | +4.40c | +5.81c | no (+) |
| drift (mu -1.5c) | **-6.48c** | -8.86c | -6.24c | no (-) |
| sig3 1.5c | **+17.22c** | +17.13c | +17.83c | no (+) |
| sig3 4.0c | **-4.49c** | -5.71c | -4.14c | no (-) |

**All four signs are unchanged** (hist +, drift -, sig3 1.5c +, sig3 4.0c -), in the day medians and in the last fit frame. The package is still a function of one unknown (weekly tail width and AAA drift): positive under hist and 1.5c, negative under drift and 4.0c. The last fit frame is slightly worse than the day median under every variant (price 0.77 vs 0.75).

## 3. The 3.40 gap and the sell edge versus the +1.0c bar (hist, 28 fit frames)
- **3.40 rung:** bridge below the M mid by a median **-1.36c** (sign kept: rich). Best executable side is the sell, median **+0.37c, below the +1.0c bar**; only 7 of 28 frames (25%) reach +1.0c (the 12-24 refresh had +0.74c, 44%). The gap closed over the day: **-0.1c at the last fit frame** (idea: -0.9c at the reference frame; -2.7c at 12-24 04:00Z), i.e. inside the fit error (weekly rms residual median 0.029). Variants at 3.40: drift sell +2.00c (71% of frames at or above 1c), sig3 1.5c sell +2.64c (71%), sig3 4.0c buy +1.54c (the sign flips to the buy side there, 57%). So the 3.40 rung does not clear +1.0c under the pre-declared bridge and its gap has faded to zero.
- **3.30 rung:** bridge above the M mid by a median **+7.00c**, buy edge median **+4.89c**, 100% of frames at or above 1c (same sign as the idea: cheap). With drift the sign flips (bridge -6.44c below, buy -8.40c, sell +4.70c), as the idea reported. At sig3 4.0c the buy edge is -1.20c.
- The 3.30 buy edge is the only leg that clears the bar, and only under mu = 0; it is exactly the leg whose sign depends on the drift assumption.

## 4. RBOB perp closed since 12-24 18:45Z: how the frames should be read
- Ledger fact (b4): `P:KXRBOBFUTURE` open flag = 1 through the 12-24 18:17:57Z frame (ref 2.4181) and 0 from the 18:48:29Z frame. Its `ref` is **2.4257 in all 20 closed frames** (ref_ts 12-24 18:44:59Z, `next_open` 12-27 23:00:00Z); the bid/ask/last/mark are also frozen. The other energy perps (crude, diesel, Brent) and the HH perp show `open` 0 in the newest frame too.
- **For the fit-based record the effect is nil: all 28 fit frames are before the close** (28 live, 0 closed), so the numbers in sections 1-3 are not touched by the frozen ref. The closed period coincides exactly with the frames where the method has no fit.
- **For reading the later frames:** from 12-24 18:48Z the RBOB ref is a constant, so it carries no information about the wholesale move; any weekly or month-end repricing in the closed frames (3.33 weekly mid 0.53 to 0.925, M 3.30 0.725 to 0.850) is not explained by the RBOB perp and cannot be tested against it. The frame-to-frame RBOB comparison of the 12-24 refresh (b3) is restricted to live frames (28 changes: 13 same sign, 11 opposite, 4 with a zero; corr of changes +0.33, levels +0.52; W median -0.35c vs RBOB ref -2.54c/gal) and is descriptive only. Frozen frames should not be counted as new independent information about the pass-through: 20 frames carry one repeated wholesale reading. The perp reopening is scheduled for 12-27 23:00Z; the holiday week, the weekly settling 12-28 and K1 all come after that, so wholesale reference data will be live again for K1.

## 5. Caveats
- One expiry (12-31), K1 not yet due. 56 frames overlap heavily (the 12-24 09:06Z/09:36Z/08:36Z fits are identical, so some are stale quotes).
- The fit stopped existing on 28 frames; the record for 12-25 is raw quotes only. That is a limit of the pre-registered fit as the weekly narrows, not evidence for or against the idea. K1 is written to use the settled weekly/KXAAAGASD reading rather than a fit, so it is not affected.
- Holiday week (12-24 to 12-28); the 51-day history contains no holiday week, so sig3 may not apply. 3.40 sell edge and gap are inside fit error.
