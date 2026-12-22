# P8 reopen gap: do the ladders price the perp reopen, and would crossing them at the last closed frame pay? (2026-12-22, research, read-only)

**Verdict.** No cheap edge, and a clear maker lesson. Across the 6 reopens where the perp `open` flag really went 0 → 1 (4 weekend 12-20: Brent, WTI, copper, natgas; 2 daily 12-21: Brent, WTI) the realised perp gaps were small against the ladder (|G|/w = 0.18, 0.07, 0.13, 0.53, 0.00, 0.04; the two daily breaks had a gap of +0.00 and −0.05 in dollars), and as z-scores against the ladder-implied sd over the closed duration all six sit inside |z_cal| < 0.4 (rms 0.18; the 5 CAL reopens add rms 0.65, n = 11 in all, |z| < 1 in 10, one at 1.09 = gold's Mon 12-21 +9.70). The ladder did **not** absorb the gap in the closed window: on the two clearest gaps it moved the wrong way before the reopen (natgas absorbed +0.0280 against a gap of −0.0560, the share of the gap being −0.50; gold weekend absorbed −1.39 against a later +9.40, silver −0.0825 against +0.372) and then re-centred after it (gold +10.59 against ref +10.40, silver +0.4695 against +0.3250, by 23:30Z). For the three weekend energy/copper ladders what moved at the reopen was the *basis*, not the gap: Brent's c − ref went −1.3601 → −0.7558 (+0.42 widths) while the perp gapped −0.26, WTI's −0.2639 → −0.0277. A taker who crossed the ladder in the last closed frame in the direction of c_L − ref_L (P1) lost: marked at the first open frame (F1) the 6 FLAG clusters (37 rungs) made M1 −3.54c per contract after the 7% fee (1 positive / 5 negative clusters), M2 −11.07c (0/6/0); all 11 clusters (78 rungs) M1 −3.60c (3/8), M2 −8.12c (2/9). Marked 15+ min after 23:00Z (Fe, books tight again) P1 is −1.32c FLAG (2/4/0) and −2.39c over 11 clusters (4/7); only the look-ahead oracle that knows the ladder's own later move clears fees (+3.53c FLAG at Fe, 4 positive / 2 negative clusters) and that oracle is negative at F1 (−0.98c, 3/3). The P8 consequence is concentrated in the **weekend** reopen, not the daily break: at the touch, 22 of 37 FLAG rungs had a mid beyond our quote at F1 (10 bids, 12 asks; mean loss 3.89c per crossed quote, max 9.50c; 2.31c per resting rung), against 0.07c (Brent) and 0.08c (WTI) per resting rung at the Mon 12-21 daily breaks; for gold and silver (perp flag never closed, calendar reopen) 20 of 21 weekend rungs were lifted (gold 11 of 12 at 6.18c, silver 9 of 9 at 14.11c). Sample: 1 weekend and 1 daily-break day, 6 FLAG clusters (11 incl. placebo); a decision needs about 30 FLAG clusters from at least 10 reopen dates (pre-declared in §7).

Author: researcher, desk P8. A measurement, not a trading claim; **n is tiny and nothing here is a significance claim**.
Reproduce: `python3 -I research/notes/p8-reopen-gap-2026-12-22.py` from anywhere in the repo (about 27 s; run three times, including once from `/`: byte-identical, md5 52042e53777ac2e17d953ab2166a9304). Full output: `research/notes/p8-reopen-gap-2026-12-22.out.txt` (section numbers below are its sections). **Every number below is printed by that script** except items tagged *[read]* (taken from an earlier note) or *INFERENCE* (my reading, not computed). The script reads only `data/snaps/*/*.json.gz` and `data/meta/perp_tape.json`; no network, no Kalshi tool, nothing under `data/ engine/ fund/ config/ scripts/ tests/ strategies/` touched. The ladder fit and the open-ok gate are copied from `p8-basis-audit-2026-12-22.py`; the fee is `0.07 p (1-p)` per contract per taker fill, unrounded.

## 0. What the data contains versus what the brief assumed (read this first)

| Brief | Data |
|---|---|
| Daily-break reopens of 12-20, 12-21, 12-22 for all six | **Only Brent and WTI ever had `open=0` after the weekend.** 12-20 is the Sunday (the weekend reopen *is* its reopen; no daily break), and 12-22's 22:00–23:00Z break is after the last frame (12-22 03:26Z). Gold and silver perps **never** showed `open=0` (0 of 102 frames); copper and natgas were closed only until the Sunday reopen (46 of 102 frames) and showed `open=1` through the 12-21 break. |
| Sunday 12-20 reopen | Brent, WTI, copper, natgas flipped 0 → 1 between frames 12-20 22:29 and 22:59 (frame 45 → 46). The perp ref is frozen across all closed frames (1 distinct value per series over frames 0–45: Brent 89.19, WTI 81.11, copper 5.4665, natgas 3.275). |

So the reopens are: **FLAG** (perp truly closed, n = 6 as above) and **CAL** (flag stayed 1, calendar 23:00Z reopen used as a *placebo/control*, n = 6: gold and silver Sun 12-20, gold, silver, copper, natgas Mon 12-21). 11 of the 12 have a usable front-event ladder pair; the CAL copper Mon 12-21 ladder has 4 qualifying rungs at L (<5) and is dropped (§1, §3).

Frames: 102, 12-19 23:36Z to 12-22 03:26Z, median spacing 30.6 min. FLAG: L = last frame with `open=0`, F1 = first with `open=1` (12-20 22:59 weekend; 12-21 23:20 daily). CAL: L = last frame stamped before 23:00:00Z, F1 = first at/after. **Fe** = first of F1..F3 stamped at least 15 min after 23:00Z that has a ladder fit (weekend: the 23:30 frame; daily: the 23:20 frame). Frame 46 (stamped 22:59:37) holds a flagged-open perp print but, on the four energy/copper/natgas ladders, a book too thin to fit (1, 3, 0, 0 qualifying rungs of Brent, WTI, copper, natgas). The earlier audit says ladder rows are fetched 85–160 s after the frame stamp *[read, not re-verified]*; for gold the 22:59 frame's ladder centre (3657.10) was still at the pre-jump ref (3656.90), so I treat it as pre-reopen for gold/silver.

The 12-21 tape (24 h; the Sunday reopen is **not** in it) pins the daily break: last tight row before it 21:58:00Z (Brent ref 89.32, WTI 81.79), first tight row after it 23:01:26Z (89.32, 81.74).

## 1. Does the ladder already price the gap? (per reopen)

Front event = earliest close with ≥ 2 h to close at F1 and ≥ 5 qualifying rungs at L (the WTI 12-21 event closes 23:30Z, 0.2 h after F1, and is excluded as post-print). ref_P = last open print (tape for the 12-21 FLAG events; the frozen closed ref for the weekend FLAG events, INFERENCE that it equals the Friday last print; frame P for CAL). c_P = ladder centre at the first frame of the sample with a fit (weekend: **not** the Friday close, which is not in the data) or the last frame before the 22:00Z break (daily). G = ref_F1 − ref_P, A = c_L − c_P, w = fitted width in dollars. Units are those of the underlying (Brent/WTI $, gold $, silver $, copper $/lb, natgas $/MMBtu).

| kind | series, reopen | ref_P | ref_L | ref_F1 | **G** | G/w_L | c_P | **c_L** | **c_Fe** (frame) | A = c_L−c_P | share_G = A/G | dc = c_Fe−c_L | dref = ref_Fe−ref_L |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FLAG | Brent Sun 12-20 | 89.1900 | 89.1900 | 88.9300 | −0.2600 | −0.18 | 88.1286 | 87.8299 | 88.2542 (23:30) | −0.2987 | 1.15 | +0.4243 | −0.1800 |
| FLAG | WTI Sun 12-20 | 81.1100 | 81.1100 | 81.0300 | −0.0800 | −0.07 | 81.0107 | 80.8461 | 81.0623 (23:30) | −0.1645 | n/m | +0.2162 | −0.0200 |
| FLAG | Copper Sun 12-20 | 5.4665 | 5.4665 | 5.4761 | +0.0096 | +0.13 | 5.4674 | 5.4684 | 5.4819 (23:30) | +0.0010 | 0.11 | +0.0135 | +0.0206 |
| FLAG | Natgas Sun 12-20 | 3.2750 | 3.2750 | 3.2190 | −0.0560 | −0.53 | 3.1095 | 3.1375 | 3.0839 (23:30) | +0.0280 | −0.50 | −0.0536 | −0.0690 |
| FLAG | Brent Mon 12-21 | 89.3200 | 89.3300 | 89.3200 | +0.0000 | +0.00 | 88.7613 | 88.7204 | 88.7303 (23:20) | −0.0408 | n/m | +0.0098 | −0.0100 |
| FLAG | WTI Mon 12-21 | 81.7900 | 81.7900 | 81.7400 | −0.0500 | −0.04 | 81.8112 | 81.8188 | 81.7718 (23:20) | +0.0076 | n/m | −0.0469 | −0.0500 |
| CAL | Gold Sun 12-20 | 3657.90 | 3656.90 | 3667.30 | +9.40 | +0.20 | 3658.49 | 3657.10 | 3667.68 (23:30) | −1.39 | −0.15 | +10.59 | +10.40 |
| CAL | Silver Sun 12-20 | 42.8950 | 42.9420 | 43.2670 | +0.3720 | +0.38 | 42.9154 | 42.8329 | 43.3025 (23:30) | −0.0825 | −0.22 | +0.4695 | +0.3250 |
| CAL | Gold Mon 12-21 | 3618.00 | 3622.80 | 3627.70 | +9.70 | +0.23 | 3616.71 | 3623.39 | 3626.86 (23:20) | +6.68 | 0.69 | +3.47 | +4.90 |
| CAL | Silver Mon 12-21 | 42.0580 | 42.1000 | 42.1980 | +0.1400 | +0.15 | 42.0535 | 42.1626 | 42.2031 (23:20) | +0.1092 | 0.78 | +0.0404 | +0.0980 |
| CAL | Natgas Mon 12-21 | 3.2180 | 3.2170 | 3.2300 | +0.0120 | +0.12 | 3.1212 | 3.1238 | 3.1342 (23:20) | +0.0027 | 0.22 | +0.0104 | +0.0130 |

"n/m" = |G| < 0.10 w_L, share not reported (fixed before looking). n = 11 reopens with a pair (FLAG 6 of 6, CAL 5 of 6).

What the table says:
- **The daily break has no gap to price.** Brent G = +0.0000, WTI −0.0500 (−0.04 w); the tape confirms (first tight row 23:01:26Z ref 89.32 / 81.74). Nothing was repriced: dc = +0.0098 and −0.0469.
- **Weekend FLAG: the closed-window ladder moved on its own, not toward the gap, and the reopen re-based it.** Absorbed (from the sample start): Brent −0.2987 (share 1.15 of a −0.26 gap, i.e. it had priced more than the gap and then moved back +0.4243 after L while the ref moved −0.1800), WTI −0.1645 then +0.2162 (ref −0.0200), natgas +0.0280 against −0.0560 (share −0.50) then −0.0536 (ref −0.0690: 0.78 of the post-L ref move, 1f). Copper: gap +0.0096 against A +0.0010 (share 0.11, near the noise floor). Sign of the absorbed part equals the sign of the gap in 3 of the 4 weekend FLAG rows (Brent, WTI, copper yes; natgas no); counts only.
- **Basis change at the reopen (1d).** b = c − ref: Brent −1.0614 (P) / −1.3601 (L) / −0.7558 (Fe); WTI −0.0993 / −0.2639 / −0.0277; natgas −0.1655 / −0.1375 / −0.1221; Brent Mon 12-21 −0.5587 / −0.6096 / −0.5897; WTI Mon +0.0212 / +0.0288 / +0.0318. b_Fe − b_L in widths: Brent +0.42, WTI +0.20, natgas +0.15, copper −0.10, Brent Mon +0.01, WTI Mon +0.00. The Brent weekend closed-window fit is also the noisiest (rms 2.61c at L against 0.84c at F2; 1e). INFERENCE: the closed-window ladder is a stale, noisier object whose offset to the perp is not the open-session offset; the reopen mostly reprices that offset.
- **Gold/silver weekend (CAL, perp open all weekend, calendar 23:00Z reopen): the ladder priced nothing and caught up completely within one frame.** Gold ref 3656.90 → 3667.30, c 3657.10 → 3667.68 (catch = dc/dref = +1.02); silver ref +0.3250, c +0.4695 (catch +1.44). Mon 12-21 gold +4.90 ref, +3.47 centre (catch +0.71), silver 0.41, natgas 0.80 (1f).

## 2. Is the ladder-implied width over the closed duration consistent with the realised gap?

sd_cal = w_L √(D/T_L), D = 49 h weekend / 1 h daily (calendar reopen − calendar closure), T_L = hours from L to the event close (23.0–25.0 h here). **Assumption (not measured): the ladder prices every calendar hour alike.** z_cal = G/sd_cal; z_w = G/w_L (gap in full ladder widths, no time scaling). n explicit: one row per reopen.

| kind | series, reopen | D h | T_L h | w_L | sd_cal | G | z_cal | z_w |
|---|---|---|---|---|---|---|---|---|
| FLAG | Brent Sun 12-20 | 49.0 | 23.5 | 1.4401 | 2.0788 | −0.2600 | −0.13 | −0.18 |
| FLAG | WTI Sun 12-20 | 49.0 | 25.0 | 1.1628 | 1.6274 | −0.0800 | −0.05 | −0.07 |
| FLAG | Copper Sun 12-20 | 49.0 | 23.5 | 0.0719 | 0.1038 | +0.0096 | +0.09 | +0.13 |
| FLAG | Natgas Sun 12-20 | 49.0 | 23.5 | 0.1061 | 0.1532 | −0.0560 | −0.37 | −0.53 |
| FLAG | Brent Mon 12-21 | 1.0 | 23.2 | 1.3487 | 0.2801 | +0.0000 | +0.00 | +0.00 |
| FLAG | WTI Mon 12-21 | 1.0 | 24.7 | 1.2578 | 0.2532 | −0.0500 | −0.20 | −0.04 |
| CAL | Gold Sun 12-20 | 49.0 | 23.0 | 48.09 | 70.19 | +9.40 | +0.13 | +0.20 |
| CAL | Silver Sun 12-20 | 49.0 | 23.0 | 0.9867 | 1.4400 | +0.3720 | +0.26 | +0.38 |
| CAL | Gold Mon 12-21 | 1.0 | 23.2 | 42.96 | 8.92 | +9.70 | +1.09 | +0.23 |
| CAL | Silver Mon 12-21 | 1.0 | 23.2 | 0.9640 | 0.2002 | +0.1400 | +0.70 | +0.15 |
| CAL | Natgas Mon 12-21 | 1.0 | 23.2 | 0.1011 | 0.0210 | +0.0120 | +0.57 | +0.12 |

Summary: FLAG n = 6, z_cal rms 0.18, |z_cal| < 1 in 6 (1–2: 0, ≥ 2: 0), z_w rms 0.24 (|z_w| < 0.5 in 5, 0.5–1 in 1). CAL n = 5, z_cal rms 0.65 (< 1 in 4, 1–2 in 1), z_w rms 0.23. All n = 11: z_cal rms 0.46, |z_cal| < 1 in 10. Using Ge (ref at Fe) instead of the F1 gap changes the FLAG rms to 0.22 and z_w to 0.30. Reading (INFERENCE): with 6 FLAG gaps this small the ladder width over the closed duration is not too *narrow* for the observed gaps (nothing near |z| = 2), and if anything is wide: rms 0.18 against a reference of about 1 for a well-calibrated sd, but 6 draws on one weekend and one daily break cannot separate "over-wide" from "this was a quiet weekend" (the earlier note found the 12-20 weekend flat for energy, gold sd $0.94 per 30 min *[read]*). Not tested, and I make no calibration claim.

## 3. Taker: cross the ladder at L, mark at F1 (and at Fe)

Rungs: every two-sided `greater` rung with mid in [0.10, 0.90] and spread ≤ 5c at L, of each event with ≥ 2 h to close at F1 and a fit at L. **Clusters = event × reopen: 11 (FLAG 6, CAL 5), 79 rungs at L (78 marked at F1)**; each reopen produced exactly one qualifying event, so clusters = reopens. Excluded: copper Mon 12-21 CAL (4 qualifying rungs), WTI Sun 12-20 second event (4), WTI Mon 12-21 12-21-event (0.2 h to close). Direction: +1 buy YES at the ask, −1 buy NO at 1 − bid. M0 = gross mid-to-mid; **M1** = mark at F mid, minus entry fee; **M2** = mark at the held side's bid (engine mark), minus entry fee; **M3** = round trip crossing again at F, both fees. Cents per contract; cells are mean over rungs / mean over clusters, brackets are clusters with value > 0 / < 0 / = 0. Cost anatomy over the 79 tradable rungs: mean spread 2.53c (half 1.27c), mean entry fee at the ask 1.29c, so a follower needs the mid to move 2.56c its way for M1 ≥ 0 and 3.82c for M2 ≥ 0.

**Predictors (all computed from frames ≤ L; fixed before results):** P1 sign(c_L − ref_L) (the brief's example); P2 = P1 minus the median basis of the last 8 open-ok fits of the same event within 8 h of L (exists for 6 clusters, none for the weekend FLAG ladders: 0 history); P3 sign of the one-frame ladder drift c_L − c_(L−1); P4 sign(perp book mid − ref); P5 per rung, buy YES if the fitted P(YES) exceeds the rung mid (revert to the fit). O1/O2 are **look-ahead oracles**: the sign of the realised ref gap and of c_Fe − c_L; upper bounds, not rules. Seven readings on 11 clusters is a multiplicity of its own; P1 is the primary.

**3a. Marked at F1 (first open frame), cents per contract: rung mean / cluster mean [pos/neg/zero clusters]**

| set | pred | n_cl / n_rung | M0 gross | M1 mark mid | M2 mark bid | M3 round trip |
|---|---|---|---|---|---|---|
| FLAG | **P1** | 6 / 37 | −0.61 / −0.60 [1/5/0] | −3.51 / −3.54 [1/5/0] | −10.31 / −11.07 [0/6/0] | −11.67 / −12.43 [0/6/0] |
| FLAG | P2 | 2 / 13 | −0.38 / −0.44 [1/1/0] | −3.25 / −3.33 [0/2/0] | −3.98 / −4.04 [0/2/0] | −5.29 / −5.36 [0/2/0] |
| FLAG | P3 | 6 / 37 | −2.53 / −2.59 [1/5/0] | −5.42 / −5.52 [0/6/0] | −12.22 / −13.05 [0/6/0] | −13.58 / −14.41 [0/6/0] |
| FLAG | P4 | 6 / 37 | +0.42 / +0.30 [2/4/0] | −2.48 / −2.63 [2/4/0] | −9.28 / −10.16 [0/6/0] | −10.65 / −11.54 [0/6/0] |
| FLAG | P5 | 6 / 37 | +1.72 / +1.78 [4/1/1] | −1.21 / −1.17 [2/4/0] | −8.00 / −8.71 [0/6/0] | −9.29 / −9.98 [0/6/0] |
| FLAG | O1 oracle | 6 / 37 | −0.23 / −0.21 [2/4/0] | −3.14 / −3.15 [1/5/0] | −9.93 / −10.69 [0/6/0] | −11.29 / −12.05 [0/6/0] |
| FLAG | O2 oracle | 6 / 37 | +2.04 / +1.95 [5/1/0] | −0.86 / −0.98 [3/3/0] | −7.66 / −8.52 [0/6/0] | −9.04 / −9.89 [0/6/0] |
| CAL | P1 | 5 / 41 | −0.95 / −1.37 [3/2/0] | −3.21 / −3.67 [2/3/0] | −4.12 / −4.58 [2/3/0] | −5.35 / −5.78 [1/4/0] |
| CAL | O1 = O2 oracle | 5 / 41 | +6.34 / +5.75 [5/0/0] | +4.09 / +3.48 [4/1/0] | +3.19 / +2.56 [3/2/0] | +1.94 / +1.35 [2/3/0] |
| ALL | **P1** | 11 / 78 | −0.79 / −0.95 [4/7/0] | −3.35 / −3.60 [3/8/0] | −7.05 / −8.12 [2/9/0] | −8.35 / −9.41 [1/10/0] |
| ALL | P5 | 11 / 78 | +0.79 / +0.90 [6/4/1] | −1.79 / −1.76 [2/9/0] | −5.49 / −6.28 [0/11/0] | −6.74 / −7.52 [0/11/0] |
| ALL | O2 oracle | 11 / 78 | +4.30 / +3.68 [10/1/0] | +1.74 / +1.05 [7/4/0] | −1.96 / −3.48 [3/8/0] | −3.27 / −4.78 [2/9/0] |

The FLAG M2 columns are dominated by the **width of the first post-reopen book**: mean spread over the same rungs at L / F1 / Fe is 1.86 / 13.00 / 1.29c (Brent Sun), 3.00 / 5.33 / 1.00c (WTI Sun), 3.33 / 54.40 / 1.67c (copper Sun), 4.00 / 14.83 / 1.00c (natgas Sun), and 2.71 / 1.86 and 3.67 / 1.00 at F1 for the two daily breaks (3a). Of the 37 marked FLAG rungs, 20 were wider than 5c at F1 (6 + 3 + 5 + 6 and none on the daily breaks). A taker cannot exit on that book, which is itself a result: the first post-reopen frame is not a tradable mark on a weekend reopen.

**3b. Marked at Fe (15+ min after 23:00Z, books back to 1.0–1.7c):** FLAG P1 6 / 38: M0 +1.29 / +1.60 [2/4/0], **M1 −1.61 / −1.32 [2/4/0]**, M2 −2.27 / −1.97 [2/4/0], M3 −3.65 / −3.36 [2/4/0]. ALL P1 11 / 79: M1 −2.44 / −2.39 [4/7/0], M2 −3.23 / −3.16 [4/7/0], M3 −4.53 / −4.46 [3/8/0]. FLAG P3 M1 −7.33 (1/5/0); P5 −1.60 (1/5/0); **P4 +1.49 (3/3/0)** (the one non-negative real predictor, 3 positive clusters against 3 negative; read as noise). Oracle O2 FLAG at Fe: M0 +6.34 / +6.45 [6/0/0], **M1 +3.44 / +3.53 [4/2/0]**, M2 +2.88 [4/2/0], M3 +1.49 [4/2/0]; so even perfect knowledge of the ladder's own re-centring pays only 1.5–3.5c after costs, from 4 of 6 clusters.

**3c. P1 cluster by cluster (marked at F1, cents per contract, cluster means)**

| kind | series, reopen | sign | rungs | M0 | M1 | M2 | M3 | sign of the realised perp gap |
|---|---|---|---|---|---|---|---|---|
| FLAG | Brent Sun 12-20 | −1 | 7 | −2.71 | −4.94 | −11.44 | −12.79 | −1 (agree) |
| FLAG | WTI Sun 12-20 | −1 | 6 | −3.50 | −6.29 | −8.96 | −10.25 | −1 (agree) |
| FLAG | Copper Sun 12-20 | +1 | 5 | −2.20 | −5.28 | −32.48 | −33.68 | +1 (agree) |
| FLAG | Natgas Sun 12-20 | −1 | 6 | +6.25 | +2.53 | −4.88 | −6.58 | −1 (agree) |
| FLAG | Brent Mon 12-21 | −1 | 7 | −0.29 | −2.91 | −3.84 | −5.12 | −1 (agree) |
| FLAG | WTI Mon 12-21 | +1 | 6 | −1.17 | −4.32 | −4.82 | −6.15 | −1 (disagree) |
| CAL | Gold Sun 12-20 | +1 | 12 | +6.54 | +4.27 | +3.31 | +2.03 | +1 (agree) |
| CAL | Silver Sun 12-20 | −1 | 9 | −15.11 | −17.38 | −18.27 | −19.64 | +1 (disagree) |
| CAL | Gold Mon 12-21 | +1 | 7 | +3.21 | +0.73 | +0.16 | −1.29 | +1 (agree) |
| CAL | Silver Mon 12-21 | +1 | 8 | +1.19 | −0.58 | −1.52 | −2.64 | +1 (agree) |
| CAL | Natgas Mon 12-21 | −1 | 5 | −2.70 | −5.40 | −6.60 | −7.34 | +1 (disagree) |

**3d. Direction table (clusters): sign of the predictor against the sign of the perp gap / of the ladder move c_Fe − c_L.** P1: 8 agree / 3 disagree / 0 undefined (perp gap) and 5 / 6 / 0 (ladder move); P2: 2 / 4 / 5 and 3 / 3 / 5; P3: 6 / 5 / 0 and 5 / 6 / 0; P4: 6 / 5 / 0 and 5 / 6 / 0. P1's agreement with the perp gap (8 of 11) is, INFERENCE, mostly the basis sign (c − ref < 0 for Brent, WTI, natgas and those gaps were down); the money is in the ladder's move (5 of 11), where it is a coin flip. The single P1 win that matters, gold Sun 12-20 (+4.27c M1), is one cluster; the silver partner of the same reopen loses −17.38c.

**Counts, not significance.** On the 6 FLAG clusters the primary taker rule is net-negative at F1 in 5 of 6 on M1 and 6 of 6 on M2/M3; at Fe in 4 of 6 on M1. Not one predictor tested earns a positive mean M1 on the FLAG set at F1. Sd of cluster means for P1 M1: FLAG 3.18c (n = 6), ALL 5.78c (n = 11), CAL 8.41c; M2 FLAG 10.89c.

## 4. P8 maker side: which quotes would have been picked off

Setup: a quote resting at the touch of every tradable rung from L, untouched until F1 (30-min frames are the only clock, so this is an **upper bound** on a maker who re-quotes inside the half hour; the real P8 bots quote 1 tick inside and cancel on ttl, not modelled). MID test: bid hit if mid_F1 < bid_L, ask lifted if mid_F1 > ask_L. STRICT: the whole new book has crossed the quote (ask_F1 ≤ bid_L or bid_F1 ≥ ask_L). Cents per contract; passive fills pay no fee.

| kind | series, reopen | rungs | MID: bids hit / asks lifted | mean loss when crossed | mean over all rungs | STRICT bids / asks | mean \|dmid\| | share crossed |
|---|---|---|---|---|---|---|---|---|
| FLAG | Brent Sun 12-20 | 7 | 1 / 4 | 5.20 | −3.71 | 0 / 2 | 4.57 | 0.71 |
| FLAG | WTI Sun 12-20 | 6 | 0 / 5 | 2.40 | −2.00 | 0 / 3 | 3.50 | 0.83 |
| FLAG | Copper Sun 12-20 | 5 | 2 / 2 | 5.25 | −4.20 | 0 / 0 | 5.80 | 0.80 |
| FLAG | Natgas Sun 12-20 | 6 | 6 / 0 | 4.25 | −4.25 | 1 / 0 | 6.25 | 1.00 |
| FLAG | Brent Mon 12-21 | 7 | 0 / 1 | 0.50 | −0.07 | 0 / 1 | 0.57 | 0.14 |
| FLAG | WTI Mon 12-21 | 6 | 1 / 0 | 0.50 | −0.08 | 1 / 0 | 1.17 | 0.17 |
| CAL | Gold Sun 12-20 | 12 | 0 / 11 | 6.18 | −5.67 | 0 / 10 | 6.54 | 0.92 |
| CAL | Silver Sun 12-20 | 9 | 0 / 9 | 14.11 | −14.11 | 0 / 9 | 15.11 | 1.00 |
| CAL | Gold Mon 12-21 | 7 | 0 / 5 | 3.50 | −2.50 | 0 / 5 | 3.36 | 0.71 |
| CAL | Silver Mon 12-21 | 8 | 0 / 4 | 1.37 | −0.69 | 0 / 3 | 1.19 | 0.50 |
| CAL | Natgas Mon 12-21 | 5 | 0 / 5 | 1.00 | −1.00 | 0 / 4 | 1.12 | 1.00 |

Totals: FLAG 6 clusters / 37 rungs, 10 bids hit + 12 asks lifted (crossed share 0.59), mean loss per crossed quote 3.89c, max 9.50c, mean over all rungs −2.31c; STRICT 2 bids + 6 asks at 4.31c. CAL 5 clusters / 41 rungs, 0 bids + 34 asks, 6.56c per crossed quote, max 20.00c, −5.44c over all rungs; STRICT 31 asks at 7.15c. At Fe instead of F1: FLAG 38 rungs, 8 bids + 17 asks (0.66); CAL 41 rungs, 0 + 34 (0.83).

**What gets picked off, and in which direction (4b).** The side that is hit follows the **ladder's re-centring**, not the perp's gap: FLAG clusters where the ladder centre moved up (4 clusters, 25 rungs) lost 12 asks and 3 bids; where it moved down (2 clusters, 12 rungs) 7 bids and 0 asks; whereas for the five FLAG clusters with a *down* perp gap (32 rungs) 8 bids were hit and 10 asks were lifted. A quote priced off the perp ref (S = ref/cs, as in every `strategies/p8_flow` file *[read: basis audit]*) therefore has the wrong sign information at the weekend reopen for Brent and WTI. INFERENCE for the desk: (i) do not leave resting quotes across the **Sunday 23:00Z** reopen on any of the six series, and especially not on gold and silver, where the perp trades all weekend, the ladder tracks it, and the 23:00Z underlying reopening moves the whole book at once (20 of 21 rungs lifted); (ii) the Mon–Fri 22:00–23:00Z break on Brent/WTI costs about 0.07–0.08c per resting rung in this sample (n = 2 clusters), too small to justify pulling quotes on its own; (iii) whether the crossed rungs are the near-the-money ones is **not measured** (no moneyness split). The earlier "−5.5c per contract on 6 NO-bid fills" *[read: maker-replay-2026-12-21]* used trade prints, which snapshots do not carry, and I did **not** reproduce it; the nearest snapshot analogue is gold Sun 12-20, 11 of 12 rungs lifted at 6.18c when crossed, which is not comparable.

## 5. What could not be measured

- **Friday close and the Friday last print.** The sample starts Sat 12-19 23:36Z; the weekend ladder absorption is measured from there (or from the first frame with a fit: copper from frame 15, silver from frame 4), not from the Friday close. ref_P for the weekend FLAG rows is the frozen closed ref (INFERENCE that it is the Friday last print).
- **The exact reopen tick.** Frames are 30 min apart; the ladder-fetch lag (85–160 s) is *[read]*. The Sunday tape is outside the 24 h tape. The 12-21 tape shows the daily break only.
- **Metals through a perp closure.** Gold and silver perps never closed; copper/natgas never closed on a weekday. The daily-break behaviour of those four is untested as a *closed-perp* case; their CAL rows are placebos where the underlying's break may or may not matter.
- **12-22's break, and 12-20 as a daily break.** Neither exists in the data (§0).
- **Two reopen days.** 6 FLAG clusters from 2 dates and 4 series; the weekend gap sizes were small (|G|/w ≤ 0.53) so "ladder width is consistent" mostly means "nothing big happened"; the bigger gold/silver jumps came with the flag open.
- **Depth and size.** The taker treats every rung as filled at the touch for 1 contract; sizes (`ybs/yas`) are not used. Fees unrounded (a rounded fee is higher on small lots).
- **Fit quality in the closed window.** Brent weekend at L has rms 2.61c on 9 rungs; closed-window ladders are stale-quoted.
- **Rung-level moneyness** of the picked-off quotes (§4).
- **Predictor P2 on the weekend**: no history of open-ok fits within 8 h before L (nhist 0 for the 4 weekend FLAG ladders).

## 6. How many reopens a decision needs

From the sample's own dispersion of cluster means for P1 M1 (§5 of the output): sd 3.18c on FLAG alone (n = 6) implies about 11 clusters for a standard error of 1.0c, 34 for ALL, and for M2 (sd 10.89c FLAG) 119. The pre-declared pass bar below asks for 30 FLAG clusters from at least 10 reopen dates. INFERENCE on timing: with Brent and WTI flagged closed each weekday and four series each weekend, a full week yields up to 14 FLAG clusters (2 × 5 daily + 4 weekend), fewer this week (12-24 early close, 12-25 holiday), so 30 clusters is roughly 2–3 weeks, i.e. around mid-January; the 12-27 weekend alone adds at most 4.

## 7. Pre-declared test for the next reopens (fixed now; printed at the end of the .out.txt)

- **Scope.** Every snapshot-flag reopen (open 0 → 1) of the six perps from 12-22 22:00Z on: Mon–Fri daily breaks and the weekend reopen 12-27 ~23:00Z. CAL reopens are logged as placebo and never counted. Holidays and early closes logged, still counted.
- **Cluster.** One per (series × reopen): the front event with ≥ 2 h to close at F1 and ≥ 5 qualifying rungs at L. n counts clusters.
- **Rule T1 (the only primary predictor).** At L: s = sign(c_L − ref_L − b_hist), b_hist = median of (c − ref) over the last 8 open-ok fits of the same event taken before the closure (anchored to the closure time, not to L: this repairs P2). No b_hist → no trade, counted. Trade every two-sided rung with mid in [0.10, 0.90] and spread ≤ 5c, cross at the touch, mark at Fe (primary) and F1 (secondary), measures M0–M3 as above.
- **Pass** (to propose a paper bot, not to trade): ≥ 30 FLAG clusters from ≥ 10 distinct reopen dates including 12-27, pooled cluster-mean M1 at Fe ≥ +1.0c, M2 at Fe ≥ 0, ≥ 60% of clusters with M1 > 0, the sign unchanged after dropping the single best cluster, and the same sign for daily-only and weekend-only subsets.
- **Kill:** at ≥ 12 FLAG clusters, pooled cluster-mean M1 at Fe ≤ 0, or fewer than 40% of clusters with M1 > 0, or the oracle O2's M1 at Fe ≤ +1.0c (then even knowing the ladder's move does not pay, whatever the predictor). P1/P3/P4/P5 are secondary readings only; choosing whichever wins later is not allowed.
- **Maker rule M-pull**, split by reopen type (weekend vs daily): adopt "no resting quotes across this reopen type" if the pooled FLAG mean section-4 MID-test loss over all resting rungs is ≥ 1.0c for that type at ≥ 12 clusters of that type; drop it for that type if < 0.5c at ≥ 12 clusters. In this sample: weekend FLAG 2.0–4.25c per resting rung (4 clusters), daily 0.07–0.08c (2 clusters), so the sample points to "weekend yes, daily no" but at n = 4 and 2.
- Rule T1 is **not implemented in this script** (P2 is its nearest relative; the difference is the history anchor); coding it is the first job of the next run.
- Re-run this script unchanged on the new frames after 12-27 23:30Z (the CAL reopen list is hard-coded for 12-20/12-21; FLAG reopens are detected from the flags, so new daily breaks appear in the FLAG list automatically; the 12-27 CAL gold/silver weekend reopen needs a one-line date addition for the placebo set).

## 8. Anything that did not reproduce or differ from the brief

- The brief's daily-break reopens of 12-20 and 12-22 do not exist in the data; gold, silver, copper and natgas have no daily-break closure at all (§0).
- The −5.5c on 6 NO-bid fills (n = 110) of the 12-21 note was not reproduced (different data: prints vs snapshots; not comparable).
- At F1 the weekend energy/copper/natgas ladders could not be fitted (1, 3, 0, 0 qualifying rungs), so the "first post-reopen frame centre" in §1 is the 23:30 frame for those four.
