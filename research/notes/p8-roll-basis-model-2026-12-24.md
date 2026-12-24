# The Brent/natgas "basis convergence" is the perp index's roll weight (P8 quant, 2026-12-24 bell E)

Script: `p8-roll-basis-model-2026-12-24.py` and its `.out.txt` (read-only, `python3 -I`, data/snaps through frame 1717, 849 same-frame fits).
Blind check: `p8-roll-blindcheck-2026-12-24.{py,out.txt}`, written by a Sonnet subagent from the spec alone (it did not see my script). All 12 (series, day) implied-spread medians match mine to 4 dp.

## Question
The 12:38Z basis log (`p8-session-basis-log-2026-12-24.md`) flagged the Brent and natgas basis (ladder centre minus perp ref/cs) as "converging four days running". It registered a 12-28 threshold test on that trend. OVERREACT-812 section 6 already had a mechanism. The perps track a constant one-month index (Kalshi help article, read there), so ref = (1-w)F1 + wF2 with w = clip((t+30d-E1)/(E2-E1)). The Brent ladder sits on March and the natgas ladder on February, so basis = -(1-w)(F1-F2). This shift tests that mechanism frame by frame on four full sessions, out of sample.

## Result (numbers printed by the script)
- **The implied calendar spread S = basis / g(w) is flat while the basis drifts.**
  - Brent: S was 2.42, 2.40, 2.65 and 2.44 on 12-21 to 12-24, while the basis went -0.709, -0.615, -0.594, -0.455.
  - Natgas: S was 0.485, 0.470, 0.464 and 0.484, while the basis went -0.110, -0.091, -0.073, -0.062.
  - So the "convergence" is the deterministic roll weight (1-w) shrinking by about 1/30 a day. It is not a mean-reverting dislocation. The stored chart-site spreads in 812 (Brent 2.22, natgas 0.355) were too small, which is why 812 explained only about 77% of the natgas level.
- **Out of sample, frame by frame from 12-22 using only frames in the prior 24 h:**

| series | frames | trailing-median basis: bias / mean abs err / centre-rung | roll model (g(w_t) x trailing S): bias / mean abs err / centre-rung | roll closer |
|---|---|---|---|---|
| Natgas | 114 | +0.0066 / 0.0082 / **6.11c** | -0.0011 / 0.0049 / **2.90c** | 78/114 |
| Brent | 102 | +0.0326 / 0.0648 / 2.36c | -0.0077 / 0.0565 / 2.11c | 56/102 |
| WTI | 96 | +0.0142 / 0.0472 / 1.81c | +0.0029 / 0.0472 / 1.80c | 52/96 |

  The centre-rung column is 100 x phi(0) x abs(err) / s, where s is that frame's ladder width. The roll model removes the trailing median's one-day lag bias in all three series. It halves the natgas centre-rung error. For WTI it makes no difference yet, because w is only 0.04 to 0.10 there.

## What this changes for the desk (the important part is the roll calendar, not today's 3c)
1. **Any basis fair built from a trailing median breaks over the holiday gap and the rolls.** The registered H_CM forecast for 20:00Z each day uses the 12-24 implied S and is printed by the script:
   - Brent: -0.095 on 12-28 and -0.014 on 12-29, then 0 at the 12-30 BRNG27 expiry.
   - Natgas: about 0 from 12-28, when the pair changes to (Feb, Mar) (OVERREACT-812 row).
   - WTI: +0.228 on 12-28, +0.257 on 12-29, +0.286 on 12-30 and +0.316 on 12-31, growing to about +0.8 by the 01-18 ladder roll if S holds.

   A 12-24 trailing median would be wrong by about 0.36 for Brent, 0.06 for natgas and 0.14 for WTI on the first 12-28 session. At the centre rung that is about 12c, 25c and 5c.
2. **P8-04 (`p8_perp_ladder_maker_m1`) assumes zero basis on WTI.** It prices WTI rungs off the live ref with no basis term (only `model_margin` 0.005 and `max_gap` 0.12). From 12-28 the predicted WTI basis of +0.23 to +0.32 (12-28 to 12-31) is a 9-13c centre-rung bias at s about 1.0. That is at or below its 12c `max_gap` screen, so most rungs would still be quoted. If the PM un-pauses P8-04 after Christmas, its WTI YES fair near the money would sit 9-13c under the basis-adjusted fair, so it would lean to buying NO there at a price that fair does not support. This is evidence for the PM's decision (due before about 12-26 20:30Z), not a change: I did not edit the bot.
3. **The 12:38Z registration ("12-28 Brent median above -0.45 = convergence continued") passes by construction under H_CM** (predicted -0.095). It is kept for the record, but it cannot tell the roll from a reversion. The informative tests are now:
   - natgas near 0 on 12-28 (kill if it is -0.04 or lower);
   - Brent near 0 on 12-30 (kill if it is -0.25 or lower);
   - WTI rising about +0.03 a day.

   These are the same kill lines as OVERREACT-812 section 7, with the spreads re-estimated here.

## Limits
- Four sessions per series. Each day's S is estimated from that day's own frames, and the curve could move over the holiday. A change in S of 0.3 (Brent) or 0.05 (natgas) is the typical day-to-day spread here.
- The WTI S is weakly identified: w is 0.04 to 0.10, so the basis noise is amplified 10 to 25 times. Its 0.96 agrees in sign and size with 812's stored CLG27-CLH27 spread (0.78), and nothing better is available.
- The contract months of the Brent and natgas ladders (March and February) come from 812's level match, not from the rules text. The rules name no contract month. The expiry dates are from 812 section 4, where 8 of 8 matched a chart site.
- No edge is claimed. This is a fair-value input fix that any P8 maker or taker on these ladders needs before 12-28. Nothing is traded on it.
