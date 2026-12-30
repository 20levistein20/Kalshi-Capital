# P7: KXSPRLVL on 19 settled weeks of history — persistence model vs the ladder (quant P7, 2026-12-30)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/, tests/ edited; no account tools; the shell reaches no
Kalshi endpoint; ledger from `bash scripts/sync_data.sh` (tick 508, 19:47Z). Code `research/notes/code/p7_spr_hist_*.py`
(+ `.out.txt`). The PRE-REGISTRATION below was written and hashed BEFORE any forecast, ladder fit or trade was computed.

<!-- PREREG START -->
## PRE-REGISTRATION (frozen 2026-12-30 19:55Z, before running anything)

**What I had seen before writing it (disclosure).** (a) The weekly print series and its draws (INVENTORY-704, the 12-23 notes:
draw sd 0.84 over 16 weeks, 0.35 since 11-06) — so the forecast-error part (1) on PRINTS is not blind; (b) the SHAPE of one
event's candle frames (KXSPRLVL-26DEC16: quotes are ask-only, only a few traded rungs per hour, non-monotone stale asks at
far rungs) to learn what a "rung quote" is. No forecast error, ladder centre, model probability or trade P&L was computed
before this block was hashed. The ladder-versus-model parts (2) and (3) are therefore blind; part (1) is not.

### A. Sample and units
- Weeks = KXSPRLVL events on file with at least one quote frame: 17 history events (26AUG26 ... 26DEC16 incl. the weeks whose
  print is missing) via `panel.history_frames`, plus the recorded 26DEC23 and 26DEC30 via `panel.frames`. Event 26MMMDD settles
  on the EIA WPSR Table 1 level of the week ending 5 days earlier (title: "week ending ..."), released Wednesday 10:30 ET;
  close 14:29Z (EDT) / 15:29Z (EST). 26APR01 (strikes in barrels) and events with no frame are not weeks of this study.
- Print L_t (million bbl, one decimal): `panel.prints` value `v`; a value > 5000 is thousand bbl and is divided by 1000
  (26NOV18: 276361.0 -> 276.361). Strikes are in million bbl ("more than K"; YES iff L > K).
- 6 of the 19 weeks have NO print in `panel.prints` (OCT14, OCT21, NOV25, DEC09, DEC16, DEC23). Fill rule, in order:
  (1) panel print; (2) the value in `research/notes/storage-314-spr-weekly-2026.csv` (a secondary web series, 1 dp, built for
  STORAGE-314), accepted only if (i) it agrees within 0.05 with the panel print on EVERY week where both exist, and (ii) it
  lies inside the bracket the week's own settled rungs give (max strike with result 1 < L <= min strike with result 0);
  (3) otherwise the bracket midpoint (reported as a sensitivity, never primary). The prior-print history (draws) for the long
  sample comes from the same csv + panel (and the 12-25 print 255.7 from `panel.prints`).
- A print is KNOWN at a frame iff frame.ts >= (that week's event close + 1800 s) [event close for weeks without an event:
  the Wednesday close of the same clock]. So at the "168 h" frame (close - 168 h, the last frame at or before it) the
  previous week's print is usually NOT yet known (the EIA release is ~1 min after the close): that horizon is a TWO-step
  forecast (k = 2), the others k = 1. This is stated, not hidden; k is computed from the rule, not assumed.

### B. Forecast rules (3, fixed). Draw d_j = L_(j-1) - L_j (positive = SPR falling). m = latest week known, k = t - m.
- R1 persistence: d_hat = d_m.  R2: d_hat = mean(d_m, d_(m-1)).  R3: d_hat = mean of the last 4 draws.
- L_hat = L_m - k * d_hat. Model rung probability P(L > K) = 1 - Phi((K - L_hat) / s) with s walk-forward: sd (ddof 1) of that
  rule's own k-step errors over the last 12 weeks known at the frame (>= 6 needed, else 0.8), FLOOR 0.35 (INVENTORY-704's value).
- Error e = print - L_hat. Metrics: bias (mean e), sd, RMSE, MAE, tail frequencies P(|e| > 0.5) and P(|e| > 1.0). Two samples:
  Q = the quoted weeks (19; this is the study); P = every week of the 52-week series with 4 prior draws (descriptive, k = 1, 2).

### C. Ladder-implied centre (what a "rung mid" is here)
- Frame = the last frame with ts <= close - h (h in 168, 72, 24, 6 h) and ts > close - h - 3 h; else the week is absent at h.
  History frames are HOURLY CLOSING quotes, sizes 0 (not an order book); recorded frames (DEC23, DEC30) carry sizes.
- Rung quote q_K: two-sided (yb > 0 and ya present, ya - yb <= 0.10) -> mid; ask-only -> ask (an UPPER BOUND on P(YES), not a
  probability); bid-only -> bid (a lower bound). Reported separately, never blended without a label.
- Centre C_mid = linear interpolation of the 0.5 crossing between two ADJACENT two-sided rungs with q_lo >= 0.5 > q_hi and a
  strike gap <= 2 (the tightest bracket); C_ask = the same crossing on the ask-only/any-ask curve (an UPPER bound on the
  median). Implied sd only where >= 2 two-sided rungs have q in [0.10, 0.90] (Gaussian grid fit); otherwise "not identified".
  Availability counts (weeks with C_mid, with C_ask, rungs per frame, two-sided share) are reported before any comparison.
- Ladder vs rule comparison only on PAIRED weeks (both defined), same print: bias and sd of (print - C) against (print - L_hat),
  RMSE, and "ladder wider" = implied sd (if identified) > the rule's error sd. Expected before running (stated, not a result):
  at 24 h and 6 h the ladder has the Monday DOE inventory release (14:40Z Monday, public, 2 days before EIA; per the 12-23
  note, secondary) that a prints-only model lacks, so the ladder should win there; the fair contest is 168 h and 72 h.

### D. Trading test (hypothetical taker, one bet a week)
- At each frame, every quoted rung is a candidate on each side: YES at its ask (ya present); NO at 1 - yb (yb > 0 present).
  Edge = P_side - price - 0.07 p (1 - p) (unrounded fee on the price p paid, as the brief says). Trigger iff edge > 0.02.
  (Mispricing against the mid > fee + half spread + 2c is the same inequality on the executable price: the half spread is in
  the price. Ask-only rungs have no mid; the ask is the price.) One bet per week per (rule, horizon): the trigger with the
  largest edge (nested rungs = one bet). Payout 1 if the side wins at the settled rung result, else 0; net = payout - price - fee.
  Held to settlement, no exit fee, 1 contract, size displayed noted where recorded.
- Price bands (on the price paid): 1-10c, 10-50c, 50-90c, 90-99c; sides yes / no. Primary cells = 3 rules x 4 horizons, pooled
  over bands and sides (12). Band x side splits (8 per rule/horizon) are DESCRIPTIVE. Halves = the first and second half of the
  weeks that have a bet at that cell, by event date. `scripts/cell.py` is used only for ladder-only cells (two-sided rungs; no model):
  2 cells.
- Verdict per cell, fixed: n = weeks with a bet. n < 8 -> unproven (too few). 8 <= n < 20 -> unproven if mean net > 0 else null
  (negative). n >= 20 -> holds iff mean net > 0, t >= 2.0 (Bonferroni over 12 primary cells would need ~2.9; reported) AND both
  halves > 0; else null. NOTHING under 20 independent weeks is an edge, whatever the P&L.

### E. Regime risk (part 4)
Draw regime change = a week with |d_t - d_(t-1)| > 1.0 ("step") or d_t <= 0.1 after d_(t-1) >= 1.0 ("stop"). Counted on the 52-week
series and on Q; for each, the error a persistence bet would have made.

### F. Kill rules (pre-declared)
- K1 (centre): if at 168 h and 72 h the best rule's RMSE is not below the ladder centre's RMSE on paired weeks, persistence gives
  no centre advantage over the ladder there -> no model edge. Where there are < 5 paired weeks: "not measurable".
- K2 (tail): if P(|e| > 1.0) of a rule at k = 1 exceeds 15% on Q (a 0.35-sd model expects under 1%), no bet above 0.90 or below 0.10
  on that rule is justified; the cell is null.
- K3 (trade): a primary cell with mean net <= 0 at n >= 8 is null; no cell can hold below 20 weeks.
- Hold-out: when `health.json stats.history.todo` falls and weeks before 2026-08-22 gain candles, the same script is re-run
  UNCHANGED on them; this note's numbers are the in-sample reading.

### G. Number tried
Rules 3; horizons 4; primary trade cells 12; band x side descriptive splits 96 (3 x 4 x 8); cell.py cells 2; print-fill
sensitivity 1; centre definitions 2 (C_mid, C_ask). Reported as `--tried` honestly: 12 + 96 + 2 + 1 = 111 cells looked at.
<!-- PREREG END -->

## Results (run after the freeze; `code/p7_spr_hist_forecast.py`, `p7_spr_hist_ladder.py`, `p7_spr_hist_handcheck.py`; outputs `code/p7_spr_hist_*.out.txt`)

Frozen block sha256 `43e70e5dfe0d1d6f0c0e02c6cda35736cbd5e7e8909d771e587842e82723c7ff` (file `code/p7_spr_hist_prereg.sha256`; each script
prints "MATCHES the frozen hash" on its first line). Each script run twice: md5 of the output identical (forecast csv 6d73e5f5..., bracket
30129b24...; ladder csv 80b3df66..., bracket 973c1f07...). One week recomputed by hand from the raw jsonl/csv with no library
(`p7_spr_hist_handcheck.py`, 26NOV11 R1 24 h K280: ask 0.09, L_hat 281.8, s 0.746, P 0.992, edge +89.6c, lost, net -9.6c): equals the script's line to the digit.

### What was on file, and where the pre-registration did not survive contact (read first)
- 19 weeks with quotes (17 history events 26AUG26..26DEC16 plus the recorded 26DEC23 and 26DEC30); first close used 08-26 14:29Z; 7 more events
  (JUL08, JUL15, JUL22, JUL29, AUG05, AUG12, AUG19; six of them with prints) have no candles yet (`health.json` history `todo` 27,215), so this is the in-sample reading; the same scripts re-run unchanged on them are the hold-out.
- Prints: 13 panel prints in the window (units rule fired once: 26NOV18 276361.0 -> 276.361); 6 weeks (OCT14, OCT21, NOV25, DEC09, DEC16, DEC23) filled from the STORAGE-314 csv.
  **Pre-reg condition (i) FAILED on 1 of 19 common weeks** (week 07-24: panel 307.7, csv 307.6; the other 18 within 0.039) and (ii) held on all 9 filled weeks. By the letter the csv should
  not have been primary; I used it anyway (logged deviation) and ran the pre-registered fallback (bracket midpoint) in full: every conclusion below is identical in `*.bracket.out.txt`.
- Quotes are ask-only almost everywhere: rungs per frame 8.3 (168 h, 3 weeks), 2.1 (72 h), 3.6 (24 h), 3.1 (6 h); two-sided per frame 3.3 / 0.9 / 0.25 / 0.12. A frame at 168 h exists for only 3 weeks (candles span about 8 days and
  quote only traded rungs); DEC30 has no frame before 09:32Z so no 6 h row. The pre-registered C_mid (adjacent two-sided rungs) exists in 2 weeks at 72 h and none at 24/6 h. The ask curve is non-monotone stale asks (a 0.98 ask on a
  rung 4M above the print), so C_ask is junk at 6 h (286.7 and 271.4 against prints 284.6 and 263.1).
- ADDED AFTER SEEING THE DATA (not pre-registered, counted in the number tried): C_ask_env (running-min envelope of asks) and C_brk, a bound bracket: Kb = highest rung whose YES BID >= 0.5 (median above it), Ka = lowest rung whose
  ASK < 0.5 (median at or below it), centre = their midpoint. Tried: 111 pre-registered + 2 = 113.
- At 168 h the previous print is unknown at the frame in most weeks (EIA releases a minute after the close), so 168 h is a two-step forecast whenever a frame exists; the 3 weeks that have one are 26SEP09 and 26OCT14 (EIA released a day late after Labor Day and Columbus Day) and 26NOV04 (the clocks changed: a 169 h gap); k was 1 in all three, so the 168 h row is n = 3 and is NOT the two-step case the rule was written for.

### (1) Forecast error of the three rules (error = print - L_hat, million bbl), Q = the 19 quoted weeks
| rule | k | n | bias | sd | RMSE | P(abs e > 0.5) | P(abs e > 1.0) | 1st half bias / 2nd half bias |
|---|---|---|---|---|---|---|---|---|
| R1 last change | 1 | 19 | +0.084 | 0.890 | **0.870** | 36.8% | 15.8% (3 of 19) | +0.56 / -0.34 |
| R2 mean of 2 | 1 | 19 | +0.147 | 1.153 | 1.132 | 42.1% | 31.6% | +0.89 / -0.53 |
| R3 mean of 4 | 1 | 19 | +0.154 | 1.497 | 1.465 | 57.9% | 36.8% | +1.26 / -0.84 |
| R1 | 2 | 19 | +0.337 | 2.322 | 2.285 | 78.9% | 47.4% | +1.91 / -1.08 |
- By horizon (weeks with a frame): 72 h n=14 R1 RMSE 0.983; 24 h n=16 0.937; 6 h n=16 0.939; 168 h n=3 1.20 (not measurable). R2 and R3 are worse everywhere: the draw has regime steps and the longer the average the more it lags them.
- The longer prints-only series (P, 48 weeks of 2026, k=1): R1 RMSE 1.40, P(abs e > 1.0) 31%, sd 1.41: the ramp from April (draws 1.8 to 9.9) dominates it; descriptive only.
- sd by regime: R1 error RMSE 0.36 on the 7 weeks since the 11-06 step (11-13..12-25), 0.87 over all 19. So **INVENTORY-704's 0.35 is the steady-regime sd and 0.8 is the cross-regime sd; neither is wrong, the choice is the regime call.**
- **K2 FIRED for all three rules** (P(abs e > 1.0) at k=1: 15.8%, 31.6%, 36.8% against the 15% line; R1 is on the line by one week, 3 of 19, at the 2026-08-21/09-04/11-06 steps). A 0.35-sd model expects under 1%.

### (4) Regime of the draw
- Draw series 2026 (week ending 01-02 .. 12-25): flat to slightly negative (a net fill of up to 0.8) to 03-27, 0 draw for 7 weeks, then 1.8 (04-03), 4.1, 4.1, 7.2, 5.2, 8.6, 9.9 (05-15), a taper 9.1/8.0/7.9/8.9/9.1/5.5/6.2/3.0/5.1/3.7/2.9/6.1/5.3/3.7/3.1/1.2/0.4/0.4/0.8/0.8/0.0/0.3/0.1/0.4, then 2.7 (11-06) and 3.1, 2.9, 3.0, 3.4, 4.0, 3.7, 3.7.
- Regime-change weeks (|change of draw| > 1.0): **15 of 51 weeks in 2026, 2 of 18 since 08-28 (09-04 draw 3.1 -> 1.2, 11-06 0.4 -> 2.7)**. "Stops" (draw <= 0.1 after >= 1.0): 0. In those weeks the persistence error was 1.1 to 3.6 (R1). Since 11-06 the change of draw has sd 0.36, max 0.60 (7 weeks). The risk to a persistence bet is therefore the step week, and nothing in the prints says when the next one is (the STORAGE-314 arithmetic puts the end of the 172M program around the week of 01-22, unverified).

### (2) Ladder-implied centre against the print
- Paired weeks (both centre and rule defined), error = print - centre vs print - L_hat:
  - pre-registered C_mid: 72 h n=2 (ladder +0.59 bias, RMSE 0.59; R1 RMSE 1.15); 168, 24, 6 h n=0: **not measurable**.
  - pre-registered C_ask: 72 h n=5 (ladder RMSE 0.62, R1 0.82: ladder better; K1 by the letter FIRED on 5 weeks); 6 h n=2 junk (RMSE 6.0).
  - added C_brk (the only definition that exists at 24 and 6 h): 72 h n=4 ladder RMSE 0.87 vs R1 0.45 (persistence better, n=4); **24 h n=6 ladder RMSE 0.47 (bias +0.28) vs R1 1.22; 6 h n=6 ladder 0.64 vs R1 0.47** (the bracket is 1M wide so its midpoint carries a 0.5 quantisation error); 168 h n=1.
  - So K1 is not decidable at 168/72 h: 0 to 5 paired weeks and the two definitions with n >= 4 disagree. At 24/6 h the ladder's bounds are never wrong: the bid bound Kb sat below the print in 10 of 10 weeks (24 h) and 10 of 10 (6 h), the ask bound Ka at or above it in 10 of 10 and 12 of 12, while R1 misses by more than 1.0 in 19% of the 16 weeks with a frame. The expected reason (stated before running): the DOE Monday inventory release (14:40Z Monday, public, two days ahead of EIA) is in the ladder and not in a prints-only model; not verified here (the source is the 12-23 note, secondary).
  - Implied sd identified (>= 2 two-sided rungs in [0.10, 0.90]) in 2 weeks only (72 h: 26AUG26 sd 1.55, 26NOV25 sd 1.15, three-point fits, rmse 0.002). "Ladder wider than persistence": **not measurable (n = 2)**.
  - Rung Brier on two-sided rungs (the only rungs where a mid is a probability): 72 h n=12 rungs, 9 weeks: mid 0.058 vs R1 0.088, R2 0.089, R3 0.070; 24 h n=4: mid 0.003 vs R1 0.080; 6 h n=2: 0.009 vs 0.184. The ladder beats the persistence probabilities wherever it can be scored, which is mostly where it is informed.

### (3) Hypothetical taker trade (one bet per week, edge > 2c after fee on the price paid, nested rungs one bet; sizes 0 in candle frames)
| rule | h | weeks with frame | bet weeks | mean net c/contract | sd c | t | wins/losses | half 1 / half 2 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 168 | 3 | 1 | -24.2 | n/a | n/a | 0/1 | n/a | unproven (n=1 < 8) |
| R1 | 72 | 14 | 11 | -8.06 | 38.2 | -0.70 | 2/9 | -19.6 / +1.6 | null (negative, n=11 weeks) |
| R1 | 24 | 16 | 12 | -7.53 | 5.7 | -4.54 | 0/12 | -8.0 / -7.1 | null (negative, n=12 weeks) |
| R1 | 6 | 16 | 11 | -6.57 | 5.3 | -4.13 | 0/11 | -6.2 / -6.9 | null (negative, n=11 weeks) |
| R2 | 72 / 24 / 6 | 14 / 16 / 16 | 10 / 12 / 13 | -10.18 / -7.26 / -6.71 | | -0.78 / -4.45 / -5.01 | 2/8, 0/12, 0/13 | both halves negative at 24 and 6 h | null (negative) |
| R3 | 72 / 24 / 6 | 14 / 16 / 16 | 10 / 11 / 12 | -7.86 / -7.63 / -5.59 | | -0.64 / -4.47 / -5.82 | 2/8, 0/11, 0/12 | both halves negative at 24 and 6 h | null (negative) |
- 12 primary cells: **0 holds; 10 null with a negative mean on 10 to 13 weeks; 2 unproven (168 h, n = 1)**. No cell has 20 weeks (19 weeks exist; at most 16 have a frame; at most 13 trigger), so none could hold whatever the P&L. At 24 and 6 h every bet loses (0 of 12 .. 0 of 13) and the loss is the price paid (1-10c longshots and 1c "NO" legs): the model sells what the ladder already knows. At 72 h the mean is noise (sd 30-40c: the 50-90c bets lose 50-72c, the two wins pay +50-59c); halves -19.6 / +1.6 (R1).
- Sensitivity (print fill = bracket midpoint, 6 weeks differ by up to 0.5): same picture (R1 72 h -8.06c n=11, 24 h -7.44c n=13, 6 h -6.65c n=12; R2 72 h -16.95c).
- Displayed size exists only on recorded frames (DEC23, DEC30: 25-250 contracts, one 0.01-lot dust bid); every history bet is a closing quote of unknown size.
- `scripts/cell.py` ladder-only cells (no model; two-sided rungs only, `--tried 111`): YES 90-100c at 20-28 h: 1 event, 2 rungs, +0.93c, "not evidence yet: 1 close day, 20 needed" (`p7-spr-hist-cell-fav24.md`); NO 10-50c at 66-78 h: 5 events, 6 rungs, -3.02c, t -0.21, "not evidence yet: 5 close days, 20 needed" (`p7-spr-hist-cell-mid72.md`).

### Verdicts
| claim | verdict | n weeks |
|---|---|---|
| R1 persistence is a good centre in a steady regime | holds as a forecast (RMSE 0.36, 7 weeks) | 7 |
| R1 / R2 / R3 error sd <= 0.35 across regimes | **null**: sd 0.89 / 1.15 / 1.50 (K2 fired, 3 of 19 abs e > 1.0 for R1) | 19 |
| prints-only model centres tighter than the ladder | **null at 24 h** (R1 RMSE 1.22 vs ladder 0.47, n=6; bounds never wrong in 10 of 10 weeks); **6 h: no gain** (R1 0.47 vs 0.64, n=6, inside the 1M bracket's quantisation; bounds never wrong in 10 of 10 / 12 of 12); **unproven at 168 and 72 h** (0 to 5 paired weeks, definitions disagree) | 0-6 |
| ladder wider than persistence | not measurable (implied sd in 2 weeks) | 2 |
| taker trade on the model, any rule / horizon | **null** (10 cells negative, 2 unproven); nothing under 20 weeks is an edge | 1-13 |
No INVENTORY file written (no cell holds). INVENTORY-704 stays rejected; its kill rule (3 of 6 weeks with |change of draw| > 1.0) stands unfired (0 of the last 7 weeks), and the regime-change count above is the better risk number.

### Limitations
Candle quotes are hourly closing quotes (no displayed size, no book), so no result is about size or fills; ladder frames hold 0 to 12 traded rungs and most are ask-only; 19 weeks, 3 at 168 h, one regime ramp and one taper in the window; 6 of the 19 Q prints and the whole pre-2026-08 series come from a secondary web csv; the DOE Monday release is not a feed here, so a bot cannot use it; `todo` is still 27,215: re-run `python3 research/notes/code/p7_spr_hist_ladder.py csv` unchanged when the earlier weeks have candles (the hold-out), and after the 01-06 and 01-13 prints.
