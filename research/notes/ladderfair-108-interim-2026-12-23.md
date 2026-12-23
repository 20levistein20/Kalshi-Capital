# LADDERFAIR-108 / 106 — INTERIM, NON-BINDING read on the first evaluation date (settle 2026-12-22), written 2026-12-23 ~18:00Z

**Status: monitoring only.** This note does **not** change the LADDERFAIR-108 rule, thresholds or kill conditions K1-K4 (`research/ideas/LADDERFAIR-108.md`), does not open the evaluation (that is 2027-01-15, >= 12 dates), and is not evidence for or against the idea. One evaluation date (12-22, Tuesday, no EIA print) cannot pass or fail any of K1-K4.
Author: quant researcher, desk P1. Files: `research/notes/ladderfair-108-interim-2026-12-23.py` (run `python3 -I research/notes/ladderfair-108-interim-2026-12-23.py`, ~10 s, output identical on repeated runs and from `/`), `.out.txt`, and `ladderfair-108-interim-2026-12-23-tape-archive.json` (input the script reads, see "Data"). Sections 8-10 of the output are the new read-outs; sections 0-7 are the frozen original 108 code (their headings still say "12-21 only" but they now pool 12-21 and 12-22).

## 1. Verdict table (everything first; design sample = 12-21 alongside)

Unit as pre-registered: ladder-day (series, settle date), then date-mean. K-series = WTI, Brent, gold, silver. Frames settle-8h and settle-4h, WIDE, leave-one-out fit, taker at the ask, fees on a 100-lot (engine/fees.py).

| Test (threshold that would kill) | Design sample 12-21 (excluded from the test) | **12-22 (first evaluation date, 1 date)** | Reading |
|---|---|---|---|
| **K1 money** (mean net/contract of short-vol cells, SIG >= 1.20, <= +1.0c) | +17.8c ladder-day mean (4 cells / 3 ladder-days, cell mean +18.3c; WTI +19.7, gold +18.7, silver +15.0), 4 wins / 0 losses | **+8.5c ladder-day mean** (5 cells / 4 ladder-days: WTI **-32.7**, Brent +20.6, gold +22.5, silver +23.5); sd across ladder-days 27.5c, naive SE 13.7c (n = 4, not independent). **Cell-pooled mean +0.3c** (4 wins, 1 loss). | Not decidable. The two aggregations straddle the +1.0c line (+8.5c on the pre-registered ladder-day unit, +0.3c pooled by cell) because one cell lost 84c. 1 date. |
| **K2 premium** (mean sigma_imp / fwd realised, 3-6h and 6-12h, <= 1.05, or < 60% of ladder-days > 1) | 3-6h 2.31, 6-12h 1.67, pooled-frames 1.88, 4 of 4 > 1 (all six series: 2.24 / 1.75, 6 of 6, as in the idea) | 3-6h **1.69**, 6-12h **1.06** (WTI 0.75), pooled-frames **1.26**, 4 of 4 > 1 (6-12h alone: 3 of 4) | Above both thresholds on 12-22 but much lower than the design date; the 6-12h bucket sits at the 1.05 line. 1 date. |
| **K3 cost** (mean break-even overstatement > 10%, or < 60% of 8h/4h frames quotable) | quotable 6 of 8 (75%; 6 of 12 = 50% on six series as in the idea); break-even 5.8% (all quotable cells; 6.9% on signal cells) | quotable **7 of 8 (88%)**; break-even **6.8%** (7 quotable cells, median 7.1%; 7.3% on the 5 signal cells) | Inside K3 limits on both readings of "cells" (the idea does not say which; both printed). 1 date. The one non-quotable 12-22 frame: silver 4h (< 5 anchors without the legs). |
| **K4 event days** (EIA/OPEC/FOMC ladder-days, mean net < -10c) | none | **none**: 12-22 was a Tuesday, not an EIA date (12-23 is); no OPEC/FOMC date inside 12-21..12-22 is known to this note (not looked up) | **No observation exists.** 12-23 ladders are the first potential K4 data (not settled yet). |

**The number that matters most for reading 12-22:** the WIDE bracket *lost* on exactly one cell, WTI settle-8h (-84.1c, frame 11:05Z). The crude perps jumped inside one 30-min frame (WTI +2.13%, Brent +1.90%, 12:38Z -> 13:08Z; gold -0.23% in that frame, silver +1.1% two hours later). The WTI 8h frame was before the jump (the bracket 80.99-83.99 was left with S* in (83.99, 84.49]); the Brent 8h frame (13:40Z) and WTI 4h frame (15:13Z) were after it and re-centred, and won. The jump is not a pre-declared K4 event type, so K4 does not count it, and relabelling 12-22 as an event day after seeing it would be a post-hoc change of K4; it is **not** done here. I flag it as exactly the exposure the idea describes ("nobody pays on a day with a jump").

106 scorecard (crude, 4 ladder-days = WTI and Brent on 12-21 and 12-22, h = 8/4/2): see section 3 below. Summary: pooled Brier ladder mid 0.0836 vs perp-implied digital 0.0749 (D = +0.0087, perp better) on 101 rungs / 4 ladder-days; perp better on 2 of 4 ladder-days; the perp beats the ladder mid in 4 of 5 mid buckets (all but 0-0.15), each cell resting on at most 4 ladder-days. It is the same observation as 108 (a ladder sd wider than V7-forecast, narrow realised moves in the last hours), not independent evidence.

## 2. Evidence for 108

### Outcomes used (public `get_market`, status `finalized`, fetched 2026-12-23; plus engine-written ledger rungs in `data/meta/settled.json`)
| ticker | result | fetched (UTC) |
|---|---|---|
| KXWTI-26DEC2218-T83.99 | yes | 2026-12-23T17:52:04Z |
| KXWTI-26DEC2218-T84.49 | no | 2026-12-23T17:51:48Z |
| KXBRENTD-26DEC2217-T91.50 | yes | 2026-12-23T17:52:04Z |
| KXBRENTD-26DEC2217-T92.00 | no | 2026-12-23T17:52:04Z |
| KXGOLDD-26DEC2217-T3590 | yes | 2026-12-23T17:52:04Z |
| KXGOLDD-26DEC2217-T3600 | no | 2026-12-23T17:51:48Z |
| KXSILVERD-26DEC2217-T41.25 | yes | 2026-12-23T17:52:04Z |
| KXSILVERD-26DEC2217-T41.50 | yes | 2026-12-23T17:52:04Z |
| KXSILVERD-26DEC2217-T41.75 | no | 2026-12-23T17:52:51Z |

Two further fetches (`KXBRENTD-26DEC2217-T92`, `KXSILVERD-26DEC2217-T41.5`) returned HTTP 404 (wrong ticker spelling: the ids are `T92.00` and `T41.50`); no data, not used. Ledger already held Brent 85..90.50 = yes and WTI T79.99 = yes for these events. Resulting settle intervals (lo, hi] (rule: YES iff S* > K), every other rung of each ladder inferred by monotonicity (the script asserts no rung lies inside the interval): **WTI (83.99, 84.49]; Brent (91.5, 92.0]; gold (3590, 3600]; silver (41.5, 41.75]**. Rule text of the WTI rung (read through `get_market`): "daily settlement price for WTI crude oil (February 2027 contract)"; no clock is given, so the 19:30Z settle assumption remains unverified from rules (the gap table in section 4 is consistent with it on both days, which is not proof). Copper and natgas 12-22 were not fetched (excluded from K1-K3; not in this note). Brent's 12-23 daily (settle 22:00Z) and WTI's 12-23 (19:30Z) are not settled at the time of writing and are not used.

### Every decision cell (WIDE, h = 8 and 4; from output section 8a)
| date | series | h | frame (UTC) | K1 - K2 | SIG | in? | quotable | net/contract |
|---|---|---|---|---|---|---|---|---|
| 12-22 | WTI | 8 | 11:05 | 80.99 - 83.99 | **1.50** | **out** | yes (ask cost 0.830, fees 1.1c) | **-84.1c** |
| 12-22 | WTI | 4 | 15:13 | 82.99 - 85.49 | **1.51** | in | yes | +18.7c |
| 12-22 | Brent | 8 | 13:40 | 90 - 93 | **1.43** | in | yes | +20.6c |
| 12-22 | Brent | 4 | 17:46 | 90.5 - 92 | 0.77 (<= 1/1.2: long-vol cell) | in | yes | short +15.0c (not a signal cell); long -21.3c |
| 12-22 | gold | 8 | 13:40 | 3550 - 3620 | **1.41** | in | yes | +22.5c |
| 12-22 | gold | 4 | 17:46 | 3570 - 3610 | 1.01 | in | yes | +17.8c (not a signal cell) |
| 12-22 | silver | 8 | 13:40 | 40.25 - 41.75 | **1.49** | in | yes | +23.5c |
| 12-22 | silver | 4 | 17:46 | - | - | - | no LOO fit | - |

Signal cells (SIG >= 1.20) in bold: 5 cells, 4 ladder-days. Control (every quotable cell, no signal filter, pre-declared in the script): 7 cells / 4 ladder-days, cell mean +4.9c, ladder-day mean +7.2c, 6 wins. Long-vol side at SIG <= 1/1.20: 1 cell (Brent 4h), -21.3c. 12-21 for comparison: control 6 cells / 4 ladder-days, +18.7c cell mean, 6 wins.

### Standard error, plainly
K1 on 12-22: n = **4 ladder-days on 1 date** (WTI and Brent co-move; gold and silver co-move: about 2 effective series). Empirical sd of the four ladder-day means 27.5c, naive SE 13.7c; with 2 effective series it is about 19c; the idea's planning sd of 0.36 per series-day gives about 25c on one date. The idea's evaluation (about 32 effective observations, SE about 6c) needs >= 12 dates. **One date cannot pass or fail K1-K4.**

### Design-sample reproduction (check that the interim script is the same test)
With the extended inputs the script reproduces the idea's design-sample figures exactly: K1 +18.3c / 4 cells / 3 ladder-days; K2 2.24 and 1.75, 6 of 6; K3 quotable 6 of 12; 16 break-even values in section 4 equal the replica used for 8d (asserted).

### Interpretation caution (no new rule)
Per-ladder-day, the premium reading is weaker than on 12-21 (K2 3-6h 1.69 vs 2.31; 6-12h 1.06 vs 1.67) and WTI's 6-12h ratio is 0.75, i.e. realised vol exceeded implied in that window (the jump). That is a description of one extra day, not a signal about the rule. Nothing was re-tuned: threshold grid, rule (WIDE) and frames are the pre-declared ones; the other grid lines (NARROW, SIG 1.0/1.1/1.3, h = 2/1) that the original script prints in sections 4-5 are in the `.out.txt` but are **not** used or discussed here.

## 3. LADDERFAIR-106 scorecard, extended to every settled crude ladder-day (output section 9)

Subjects: WTI and Brent, settle 12-21 and 12-22 (4 ladder-days; WTI/Brent on 12-23 not settled). Frames: latest at or before settle-h and within 1 h of it (the 106 frame rule; h = 8, 4, 2; tau 8.2-8.5 / 4.2-4.4 / 2.2-2.3 h). Ladder mid = (yb+ya)/2 for rungs with both sides quoted and spread <= 5c. Perp-implied digital: zero-drift lognormal at the same V7 as 108 (`v7_asof`, trailing 7 days of consecutive-hour candle closes) at the frame's perp ref/cs. Outcome from the settled interval. **Cross-check:** the 12-21 h = 4 and h = 2 rows equal ladderfair106_scorecard.out.txt "all" rows exactly (WTI 9 rungs 0.0392/0.0257, 6 rungs 0.0928/0.1428; Brent 6 rungs 0.1323/0.0443, 4 rungs 0.0554/0.0939).

Overall Brier (lower is better; D = ladder - perp, positive = perp better):
| horizon | rungs | ladder-days | Brier ladder mid | Brier perp V7 | D | ladder-days where perp better |
|---|---|---|---|---|---|---|
| h = 8 | 44 | 4 | 0.1008 | 0.1083 | **-0.0075** | 3 of 4 |
| h = 4 | 35 | 4 | 0.0652 | 0.0306 | +0.0346 | 4 of 4 |
| h = 2 | 22 | 4 | 0.0784 | 0.0784 | +0.0001 | 2 of 4 |
| pooled 8/4/2 | 101 | 4 | 0.0836 | 0.0749 | +0.0087 | 2 of 4 |

(At h = 8 the pooled perp Brier is worse although it is better on 3 of 4 ladder-days: the whole difference is WTI 12-22 at 11:05Z, the pre-jump frame, ladder 0.2007 vs perp 0.2470.)

Calibration by ladder-mid bucket, horizons 8/4/2 pooled (rungs; ladder-days contributing; (ladder-day, horizon) clusters):
| mid bucket | rungs | ladder-days | clusters | mean mid | mean perp | YES rate | Brier ladder | Brier perp | D | ladder-days perp better |
|---|---|---|---|---|---|---|---|---|---|---|
| 0-0.15 | 28 | 4 | 12 | 0.062 | 0.108 | 0.036 (1 YES) | 0.0334 | 0.0696 | **-0.0362 (ladder better)** | 1 of 4 |
| 0.15-0.35 | 11 | 4 | 10 | 0.245 | 0.376 | 0.455 (5) | 0.2964 | 0.2281 | +0.0683 | 2 of 4 |
| 0.35-0.65 | 14 | 4 | 11 | 0.493 | 0.566 | 0.857 (12) | 0.2330 | 0.1893 | +0.0438 | 2 of 4 |
| 0.65-0.85 | 12 | 4 | 9 | 0.749 | 0.850 | 1.000 (12) | 0.0677 | 0.0362 | +0.0316 | 3 of 4 |
| 0.85-1 | 36 | 4 | 12 | 0.943 | 0.989 | 1.000 (36) | 0.0047 | 0.0005 | +0.0042 | 4 of 4 |

**Does the perp-implied digital beat the ladder mid on any bucket?** On the pooled sample: yes in the four buckets above 0.15, no in 0-0.15. By horizon (output 9c): h = 8: the perp is **worse** in 0-0.15 and 0.15-0.35 (0 of 4 ladder-days better in 0.15-0.35, D = -0.149) and better in the three upper buckets; h = 4: better in every bucket except 0-0.15 (4 of 4 ladder-days in 0.15-0.35 and 0.35-0.65); h = 2: mixed (n = 2-4 per bucket). By date (9d): same sign pattern on 12-21 and 12-22. **Counts behind each cell are in the tables above and in output 9b-9d; no cell has more than 4 ladder-days, and the three horizons of a ladder-day are nested.**

Calibration read: every YES rate in the body buckets is above the ladder mid (0.35-0.65: 12 of 14 rungs YES against a mean mid 0.49; 0.65-0.85: 12 of 12 against 0.75), and the wing bucket 0-0.15 was slightly over-priced (mean mid 0.062, YES 1 of 28). That is the favourite-longshot shape the idea's mechanism describes, and it is the same shape the design date showed (idea: mid 0.65-0.85 resolved YES 94%), now on 4 ladder-days. The perp digital being sharper than the ladder is the mirror of "ladder sd wider than V7": same evidence, counted once.

**Warning on co-moving rungs:** rungs of one ladder at one frame share one outcome (S* lands in one interval), so 101 rungs are 12 (ladder-day x horizon) clusters, which are 4 ladder-days, which are about 2 subjects (WTI and Brent both jumped +2% in the same half hour on 12-22 and both finished inside their bracket ranges on 12-21) on 2 dates. Rung counts overstate n; read the ladder-day columns.

## 4. Perp-to-settle gap, settled crude dailies (output section 10)

Perp ref/cs (2-min tape row with age <= 300 s; the 12-22 WTI settle-4h row is a 30-min snapshot, age 16 min, because the tape has a hole 12-22 04:20Z-17:48Z) against the settled interval; "ladder centre" = YES-mid 0.5 crossing (spread <= 10c, 106 method) at the latest frame at or before the time.

| date | series | interval (lo, hi] | settle-4h ref | settle-1h ref | settle-10min ref | ref minus interval midpoint at -10min | ladder centre at -10min frame; centre - same-frame ref |
|---|---|---|---|---|---|---|---|
| 12-21 | WTI (19:30Z) | (81.49, 81.99] | 81.87 inside | 81.35 (-0.14 below) | 81.37 (-0.12 below) | -0.37 | 81.509 inside; -0.011 |
| 12-22 | WTI (19:30Z) | (83.99, 84.49] | 84.16 inside | 84.31 inside | 84.09 inside | -0.15 | 84.035 inside; -0.055 |
| 12-21 | Brent (22:00Z) | (88.50, 89.00] | 88.69 inside | 89.23 (+0.23 above) | 89.38 (+0.38 above) | +0.63 | 88.750 inside; **-0.650** |
| 12-22 | Brent (22:00Z) | (91.50, 92.00] | 91.69 inside | 92.00 inside (at hi) | 92.10 (+0.10 above) | +0.35 | 91.357 (-0.143 below); **-0.693** |

(2 settle dates per series; crude co-moves, so this is 2 dates, not 4.) Brent: the ladder centre sat 0.54-0.71 below the same-frame perp ref in all 6 frames (about -0.6% to -0.8%), as the idea recorded for 12-21 (-0.80%), and the perp ref was above the settled interval at settle-1h/-10min on 12-21 (+0.23 / +0.38) and at -10min on 12-22 (+0.10); the ladder centre was inside the interval on 12-21 and 0.13-0.14 below it on 12-22. WTI: centre - ref within +/-0.11 in all 6 frames; ref minus interval midpoint at -10min was -0.37 and -0.15. The WTI interval contains the ref at settle-4h/-1h/-10min on 12-22 and at -4h on 12-21 only: 2 dates, so no stable "WTI offset" can be stated. The perp, a 1-hour-fresh ref, stayed within 0.38 of the interval ten minutes before the settle on all 4 ladder-days.

## 5. What this cannot show
- **n.** 1 evaluation date; 4 K-series ladder-days that are about 2 effective series; design date also 1. No SE on a date-level statistic exists with n = 1. K1's two aggregations (ladder-day +8.5c vs cell-pooled +0.3c) differ by more than the threshold distance, and one 84c cell drives it; remove or keep it and the sign relative to +1.0c changes.
- **Event days.** K4 has no observation. 12-23 (EIA print, settles later today) is the first possible one. The 12-22 crude jump was unscheduled and not a K4 type; whether the premium is a jump premium is exactly what a sample with jumps and EIA Wednesdays must answer, not this one.
- **Frame timing.** The 8h frames sit at different clock times per series (WTI 11:05Z before the jump; Brent/gold/silver 13:40Z after it). The cells are real quotes but the pre/post-jump split is a feature of this one day, not a rule.
- **Quotability is thin.** 4h frames lose LOO fits on Brent (12-21) and silver (both days): 3 of 16 K-series decision frames over both dates are unusable (12-21 Brent 4h, 12-21 silver 4h, 12-22 silver 4h); leg sizes (top of book) are not re-analysed here.
- **Not independent of the idea's own design.** 106 and 108 scorecards read the same days' ladders; the 106 Brier gaps and the 108 SIG signal are one observation counted twice. Calibration cells have <= 4 ladder-days; the V7 lognormal is not a tuned forecaster.
- **No look-ahead check beyond the construction:** decision frames, fits, V7 and strikes use only data at or before the frame; the realised ratio (K2) and ORA columns use the later path and are diagnostics, not inputs. The ladder `get_market` `result` values were fetched 2026-12-23 ~17:52Z, ~20 h after the settle.
- **Basis.** The WTI 19:30Z settle clock is still not verified from rule text; the perp-to-interval gaps (section 4) are 2 dates.

## 6. Script / data issues found (for the lead; none fixed in existing files)
1. **The committed `ladderfair-108-vrp-2026-12-22.py` no longer runs on today's `data/`:** it crashes at `TAPE_OK = all(TTS[p][0] ...)` with `IndexError: list index out of range` (live `perp_tape.json` is a rolling 24 h window now starting 12-22 17:48Z, so with its default ASOF no tape row passes the cut). Its committed `.out.txt` is therefore not reproducible on current data. The review note's "byte-identical" held only before the tape rolled.
2. **The pre-registered 2027-01-15 command (`--asof ... --ext ...`) will lose every WTI settle point** unless an archived tape for each day is provided: `rv_candle` takes the 19:30Z settle price (not on the hour) only from the 2-min tape and only if `TAPE_OK` (tape must reach back to 12-21 04:51Z). With the live 24 h tape alone `TAPE_OK` is false, `rv_candle` returns None for every WTI frame, and WTI silently drops out of K2 (25% of the K-series). `ladderfair106_scorecard.py --archive-tape` writes an archive but nobody runs it daily; its archive stops at 12-22 04:20Z. I saved the union as `ladderfair-108-interim-2026-12-23-tape-archive.json` (12-21 04:22Z to 12-23 17:46Z, six series, 1,496 rows each; hole 12-22 04:20Z-17:48Z in the source) and the interim script reads it; **a daily archive append is needed before 01-15** (the 12-22 19:30Z WTI row rolls out of the live tape around 12-23 19:30Z; it is now preserved in the file above, which should be committed). The 12-23 19:30Z row will roll out around 12-24 19:30Z.
3. **Missing hourly candle across the daily break** (WTI/Brent perps have no 23:00Z candle: 22:00 -> 00:00): frames with tau above about 19 h on the day before a settle include a 2-hour "return" in the candle path (hence `max single return interval 2.00 h` in section 1 of the new output vs 1.00 h originally) and count the closed break hour in tau. It affects only the 12-24 h bucket (not K2's 3-12 h, not the decision frames). Cosmetic, but the guard text "a gap > 1.1 h would mean a missing candle" now fires for a benign reason.
4. **Fee rounding differs between scripts:** 106's `fee_pc` rounds to a centicent; 108's `fee_lot` and `engine/fees.py` round up to the cent on the lot. Affects only the 106 bot / favourite-longshot net lines (not Brier); 108's number is the engine's.
5. **Stale headings** in the 108 script (sections 2-7 say "12-21 only / ONE settle date" and the headline hardcodes "1 settle date") once later dates are loaded; the numbers pool all settled events. The K-statistics are therefore not in the original script at all (it prints 6-series, all-horizon pools); the interim script's 8b-8e computes them per date and reproduces the idea's design-sample figures.
6. `ladderfair-108` section 4 control ("every cell") and the SIG grid are over h in {8,4,2,1}; K1 is defined on {8,4} only. They coincide on 12-21, not necessarily later, so the evaluation must use the {8,4} restriction (the interim script does).

## Runs (all of them)
- `python3 -I research/notes/ladderfair-108-vrp-2026-12-22.py` on today's data: **crashed** (issue 1).
- `python3 -I research/notes/ladderfair106_scorecard.py` (default 12-21): output identical to the committed `.out.txt` (used as the scorecard cross-check).
- `python3 -I research/notes/ladderfair-108-interim-2026-12-23.py`: 9 runs in all while developing (same logic) (formatting, the break-even replica assertion, the cross-check table, the 30-min jump read-out and the archive path were added between runs; no rule, threshold, frame or K definition changed and no number in 8b-8e changed between runs); final run identical on a second run and from `/`.
- Connector calls (public read-only `get_market` only): 11 (9 results above, 2 HTTP 404 on wrong spellings). No balance, positions, fills, orders, settlements, alerts or perps account tools were called. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, other desks' files or existing `research/` files was changed; nothing committed.
