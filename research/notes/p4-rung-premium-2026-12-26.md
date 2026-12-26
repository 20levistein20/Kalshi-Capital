# P4 rung premium on AAA ladders — 2026-12-26

Script `p4-rung-premium-2026-12-26.py`, stdout `p4-rung-premium-2026-12-26.out.txt` (re-run twice, byte-identical; data snapshot tick 301, 2026-12-26 09:16Z).
Every number below is in that output. **Result: null.** No premium on the rung nearest 0.5; nothing tradeable.

## Data and definitions
- Series KXAAAGASD/W (gas), KXDIESELD/W (placebo). One observation per event per window (1-2h, 3-6h, 12-24h before close): the newest frame in the window where the nearest-0.5 rung (over all two-sided rungs, 0<yb<ya<1, ties to the lower strike) has both adjacent strikes two-sided and all three mids in [0.03, 0.97]. Only events with a settlement print are used (outcome used only to score).
- Recorded frames (301, 2026-12-19..26) and history frames (2381 hourly candle frames, 2026-09-11..12-19). History differences: yb/ya = closing bid/ask of the hour, sizes 0, no perps.
- Coverage is thin: candle quotes are mostly one-sided, so only 27/40/85 of ~102 daily-gas events have an eligible frame at 1-2h/3-6h/12-24h; weekly gas has **2** eligible events per window (diesel weekly 2/3/7). 350 event-windows had no eligible frame. Recorded frames supply only 13 observations over 5 close days. Weekly results are not interpretable.
- Residual (cents) = mid(rung) - interpolation of neighbour mids: probit (Phi of linear interp of Phi^-1) and linear. The desk's log-linear definition was not used (see Part 0).

## Part 0 — the quoted +9.4c
Not reproduced. W-28 rung 3.34 on 12-25 UTC, 44 frames with all three rungs two-sided: log-linear mean +25.8c (44/44 positive), linear +3.6c (27/44), probit +6.3c (33/44). Log-linear is positive by construction on a steep sigmoid. In those frames the linear residual is 0.93-correlated with (mid - 0.5), slope +68c per 1.0; intercept +2.9c (frames 30 min apart, one rung, one event).

## Part 1 — systematic residual (events as unit)
Gas daily+weekly, probit, mean / median / sd / t (n): 1-2h -7.9 / -7.2 / 18.7 / -2.26 (29); 3-6h -8.0 / -9.9 / 14.6 / -3.53 (42); 12-24h -2.4 / -2.0 / 11.1 / -2.00 (87). Linear: -8.4 (t -2.49), -8.1 (-3.17), -2.4 (-1.98). Negative, i.e. the opposite sign to the claim; negative in 19/29, 32/42, 53/87 events. Halves (first/second): -3.9/-11.6, -3.9/-12.1, -1.5/-3.2 (second half more negative). Daily-only series are the same (n 27/40/85).
Diesel placebo shows the same sign: -3.9 (t -1.60), -5.9 (-3.23), -3.3 (-2.64).
**Cause: mechanical.** The residual is ~0.7-0.9 x (mid - 0.5) (corr 0.8-0.97). Nearest-0.5 rungs below 0.5 give -8 to -16c, above 0.5 give +4 to +11c, in gas and diesel alike (the ladder is steeper than the rung spacing, so the neighbours straddle 0.5 and the residual is just the rung's distance from 0.5). The intercept at mid = 0.5 (Part 1b), gas probit: +0.1 (se 1.9; 1-2h), -1.9 (se 1.1; 3-6h), -1.2 (se 0.9; 12-24h); linear -0.6 to -0.7 at 3-24h. Upper 95% bound of a premium at 0.5: about +3.8c (1-2h), +0.3c (3-6h), +0.6c (12-24h). Diesel intercepts -1.8 to -3.0c.
Smallest effect detectable at 80% power (events as unit): 9.7c (1-2h), 6.3c (3-6h), 3.3c (12-24h) for the raw mean.

## Part 2 — spacing and strike ending
The ladders have gaps 0.002, 0.005, 0.01, 0.02 (no 0.05); gap is confounded with series (daily 0.005; diesel weekly 0.02). Gas has only one populated spacing class (0.005: n 26/40/85; every other gap has n 1-2). Diesel 0.005 vs 0.02: n 35/52/87 vs 2/3/7. ANOVA across classes with n>=3: p 0.36 and 0.70. Strike ending (gas, probit mean, n): whole-cent ending 0/5: 2/1/5 events; other whole-cent 16/25/29; half-cent (x.xx5) 9/15/52. Half-cent vs whole-cent Welch p 0.71, 0.27, 0.95. Diesel 0/5 vs other whole-cent: p 0.82, 0.020 (t +2.47, 3-6h, n 5 vs 25), 0.36. No dependence beyond chance (the one p=0.02 is one of 100 cells).

## Part 3 — does the residual improve the centre? (fit on first half, score on second)
Centre = probit-linear WLS fit of all rungs with mids in [0.03, 0.97]; correction a + b*sigma*r_z fitted on the first half of events. Gas daily, test n 14/20/43, paired change in |error| (positive = better): 1-2h -0.31c (t -5.8), 3-6h -0.06c (t -2.6), 12-24h -0.04c (t -1.6): the correction makes the centre worse; fitted slope b flips sign (+0.94, -0.70, -1.35). Diesel placebo: -0.015 (t -0.45), -0.012 (-0.39), +0.002 (+1.73): nothing. Rung level: the neighbour interpolation is not a better predictor of the rung's own settlement than its mid (gas 1-2h Brier difference t -2.6 in the wrong direction; 3-6h and 12-24h t -1.3, +0.2). Weekly: test n 1-4, not scoreable.

## Part 4 — tradeable?
Fee (engine.fees.kalshi_fee): 1.75c/contract at p=0.5 on a 100 lot, 2c on one contract; mean 1.2c on the recorded gas rungs. Sell YES at the bid is the same trade as buy NO at 1-yb; the mirrors scored are buy YES at the ask and signal-conditional (sell if residual > 0, buy if < 0). Recorded displayed size at the quote: YES bid median 232 (1-2h, n=1), 2071 (3-6h, n=1), 1032 (12-24h, n=5, min 13); YES ask median 50 at 12-24h (min 1). Spread on recorded gas rungs 1.0-2.8c, diesel 8.8-10c: half-spread plus fee is ~2.3c per contract one way for gas.
Recorded frames, sell YES at the bid, gas 12-24h: -15.8c/day over 5 close days (t -0.69), mirror +10.3c (t +0.46); 1-2h and 3-6h have 1 close day each. Verdict: not evidence (5 close days, 20 needed; MDE ~64c).
History candle quotes (lead only: closing hourly quote, size unknown, may not be takeable), gas, net per day: sell YES@bid +8.7c (t +1.13, 26 days), -4.2c (t -0.58, 39 days), +3.4c (t +0.61, 80 days); mirror buy YES@ask -14.6c (t -1.88), -1.2c, -9.9c (t -1.80). Diesel placebo sell YES@bid: -6.9c, -6.3c, -12.2c (t -2.17). Best-looking cell, gas 12-24h sell YES when residual > 0: +12.7c over 32 days (t +1.52, halves +14.9/+10.6, diesel placebo +5.8c, t +0.80): not told apart from luck. MDE for these cells is 15-22c a day.

## Multiple testing
N tried = 334 printed cells (part 1: 72, 1b: 24, 2: 100, 3: 72, 4: 66). About 17 would show |t|>2 by luck. The cells passing Bonferroni (p < 0.00015) are 12, all the "nearest rung below 0.5" splits in Part 1, which are the mechanical effect and appear equally in diesel. **No edge claimed.**

## Could not verify
- The desk's 16-frame subset (+9.4c) — no definition tried on 12-25 reproduces it.
- Whether the missing quotes (350 event-windows with no eligible frame, mostly one-sided candles) bias which events are tested.
- Real depth for the 2026-09..12-19 months; real fills; weekly gas (n = 2 eligible events); the recorded W-28 event is unsettled until 12-28.
