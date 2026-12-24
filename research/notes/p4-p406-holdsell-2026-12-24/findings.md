# P4-06 hold vs sell the 118 YES >3.34 (desk request 2, 2026-12-24 22:23Z frame) - MEASUREMENT, NO EDGE CLAIMED
Paper only; read-only on data/, strategies/, engine/. Run `python3 0N_*.py` (N=1..6, in order) from this folder; each `.txt` is that script's output. Real bot code (`on_tick`, `carry_forward`) on ledger frames; margin 0.75 (bot uses 0.7547) and 0.93.
Latest frame 12-24 22:23Z: W-28 crossing 3.3334 (fit sd 0.77c, 3 rungs), D-25 crossing 3.3481, last print 3.3525 (12-24), centre 3.3401 @0.75 / 3.3555 @0.93, RBOB ref 2.4257 (frozen since 18:48Z: perp closed; last live bar 2.4181 at 18:17Z).

## 1. Series 12-21..now (`01_series.txt/.csv`, 185 frames, W-28 listed 12-21 15:37Z)
| frame (Z, end of day) | W-28 x | fit sd c | D-next x | last print | centre .75 | centre .93 | RBOB ref |
|---|---|---|---|---|---|---|---|
| 12-21 23:50 | 3.3683 | 4.4 | 3.3495 | 3.3425 | 3.3319 | 3.3602 | 2.4829 |
| 12-22 23:55 | 3.3646 | 2.6 | 3.3594 | 3.3525 | 3.3446 | 3.3681 | 2.5013 |
| 12-23 23:54 | 3.3327 | 1.6 | 3.3531 | 3.3575 | 3.3420 | 3.3617 | 2.4730 |
| 12-24 22:23 | 3.3334 | 0.8 | 3.3481 | 3.3525 | 3.3401 | 3.3555 | 2.4257 |
W-28 ranged 3.3251 (first frame) .. 3.3746 (12-22 09:32Z) .. 3.3334. 12-21 23:50Z -> 12-24 22:23Z: ladder -3.49c, centre@.75 +0.82c, @.93 -0.47c, last print +1.00c, RBOB ref -5.7c.
The desk's windows: RBOB -6.31c (ref, 12-23 17:16Z->12-24 18:17Z) with W-28 **-0.96c** and centre -0.53c over the same window; the "-0.2c" is 06:33Z->18:17Z (RBOB -3.83c). Desk bid 0.13/mark 0.25 are stale: **bid is 0.21/0.22 now** (W-28 crossing +0.2c since 17:47Z; rung >3.34 mid 0.14 -> 0.215).

## 2. Question A: should the centre have moved more than 0.8c? (`02`, `03`, `04`)
**No, not under its own parameters.** lag_days 6: the 12-28 centre reads RBOB at 12-22 00:00Z (2.4805); 12-26/27 read 12-20/21. Undoing or doubling the -6.5c RBOB fall changes the centre by **0.000c**. The fall first enters events dated 12-29 (reads 12-23 2.5002) .. 12-31 (2.4257).
Even lag 0 gives only -0.29c (3.3372); lag 4 (band edge) +0.10c. Speed is the lever: drift = k_down x gap (retail is +11.7c above RBOB+0.75 target) = -0.265c/day. k_down 0.04 would match the ladder (3.3339); 0.08 -> 3.3208. k_down is not in BANDS.
Descriptive lag check (AAA daily change vs RBOB change L days earlier, n=6..13, one falling stretch): corr +0.43 (L0), +0.78 (L4, n=9), +0.46 (L6, n=7). Does not estimate the lag.
History (gas prints 10-27..12-24, 59 days contiguous, brackets 0.5-2c; csv = settled.json on 12-22..24): 1-day mean -1.55c sd 1.27 (11-01..), lag-1 acf +0.59. 7-day change: 11-01 window n=47 mean -11.41 sd 6.20, **n_eff ~7**; 59-day n=52 -11.55/5.92, 8 non-overlapping blocks -10.94/6.88. The earlier -10.9/5.8 is not reproduced exactly by any window (nearest above). 4-day: -6.43/3.81 (n=55, n_eff ~13.5). Overlapping 4-day series lag-1 acf +0.90.
Error of a h-day forecast from the print (c, no look-ahead, n overlapping, n_eff in brackets):
| rule | h=4 bias / sd | h=7 bias / sd |
|---|---|---|
| persistence | -6.41 / 3.98 (12) | -11.41 / 6.27 (7) |
| + trailing 3-day drift | +0.42 / 3.53 (27) | +0.87 / 5.60 (15) |
| + trailing 7-day drift | +0.65 / 3.01 (15) | +1.21 / 5.13 (9) |
| + trailing 14-day drift | +1.50 / 3.26 (12) | +3.09 / 5.37 (7) |
Table (`04`): where is the centre 3.3401 relative to each reading of the 12-28 print? (c = centre minus row; ladder sd 0.77c; rule sd 3.01c)
| reading | value | centre - row | in rule sd |
|---|---|---|---|
| (i) last print 3.3525, no drift | 3.3525 | -1.24 | -0.41 |
| (i) + 4 x trailing 3d / 7d / 14d / 54d drift | 3.3658 / 3.3425 / 3.3204 / 3.2910 | -2.57 / -0.24 / +1.97 / +4.91 | -0.86 / -0.08 / +0.66 / +1.63 |
| (ii) W-28 ladder crossing | 3.3334 | +0.67 | +0.22 (0.9 ladder sd) |
| (ii) D-25 crossing flat | 3.3481 | -0.80 | -0.26 |
| (iii) bot lag/speeds from the last print, margin .75 / .93 | 3.3415 / 3.3612 | -0.14 / -2.11 | -0.05 / -0.70 |
Reading: the centre is within noise of the 7-day drift, the ladder and the model run from the print; it is high only against long-window decay (54-day mean -1.54c/day is in-sample, a falling regime, and the last 5 daily changes were -0.67, +0.01, +1.00, +0.50, -0.50). The persistence+7d-drift forecast moved **+7.25c** since 12-21 (3.2700 -> 3.3425: the drift window rolled off the fall), centre +0.82c, ladder -3.49c: three different signs, so "the centre should have followed RBOB" is not what any of them did.
D-next vs W-28 slope per AAA day (c/day, (W28 - D-next)/days to 12-28): 12-21 +0.31, 12-22 +0.10, 12-23 **-0.51**, 12-24 **-0.49**. The "-0.5c/day" exists only since 12-23 (W-28 not listed before 12-21 15:37Z, so 4 days not 5). Model drift -0.27c/day vs ladder -0.49c/day: the ladder expects a further -0.67c more than the model by 12-28. D-ladder one-day record (n=3): listing error -1.98/+0.74/+1.05c, last-frame error -0.01/+0.09/+0.04c vs the printed bracket mid. W-21 (n=1): crossing missed the print by -0.4..-0.7c at 1.2..0 d out.

## 3. Question B: hold vs sell now (`05_hold_vs_sell.txt`)
Sell 118 at the bid 0.21 (size 4,349; broker fills 50% of a level per tick): proceeds 24.78, taker fee 1.38 (0.07 x118x0.21x0.79 = 1.3703, rounded up), net **23.40 = 0.1983/contract**. 14 x >3.36: no bid, unsellable either way. **Break-even: sell beats hold iff P(print > 3.34) < 0.198** (at the 17:47Z bid 0.13 it was 0.122). Entry fees 2.20 and avg price are sunk.
| probability source | P(>3.34) | hold - sell (118 lots) | sd hold payoff |
|---|---|---|---|
| 1 W-28 ladder mid (bid .21 / ask .22) | 0.215 (0.220) | +$1.97 (+$2.56) | $48 |
| 2a bot's own fair (trust .5, cap .15; shift +0.67c) | 0.349 | +$17.8 | $56 |
| 2b bot full trust @.75 / @.93 (counterfactual) | 0.505 / 0.969 | +$36.2 / +$90.9 | $59 / $21 |
| 3 persistence 0 drift, sd 3.98 | 0.623 | +$50.1 | $57 |
| 3 persistence + 7d drift (mean 3.3425), sd 3.01; empirical errors | 0.533; 0.562 | +$39.5; +$43.0 | $59 |
| 3 persistence + 14d drift (3.3204), sd 3.26 | 0.273 | +$8.9 | $53 |
| 3 persistence + 54d drift (3.2906) [in-sample, look-ahead] | 0.108 | **-$10.7** | $37 |
Outcome by 12-28 print (P&L vs cost basis, after the $2.20; 14 lots held in both; "sell" = 118 sold now at 0.21):
| print x | hold | sell now | hold - sell | P ladder | P bot (a) | P persist+7d |
|---|---|---|---|---|---|---|
| <= 3.330 | -70.94 | -47.54 | -23.40 | 0.340 | 0.190 | 0.339 |
| (3.330, 3.340] | -70.94 | -47.54 | -23.40 | 0.445 | 0.462 | 0.128 |
| (3.340, 3.360] | +47.06 | -47.54 | +94.60 | 0.205 | 0.334 | 0.253 |
| > 3.360 | +61.06 | -33.54 | +94.60 | 0.010 | 0.015 | 0.280 |
Expected hold P&L: ladder -45.43, bot(a) -29.57, persist+7d -4.11 (zero drift +8.55); sell now -47.4..-41.6. Hold beats sell in 9 of 10 rows; the margin is a spread-and-fee $2 under the ladder.
**Why the sources disagree:** the ladder's sd at 3.5 d to go is 0.77c, the persistence rule's measured 4-day error sd is 3.0c (4x wider; the ladder sd was 4.4c 7 days out, the same order as the 5-6c 7-day history). The ladder is market information we cannot reproduce; persistence uses none. Nothing tested here says which sd is right at 4 days.

## 4. Question C: pre-registered line for the next trader shift (JUDGEMENTS, not edges; `06_rule_numbers.txt`)
- **FLATTEN the 118 at the bid before the print iff, at the first frame after the 12-25 print posts (~14:17Z), either the 12-25 print mid <= 3.3317 (bracket top <= 3.335; -2.1c from 3.3525, where persistence+7d-drift P(>3.34) drops to the 0.198 break-even and the bot's carry-from-print centre is <= 3.3255) or the >3.34 bid >= 0.37 (net of fee >= the bot's own fair 0.349).** Such a one-day fall was <= -2.2c on 16 of 54 days in the sample but 0 of the last 10.
- **HOLD to the print otherwise** (in particular while the 12-25 print mid >= 3.3425, where persistence+7d P >= 0.42, the bot's shift is > -0.08c (its fair stays >= 0.198) and the bid < 0.37). The code's own exit (shift <= -0.84c) stays on and is unchanged.
- Re-compute the break-even (bid minus fee per contract, table (a)) every shift: it moves 1:1 with the bid.

## Caveats
- One weekly event (12-28), two correlated rungs, one falling-then-flat regime; the 7-day sample has n_eff ~7, 4-day ~13. All persistence/drift probabilities are normal approximations with in-sample sd (an empirical-error variant is shown). The ladder sd rests on 3 rungs.
- Print mids carry +-0.25c (up to +-1c in early wide brackets). 12-21..12-24 print publication times are the settled.json first-seen times (~14:16Z); earlier ones are assumed.
- 18:48Z+ RBOB ref is a closed-market value; it cannot enter the 12-28 centre at lag 6 but is what `ctx.perp` shows as "now" (the desk's request 1 on the perp holiday gap, not analysed here).
- Bin probabilities for the bot are the trust-0.5 curve (cap applied at >3.34 only).

## What is NOT shown
- No edge: nothing here says the ladder, the bot or persistence is right at 4 days; the **only independent test is the 12-28 print** (n=1, cannot reach significance).
- No sizing recommendation, no margin or k_down change (the k_down 0.04 match to the ladder is arithmetic, not a fit). No test of whether RBOB leads AAA beyond 14 days of data. No look at P4-05 or diesel. No Kalshi account tools or connector calls were used.
