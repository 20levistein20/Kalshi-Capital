# P7 copper shock of 2026-12-31: how the open copper ladders reacted (event study, n = 1)

Desk P7 (quant). Research only: paper money, recorded frames only, no order, no credential, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched, the hold-out never opened (`panel.frames(..., fine=True)` and `panel.outcomes` with their defaults; every market here closes 2026-12-31 22:00Z). **This is ONE event: every ladder, every rung and every frame below is one bet seen many times, and nothing here is evidence of an edge.**

Code: `research/notes/code/p7_copper_shock_1231_ladder_reaction.py`. Outputs it writes: `p7_copper_shock_1231_ladder_reaction.out.txt` (stdout, 2,531 lines: frame census, perp stream, every table, every fill), `p7_copper_shock_1231_rungs.csv` (**the rung-by-rung table**: 11,149 rows, one per frame x ladder x rung: right side, ask, displayed size, order, fee, P&L, next-row price, the rule's fair and its fill), `p7_copper_shock_1231_tables.md` (the tables of this note, machine-written; they are appended unedited under "Appendix"). Run `python3 -I research/notes/code/p7_copper_shock_1231_ladder_reaction.py` from anywhere, about 10 s.
**Reproducibility:** run twice on the same synced ledger (`data synced: tick 561 at 22:47:35Z`); identical bytes both times: `.out.txt` md5 `15947e90c3ed9a763bb2177757e06005`, `_rungs.csv` md5 `351a570b36c5a68148d9e74a83e0931e`, `_tables.md` md5 `743cd83d970184cbd2732ae29ab5bb77`.

## What was reused, what was chosen
Reused from this desk's ladder reading (`p7_coppermon_ladder_study.py`, read together with `p7_cuau_lib.py` and `p7_scorekit_copper_horizon.py`; the first runs a whole study at import, so its functions are **copied**, not imported): YES <=> round(S,2) > K, so fairs and fits use K + 0.005; the driftless-lognormal ladder fit P(S>K) = N((u - ln K' - s^2/2)/s) by least squares on rung mids with 0.03 <= mid <= 0.97 and no spread filter (**variant A**; "centre" = S* = e^u, the implied spot; `sig` = s / sqrt(T to the close) annualised); the scorekit's spread <= 10c rung filter as **variant B**; vol of the perp ref = `engine.sdk.realized_vol_bars` on `perp_bars.json`, open and not-stale bars (`engine.perptape.bar_flags`), last 192, gaps excluded, a bar counted only when its slot has ended (`sigma_b`). Fee: `engine.fees.fee` = round-up-to-the-cent of 0.07 x qty x p x (1-p) on the **whole order** (so per contract = order fee / qty). The repo's fee function is the broker's rounding, as the brief asked.
Pairing: every quote is paired with the perp ref of the **previous frame** of the combined stream (the last frame with a smaller ts that carries the copper perp), never the same frame's. Between 00:00Z and 22:00Z that is the two-minute near-close frame in which only the perps were recorded (age 120 s in most frames, 70-127 s in all of them except 101 s at 02:27:19Z), except the recorder gap 07:58Z..10:02Z (previous-frame ages 600, 1861, 1894, 1844 s at the 08:08, 08:39, 09:10 and 09:41Z frames; census table in the `.out.txt`).

## Frames used and every filter
- Stream: `panel.frames('data', start=12-30 23:00Z, end=22:00:00Z, fine=True)`: 646 distinct timestamps (a raw and a fine frame with the same ts are merged by market id; their shared rows agree on yb/ya/ybs/yas in all cases, 0 disagreements). Those before 00:00Z serve only as "previous frame".
- **Ladder frames (00:00Z..22:00Z, ts <= close): 100 = 42 full 30-minute frames** (00:25:55Z, 00:56:48Z, ... 21:33Z; the whole ladder: 25 rows at 00:25Z, 140 at most once the rungs were added after the jump) **+ 58 near-close frames, two minutes apart, 20:01:37Z..21:58:53Z**. Of the 31 frames between 19:00Z and 20:00Z only the two full ones carry copper rows, so the near-close ladder rows of this event start at 20:01:37Z, not at the 3 h mark. They are partial: W has no row in the near-close frames from 20:01Z to 20:59Z (it is in the full frame at 20:30:47Z, then 40 rows from 21:01Z), MON has 20-23 rows until 20:59Z and 40 after, and in the last half hour D has 1-2 two-sided rungs of 60. Frames at or after 22:00:00Z are excluded. 621 perp frames carry the ref (age of a ref at its frame at most 1 s). The first ladder frame of 12-31 is 00:25:55Z (the frames between 23:55:01Z and 00:25:55Z carry no ladder rows).
- Rows: event suffix 26DEC3117 of KXCOPPERD (60 rungs), KXCOPPERW (40), KXCOPPERMON (40); 140 market ids, all with a result; **the results match the rule YES <=> round(6.02,2) > K on all 11,194 recorded rows (0 mismatches)**; the three prints are 6.02. KXCOPPERHIGHM/LOWM are not studied. D and MON have **no strike in common** (D 5.40..6.58 by 0.02; MON a different grid); D&W share 20 strikes, W&MON 20.
- Informed bound: every rung with a displayed ask on the side the result says won; displayed size >= 1 contract; 0 < price < 1; order = min(100, displayed size) contracts at that ask; P&L = q(1 - p) - order fee. NO ask = 1 - yb (checked against the recorded `na` on 7,783 rows: 0 differences), its size = ybs.
- Rule (no ladder input): fair_yes = N((ln(ref_prev) - ln(K+0.005) - s^2/2)/s), s = sigma_b x sqrt((22:00Z - ref_ts_prev)/year); buy YES when fair_yes - ya - fee/ct > 3c, buy NO when (1 - fair_yes) - na - fee/ct > 3c; same size >= 1, q = min(100, size) filters; no spread, age or rung-count filter; one vol (sigma_b x 1). Variants shown next to it: sigma_b x0.75, x1.25, edge > 5c and > 0c, and the ref one ladder frame (about 30 min) older. A candle vol was not used (the hourly candle cache ends 01:00Z on 12-31).
- Added after I had seen the per-frame centre table (so treat as descriptive): the "bracketed" variant (usable mids on both sides of 0.5; an unbracketed fit is an extrapolation), the `x` mark for a failed fit (rmse above 10c of probability), and the five period splits.

## Jump clocks (from the perp stream, code section 0 / 0a)
Pre-jump ref 5.5295 (02:27:19Z); 5.5385 at 02:43:19Z; **onset = first frame >= +1%: 02:45:19Z, ref 5.6535**; >= +7.5% at 02:54:16Z (5.9885); 6.0397 at 02:56:16Z, 6.156 at 02:58:16Z; **03:29:10Z = first frame >= +15%: 6.3782**; day high 6.4880 at 04:32:55Z; low 5.4880 at 01:04:49Z; last frame 21:58:53Z 6.0242; print 6.02. The ref went 5.54 -> 5.65 -> 5.82 in four minutes (02:43:19Z..02:47:19Z) and was at 6.04 by 02:56:16Z, 11 minutes after the onset frame.

## (1) How long until the ladder centre was within 1% and 0.3% of the previous frame's perp ref
Variant A, all fits (minutes from the 02:45:19Z onset; "frames" = ladder frames from the onset up to and including the hit, fitted or not; full table with the bracketed and B variants in F2):

| ladder | within 1%: first frame | min after onset | frames | min after the 03:29 frame | within 0.3%: first frame | min after onset | frames |
|---|---|---|---|---|---|---|---|
| D | 04:00Z (+92 bp) | 75 | 3 | 31 | 05:33Z (+14 bp) | 168 | 6 |
| W | 03:29Z (+84 bp) | 44 | 2 | 0 | 05:33Z (+29 bp) | 168 | 6 |
| MON | 04:00Z (+92 bp) | 75 | 3 | 31 | 06:04Z (-26 bp) | 199 | 7 |

- Bracketed fits only: D within 1% at 04:30Z (106 min), the others as above. Variant B (spread <= 10c): W and MON within 1% at 03:29Z (+84, +89 bp), D at 04:30Z; within 0.3%: D 04:30Z (106 min), MON 06:04Z, W 06:35Z (230 min).
- **The first ladder frame after the onset (02:58:16Z, 13 minutes on) was not within 1% in any ladder**: the fits were at S* 6.364 (D), 6.541 (W), 6.363 (MON) against a previous-frame ref of 6.0397 (+523, +798, +521 bp), but all three are extrapolated fits (usable mids do not bracket 0.5; `*` in F1), implied vol 1.1 to 1.7 annualised against 0.30-0.31 before the jump. Against their own 02:27Z centres (5.525, 5.527, 5.528) the three ladders had re-priced by about +15% (D, MON) and +18% (W) by then, on weak fits: they were not slow, they overshot a ref that kept rising. At 03:29:10Z W and MON were +84 and +108 bp above the previous ref and D +448 bp (rmse 6.6c, a poor fit); at 04:00:01Z all three were +92, +86, +92 bp above the previous ref (6.3325).
- **0.3% is at the noise floor, not a finish line**: the three centres' offset to the previous frame's ref over the five pre-jump ladder frames was 0-23 bp, mean 8 (D), 10 (W), 9 (MON) bp. From 10:12Z to 13:48Z every one of the 24 ladder-frame cells has the centre ABOVE the previous ref (+4 to +170 bp) while the ref drifted from 6.06 to 5.94. **From the onset, the offset stayed under 1% in every later fitted frame before 19:00Z only from 14:19Z (D, MON) / 13:17Z (W), and under 0.3% only from 14:50Z (D), 17:24Z (W), 17:55Z (MON)** (F2). The failed fits at 19:59Z onward (D S* 10.9 to 243, rmse 68-79c, on 3-7 usable rungs) are why "stays to the close" reads "never" in the `.out.txt`; they are not information.
- Against the print (hindsight, bracketed, rmse <= 10c fits; section 1c): 06:00Z..19:00Z mean |S* - ref_prev| 60 / 57 / 54 bp (D / W / MON) and mean |S* - 6.02| 128 / 146 / 131 bp, while the previous-frame ref itself was 126-131 bp from the print in the same frames: **the ladder centres were no closer to where the print landed than the perp was**.
- Ladder-implied vol after the shock (annualised, from s to the close; F8 / section 4b): 0.49 / 0.50 / 0.58 at 04:00Z, 0.40 / 0.51 / 0.47 at 04:30Z, 0.55 / 0.51 / 0.45 at 05:02Z, 0.76 / 0.56 / 0.52 at 05:33Z (D / W / MON), against sigma_b 1.07 at 03:29Z rising to 1.17 by 05:33Z (the jump's return enters the 192-bar window with the 02:30Z bar, complete at 03:00Z; before that sigma_b was 0.254).

## (2) Taker P&L net of the engine fee
### Hindsight bound (perfectly informed taker; sums over rung-frames, one bet)
Buy the right side of every rung with a takeable ask, every frame (the same rung is re-bought at every frame, so these are bounds on what the quotes displayed, not a portfolio):

| ladder | rung-frames | contracts | $ | c per contract |
|---|---|---|---|---|
| D | 705 | 23,413 | 8,529.56 | 36.43 |
| W | 500 | 25,026 | 7,041.57 | 28.14 |
| MON | 359 | 21,867 | 5,821.88 | 26.62 |

Sum of the three ladders $21,393.01 (the three printed lines added); on the 42 full 30-minute frames only $19,397.25 (F6). By time: before the onset 115 rung-frames, 9,928 contracts, **$5,596.96 (56.37 c/ct)** (every pre-jump rung, strikes 5.33-5.76, settled YES, so this is the YES side of the whole pre-jump ladder, mostly cheap out-of-the-money rungs the jump later put in the money; nothing there was knowable); onset to the 03:29 frame 57 rung-frames, 4,567 ct, $403.69 (8.84 c); from 03:29Z to the close 1,392 rung-frames, 55,810 ct, $15,392.36 (27.58 c). **A purchase once per rung** at its first takeable right-side ask of the day: 120 rungs, 7,306 ct, $2,475.81 (33.89 c/ct); once per rung at or after the 03:29 frame: 107 rungs, 5,282 ct, $1,039.22 (19.67 c/ct). The per-frame, per-ladder table is F3; **every rung of every frame is in the CSV**. After the onset the right side was often displayed in tiny size: at 03:29Z D offered 26 right-side rungs with 311 contracts in all (18.7 c/ct, $58.22) while at 04:00Z it offered 21 rungs with 1,951 contracts ($1,482.60, 76.0 c/ct). The broker fills at most 50% of the displayed size; this bound uses the full displayed size up to 100 (not halved).

### The rule (ladder-independent fair around the previous frame's ref, buy when fair - ask - fee > 3c)
Primary run: **1,657 fills in 100 frames, 55,764 contracts, +$4,156.94 (7.45 c/ct); 266 winning and 1,391 losing fills** (D 847 fills +$1,724.60, W 468 +$1,764.45, MON 342 +$667.90). One position per rung (first fire): 113 rungs, 7,664 ct, **+$1,185.13 (15.46 c/ct), 69 winners, 44 losers**. By side: YES 626 fills **-$1,877.57**, NO 1,031 fills +$6,034.51. On the 42 full frames only: 1,029 fills, +$4,562.87.

| period (chosen after the frame tables were seen) | rule fills | contracts | $ | c/ct |
|---|---|---|---|---|
| A pre-jump 00:00Z..02:45Z | 22 | 1,905 | -112.16 | -5.89 |
| B onset..03:29Z | 32 | 2,165 | +307.58 | +14.21 |
| C 03:29Z..06:00Z | 167 | 12,147 | **+5,052.82** | +41.60 |
| D 06:00Z..19:00Z | 718 | 20,381 | -784.24 | -3.85 |
| E last 3 h 19:00Z..22:00Z | 718 | 19,166 | -307.06 | -1.60 |
| total | 1,657 | 55,764 | +4,156.94 | +7.45 |

- **One frame and one outcome carry it**: the 04:00:01Z frame alone is +$2,849.16 (68.5% of the total) on 53 fills, median displayed size 500; nine of the twelve largest fills of the day are there: nested NO rungs K = 6.02..6.12 bought at 5-6c at q = 100 (fair 0.17-0.27), each +$93.60 to +$94.66 (the other three of the twelve are two MON fills at 05:33Z and 06:04Z, +$93.60 each, and the largest loss, below). They won because the print landed at 6.02: ln(6.02 / 6.3325) = -5.06%, which is 0.99 s.d. of the rule's own distribution at that frame (s = 5.10% to the close) and 1.9 to 2.3 s.d. of the ladders' own fitted s (2.2-2.6%). The same rule at 01:57Z bought NO at 94c on K = 5.66 (W, q 100) and lost $94.40 when the jump came.
- The rule's vol was twice the ladder's after the shock (sigma_b 1.1-1.2 against implied 0.4-0.6), and before it (02:58Z) it still used the pre-jump vol 0.254 around a ref of 6.04 (s = 1.2%) and still made +$307.58 on 32 fills that frame: stale-vol and wide-vol are both "one draw".
- **Sensitivities (F5)**: sigma_b x0.75 $4,185.82 (958 fills); x1.25 $4,056.96 (2,251 fills); edge > 5c $4,845.66; edge > 0c $2,322.32 (3.07 c/ct); **ref one ladder frame (30 min) older: $3,825.13 all frames but first-fire-per-rung only +$96.68 (1.92 c/ct, 51 winners, 64 losers)**: the per-rung result is not stable to a 30-minute-older ref. Every variant is positive on this one path and the YES side loses in all of them (-$614.65 to -$2,535.00).
- **Displayed size at the fills**: p10 6.0, p25 6.0, median 6.0, p75 100, p90 250, max 3,380.5 contracts; 976 of 1,657 fills (59%) show under 10 contracts; the fills with size >= 100 earned 119% of the total P&L (the small ones net lost). The broker would take at most 50% of that size.
- **Independent bets: 1.** All three ladders and all 140 rungs close at 22:00:00Z on one print; 100 frames, 1,657 fills and 113 first-fire rungs are one bet seen repeatedly (nested rungs of a ladder are one bet, the three ladders share the shock, the frames share the path). No t-statistic is computed because there is no sample to compute it on.

## (3) One tick later (the same order at the market's next recorded row)
| order set | next row | fills / orders with a later quote | price same / cheaper / dearer | $ at the fill | $ at the later row | c/ct now | c/ct later | median gap |
|---|---|---|---|---|---|---|---|---|
| rule | any later row | 1,651 / 1,657 | 638 / 499 / 514 | 4,173.74 | 3,534.63 | 7.53 | 6.38 | 30.8 min |
| rule | later row within 200 s | 671 / 1,657 | 472 / 136 / 63 | -405.34 | -411.13 | -2.29 | -2.32 | 2.0 min |
| hindsight | any later row | 1,398 / 1,564 | 419 / 411 / 568 | 21,011.09 | 18,722.63 | 34.50 | 30.74 | 30.9 min |
| hindsight | later row within 200 s | 300 / 1,564 | 207 / 47 / 46 | 2,070.16 | 2,035.07 | 18.79 | 18.47 | 2.0 min |

**The data allow a true one-tick line only for the last two hours**: a later row within 200 s exists only for fills at 19:59:37Z..21:56:53Z (61 frames), because between the 30-minute frames the ladders of this event are not recorded before 20:01:37Z (W rows are absent from the 20:01-20:59Z near-close frames). **For every fill at the shock (02:58Z..06:00Z) the next row is 30 minutes later, so the "any later row" line is a 30-minute-later line, not a tick: it says the 30-minute-late order would have cost 1.15 c/ct more on the whole and still paid; it does not tell what a two-minute-late order would have paid at the shock.** The late-day fills lose with or without a tick (-2.29 vs -2.32 c/ct).

## (4) Did the daily, weekly and monthly ladders disagree?
Same print, same close, so at a common strike the three contracts are one contract. Centres (F8; failed fits blanked): before the jump the three fitted centres were within 7 bp of each other; at 02:58Z W (6.541) sat 275 bp above D (6.364) and 277 bp above MON (6.363) (all three unbracketed fits); at 03:29Z D (6.610, rmse 6.6c) was 363 bp above W (6.374) and 339 above MON (6.389), which agreed within 24 bp; at 04:00Z the three agreed within 6 bp (6.391, 6.387, 6.391); from 04:30Z to 14:19Z D-W ranged -67 to +75 bp and W-MON -67 to +62 bp (not counting the 08:39Z and 09:10Z D fits on 3 rungs, +1,015 and +1,031 bp); from 14:19Z to 19:28Z D's centre is below W's and MON's in all 11 frames (by 9 to 45 bp and 11 to 30 bp) and W-MON stays within 15 bp. Same-strike mids (F9; pairs of rungs with both sides quoted; D-MON has no common strike): mean absolute difference **D-W 0.57c before the jump, 4.52c from 03:29Z to 06:00Z, 4.86c 06:00-19:00Z, 5.38c in the last 3 h (max 17.5c); W-MON 0.90c, 3.10c, 3.19c, 2.63c (max 15.5c)**. **Cross-ladder locks (YES ask on one ladder + NO ask on another at the same strike costing under $1 before fees, positive after both fees): 0 in all 100 frames.** The ladders disagreed by several cents in their mids after the shock, never as a crossed book that a taker could lock; the monthly was not an outlier of the other two on this day.

## Caveats (what this does not show, what I could not check)
1. n = 1. One path, one print, one shock; no number here has a sampling distribution. The hindsight bound is not an edge: it needs the print.
2. The rule's total is driven by one frame (04:00Z, 68.5%) and by NO longshots that won because the print came back to 6.02; with the ref 30 minutes older the first-fire-per-rung total is +$96.68. Do not read 7.45 c/ct or +$4,157 as an expectation. The rule was run with a vol (sigma_b) chosen before the run, not tuned; the five periods, the bracketed variant and the failed-fit mark were added after the per-frame tables were seen.
3. Orders are the full displayed size up to 100, NOT halved by the broker's 50% fill fraction and with no book walking (recorded frames hold the top of book only here); 59% of the rule's fills show under 10 contracts.
4. The ladder fits are mid fits to books that were one-sided and wide after the shock (many rungs have a bid only or an ask only; the usable-rung count and rmse are in F1). Fits at 02:58Z (unbracketed), 03:29Z (D, rmse 6.6c) and 08:39Z..09:10Z (3 rungs) are weak; the fits from 19:59Z are failed. The 0.3% test is at the noise floor of both the fit and the perp.
5. Ladder rows are the scan/recorded quote of the frame (the one-book-per-tick change landed at 2026-12-31 13:15Z, so earlier frames may differ from what the depth book would have filled; I did not check which of these markets were watched).
6. Recorder gap 07:58Z..10:02Z: ladder frames 08:08:23Z, 08:39:24Z, 09:10:58Z, 09:41:42Z pair with a previous frame 10, 31, 32 and 31 minutes old (the 09:41:42Z one has no usable rung in any ladder: 18, 3 and 24 rows, no two-sided rung in D, W or MON); MON has no two-sided rung at 08:39Z, 09:10Z and 09:41Z.
7. I did not check what caused the jump (a market move or an index artefact): I used the ledger's `ref` as it was recorded, and the D, W and MON prints all equal 6.02, so the print agrees with the perp. I did not read the contract rules for D and W (the +0.005 rounding convention is from the MON study; 0 of 11,194 recorded result rows contradict it).
8. The 03:29Z frame is itself paired with the 03:27:10Z ref (6.3205), 2 minutes older than the 6.3782 of that frame: the W and MON "within 1%" hits at 03:29Z are measured against a ref 0.9% below that frame's own (6.3205 vs 6.3782), which the brief's pairing rule requires; against the same-frame ref the offsets would be smaller (not computed, and not the honest pairing).

## Verdict
**What this shows:** on 2026-12-31 the three copper ladders re-priced (on weak, extrapolated fits) within the first recorded frame after the +1% onset (13 minutes), overshooting the lagging previous-frame ref, were within about 1% of the perp ref from 44 to 75 minutes after the onset, and were within 0.3% (the pre-jump offsets average 0.08-0.10%) first at 168 to 199 minutes; they then disagreed with one another by a few cents per strike for the rest of the day without ever crossing, and their centres were no closer to the 6.02 print than the perp was. A perfectly informed taker could have made up to about $21k summed over rung-frames on displayed size, $19k on the 30-minute frames alone (a bound, not a strategy; it repeats the same rungs), and a ladder-independent lognormal rule would have made +$4,157 (YES side -$1,878, NO side +$6,035), almost all of it at the 04:00Z frame on one outcome. **What this does not show:** any repeatable lag, any edge for a rule, any value of the ladders' vol over the perp's, or that the displayed size could be taken: n = 1 independent bet, a 50% broker fill fraction not modelled, a 30-minute not a two-minute one-tick line at the shock. Nothing beyond "describe this event and keep the code" is supported.

---
## Appendix: the machine-written tables (`p7_copper_shock_1231_tables.md`, unedited)
### F1. Ladder centre vs the previous frame's perp ref, every full 30-minute ladder frame (variant A; `*` = usable mids do not bracket 0.5; `x` = failed fit, rmse above 10c of probability)
| frame | ref_prev | D n | D S* | D off bp | D rmse c | W n | W S* | W off bp | W rmse c | MON n | MON S* | MON off bp | MON rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 00:25Z | 5.5050 | 8 | 5.505 | -1 | 1.4 | 6 | 5.501 | -7 | 1.9 | 7 | 5.501 | -8 | 1.5 |
| 00:56Z | 5.5052 | 9 | 5.503 | -4 | 1.5 | 6 | 5.501 | -8 | 0.5 | 7 | 5.503 | -3 | 1.4 |
| 01:26Z | 5.5050 | 9 | 5.499 | -11 | 1.7 | 6 | 5.499 | -10 | 0.9 | 6 | 5.500 | -9 | 1.4 |
| 01:57Z | 5.5267 | 9 | 5.515 | -21 | 1.4 | 8 | 5.514 | -23 | 1.7 | 7 | 5.515 | -20 | 1.8 |
| 02:27Z | 5.5269 | 10 | 5.525 | -3 | 1.3 | 10 | 5.527 | -0 | 0.9 | 7 | 5.528 | +2 | 1.4 |
| 02:58Z | 6.0397 | 25 | 6.364 | +523* | 3.9 | 24 | 6.541 | +798* | 2.6 | 14 | 6.363 | +521* | 3.2 |
| 03:29Z | 6.3205 | 35 | 6.610 | +448 | 6.6 | 35 | 6.374 | +84 | 4.4 | 20 | 6.389 | +108 | 3.9 |
| 04:00Z | 6.3325 | 33 | 6.391 | +92* | 3.3 | 27 | 6.387 | +86 | 3.0 | 11 | 6.391 | +92 | 2.1 |
| 04:30Z | 6.4850 | 45 | 6.465 | -31 | 6.5 | 22 | 6.454 | -49 | 4.6 | 14 | 6.463 | -34 | 3.1 |
| 05:02Z | 6.4575 | 42 | 6.373 | -132 | 5.0 | 17 | 6.416 | -65 | 2.9 | 11 | 6.401 | -88 | 5.8 |
| 05:33Z | 6.2870 | 38 | 6.296 | +14 | 3.9 | 24 | 6.305 | +29 | 3.0 | 14 | 6.313 | +41 | 2.0 |
| 06:04Z | 6.3340 | 43 | 6.292 | -67 | 3.3 | 21 | 6.331 | -4 | 3.5 | 10 | 6.318 | -26 | 3.3 |
| 06:35Z | 6.2657 | 46 | 6.290 | +38 | 4.7 | 16 | 6.301 | +57 | 3.3 | 9 | 6.299 | +54 | 4.0 |
| 07:06Z | 6.2820 | 51 | 6.285 | +5 | 2.2 | 21 | 6.286 | +6 | 2.2 | 15 | 6.286 | +6 | 1.5 |
| 07:37Z | 6.2155 | 47 | 6.253 | +60 | 3.7 | 23 | 6.236 | +33 | 3.0 | 15 | 6.211 | -7 | 2.8 |
| 08:08Z | 6.1485 | 12 | 6.236 | +141 | 4.7 | 14 | 6.190 | +67 | 5.9 | 7 | 6.151 | +4 | 4.0 |
| 08:39Z | 6.1240 | 3 | 6.872 | +1152* | 0.4 | 7 | 6.209 | +137 | 2.0 | 0 | no fit |  |  |
| 09:10Z | 6.1110 | 3 | 6.872 | +1173* | 0.4 | 6 | 6.198 | +142 | 2.6 | 0 | no fit |  |  |
| 09:41Z | 6.1125 | 0 | no fit |  |  | 0 | no fit |  |  | 0 | no fit |  |  |
| 10:12Z | 6.0630 | 31 | 6.159 | +157 | 4.3 | 18 | 6.136 | +120 | 2.6 | 8 | 6.123 | +99 | 5.0 |
| 10:43Z | 6.0280 | 39 | 6.069 | +68 | 4.1 | 19 | 6.068 | +66 | 2.7 | 9 | 6.064 | +60 | 4.5 |
| 11:14Z | 6.0007 | 41 | 6.020 | +32 | 3.3 | 18 | 6.015 | +25 | 2.2 | 9 | 6.003 | +4 | 1.3 |
| 11:45Z | 5.9832 | 47 | 6.086 | +170 | 4.6 | 18 | 6.047 | +106 | 2.8 | 9 | 6.031 | +79 | 3.2 |
| 12:15Z | 5.9407 | 47 | 6.018 | +129 | 3.0 | 18 | 6.007 | +111 | 2.6 | 9 | 6.027 | +144 | 3.3 |
| 12:46Z | 5.9404 | 47 | 6.025 | +142 | 4.0 | 19 | 6.002 | +103 | 2.8 | 9 | 6.041 | +169 | 2.1 |
| 13:17Z | 5.9445 | 35 | 6.038 | +155 | 3.9 | 19 | 6.004 | +99 | 2.5 | 10 | 6.036 | +153 | 3.0 |
| 13:48Z | 5.9622 | 35 | 6.036 | +124 | 3.6 | 17 | 6.008 | +76 | 2.6 | 9 | 6.048 | +143 | 2.9 |
| 14:19Z | 6.0097 | 27 | 6.029 | +32 | 3.8 | 15 | 6.035 | +42 | 2.9 | 9 | 6.040 | +50 | 3.0 |
| 14:50Z | 6.0327 | 24 | 6.027 | -10 | 4.5 | 14 | 6.054 | +35 | 4.4 | 9 | 6.045 | +20 | 2.6 |
| 15:20Z | 6.0640 | 33 | 6.067 | +5 | 5.3 | 14 | 6.079 | +25 | 2.9 | 7 | 6.081 | +28 | 1.8 |
| 15:52Z | 6.0670 | 22 | 6.077 | +16 | 4.6 | 12 | 6.089 | +35 | 3.0 | 7 | 6.095 | +46 | 2.2 |
| 16:22Z | 6.0500 | 25 | 6.050 | -0 | 6.1 | 13 | 6.064 | +23 | 3.5 | 8 | 6.057 | +12 | 2.8 |
| 16:53Z | 6.0225 | 24 | 6.032 | +16 | 6.4 | 11 | 6.042 | +32 | 3.6 | 8 | 6.039 | +28 | 3.4 |
| 17:24Z | 6.0275 | 24 | 6.034 | +11 | 6.4 | 12 | 6.043 | +26 | 3.6 | 8 | 6.048 | +34 | 2.7 |
| 17:55Z | 6.0260 | 21 | 6.031 | +9 | 5.7 | 9 | 6.037 | +18 | 3.6 | 7 | 6.044 | +29x | 10.7 |
| 18:26Z | 6.0477 | 16 | 6.047 | -1 | 4.6 | 10 | 6.058 | +18 | 3.7 | 7 | 6.062 | +24 | 3.3 |
| 18:56Z | 6.0500 | 16 | 6.050 | -0 | 5.2 | 7 | 6.058 | +13 | 3.0 | 7 | 6.057 | +11 | 3.3 |
| 19:28Z | 6.0289 | 10 | 6.034 | +9 | 5.0 | 7 | 6.040 | +18 | 3.2 | 6 | 6.048 | +32 | 6.9 |
| 19:59Z | 6.0380 | 7 | 10.920 | +5925x | 73.2 | 4 | 6.048 | +16 | 3.4 | 2 | no fit |  |  |
| 20:30Z | 6.0415 | 5 | 36.323 | +17938x | 75.9 | 4 | 6.045 | +5 | 3.4 | 1 | no fit |  |  |
| 21:01Z | 6.0195 | 3 | 25.244 | +14336*x | 79.1 | 3 | 18.529 | +11243x | 78.4 | 1 | no fit |  |  |
| 21:33Z | 6.0250 | 4 | 243.616 | +36997x | 68.2 | 2 | no fit |  |  | 1 | no fit |  |  |

### F2. Time until the fitted ladder centre is within X of the previous frame's perp ref (first frame; and the frame from which every later fitted frame before 19:00Z stays within)
Clocks: onset 02:45Z (first frame >= +1% on 5.5295), full 03:29Z (first frame >= +15%). Minutes are from the clock to the ladder frame's ts; 'frames' counts ladder frames from the onset clock up to and including the hit (fitted or not).
| variant | ladder | X | first frame within X | min after onset | frames from onset (incl.) | min after the 03:29 frame | stays within (before 19:00Z) from |
|---|---|---|---|---|---|---|---|
| A all fits | D | 1.0% | 04:00Z (+92 bp) | 75 | 3 | 31 | 14:19Z (+32 bp) |
| A all fits | D | 0.3% | 05:33Z (+14 bp) | 168 | 6 | 124 | 14:50Z (-10 bp) |
| A all fits | W | 1.0% | 03:29Z (+84 bp) | 44 | 2 | 0 | 13:17Z (+99 bp) |
| A all fits | W | 0.3% | 05:33Z (+29 bp) | 168 | 6 | 124 | 17:24Z (+26 bp) |
| A all fits | MON | 1.0% | 04:00Z (+92 bp) | 75 | 3 | 31 | 14:19Z (+50 bp) |
| A all fits | MON | 0.3% | 06:04Z (-26 bp) | 199 | 7 | 155 | 17:55Z (+29 bp) |
| A bracketed | D | 1.0% | 04:30Z (-31 bp) | 106 | 4 | 62 | 14:19Z (+32 bp) |
| A bracketed | D | 0.3% | 05:33Z (+14 bp) | 168 | 6 | 124 | 14:50Z (-10 bp) |
| A bracketed | W | 1.0% | 03:29Z (+84 bp) | 44 | 2 | 0 | 13:17Z (+99 bp) |
| A bracketed | W | 0.3% | 05:33Z (+29 bp) | 168 | 6 | 124 | 17:24Z (+26 bp) |
| A bracketed | MON | 1.0% | 04:00Z (+92 bp) | 75 | 3 | 31 | 14:19Z (+50 bp) |
| A bracketed | MON | 0.3% | 06:04Z (-26 bp) | 199 | 7 | 155 | 17:55Z (+29 bp) |
| B spread<=10c | D | 1.0% | 04:30Z (-28 bp) | 106 | 4 | 62 | 14:19Z (-57 bp) |
| B spread<=10c | D | 0.3% | 04:30Z (-28 bp) | 106 | 4 | 62 | 17:55Z (+27 bp) |
| B spread<=10c | W | 1.0% | 03:29Z (+84 bp) | 44 | 2 | 0 | 13:17Z (+94 bp) |
| B spread<=10c | W | 0.3% | 06:35Z (-23 bp) | 230 | 8 | 186 | never |
| B spread<=10c | MON | 1.0% | 03:29Z (+89 bp) | 44 | 2 | 0 | 14:19Z (+50 bp) |
| B spread<=10c | MON | 0.3% | 06:04Z (-26 bp) | 199 | 7 | 155 | 17:55Z (+7 bp) |

### F3. Hindsight bound per full frame: buy the right side of every rung with a displayed ask (q = min(100, size)), net of the engine fee
| frame | D rungs | D $ | D c/ct | W rungs | W $ | W c/ct | MON rungs | MON $ | MON c/ct | all $ |
|---|---|---|---|---|---|---|---|---|---|---|
| 00:25Z | 7 | 446.79 | 73.8 | 6 | 242.64 | 48.3 | 8 | 236.75 | 53.1 | 926.18 |
| 00:56Z | 9 | 617.31 | 68.6 | 6 | 297.66 | 49.6 | 8 | 279.51 | 47.4 | 1194.48 |
| 01:26Z | 9 | 627.92 | 69.8 | 7 | 218.98 | 36.1 | 8 | 278.37 | 45.4 | 1125.26 |
| 01:57Z | 9 | 483.05 | 67.8 | 8 | 365.68 | 45.7 | 8 | 263.54 | 48.0 | 1112.27 |
| 02:27Z | 5 | 320.68 | 79.0 | 10 | 516.80 | 51.7 | 7 | 401.29 | 57.3 | 1238.77 |
| 02:58Z | 23 | 95.92 | 5.8 | 20 | 204.97 | 11.9 | 14 | 102.80 | 8.5 | 403.69 |
| 03:29Z | 26 | 58.22 | 18.7 | 33 | 514.68 | 25.0 | 19 | 291.08 | 22.4 | 863.98 |
| 04:00Z | 21 | 1482.60 | 76.0 | 34 | 1162.20 | 44.5 | 11 | 559.03 | 50.8 | 3203.83 |
| 04:30Z | 23 | 1274.20 | 71.7 | 7 | 77.73 | 15.4 | 14 | 677.02 | 48.4 | 2028.95 |
| 05:02Z | 11 | 229.02 | 87.1 | 12 | 61.49 | 54.8 | 12 | 124.74 | 20.9 | 415.26 |
| 05:33Z | 23 | 258.40 | 66.8 | 22 | 193.66 | 21.1 | 14 | 439.88 | 33.7 | 891.94 |
| 06:04Z | 21 | 58.88 | 43.9 | 14 | 129.32 | 77.3 | 10 | 328.10 | 51.0 | 516.30 |
| 06:35Z | 16 | 91.25 | 58.3 | 10 | 82.18 | 83.4 | 7 | 54.93 | 43.9 | 228.36 |
| 07:06Z | 21 | 706.58 | 44.1 | 20 | 227.72 | 46.6 | 17 | 427.56 | 25.2 | 1361.86 |
| 07:37Z | 28 | 229.02 | 13.8 | 15 | 47.54 | 23.0 | 18 | 184.66 | 11.4 | 461.22 |
| 08:08Z | 7 | 58.26 | 19.2 | 3 | 13.34 | 10.1 | 7 | 22.11 | 12.4 | 93.71 |
| 08:39Z | 9 | 59.78 | 39.6 | 8 | 65.11 | 20.6 | 0 | 0.00 | n/a | 124.89 |
| 09:10Z | 9 | 59.78 | 39.6 | 7 | 55.24 | 18.4 | 0 | 0.00 | n/a | 115.02 |
| 09:41Z | 4 | 0.93 | 7.6 | 1 | 66.47 | 66.5 | 0 | 0.00 | n/a | 67.39 |
| 10:12Z | 7 | 7.23 | 19.0 | 9 | 9.03 | 3.8 | 4 | 4.60 | 4.0 | 20.86 |
| 10:43Z | 15 | 11.96 | 11.7 | 14 | 58.40 | 10.5 | 9 | 93.37 | 22.9 | 163.73 |
| 11:14Z | 10 | 158.38 | 21.8 | 14 | 174.67 | 15.6 | 8 | 102.06 | 16.7 | 435.11 |
| 11:45Z | 5 | 3.00 | 10.6 | 11 | 65.12 | 8.7 | 9 | 38.09 | 21.9 | 106.21 |
| 12:15Z | 12 | 6.19 | 7.5 | 17 | 47.54 | 9.9 | 9 | 12.95 | 7.5 | 66.69 |
| 12:46Z | 14 | 4.82 | 6.2 | 18 | 38.94 | 10.2 | 9 | 6.41 | 6.9 | 50.17 |
| 13:17Z | 8 | 3.66 | 8.7 | 16 | 18.26 | 8.0 | 9 | 23.89 | 8.5 | 45.81 |
| 13:48Z | 9 | 5.53 | 4.0 | 16 | 34.49 | 13.9 | 9 | 7.07 | 8.7 | 47.09 |
| 14:19Z | 20 | 34.69 | 15.4 | 12 | 84.32 | 18.9 | 9 | 65.20 | 14.8 | 184.21 |
| 14:50Z | 11 | 5.06 | 8.6 | 14 | 137.77 | 17.9 | 9 | 78.14 | 18.0 | 220.97 |
| 15:20Z | 8 | 13.50 | 15.9 | 14 | 103.75 | 13.6 | 6 | 97.66 | 23.0 | 214.91 |
| 15:52Z | 7 | 12.47 | 19.4 | 12 | 186.22 | 25.7 | 6 | 109.12 | 33.4 | 307.81 |
| 16:22Z | 9 | 6.08 | 10.4 | 10 | 52.28 | 8.4 | 8 | 70.51 | 20.6 | 128.87 |
| 16:53Z | 8 | 5.11 | 7.6 | 9 | 47.35 | 11.2 | 8 | 41.62 | 15.3 | 94.08 |
| 17:24Z | 8 | 8.33 | 10.8 | 8 | 19.91 | 5.8 | 8 | 36.81 | 14.8 | 65.05 |
| 17:55Z | 5 | 1.87 | 3.4 | 7 | 77.10 | 23.7 | 6 | 28.87 | 19.0 | 107.84 |
| 18:26Z | 4 | 6.46 | 22.9 | 8 | 145.64 | 27.5 | 5 | 55.11 | 41.3 | 207.21 |
| 18:56Z | 5 | 5.61 | 13.9 | 5 | 89.30 | 28.6 | 6 | 46.14 | 33.1 | 141.05 |
| 19:28Z | 10 | 4.66 | 5.5 | 5 | 78.95 | 33.9 | 4 | 20.38 | 16.5 | 103.99 |
| 19:59Z | 7 | 5.39 | 12.2 | 1 | 72.65 | 72.7 | 1 | 29.50 | 29.5 | 107.54 |
| 20:30Z | 5 | 8.18 | 25.6 | 3 | 98.57 | 32.9 | 1 | 0.23 | 23.0 | 106.98 |
| 21:01Z | 3 | 2.26 | 17.1 | 3 | 11.05 | 7.2 | 1 | 6.33 | 11.3 | 19.64 |
| 21:33Z | 4 | 8.62 | 3.0 | 1 | 68.53 | 68.5 | 1 | 0.93 | 0.9 | 78.08 |

### F4. Primary rule per full frame (fair = lognormal around the previous frame's ref, sigma_b; buy when fair - ask - fee > 3c)
| frame | ref_prev | sigma_b | s to close | D fills | D $ | W fills | W $ | MON fills | MON $ | all $ | median displayed size at the fills |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 00:25Z | 5.5050 | 0.251 | 0.0125 | 1 | -92.52 | 1 | 0.22 | 1 | 0.18 | -92.12 | 2.0 |
| 00:56Z | 5.5052 | 0.251 | 0.0123 | 1 | -92.52 | 0 | 0.00 | 0 | 0.00 | -92.52 | 500.1 |
| 01:26Z | 5.5050 | 0.251 | 0.0121 | 1 | 21.76 | 2 | 41.63 | 0 | 0.00 | 63.39 | 500.1 |
| 01:57Z | 5.5267 | 0.251 | 0.0120 | 3 | 141.41 | 8 | -2.21 | 2 | 46.42 | 185.62 | 500.0 |
| 02:27Z | 5.5269 | 0.254 | 0.0120 | 0 | 0.00 | 2 | -176.53 | 0 | 0.00 | -176.53 | 200.0 |
| 02:58Z | 6.0397 | 0.254 | 0.0118 | 15 | 58.01 | 13 | 175.44 | 4 | 74.13 | 307.58 | 230.0 |
| 03:29Z | 6.3205 | 1.070 | 0.0492 | 7 | 13.82 | 13 | 353.01 | 9 | 178.32 | 545.15 | 6.0 |
| 04:00Z | 6.3325 | 1.123 | 0.0510 | 24 | 1411.01 | 19 | 1002.43 | 10 | 435.72 | 2849.16 | 500.0 |
| 04:30Z | 6.4850 | 1.125 | 0.0503 | 15 | 893.66 | 3 | -93.36 | 9 | 372.98 | 1173.28 | 250.0 |
| 05:02Z | 6.4575 | 1.148 | 0.0506 | 7 | -154.91 | 6 | -16.63 | 7 | 66.84 | -104.70 | 60.5 |
| 05:33Z | 6.2870 | 1.173 | 0.0509 | 8 | 211.59 | 17 | 126.67 | 13 | 251.68 | 589.94 | 52.0 |
| 06:04Z | 6.3340 | 1.173 | 0.0501 | 22 | -247.25 | 18 | 103.55 | 13 | 157.31 | 13.61 | 6.0 |
| 06:35Z | 6.2657 | 1.179 | 0.0495 | 17 | 13.58 | 19 | 72.70 | 11 | 8.42 | 94.69 | 6.0 |
| 07:06Z | 6.2820 | 1.179 | 0.0487 | 25 | 230.28 | 16 | 165.38 | 11 | 251.03 | 646.69 | 6.0 |
| 07:37Z | 6.2155 | 1.181 | 0.0479 | 23 | 4.05 | 16 | -9.99 | 12 | -52.47 | -58.41 | 13.5 |
| 08:08Z | 6.1485 | 1.181 | 0.0473 | 7 | -21.38 | 7 | -10.79 | 4 | -5.77 | -37.94 | 15.5 |
| 08:39Z | 6.1240 | 1.187 | 0.0472 | 8 | -12.83 | 6 | 27.79 | 1 | -5.27 | 9.69 | 16.5 |
| 09:10Z | 6.1110 | 1.187 | 0.0463 | 9 | -15.80 | 3 | 32.56 | 1 | -5.27 | 11.49 | 16.5 |
| 09:41Z | 6.1125 | 1.187 | 0.0454 | 2 | -8.95 | 1 | 66.47 | 1 | -5.27 | 52.25 | 110.0 |
| 10:12Z | 6.0630 | 1.187 | 0.0436 | 6 | 2.41 | 11 | -32.23 | 9 | -18.07 | -47.89 | 12.6 |
| 10:43Z | 6.0280 | 1.190 | 0.0428 | 4 | -7.82 | 13 | -58.59 | 9 | -63.77 | -130.18 | 8.9 |
| 11:14Z | 6.0007 | 1.191 | 0.0418 | 12 | -32.13 | 9 | -14.81 | 9 | -69.33 | -116.26 | 6.0 |
| 11:45Z | 5.9832 | 1.191 | 0.0408 | 10 | -34.78 | 9 | -92.12 | 5 | -76.46 | -203.36 | 56.0 |
| 12:15Z | 5.9407 | 1.192 | 0.0398 | 10 | -8.93 | 9 | -10.91 | 6 | -9.89 | -29.73 | 6.0 |
| 12:46Z | 5.9404 | 1.193 | 0.0388 | 9 | -11.49 | 7 | -41.64 | 5 | -51.45 | -104.58 | 6.0 |
| 13:17Z | 5.9445 | 1.193 | 0.0377 | 4 | -6.18 | 8 | -68.26 | 5 | -49.15 | -123.59 | 6.0 |
| 13:48Z | 5.9622 | 1.193 | 0.0366 | 8 | -10.82 | 8 | -119.14 | 5 | -35.09 | -165.05 | 7.0 |
| 14:19Z | 6.0097 | 1.198 | 0.0355 | 4 | -8.45 | 11 | -152.36 | 7 | -90.34 | -251.14 | 100.0 |
| 14:50Z | 6.0327 | 1.200 | 0.0344 | 8 | -14.87 | 11 | -98.52 | 8 | -72.72 | -186.11 | 6.0 |
| 15:20Z | 6.0640 | 1.200 | 0.0331 | 12 | -4.17 | 13 | -13.85 | 8 | 2.26 | -15.76 | 6.0 |
| 15:52Z | 6.0670 | 1.200 | 0.0318 | 10 | -10.06 | 14 | 33.09 | 7 | 30.36 | 53.39 | 6.0 |
| 16:22Z | 6.0500 | 1.200 | 0.0305 | 12 | -10.28 | 12 | -20.94 | 8 | -46.56 | -77.79 | 6.0 |
| 16:53Z | 6.0225 | 1.198 | 0.0290 | 10 | -7.90 | 7 | -11.60 | 7 | -16.43 | -35.92 | 6.0 |
| 17:24Z | 6.0275 | 1.198 | 0.0275 | 8 | -6.50 | 12 | -44.19 | 6 | -13.26 | -63.95 | 6.0 |
| 17:55Z | 6.0260 | 1.198 | 0.0259 | 13 | -11.96 | 10 | -45.03 | 5 | -31.49 | -88.48 | 6.0 |
| 18:26Z | 6.0477 | 1.198 | 0.0243 | 12 | -19.15 | 7 | 47.82 | 6 | 30.76 | 59.42 | 7.0 |
| 18:56Z | 6.0500 | 1.199 | 0.0225 | 13 | -10.55 | 9 | 44.83 | 5 | -23.62 | 10.67 | 6.0 |
| 19:28Z | 6.0289 | 1.199 | 0.0205 | 10 | -5.97 | 8 | 33.96 | 4 | -14.67 | 13.32 | 6.0 |
| 19:59Z | 6.0380 | 1.198 | 0.0183 | 10 | -4.39 | 7 | 61.12 | 3 | -9.00 | 47.73 | 6.0 |
| 20:30Z | 6.0415 | 1.198 | 0.0158 | 10 | -8.11 | 8 | 58.04 | 3 | -8.49 | 41.44 | 6.0 |
| 21:01Z | 6.0195 | 1.198 | 0.0128 | 7 | -22.87 | 5 | -15.06 | 3 | -16.44 | -54.37 | 7.0 |
| 21:33Z | 6.0250 | 1.199 | 0.0089 | 6 | -3.51 | 4 | 55.73 | 2 | -1.47 | 50.75 | 6.0 |

### F5. Rule variants (every run re-runs the rule at every ladder frame; 'first fire' = one position per rung)
| variant | fills | contracts | $ all frames | c/ct | $ full frames only | first-fire rungs | first-fire $ | Y-side $ | N-side $ | $ at the 03:29 and 04:00 frames |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY sigma_b x1, edge>3c | 1657 | 55764 | 4156.94 | 7.45 | 4562.87 | 113 | 1185.13 | -1877.57 | 6034.51 | 3394.31 |
| sigma_b x0.75 | 958 | 37687 | 4185.82 | 11.11 | 3766.22 | 114 | 1162.83 | -614.65 | 4800.46 | 3431.98 |
| sigma_b x1.25 | 2251 | 70917 | 4056.96 | 5.72 | 4941.72 | 110 | 1324.31 | -2535.00 | 6591.96 | 3305.47 |
| ref 30 min older | 1764 | 57281 | 3825.13 | 6.68 | 4287.60 | 115 | 96.68 | -2498.63 | 6323.77 | 3707.70 |
| edge>5c | 1343 | 46085 | 4845.66 | 10.51 | 5062.67 | 99 | 1423.03 | -1877.16 | 6722.82 | 3436.42 |
| edge>0c | 2187 | 75752 | 2322.32 | 3.07 | 2939.42 | 120 | 519.22 | -1736.49 | 4058.81 | 3451.67 |

### F6. By period (descriptive splits chosen after the per-frame tables were seen)
| period | rule fills (all frames) | contracts | $ | c/ct | rule $ on full frames only | hindsight bound on full frames: rungs | $ | c/ct |
|---|---|---|---|---|---|---|---|---|
| A pre-jump (00:00Z..02:45Z) | 22 | 1905 | -112.16 | -5.89 | -112.16 | 115 | 5596.96 | 56.37 |
| B onset..full (02:45Z..03:29Z) | 32 | 2165 | 307.58 | 14.21 | 307.58 | 57 | 403.69 | 8.84 |
| C 03:29Z..06:00Z | 167 | 12147 | 5052.82 | 41.60 | 5052.82 | 282 | 7403.95 | 44.62 |
| D 06:00Z..19:00Z | 718 | 20381 | -784.24 | -3.85 | -784.24 | 768 | 5576.41 | 21.17 |
| E last 3 h 19:00Z..22:00Z | 718 | 19166 | -307.06 | -1.60 | 98.87 | 50 | 416.23 | 24.11 |
| TOTAL 00:00Z..22:00Z | 1657 | 55764 | 4156.94 | 7.45 | 4562.87 | 1272 | 19397.25 | 32.79 |

### F7. One tick later (primary rule; the same order at the market's next recorded row)
| next row | fills with a later quote / all fills | price same / cheaper / dearer | $ at the fill | $ at the later row | c/ct now | c/ct later | median gap min |
|---|---|---|---|---|---|---|---|
| any later row | 1651 / 1657 | 638 / 499 / 514 | 4173.74 | 3534.63 | 7.53 | 6.38 | 30.8 |
| later row within 200 s | 671 / 1657 | 472 / 136 / 63 | -405.34 | -411.13 | -2.29 | -2.32 | 2.0 |
| hindsight bound, any later row | 1398 / 1564 | 419 / 411 / 568 | 21011.09 | 18722.63 | 34.50 | 30.74 | 30.9 |
| hindsight bound, later row within 200 s | 300 / 1564 | 207 / 47 / 46 | 2070.16 | 2035.07 | 18.79 | 18.47 | 2.0 |

### F8. Daily vs weekly vs monthly, every full frame (S* variant A, a failed fit (rmse > 10c) shown as n/a; bp = 1e4 ln ratio; mid diff = |mid_a - mid_b| in cents at the same strike, pairs with both sides quoted)
| frame | S*_D | S*_W | S*_MON | D-W bp | D-MON bp | W-MON bp | strike pairs | mean mid diff c | max mid diff c |
|---|---|---|---|---|---|---|---|---|---|
| 00:25Z | 5.5045 | 5.5010 | 5.5005 | +6 | +7 | +1 | 5 | 0.50 | 2.0 |
| 00:56Z | 5.5028 | 5.5009 | 5.5034 | +3 | -1 | -5 | 5 | 0.90 | 1.5 |
| 01:26Z | 5.4990 | 5.4993 | 5.4999 | -1 | -2 | -1 | 6 | 1.00 | 3.0 |
| 01:57Z | 5.5150 | 5.5142 | 5.5155 | +1 | -1 | -2 | 7 | 1.07 | 2.5 |
| 02:27Z | 5.5253 | 5.5268 | 5.5279 | -3 | -5 | -2 | 9 | 0.67 | 2.0 |
| 02:58Z | 6.3638 | 6.5414 | 6.3627 | -275 | +2 | +277 | 22 | 2.00 | 13.0 |
| 03:29Z | 6.6098 | 6.3739 | 6.3893 | +363 | +339 | -24 | 29 | 4.14 | 12.5 |
| 04:00Z | 6.3910 | 6.3874 | 6.3908 | +6 | +0 | -5 | 21 | 1.76 | 6.5 |
| 04:30Z | 6.4652 | 6.4535 | 6.4627 | +18 | +4 | -14 | 22 | 3.25 | 10.5 |
| 05:02Z | 6.3729 | 6.4156 | 6.4009 | -67 | -44 | +23 | 17 | 5.82 | 15.5 |
| 05:33Z | 6.2958 | 6.3053 | 6.3127 | -15 | -27 | -12 | 22 | 4.18 | 13.0 |
| 06:04Z | 6.2917 | 6.3314 | 6.3177 | -63 | -41 | +22 | 19 | 3.79 | 16.5 |
| 06:35Z | 6.2896 | 6.3014 | 6.2994 | -19 | -16 | +3 | 16 | 3.00 | 9.5 |
| 07:06Z | 6.2852 | 6.2858 | 6.2858 | -1 | -1 | -0 | 21 | 2.57 | 7.5 |
| 07:37Z | 6.2527 | 6.2359 | 6.2114 | +27 | +66 | +39 | 23 | 2.85 | 11.0 |
| 08:08Z | 6.2360 | 6.1896 | 6.1512 | +75 | +137 | +62 | 7 | 8.71 | 17.5 |
| 08:39Z | 6.8716 | 6.2087 | n/a | +1015 | n/a | n/a | 0 | n/a | n/a |
| 09:10Z | 6.8716 | 6.1983 | n/a | +1031 | n/a | n/a | 0 | n/a | n/a |
| 09:41Z | n/a | n/a | n/a | n/a | n/a | n/a | 0 | n/a | n/a |
| 10:12Z | 6.1591 | 6.1360 | 6.1233 | +38 | +58 | +21 | 16 | 4.91 | 13.0 |
| 10:43Z | 6.0689 | 6.0680 | 6.0645 | +1 | +7 | +6 | 18 | 3.06 | 9.0 |
| 11:14Z | 6.0197 | 6.0155 | 6.0031 | +7 | +28 | +21 | 16 | 3.00 | 9.0 |
| 11:45Z | 6.0860 | 6.0467 | 6.0306 | +65 | +91 | +27 | 16 | 4.72 | 14.0 |
| 12:15Z | 6.0177 | 6.0072 | 6.0268 | +17 | -15 | -33 | 18 | 3.86 | 13.5 |
| 12:46Z | 6.0255 | 6.0017 | 6.0414 | +40 | -26 | -66 | 19 | 6.21 | 14.5 |
| 13:17Z | 6.0376 | 6.0036 | 6.0363 | +56 | +2 | -54 | 19 | 5.71 | 14.5 |
| 13:48Z | 6.0364 | 6.0076 | 6.0479 | +48 | -19 | -67 | 17 | 6.97 | 12.5 |
| 14:19Z | 6.0291 | 6.0350 | 6.0400 | -10 | -18 | -8 | 15 | 3.60 | 9.5 |
| 14:50Z | 6.0267 | 6.0540 | 6.0448 | -45 | -30 | +15 | 14 | 4.61 | 17.5 |
| 15:20Z | 6.0669 | 6.0792 | 6.0808 | -20 | -23 | -3 | 13 | 2.92 | 10.5 |
| 15:52Z | 6.0769 | 6.0886 | 6.0947 | -19 | -29 | -10 | 12 | 3.25 | 8.0 |
| 16:22Z | 6.0497 | 6.0640 | 6.0574 | -24 | -13 | +11 | 13 | 3.19 | 12.0 |
| 16:53Z | 6.0321 | 6.0418 | 6.0391 | -16 | -12 | +4 | 11 | 3.50 | 10.5 |
| 17:24Z | 6.0343 | 6.0434 | 6.0479 | -15 | -22 | -7 | 10 | 3.45 | 10.5 |
| 17:55Z | 6.0315 | 6.0368 | n/a | -9 | n/a | n/a | 8 | 4.50 | 12.5 |
| 18:26Z | 6.0471 | 6.0585 | 6.0620 | -19 | -25 | -6 | 9 | 3.00 | 9.0 |
| 18:56Z | 6.0499 | 6.0581 | 6.0566 | -13 | -11 | +2 | 7 | 2.14 | 5.5 |
| 19:28Z | 6.0341 | 6.0400 | 6.0483 | -10 | -23 | -14 | 7 | 4.29 | 11.0 |
| 19:59Z | n/a | 6.0476 | n/a | n/a | n/a | n/a | 3 | 5.33 | 8.0 |
| 20:30Z | n/a | 6.0448 | n/a | n/a | n/a | n/a | 3 | 1.67 | 3.5 |
| 21:01Z | n/a | n/a | n/a | n/a | n/a | n/a | 2 | 5.50 | 9.0 |
| 21:33Z | n/a | n/a | n/a | n/a | n/a | n/a | 2 | 7.00 | 12.0 |

### F9. Same-strike mid differences by period (all ladder frames)
| period | pair | n | mean c | median c | p90 c | max c |
|---|---|---|---|---|---|---|
| A pre-jump (00:00Z..02:45Z) | D-W | 7 | 0.57 | 0.50 | 2.00 | 2.0 |
| A pre-jump (00:00Z..02:45Z) | W-MON | 25 | 0.90 | 0.50 | 2.00 | 3.0 |
| B onset..full (02:45Z..03:29Z) | D-W | 9 | 2.67 | 1.50 | 13.00 | 13.0 |
| B onset..full (02:45Z..03:29Z) | W-MON | 13 | 1.54 | 1.50 | 2.50 | 2.5 |
| C 03:29Z..06:00Z | D-W | 53 | 4.52 | 3.50 | 10.50 | 13.0 |
| C 03:29Z..06:00Z | W-MON | 58 | 3.10 | 2.50 | 7.00 | 15.5 |
| D 06:00Z..19:00Z | D-W | 170 | 4.86 | 3.50 | 10.50 | 17.5 |
| D 06:00Z..19:00Z | W-MON | 167 | 3.19 | 2.00 | 7.50 | 13.5 |
| E last 3 h 19:00Z..22:00Z | D-W | 37 | 5.38 | 4.00 | 12.00 | 16.0 |
| E last 3 h 19:00Z..22:00Z | W-MON | 26 | 2.63 | 2.00 | 6.00 | 11.0 |

Cross-ladder locks (YES on one ladder + NO on another at the same strike costing < $1 before fees, net positive after both fees, size >= 1): 0 pairs in 0 ladder frames.
