# m5 `roll_shift` replayed on recorded WTI frames (2026-12-24, research, read-only)

Rerun: `cd /home/claude/kalshi-capital && python3 -I research/notes/p8-roll-shift-replay-2026-12-24.py > research/notes/p8-roll-shift-replay-2026-12-24.out.txt` (about 22 s, deterministic; output diffed against a second run).
The script imports the real `PerpLadderMaker` from `strategies/p8_flow/p8_perp_ladder_maker_m5.py`. Its `self.p` comes from `Strategy.__init__` (`Obj(PARAMS)`). The markets are `engine.model.Market` objects. The target fitter is imported from `p8-session-basis-log-2026-12-24.py`. Nothing was edited or committed.

## Harness
- 176 frames from 12-21 00:00Z, 170 with the WTI perp open. 135 of those have a scipy ladder fit (same-day event, at least 5 rungs).
- Two real calls per frame:
  - **PRE** is `roll_shift` with an empty market list. It makes no memory update and returns w(t) x S_hat from strictly earlier frames. This is predictor B.
  - **LIVE** is `roll_shift` with the frame's markets. It is the shift the bot applies in that tick. It folds the frame's own fit into the EMA first, so it is not look-ahead free. It is shown only as a side column.
- A diagnostic replica of `roll_shift`'s OLS block is asserted equal to the real function's n-obs increments on all 170 frames.

## Table (error = actual − predicted basis, price units; c = centre-rung cents = 100 phi(0) |err| / s)
Frames after the first 12 h (from 12-21 12:01Z) with at least 8 earlier fits in the previous 24 h: n = 112.

| day | n | zero: mean err / MAE / c | A trailing-24h: mean / MAE / c | B roll_shift (oos): mean / MAE / c |
|---|---|---|---|---|
| ALL | 112 | +0.0461 / 0.0689 / 2.83c | +0.0210 / 0.0511 / 2.09c | +0.0078 / 0.0483 / 1.96c |
| 12-21 | 12 | +0.0273 / 0.0748 / 3.96c | +0.0655 / 0.0822 / 4.47c | +0.0273 / 0.0748 / 3.96c (roll_shift off: w ≤ 0.03) |
| 12-22 | 36 | −0.0012 / 0.0481 / 1.76c | +0.0106 / 0.0504 / 1.86c | −0.0138 / 0.0509 / 1.82c |
| 12-23 | 34 | +0.0645 / 0.0696 / 2.41c | +0.0280 / 0.0493 / 1.71c | +0.0238 / 0.0435 / 1.55c |
| 12-24 (to 17:17Z) | 30 | +0.0895 / 0.0908 / 4.14c | +0.0079 / 0.0415 / 1.84c | +0.0079 / 0.0399 / 1.78c |

- Paired, B vs A: mean(|e_A| − |e_B|) = +0.0028, naive se 0.0018 (frames are autocorrelated, so the se is optimistic). B is closer on 65 of 112 frames.
- Paired, B vs zero: +0.0206, se 0.0036. B is closer on 67 of 112.
- The LIVE column is slightly better than the oos one (MAE 0.0473, 1.92c), which is the own-frame leakage.

Other counts:
- LIVE returned exactly 0 on **51 of 170** frames: 44 with w ≤ roll_min_w 0.03 (no fit attempted, all of 12-21), and 7 warm-up frames with w > 0.03 and fewer than 8 accepted fits. The first nonzero shift came at 12-22 03:26Z.
- roll_shift's fit was not accepted on 31 of 126 frames with w > 0.03. Mostly these were frames in the last hours before the 23:30Z close, when fewer than 5 rungs have a mid in 0.10–0.90. On 12-24 the last accepted fit was 13:41Z.
- Shift on the last frame of each day:

| day | last fit frame | LIVE shift | last open frame | LIVE shift |
|---|---|---|---|---|
| 12-21 | 17:40Z | 0.0000 | 23:50Z | 0.0000 |
| 12-22 | 18:17Z | +0.0169 | 23:55Z | +0.0180 |
| 12-23 | 17:46Z | +0.0557 | 23:54Z | +0.0711 |
| 12-24 | 17:17Z | +0.0901 | 17:47Z | +0.0906 |

- Forecast from the final memory (s_hat +0.799, n = 95; pure arithmetic, not a score): 12-28 20:00Z +0.190, 12-29 +0.214, 12-30 +0.238, 12-31 +0.262. For contrast:
  - A trailing-24h median would carry +0.090 into 12-28.
  - The through-origin WLS S (0.781) gives about +0.185.
  - The intercept-plus-slope fit gives +0.245.
  - The earlier note's S = 0.96 gives +0.228.
- At e1 − 1 s the shift is +0.727. At e1 (01-20 00:00Z) it is 0.0 and memory is reset to s = 0, n = 0, as designed.
- At e1 + 1 d, at w = 1 exactly (e1 + 3 d) and at w = 0 it is 0.0. The `w >= 1.0` branch is dead code: w ≥ 1 needs now ≥ e1 + 3 d, so `ctx.now >= e1` fires first. It is harmless.

## Findings on roll_shift
1. **No sign or formula bug.**
   - K = c + s·z with z = Phi⁻¹(1 − mid) is the right orientation for "greater" rungs.
   - b = c − S uses the unshifted S, and the shift is added afterwards.
   - The OLS centre matches the independent scipy centre: mean −0.0008, sd 0.0125, |max| 0.04 over 109 frames. Both fits give the same centre; the difference is within rung noise.
   - The frame counts and the asserted accept/reject agreement show the replica equals the real code.
2. **The EMA warm-up is poorly built, and the data show it.**
   - The first accepted fit sets s outright, and the shift starts at the 8th fit (about 3.5 h later). The first obs still carries 81% of the weight at that point.
   - b/w is hugely noisy when w is about 0.03–0.06: daily sd of b/w is 1.56 on 12-22, 0.63 on 12-23 and 0.47 on 12-24. Every frame gets the same EMA weight, although the noise in b/w scales as 1/w. An efficient estimator would weight by w².
   - The first obs here (+0.805) happened to be near the later answer by luck.
   - On 12-22 s_hat swung from +0.72 to +0.19 and back to +0.78 by 12-23 23:23Z. B was worse than zero and A that day (MAE 0.0565 vs 0.0531 and 0.0530 on the active frames).
3. **There is probably an intercept the model omits.**
   - OLS b = −0.028 + 1.149·w (naive se: intercept 0.010, slope 0.16, autocorrelated so optimistic). 12-21 frames with w ≈ 0 have median b = −0.048.
   - roll_shift absorbs it into s_hat = 0.80 against a slope near 1.15. The 12-28 forecast therefore ranges from +0.19 (roll_shift) to +0.245 (intercept fit), about 2c at the centre rung. This is one more reason the estimate is uncertain; four days cannot settle it.
4. **A different event than the target's.** `roll_shift` fits the nearest unexpired close among markets that have both a bid and an ask. The own-date event is still listed until its 23:30Z close, but I checked the 12-22 19:50Z frame: all 30 of its rungs are one-sided (bids 0.97–0.99 below about 84, asks 0.01–0.04 above), so the ladder is already effectively settled. This is my inference that the CME settle (about 19:30Z) has printed.
   - The settled event drops out of `ms`, and `c0` moves to the next day's event. That happened on 15 of 170 frames (19–23Z, 13 accepted by the EMA).
   - I refit those 13 with scipy on the same event: c_ols − c_scipy is within 0.02, so the fit itself is fine. Those frames have no scored target, because the target uses the own-date event.
   - Fragility: if the settled event keeps even one two-sided rung, `c0` stays on it, fewer than 5 rungs pass and the update is skipped (rungs = 0 at 12-22 21:22Z and 21:52Z). So late-evening updates depend on stray quotes.
   - Related (the approach to that settle): the usable ladder shrinks to 3 rungs by about 15:44Z each day and the width falls to 0.49 by 17:17Z. Nearly all EMA updates come from 00:00Z–14:00Z.
   - No multiple-event or weekly mixture appears in the KXWTI series in these frames.
5. **Prospective bug, not testable on data: e1 is the wrong reset date for the ladder.** OVERREACT-812 says Kalshi's WTI ladder rolls Feb → Mar on **01-18** (read from that note, not verified by me), while `e1` = CLG27 last trade = 01-20.
   - On 01-18 and 01-19 the bot would still add about +0.55 to +0.7 (the forecast at 01-18 00:00Z is +0.678).
   - The ladder will then sit on March, where the model's own basis is (1 − w)·S ≈ +0.1 (index = (1 − w)·Feb + w·Mar).
   - The EMA only unwinds at alpha = 0.03 per tick (half-life about 23 fits), and the cap of 0.012·S = 0.97 does not bind. Roll the reset to the ladder-roll date, or the series changes in the config at 01-18.
6. **Memory behaviour.** Memory resets at e1 and `roll_shift` returns 0 forever after, because the config has only one pair. The bot reverts to exactly m4 (zero basis) on 01-20 until the config gets the next pair. That is by design, but a gap.

## Honest verdict
`roll_shift` is correctly implemented and does what its docstring says, with no look-ahead in the oos column. Over these four sessions its mean abs error is 0.048 against 0.051 for the trailing median and 0.069 for zero. That is 1.96c vs 2.09c vs 2.83c at the centre rung. B beats A by an amount inside the noise (naive paired se 0.0018, optimistic), and B is not better than zero on 12-22 (basis about 0 at w = 0.04), where its warm-up noise cost it. The window cannot show the benefit: w only moved 0.03 → 0.11, so a trailing median lags by about 0.012–0.02, and zero is worse only because the basis already reached +0.07–0.09 by 12-23/24. The informative test is 12-28 onward, where w jumps by about 0.12 over the holiday gap. roll_shift predicts +0.19 against about +0.09 for a trailing median and 0 for m1/m4, a gap of about 0.1, or 4c at the centre rung. Treat m5 as untested on the case it was built for. The warm-up weighting, the omitted intercept and the 01-18 vs 01-20 reset are real weaknesses to fix or monitor. Nothing here is tuned.
