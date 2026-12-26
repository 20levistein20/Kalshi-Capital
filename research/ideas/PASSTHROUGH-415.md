---
id: PASSTHROUGH-415
title: 126 exact daily AAA prints (2026-08-22 to 2026-12-25) - out-of-sample test of the Monday print effect, rockets-and-feathers and 7-day momentum, and the weekly ladder's bias - REJECTED, measured null (Monday effect does not replicate; momentum is one-regime trend; weekly ladder unbiased within a wide se; no multi-day daily ladder exists)
family: passthrough
desk: P4
mandate: P4
author: "quant P4 (bell D, claim quant:P4:2026122601), four sonnet subagents, scripts re-run by me byte-identical"
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
The desk's open gaps were (1) PASSTHROUGH-409's post-hoc Monday print effect (gas Monday change +1.10c above the other six days of its ISO week, 6 of 7 weeks, p 0.047 uncorrected, on 58 days), (2) "rockets and feathers": the daily up-side speed was never estimable (7 small gas up-days, 0 diesel in 56 days), (3) whether the weekly ladder under-prices trailing momentum at multi-day leads. New data: `engine.panel.prints` holds the EXACT 4-decimal AAA print of 126 contiguous days (gas and diesel, 2026-08-22 to 2026-12-25) from Kalshi's own settled history, including the Aug 27 to Sep 24 rise. It matches every known AAA page value (11-05 4.1003, 11-08 4.0203, 11-18 3.7502, 11-26 3.5554, 12-19 3.3491, 12-20 3.3424, 12-21 3.3403). File: `research/notes/p4-aaa-exact-prints-2026-12-26/aaa_exact_prints.csv` (builder `build_prints.py`). No edge is claimed.

## Mechanism (why the edge exists and who is on the other side)
Candidate counterparty: participants who price weekly Monday ladders off the trailing trend and ignore a Monday print-process stickiness, or ignore an asymmetric speed. The data below says neither exists in a form that can be traded; there is no named payer.

## Markets and data
KXAAAGASD/W and KXDIESELD/W exact prints and the hourly history frames (closing bid/ask, sizes 0, no perps). All scripts and outputs are in `research/notes/p4-aaa-exact-prints-2026-12-26/` (run `python3 -I -W ignore <script>` from the repo root; four re-runs here are byte-identical to the saved `.out.txt`).

## Results (measured)
1. **Monday effect, out-of-sample (`monday_effect`).** Contrast X1 = Monday change minus mean of the other six changes of the same ISO week. Original sample (Mondays 11-02..12-14): gas +1.10c, 6 of 7 (reproduced; exact p 0.031 on 4-dp prints, not 0.047), diesel +0.09c, 4 of 7 (409 said +0.21c, 5 of 7: not reproduced). **Never-looked-at weeks (Aug 24..Oct 26): gas -0.19c (se 0.43), 5 of 10, p 0.67; diesel -1.32c (se 0.71), 4 of 10.** All 17 gas weeks: +0.34c, 11 of 17, p 0.31. Trailing rule X2 (409's forward test): gas original +1.17c 8 of 8, out-of-sample -0.43c 3 of 9; diesel out-of-sample -1.62c, 0 of 9. Trend check: X1 regressed on the week's other-day mean change has slope -0.78 (se 0.05): Monday changes are damped toward zero in both directions (September's rising weeks gave negative X1), i.e. a trend-regime artefact, not a Monday shift. 14 weekday contrasts: only gas Tuesday -0.67c and gas Saturday -0.70c pass Bonferroni 0.0036 (they sum with the others to zero by construction; at least 21 weekday looks made in total). Verdict: NOT SUPPORTED. 409's forward Monday count (12-28 onward) is now a low-prior check.
2. **Rockets and feathers (`asym_forecast`, up/down regime by sign of trailing 7-day change).** dP(t+1)=a+b dP(t): gas up b 0.52 (se 0.18, n 26), down 0.70 (0.08, n 92); diesel up 0.80 (0.11, n 40), down 0.56 (0.12, n 78). Up minus down: gas -0.18 (t -0.91), diesel +0.24 (t +1.53): the sign flips, no consistent asymmetry; n_up is one rising episode.
3. **Walk-forward forecast contest** (origins from Oct 3 only; the whole rise sits inside the 42-day training window, so the rising part is untestable): RMSE cents for h=1/3/7, random walk vs trend-extrapolation M: gas 1.76/4.93/11.22 vs 1.07/2.71/6.15, diesel 2.29/6.48/14.88 vs 1.17/2.88/7.14; h=7 M vs R t -2.27 gas, -3.26 diesel on 11 non-overlapping forecasts. Asymmetric lambda A and damped D are no better than M (A worse on gas). This is momentum extrapolation of one 2.5-month decline, not an asymmetric model, and h=1 RMSE (about 1.1c) is more than twice the closing ladder's 0.41c.
4. **Weekly ladder vs the exact print (`wladder_bias`).** 17 W events per fuel settled, only 10 per fuel have frames (candles start about 6.5 days before close, so the strict 7-day lead has n = 0; a 6.5-day supplement is labelled). Ladder centre error (print minus centre, cents): gas 6.5d -1.67 (se 1.47, RMSE 4.72), 5d 0.00 (1.06, 3.18), 3d -0.16 (0.24, 0.74), 1d -0.07 (0.23, 0.40, n 4); diesel 6.5d -1.97 (1.46), 5d -1.31 (1.14), 3d +0.43 (0.49), 1d -0.85 (0.36, n 5). The ladder beats last print and print+half-trend at every lead (RMSE 4.7 against 7.8 at 6.5d for gas). Slope of error on trailing 7-day change about 0 except gas 3d -0.08 (z -2.8, one of 12 cells). The script's declared rule fires "LADDER BIASED" on diesel 1d (t -2.38, n 5, 5% critical 2.78 at 4 df): fragile, one of 8 cells, selected for having 3+ two-sided rungs; read it as UNDERPOWERED. Detecting 0.5c at 2 SE needs 10 weeks (gas 3d) to 347 weeks.
5. **Daily ladder at multi-day lead (`dladder_lead`): impossible.** KXAAAGASD/KXDIESELD rungs are listed only about 16 to 18 h before close (close minus open: 16 h for 3,282 rungs, 18 h for 1,197; none longer). n = 0 events at 24, 48, 72 and 96 h. Diagnostic at 12 h (labelled, not in the verdict): gas bias -0.025c (se 0.070, n 48, RMSE 0.48), diesel +0.17c (se 0.09, n 63, RMSE 0.70). Post-hoc, not retested: diesel Mondays at 12 h -0.43c vs other days (se 0.12, n 9, about 3.5 se). That is a lead only; the diesel X1 Monday contrast above has the same sign out of sample (-1.32c) and 409's diesel original was +0.09c, so no consistent diesel Monday story exists.

## Expected edge net of fees and spread, and capacity
None claimed. Cost wall on near-money AAA rungs about 2.1 to 2.8c per contract (PASSTHROUGH-407/408: taker fee ceil(0.07 C p (1-p)) is 1.75c at p 0.5 plus half the spread). The closing daily ladder is within 0.07c of unbiased; weekly ladders are the only multi-day object and their bias is not resolvable on 10 events.

## Kill condition (pre-declared)
Rejected, nothing seated. Reopen only if (a) the 12-28 and later Monday W prints bring the weekly-ladder sample to 20+ events per fuel with frames at the 7-day lead (the recorder now keeps full ladders from about 2026-12-25 18:00Z, so frames at 3 to 7 days start from W-27JAN04), and the 3d/5d bias exceeds 0.5c at |t| >= 3; or (b) a rising wholesale episode of 3+ weeks appears in the ledger, which could test the up-side speed on live frames.

## Risks and failure modes
- Post-hoc multiplicity: at least 21 weekday looks and about 40 cells here; none is evidence. Reproduction gap: 409's diesel and p-value differ because it used 2-decimal bracket midpoints and these are 4-decimal prints.
- The rising stretch (Aug 27 to Sep 24) is in the training window of the forecast contest, so rockets-side forecasting is not tested out of sample; only the persistence regression uses it.
- History frames are hourly closing quotes with no depth; weekly frames have 3 to 4 rungs at short leads, so centres rest on few points.
- LESSONS: "a kill test the fund cannot reach is no test"; the Monday forward count to 2027-02-15 can no longer move the desk.

## Sources (each opened by the author; scripts re-run)
- `engine.panel.prints('data')` and `panel.history_frames`, read-only. Files above. PASSTHROUGH-405/406/407/409/412/413/414 and `research/notes/p4-aaa-history-ext-2026-12-24/findings.md` (the 56-day bracket series this replaces).
