# P8 offset persistence: does "ladder centre − perp ref" carry from the 12-21 event to the 12-22 event, and can past offsets predict it? (2026-12-22, research, read-only)

**Verdict.** Only Brent clears the bar (median-over-K MAE reduction ≥ 40% AND effective n ≥ 10 on the 12-22 event) and it clears it only for the predictor that carries the series' front-event offsets across events (version B: reductions 92/91/90% at K = 4/8/12, n_eff 18/20/18); the strict same-event-same-session predictor (version A) cuts Brent's MAE by 91/89/91% but its effective n is 19/14/6, so it fails the n ≥ 10 test at K = 12. Natgas (91–93%) and copper (52–63%) cut the error by far more than 40% on every 12-22 cut but have too few 12-22 fits to qualify (9 and 10 open-ok fits, n_eff at most 7 and 9, and as low as 2 and 3), and WTI, gold and silver fail outright because the corrected centre is *worse* than the zero-offset centre (WTI, gold, silver: ratios 0.96–1.42, only one cell below 1).

Author: researcher, desk P8 (flow and market making). A measurement, not a trading claim.
Reproduce: `python3 -I research/notes/p8-offset-persistence-2026-12-22.py` from anywhere in the repo (about 30 s; byte-identical on repeated runs and from `/`; every bootstrap is seeded). Output: `research/notes/p8-offset-persistence-2026-12-22.out.txt`. **Every number below is printed by that script** except items tagged *[read]* (taken from a file or the earlier note) or *INFERENCE* (my reading, not computed). The script reads only `data/snaps/*/*.json.gz` and `data/meta/{perp_tape,settled,rules}.json`; it writes nothing and uses no network and no Kalshi tool. Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched. The ladder fit and loading code are copied from `p8-basis-audit-2026-12-22.py`; the fit gates are the same (≥ 5 two-sided `greater` rungs with mid in [0.03, 0.97], spread ≤ 5c; `open==1` perp, spread < 60 bps, |mid−ref|/ref < 1%).

## 0. Counts and caveats (read this first)

**Data.** `bash scripts/sync_data.sh` was run first. 99 snapshot frames, 12-19 23:36Z to 12-22 01:54Z (`ok` in all 99); tape to 12-22 02:04:50Z; snapshot perp `ref` equals tape column 4 in 282 of 282 same-second pairs. Only **3 frames** are later than the earlier audit's last frame (00:21:13Z) *[read: that note]*. `settled.json` still holds the same 17 ids: **no 12-22-close rung has settled** (the event closes 12-22 22:00Z, after the data end), so nothing here can be scored against a 12-22 settlement.

**Open-ok fits kept** (E1 = 12-21-close event, E2 = 12-22-close event): Brent 37 / 27, WTI 36 / 50, gold 86 / 23, silver 80 / 28, copper 38 / 10, natgas 44 / 9. 0 fits failed or hit a bound; 0 open-failing fits (every `open==1` frame passed the perp-quality gates); fit rms median 0.98c; 5 of 664 centres lie outside the rung strike range. The WTI 12-23 event had 2 event-frames and no fit. The 12-22 ladders have fewer fits because they appear later and many frames have < 5 qualifying rungs (copper: 11 of 21 event-frames, natgas: 12 of 21).

**Caveats that bound every conclusion.**
1. **E2's evidence is not independent of E1's.** E2 is listed during the whole of 12-21, so most E2 fits come from the same frames as E1 fits. In those frames the two ladders carry the *same* offset (Brent: median of b₂−b₁ over 15 shared frames = +0.0005, IQR −0.0128..+0.0076). So the "12-22 event" bar sample is largely the same offset seen through a second ladder. The only data that are genuinely later are the **E2-own** frames (E2 after E1's close: Brent 5, WTI 5, gold 8, silver 8, copper 5, natgas 8 fits) and, strictly after the earlier audit, **3 frames** (E2-post). Every E2-own / E2-post cut below has n_eff ≤ 8.
2. **Session resets only bite for Brent and WTI.** Those two perps closed 12-21 22:17Z–22:49Z and reopened 23:20Z (Brent and WTI session 1 has 6 frames). Gold and silver never closed in the sample; copper and natgas were open through the 22:00Z close. So version A's "reset on reopen" is exercised for two series only, and Brent/WTI reach K = 4 only after 4 post-reopen fits (Brent version A has 1 E2-own target at K = 4 and none at K = 8 and 12).
3. **Effective n.** n_eff = n(1−ρ)/(1+ρ) with ρ the lag-1 autocorrelation of the per-frame gain d = |b| − |b − median| (pooled within events; no reduction if ρ ≤ 0). Natgas's offset trends (ρ = +0.87 to +0.92 on E1), so its E1 sample is worth about 2–3 independent observations at 36–44 frames.
4. The fitted centre is the median of a normal CDF through the rung mids. It is not a settlement forecast. The offset is relative to the snapshot's perp `ref`, which is stamped at the frame, while ladder quotes were fetched some 85–160 s later *[read: earlier audit, not re-verified here]*. Part of the frame-to-frame noise is therefore timing (INFERENCE; not decomposed).
5. The ATM conversion is the brief's rule: P(YES) error = |offset error| / w × 0.4, with each frame's own fitted w, averaged over targets.
6. The "bar" needed two interpretation choices that I fixed in the script before looking at results: the *median* of the three K reductions, and n_eff ≥ 10 at *every* K. Version A was named primary. Because Brent is decided by that choice (A fails at K = 12 only; B passes), both are shown and the verdict says so.

## 1. Persistence of the offset across events (open-ok perp frames; b = c − ref/cs, dollars of the underlying)

| series | E1 median (IQR) | E2-all median (IQR) | diff E2−E1 [90% block-boot CI] | diff / mean IQR | agree (≤ 1 IQR)? | diff at the money | E2-own median [n] | E1 last-8 median → E2-own |
|---|---|---|---|---|---|---|---|---|
| Brent | −0.7135 (−0.748..−0.653) | −0.6106 (−0.646..−0.562) | +0.1029 [+0.034, +0.145] | 1.15 | **NO** | +2.71c | −0.5741 [5] | −0.5702 → −0.5741 (0.14 IQR) |
| WTI | −0.0295 (−0.048..+0.033) | −0.0103 (−0.055..+0.054) | +0.0192 [−0.013, +0.060] | 0.20 | yes | +0.49c | +0.0266 [5] | +0.0934 → +0.0266 (1.63 IQR) |
| Gold | +0.5235 (+0.159..+0.856) | +0.2983 (−0.510..+1.140) | −0.2252 [−0.991, +0.134] | 0.19 | yes | −0.20c | +0.5965 [8] | +0.4008 → +0.5965 (0.12 IQR) |
| Silver | −0.0068 (−0.032..+0.011) | +0.0098 (−0.005..+0.031) | +0.0166 [+0.005, +0.040] | 0.43 | yes | +0.63c | +0.0015 [8] | +0.0042 → +0.0015 (0.07 IQR) |
| Copper | −0.0068 (−0.0084..−0.0050) | −0.0059 (−0.0067..−0.0036) | +0.0009 [−0.0007, +0.0023] | 0.29 | yes | +0.49c | −0.0060 [5] | −0.0039 → −0.0060 (3.78 IQR) |
| Natgas | −0.1109 (−0.1162..−0.0853) | −0.0940 (−0.0957..−0.0929) | +0.0169 [−0.0077, +0.0215] | 1.01 | **NO** | +6.87c | −0.0936 [8] | −0.0835 → −0.0936 (3.14 IQR) |

"agree" = |median E2 − median E1| ≤ the mean of the two within-event IQR widths. The CI is a moving-block bootstrap (block 4, 3000 draws), E1 and E2 resampled independently; it is n/a for the 4–8-fit E2-own/E2-post cuts. E2-post (3 frames) medians: Brent −0.5741, WTI +0.0331, gold +1.2474, silver −0.0152, copper −0.0058, natgas −0.0909.

How to read it. The 12-21 and 12-22 offsets agree to within the within-event spread for four series, but for WTI, gold and silver that is "agree" because the offset is not distinguishable from zero in either event: the E1 IQR excludes 0 for Brent, gold, copper and natgas, but the E2-all IQR excludes 0 only for Brent, copper and natgas (gold's is −0.51..+1.14). The two series the desk cares about most **disagree** in the strict sense: Brent's median moved +0.10 (1.15 IQR; 2.25 IQR against the E2-own frames) and natgas's +0.017 (1.0 IQR). In trading units these are +2.7c and +6.9c at the money, against zero-offset errors of 15.6c and 37.8c. The Brent difference is a *drift inside E1*, not an event effect (section 3): E1's last-8 median (−0.5702) equals the E2-own median (−0.5741), but E1's all-day median (−0.7135) is dragged down by the overnight frames. Natgas is the opposite: E1's late offset (−0.0835) is 0.0101 *above* E2-own (−0.0936), i.e. it did not stay at its late-E1 level (−4.1c at the money).

## 2. Strictly causal prediction of the offset (the main table)

Target = every open-ok fit at frame t; history uses fits from frames strictly before t. Zero-offset: ĉ = S_t (S_t = the frame's perp ref/cs). Corrected: ĉ = S_t + median of the last K offsets. Windows must be full, newest history frame ≤ 50 min before t, oldest ≤ 8 h before t. **A** = same event, same perp session (resets on reopen). **B** = the series' front-event offsets, across events and reopens (reaches into the previous event day). **C** = frozen median of the previous event's last K offsets applied to the next event's own-day frames. MAE in dollars; ATM = mean implied P(YES) error at the money in cents. Reduction = 1 − MAE_corrected / MAE_zero on the same targets.

**2a. 12-22 event, all open-ok fits (E2-all), K = 8 shown; reductions and n_eff at K = 4/8/12.**

| series | ver | n tgt (K=4/8/12) | MAE zero $ → corrected $ (K=8) | ATM err zero → corrected, cents (K=8) | reduction K=4/8/12 | ratio 90% CI (K=8) | n_eff (K=4/8/12) | bar |
|---|---|---|---|---|---|---|---|---|
| Brent | A | 19/14/10 | 0.5920 → 0.0637 | 15.84 → 1.66 | +91/+89/+91% | [0.08, 0.13] | 19/14/6 | FAIL (n_eff at K=12) |
| Brent | B | 25/25/25 | 0.6124 → 0.0549 | 15.59 → 1.39 | +92/+91/+90% | [0.07, 0.12] | 18/20/18 | **PASS** |
| WTI | A | 42/36/32 | 0.0694 → 0.0861 | 1.76 → 2.21 | +4/−24/−42% | [1.06, 1.52] | 36/28/19 | FAIL |
| WTI | B | 45/41/37 | 0.0650 → 0.0775 | 1.67 → 2.02 | −5/−19/−19% | [1.08, 1.40] | 45/28/19 | FAIL |
| Gold | A | 19/15/11 | 1.1386 → 1.3164 | 1.02 → 1.18 | −12/−16/−4% | [1.12, 1.31] | 19/15/8 | FAIL |
| Gold | B | 23/23/23 | 1.0323 → 1.1482 | 0.90 → 1.01 | −13/−11/−4% | [1.00, 1.31] | 23/23/23 | FAIL |
| Silver | A | 24/20/16 | 0.0227 → 0.0265 | 0.91 → 1.06 | −8/−17/−11% | [0.91, 1.52] | 24/9/9 | FAIL |
| Silver | B | 28/28/28 | 0.0242 → 0.0258 | 0.93 → 1.00 | −4/−7/−3% | [0.95, 1.20] | 28/20/18 | FAIL |
| Copper | A | 5/0/0 | K=4: 0.0048 → 0.0017 | K=4: 2.57 → 0.91 | +65%/n/a/n/a | n/a | 5/0/0 | FAIL (no targets at K = 8, 12) |
| Copper | B | 9/5/5 | 0.0048 → 0.0020 | 2.40 → 1.04 | +63/+57/+52% | n/a (n=5) | 9/5/3 | FAIL (n_eff 3) |
| Natgas | A | 5/1/0 | K=4: 0.0923 → 0.0031 | K=4: 37.66 → 1.25 | +97%/+100%/n/a | n/a | 5/1/0 | FAIL |
| Natgas | B | 9/9/9 | 0.0937 → 0.0074 | 37.81 → 2.96 | +93/+92/+91% | [0.05, 0.11] | 7/6/2 | FAIL (n_eff 2 at K=12) |

Bar column: median of the three reductions ≥ 40% AND n_eff ≥ 10 at every K (a K with no targets counts as n_eff 0). The last sentence of `out.txt` section 5 repeats the verdicts for A, B, C and for E2-own.

**2b. The same predictor on the 12-21 event (E1), version B, K = 8** (the sample the offsets were first seen in; shown for scale): Brent n 29, 0.6599 → 0.0626 (25.33c → 2.61c), reduction +91%, n_eff 14; WTI n 28, 0.0648 → 0.0656 (−1%); gold n 78, 0.7982 → 0.7091 (+11%, ratio CI [0.73, 1.00]); silver n 72, 0.0270 → 0.0256 (+5%); copper n 30, 0.0064 → 0.0020 (+69%, n_eff 23); natgas n 36, 0.1001 → 0.0062 (+94%, n_eff 2).

**2c. Out-of-sample slices of E2 (E2-own = frames after E1's close; version B, K = 8; n_eff ≤ 8 everywhere, so counts only):** Brent 3/3 frames improved (MAE 0.5593 → 0.0378, ATM 15.27c → 1.03c); natgas 8/8 (0.0933 → 0.0067, 37.75c → 2.69c, n_eff 6); gold 2/8 improved (ratio 1.21); silver 2/8 (1.17); WTI 3/5 (ratio 1.02); copper no targets at K = 8. With the frozen previous-event median (C, K = 4/8/12): Brent +95/+96/+91% (5 frames, n_eff 5, 5/5 wins; ATM 15.56c → 0.80/0.62/1.33c), natgas +90/+89/+89% (8 frames, 8/8 wins, 37.75c → 3.83/3.98/3.97c), copper +67/+53/+64% (5 frames, 4/5 wins), gold +6/+10/+14% (ratio CI at K = 8 [0.73, 1.13], i.e. no better than zero), silver −3/0/0%, WTI −108/−108/+15% (1/5 wins at K = 4 and 8, 3/5 at K = 12). The frozen Brent history is stale: its newest E1 fit is 3.8 h before the E1 close (the last 8 span 7.4–3.8 h before it), and at the E2-own targets the oldest fit used is a median 8.2 h (K = 4) to 12.3 h (K = 12) old; the 12-21 Brent ladder has no qualifying fit in its last 3.8 h.

**2d. In trading units (E2-all, version B, K = 8, cents of P(YES) at the money):** Brent 15.59 → 1.39, natgas 37.81 → 2.96, copper 2.40 → 1.04, WTI 1.67 → 2.02, gold 0.90 → 1.01, silver 0.93 → 1.00. So for gold, silver and WTI the entire zero-offset error is already about 1–2c at the money, within the noise of any trailing median; for Brent and natgas it is 15–38c and a trailing median removes about 91–92% of it (arithmetic on the printed cents).

## 3. Is the offset stable across the day? Does it depend on hours-to-close?

**3a. Hour-of-day buckets (median offset by 4-hour UTC bucket of the frame stamp, event E1 / E2).**

| series | E1 00–04Z | 04–08 | 08–12 | 12–16 | 16–20 | max−min of buckets (n ≥ 3) / event IQR |
|---|---|---|---|---|---|---|
| Brent | −0.7694 [8] | −0.7376 [8] | −0.7138 [7] | −0.6558 [8] | −0.5444 [5] | 0.2250 / 0.0948 = **2.37** (E2: 0.92) |
| WTI | −0.0483 [8] | −0.0127 [8] | −0.0275 [7] | −0.0178 [8] | +0.0934 [4] | 1.74 (E2: 1.13) |
| Gold | +0.6640 [16] | +0.2168 [16] | +0.3076 [15] | +0.7301 [16] | +0.5969 [15] | 0.74 (E2: 0.95) |
| Silver | −0.0027 [12] | −0.0261 [16] | −0.0328 [15] | −0.0027 [16] | +0.0085 [14] | 1.62 (E2: 0.71) |
| Copper | −0.0079 [8] | −0.0082 [8] | −0.0054 [7] | −0.0057 [8] | −0.0052 [6] | 0.90 (E2: 0.70) |
| Natgas | −0.1207 [8] | −0.1126 [8] | −0.1155 [7] | −0.0982 [8] | −0.0835 [8] | 1.21 (E2: 1.16, 2 buckets) |

(The 20–24Z bucket has 1–8 fits and is in `out.txt`.) Brent's bucket medians rise monotonically through the 12-21 UTC day by 2.4 IQRs and natgas's rise too (with one dip, 04–08Z to 08–12Z) by 1.2 IQRs; WTI and silver bucket medians span 1.7 and 1.6 IQRs without a monotone shape; gold and copper span less than one IQR.

**3b. Drift.** Theil–Sen slope of b on time, per event and perp session: Brent **+0.01133 $/h** in E1 (37 fits; first-half median −0.7505, second-half −0.6585) and +0.00819 $/h in E2's 12-21 session (22 fits; −0.6487 → −0.6235); natgas +0.00202 $/h in E1 (44 fits; −0.1158 → −0.0852); WTI +0.00513 $/h in E1 (−0.0414 → −0.0258) and +0.00208 in E2 (44 fits); gold −0.00160 $/h in E1 and silver +0.00063 $/h in E1 (both much smaller than their IQR per day: −0.05 and +0.36 IQR/day); copper +0.00014 $/h in E1 (0.97 IQR/day). Brent drifts about 2.9 (E1) and 2.3 (E2) IQRs per day. E2 slopes from short samples (Brent session 1: 5 fits, too few to fit; WTI session 1: 6; copper E2: 10; natgas E2: 9) are flagged unreliable in the output (n < 12 or span < 6 h) and are not used.

**3c. Hours to close.** Spearman rho of b against hours-to-close, with an approximate 90% null band ±1.645/√n_eff (rough; rank correlation on a trending series is anti-conservative): **Brent −0.79 in E1 (n_eff 9, band 0.55) and −0.52 in E2 (n_eff 15, band 0.43), outside the band both times**; WTI −0.42 in E1 (outside) and −0.25 in E2 (inside); copper −0.36 in E1 (outside) and +0.15 in E2 (inside); gold +0.05 / −0.10 and silver −0.23 / +0.14, all inside; natgas −0.90 in E1 but n_eff 2 (band 0.95, inside) and −0.65 in E2 (n_eff 8, outside). Brent's E1 median by hours to close: −0.7472 (12–24 h, 20 fits), −0.6689 (6–12 h, 12 fits), −0.5444 (2–6 h, 5 fits); natgas E1: −0.1164 (12–24 h), −0.1097 (6–12 h), −0.0835 (2–6 h), −0.0838 (< 2 h, 4 fits), but E2 sits at −0.0936 with 20–24 h to go, so hours-to-close alone does not reproduce natgas's offset across the two events. Time of day and hours-to-close are confounded inside one event (both are monotone in time), so I cannot say which one the Brent and natgas drift follows; INFERENCE: the cleaner reading is a slowly moving state, not a clock effect (Brent's level at the 12-22 reopen, −0.57, continues E1's late level, −0.57, rather than resetting to E1's early-day level, −0.77).

## 4. Hindsight cross-check against the ledger (12-21 only; outcomes are information from after the frames)

Predicted centre = tape ref/cs at the source time + median of the last 12 open-ok E1 offsets at or before that time. Brent: settled bracket (88, 89]; zero-offset centre 89.3200 is **outside** by 0.3200; corrected centre 88.7057 (median offset −0.6143, history 12-21 12:34Z–18:11Z) is **inside**. WTI (81.49, 81.99], source time ASSUMED 19:30Z *[read: earlier audit]*: both inside (81.68 and 81.7043). Gold (> 3618) and copper (> 5.48) are one-sided: both inside. Silver and natgas have no settled rung. This is one settlement day per series, one informative case (Brent).

## 5. The bar, stated plainly

Bar: median of the three K reductions ≥ 40% AND n_eff ≥ 10 at every K, on the 12-22 event (E2-all).

| series | version A (strict, same session) | version B (front-event offsets, across reopens) | reduction ≥ 40% ignoring n_eff | what limits it |
|---|---|---|---|---|
| **Brent** | FAIL: reductions 91/89/91% but n_eff 19/14/**6** | **PASS**: 92/91/90%, n_eff 18/20/18 | yes (A and B) | independence: shared frames with E1; fresh E2-own evidence is 3–5 frames, all improved |
| **Natgas** | FAIL: n = 5/1/0 | FAIL: 93/92/91% but n_eff 7/6/**2** | yes for B | only 9 open-ok E2 fits (12 of 21 event-frames had < 5 rungs); E1's own n_eff is 2 because the offset trends |
| Copper | FAIL: n = 5/0/0 | FAIL: 63/57/52% but n_eff 9/5/**3** | yes for B | only 10 open-ok E2 fits |
| WTI | FAIL: +4/−24/−42% | FAIL: −5/−19/−19% | no | offset ≈ 0 (E1 median −0.0295, IQR spans 0); the trailing median only adds noise |
| Gold | FAIL: −12/−16/−4% | FAIL: −13/−11/−4% | no | offset not distinguishable from zero (E2 IQR −0.51..+1.14, ladder rungs $10 apart) |
| Silver | FAIL: −8/−17/−11% | FAIL: −4/−7/−3% | no | offset ≈ 0 (IQR spans 0) |

**Brent and natgas, plainly.** Brent: the offset is real (−0.57 to −0.77 $/bbl, IQR excludes 0 in every cut), it drifts upward over the day by about two to three IQRs, and a trailing median of the previous 4–12 frames tracks that drift, removing 89–92% of the zero-offset error on E1, on E2-all and on the few fresh frames; a *static* all-day constant leaves a miss (E1's median, −0.7135, sits 0.14 below E2-own: +3.84c at the money). Its statistical qualification is marginal because E2's evidence overlaps E1's frames. Natgas: the same mechanism works even better in size (−0.094 to −0.121 $/MMBtu; 37.8c → 2.96c at the money, version B) but the 12-22 ladder yields only 9 qualifying fits and the offset's autocorrelation leaves 2–7 independent observations; natgas also has no settled rung in the ledger, so nothing says that the *ladder's* centre rather than the perp ref is the correct side. **So: Brent qualifies under version B; natgas does not qualify on sample size and cannot be validated against a settlement.**

## 6. What I could not measure

- Whether the offset is a **settlement-source basis** (the settle differs from the perp ref), a **maker bias** in the ladders, or a **term-structure** difference. Only Brent has a bracket that separates it from zero (section 4, one day); silver and natgas have no settled rung; the 12-22 event settles after the data end, which is the real out-of-sample test and should be rerun once it is in `settled.json`.
- A decomposition of timing noise (ladder quotes fetched 85–160 s after the frame stamp *[read]*; the tape holds the perp ref at other times, but the quote-fetch time is not in the data).
- The 12-22 session after 02:04Z, any E2-own fit beyond 3 genuinely fresh frames, and whether the session-reset rule matters (gold, silver, copper and natgas never reopened in the sample).
- Anything about fees, fills or P&L: this note is about the fitted centre only, not an edge claim.
