# P7 copper ladders (KXCOPPERD, KXCOPPERW) on Kalshi's own history: PIT / width / centre calibration, leave-one-out entries and the perp drift split (measurement note, 2026-12-25)

Desk P7 (industrials and fundamentals), quant researcher. **Measurement only**: paper fund, no bot built or seated, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/`, `pods/` touched, no Kalshi tool called, no git command run.
Pre-registration (written before any z, bias, centre gap, perp move or P&L was computed, unchanged since): `research/notes/p7-hist-pit-copper-2026-12-25.prereg.txt`.
Script: `research/notes/code/p7_hist_pit_copper.py`, a **declared fork** of `research/notes/code/p6_hist_pit.py` (desk P6, gold and silver; look-ahead guard, fee check against `engine.fees`, `loo_fair`, clustering, `cstats`/`halves`/`verdict` are theirs; changes listed in the script header and in section 8 below). Read-only, numpy + scipy, deterministic: three runs of the final script (two default, one with PYTHONHASHSEED=7) byte-identical (`cmp`), sha256 `e1a8162838d9d19612355f2c58a1fffd39f82dbae6e969e66c416f5f17f88569`.
Exact output: `research/notes/p7_hist_pit_copper.out.txt`. **Every number below is pasted from that output** (the tables are extracted by program from it, not retyped; the prose quotes cells of those tables). Exceptions are marked: `(P6 note)` for a figure cited from `research/notes/p6-hist-pit-2026-12-25.md`, `(P7 note)` for one cited from an earlier P7 note, and `(arithmetic)` for a sum or a ratio I computed from output numbers.

## 0. Summary

- **Verdict: nothing is a candidate; the correct verdict is `unproven` (and `no edge` where the cell has enough clusters and |t| < 1).** 0 of 72 confirmatory cells reach the bar (3 rows x 4 horizons x 6 statistics; fund bar t >= 3.34, Bonferroni bar for 72 cells 3.39, 3.39 applied). The census is 0 candidate / 39 unproven / 33 no edge (arithmetic from the census table). Unlike the gold/silver study, this sample is big enough to try: **37 daily and 10 weekly copper closes have quotes** (the engine's backfill has since extended the candle files: the first history frame is 2026-10-09 22:00Z and the first scored close 2026-10-15; the brief expected about 29 + 8), so DAILY and ALL have 36 to 47 clusters at every horizon. Among cells with >= 30 clusters the largest |t| is **1.89** (S1 mean z, ALL, 24 h, 46 clusters); among cells with >= 10 clusters it is 2.38 (S6, DAILY, 2 h, 14 clusters). The cells whose |t| is above 3.39 (S4/S5 WEEKLY 2 h t -82.83 on 2 clusters, S4/S5 WEEKLY 4 h t -3.62 on 3, S6 WEEKLY 4 h t +4.24 on 3 and 24 h t +3.90 on 4) have **2 to 4 clusters** and carry no information.
- **Three numbers that matter.**
  1. **Centre: the ladder is centred on the print to within what 36 days can show at 2, 4 and 8 h, and is higher than the print at 24 h.** DAILY mean z -0.17 / -0.04 / -0.03 / -0.41 at 2 / 4 / 8 / 24 h (t -0.98 / -0.25 / -0.15 / -1.86, 36 / 37 / 37 / 36 clusters). z < 0 means the print finished below the ladder centre. The 24 h figure is the only one that leans (centre above the print by +61.2 bp, t +1.89, both halves the same sign: z -0.40 and -0.43); it does not clear 3.39.
  2. **Width: the lognormal is about the right width at 2 to 8 h and too narrow at 24 h.** DAILY std z 1.03 [0.84, 1.35] / 1.00 [0.81, 1.30] / 1.03 [0.84, 1.34] / **1.34 [1.08, 1.74]**; the central 90% band covers 0.94 / 0.95 / 0.95 / **0.75** (nominal 0.90). The pre-registered width test (S2: mean z^2 against 1, over day clusters) is +0.17 / -0.08 / +0.06 / **+1.55** (unproven at 24 h; the std z interval above is chi-square on independent events and is descriptive). This is not what P6 found for gold and silver at 2 to 4 h (std z 1.26 and 1.31, `P6 note`): copper's short-horizon width is right.
  3. **Leave-one-out entries: no taker edge at 5c, and the perp explains the centre error.** LOO-S at 5c, DAILY: 56 entries on 28 clusters at 2 h net **+0.34c per contract (t +0.07)**, 12 entries on 10 clusters at 4 h -5.45c (t -0.66), 9 entries on 7 clusters at 8 h +7.01c (t +0.48), 0 entries at 24 h. At the 1c and 3c margins the DAILY means are +1.41 / -0.57 / +1.15 / +14.13c and -1.31 / -2.56 / +3.39 / +36.35c (t at most +1.27, on 3 clusters at 24 h; the 3c 24 h cell has 1 entry). On the perp: print-minus-ladder-centre moves with the perp's own move over the same window (OLS slope of e on M, DAILY: +0.937, +0.688, +1.467, +1.103 at 2 / 4 / 8 / 24 h, r +0.81 / +0.81 / +0.81 / +0.98, 14 / 14 / 13 / 10 clusters), so most of the centre error is news after the quote, not a mispricing; what is left after removing the perp's move (S6) is DAILY -13.5 / -16.8 / +32.6 / -13.1 bp (t -2.38 / -1.71 / +1.03 / -1.03) and the sign-stable piece of it is the print sitting about 9 bp (0.5c) below the perp's candle close (B, DAILY -9.0 bp, t -2.14), a perp-vs-print basis, not a ladder offset (O, the ladder against the perp at the frame, is -4.5 bp, t -0.75, at 2 h).
- **Half-session closes** (history: the 2026-11-26 daily 19:30Z and the 2026-11-27 weekly 19:45Z; recorded: the 2026-12-24 18:45Z daily and weekly): **no inference is possible (2 clusters in the history, 1 more in sample B).** The two history events have small z^2 at 2 to 4 h (0.07 and 0.08 at 2 h; 0.51 and 0.24 at 4 h) against full-session means of 1.06 and 0.94, and ladder sd about twice the full-session sd (0.00556 and 0.00567 at 2 h against a daily median 0.00273); at 8 h and 24 h the pair is mixed (z^2 0.04 and 1.00; 0.20 and 2.71). The third half-session close (12-24, sample B) does not show the wide sd (0.00353 at 2 h) and has z -0.48 / -0.48 / +0.02 / +0.59. A pattern in 2 events is a coincidence until a third and fourth agree.
- **Is any lead worth a recorded-frame test?** One, at no cost, as a monitor and not as a seat: **the 24 h daily ladder** (mean z -0.41, std z 1.34, 90% coverage 0.75, centre above the print by $0.0358/lb, section 2b). It is below the bar on every statistic (S1 t -1.86, S2 t +1.55) and I picked it after looking at the table, so it is a hypothesis from this sample, not a result. A confirmation sample needs about 30 more independent daily closes, i.e. about 8 weeks of Mon-Thu closes (arithmetic, 4 closes a week), and at 24 h the recorded copper ladders have 4 to 7 filtered rungs and no PIT fit on 2 of the 5 recorded events (sample B table), so the test is slow and thin. The half-session width is a second hypothesis with n = 2 + 1 and I do not propose a test for it. The WEEKLY 2 h scorer bias (+7.4c, t +2.26, p 0.050, 10 clusters, both halves positive: +6.4 and +8.5) has the same sign as P6's gold weekly cell at 2 h (+11.8c, t +2.76, `P6 note`); it is a spacing-scaled centre statistic on 3 to 4 rungs (median two-sided rungs 4, strike step 3.00c), only 3 of 10 weekly events have a PIT fit at 2 h. I did not pool the two metals (not pre-registered).
- **Recommendation: a copper ladder bot is NOT justified by this evidence (no).** The ladder is calibrated in centre and width at 2 to 8 h on 36 to 37 clusters, its own leave-one-out shape disagrees with itself by 5c net of fee on only 56, 12, 9 and 0 held-out rungs at 2, 4, 8 and 24 h (DAILY) and the 2 h entries, the only ones with enough clusters, earn +0.34c (not distinguishable from 0), and the one place the ladder leans (24 h, centre and width) is unproven and has no entry test (LOO has 0 entries at 5c there; a tails or wings entry was not tested). A seat built on the perp move is a directional copper view over 2 to 24 h, which this study neither tests nor supports. Even a nonzero LOO P&L would still have to survive depth, which the candle history does not have.
- **What would change it:** (a) about 30 more independent daily closes on recorded frames, which have fresh quotes, depth and perps (`panel.frames`; the pre-registration carries over); (b) a 24 h daily mean z near -0.4 and std z near 1.3 reproducing there (a statistic of about 0.56 cluster-standard-deviations is what t >= 3.39 needs at 37 clusters, arithmetic from the pre-registration; the observed 24 h mean z of -0.41 is below that); (c) the 30 daily + 7 weekly events with prints but no quotes (closes 2026-08-24 to 2026-10-14) gaining candles, which would raise DAILY from 37 to 67 clusters without a code change; (d) depth for any entry claim; (e) the perp history (starts 2026-11-25) growing, which is the only way S6 can reach 30 clusters (it has 10 to 17 today).

## 1. Data, clocks and what was done

Inputs: `panel.history_markets` (KXCOPPERD 67 events, KXCOPPERW 17), `panel.prints` (a print for all of them, source `history`), `panel.history_frames` (1687 hourly frames, first 2026-10-09 22:00Z, last 2026-12-19 04:00Z; copper ladders only), `data/cache/perp_candles.json` key `KXCOPPERPERP` (504 hourly candles, 2026-11-25 01:00Z to 2026-12-24 19:00Z; unit USD/lb: perp candle close at the frame divided by the fitted ladder centre has median 1.0005, min 0.9906, max 1.0419, so the perp and the strikes share the unit), and for sample B `panel.frames(start=2026-12-19 00:00Z)` with `panel.outcomes`. Frame for horizon h = the last frame with ts <= close - 3600 h (skipped if more than 90 min beyond h; none were skipped). Cluster = UTC date of the close in every row (a daily and weekly that share a close are one cluster: none do in the history, one does in sample B).

**Caveats that apply to every history number:** (i) `yb`/`ya` are the CLOSING best bid and ask of the hour, one quote an hour, so a mid can be an hour old (20.5% of two-sided rung records repeat the previous hour's quote); (ii) sizes are 0: depth is unknown, so a taker fill at the touch is an **assumption** and the LOO P&L is what a fill at the quoted touch would have earned, not what a fill would have; (iii) no perps in those frames: the perp is the separate hourly candle file, its price type (last trade, mark or mid) is not stated in the file and the perp has closed hours; (iv) 20.6% of rung records are one-sided; (v) the lognormal is a two-parameter shape fitted to a median of 6, 9, 15 and 13 filtered mids at 2, 4, 8 and 24 h (daily), so z contains the fit's own error; (vi) 37 days is one regime (October to December 2026), autocorrelated in vol, one daily close per cluster; the lag-1 autocorrelation of the cluster z is negative (-0.18, -0.13, -0.22, -0.19 for DAILY), so serial correlation is not inflating the t's; (vii) the sample was not split by weekday or by the data release calendar (not pre-registered).

**One copper-specific modelling choice, declared in the pre-registration:** the settle is a 2-dp value and a rung is YES iff the print is strictly above K, i.e. S >= K + 0.005 (P7's established rule). The primary PIT fit therefore uses K_eff = K + 0.005. The data support the strict rule through ties: a print equal to a strike occurs on **34 rung records (32 daily, 2 weekly) and all 34 resolved NO** (0 resolved YES); if the settle were an unrounded value compared with K, about half of such ties would be YES (my reasoning, not an output number). The shift is not cosmetic: **the sign of the mean z at short horizons depends on it** (DAILY mean z at 2 h is -0.17 with K_eff and +0.14 with raw K; at 4 h -0.04 and +0.16, both |t| < 1.2; table 1a). The LOO uses the scorer's raw-K `loo_fair` verbatim (the shift is absorbed by the fitted centre).

### 1a. Data hygiene

| series | events in history | with print | with >= 1 frame | rungs/event min-median-max | median strike step (cents) | print vs rung result: disagree (print > K) / ties (print == K) / ties resolved YES | rungs without res | events whose rungs disagree on print or close | first close | last close (events with frames) |
|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 67 | 67 | 37 | 40-50-60 | 2.00 | 0 / 32 / 0 | 0 | 0 | 2026-10-15 | 2026-12-17 |
| KXCOPPERW | 17 | 17 | 10 | 40-40-50 | 3.00 | 0 / 2 / 0 | 0 | 0 | 2026-10-16 | 2026-12-18 |

- Print vs rung result: **0 disagreements** on every rung of the 84 events (res = 1 iff print > K strictly). No rung lacks a result; no event's rungs disagree on print or close; 0 duplicate market records inside a frame, 0 frames off the hour, 0 crossed quotes, 0 frames stamped after an event's close.
- Rung counts per event: daily 40-50-60 (median strike step 2.00c), weekly 40-40-50 (3.00c); 37 + 10 events with frames, first close 2026-10-15, last close 2026-12-18; the other 30 daily and 7 weekly events (closes 2026-08-24 to 2026-10-14) have prints and results but no frames and cannot be scored.
- **Shared closes: 0 in the history**: the dailies are Mon-Thu closes, the weeklies Fri (0 dates carry both a daily and a weekly). In sample B the 12-24 daily and weekly share one close and are one cluster. The two series therefore never double-count in the history; ALL is DAILY plus WEEKLY.
- One-sided rung records: 12424 of 60431 (20.6%); staleness: 8721 of 42614 (20.5%) two-sided records repeat the previous hour. Mid-monotonicity violations in the chosen frames: 7 of 213 adjacent pairs at 2 h (6 events), 11 of 312 at 4 h, 10 of 526 at 8 h, 3 of 458 at 24 h (daily), so the fitted shape is a smoothed ladder.
- Half-session closes with frames: KXCOPPERD-26NOV2614 (2026-11-26 19:30Z) and KXCOPPERW-26NOV2714 (2026-11-27 19:45Z). Weekday of the close (events with frames): KXCOPPERD Mon 9, Tue 9, Wed 9, Thu 10; KXCOPPERW Fri 10.
- No PIT fit sat at a bound (0 at every row and horizon), and the four-start fit never beat the single 0.003 start (0 at every row and horizon).
- Weekly ladders near the close are thin: at 2 h the weekly frame has a median of 4 two-sided rungs and only 3 of 10 weekly events have the 5 filtered rungs the fit needs (9 of 10 at 4 h); the weekly rows at 2 and 4 h are 3 and 9 clusters.
- Sample B: 282 recorded frames read; 5 events with a print (D21, D22, D23, D24, W24; 4 clusters), D28 and W31 dropped for no print; 69 rungs, 0 without a result, 0 print/result disagreements, 2 ties; 1 date with both series; 0 events also in the history.

| series | h | events | frame none | frame > 90 min away | frame used | mean frame age beyond h (min) | two-sided rungs med [min,max] | filtered rungs med [min,max] | >= 5 filtered | >= 5 two-sided | monotonicity violations / adjacent pairs (events with >= 1) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2 | 37 | 0 | 0 | 37 | 1 | 6 [5,14] | 6 [4,14] | 36 | 37 | 7 / 213 (6) |
| KXCOPPERD | 4 | 37 | 0 | 0 | 37 | 1 | 9 [6,17] | 9 [6,17] | 37 | 37 | 11 / 312 (9) |
| KXCOPPERD | 8 | 37 | 0 | 0 | 37 | 1 | 15 [8,22] | 15 [6,22] | 37 | 37 | 10 / 526 (7) |
| KXCOPPERD | 24 | 37 | 0 | 0 | 37 | 1 | 13 [7,27] | 13 [1,27] | 36 | 37 | 3 / 458 (3) |
| KXCOPPERW | 2 | 10 | 0 | 0 | 10 | 4 | 4 [3,6] | 4 [3,6] | 3 | 3 | 1 / 32 (1) |
| KXCOPPERW | 4 | 10 | 0 | 0 | 10 | 4 | 6 [4,11] | 6 [4,11] | 9 | 9 | 1 / 54 (1) |
| KXCOPPERW | 8 | 10 | 0 | 0 | 10 | 4 | 9 [8,13] | 9 [8,13] | 10 | 10 | 0 / 91 (0) |
| KXCOPPERW | 24 | 10 | 0 | 0 | 10 | 4 | 13 [9,19] | 13 [9,19] | 10 | 10 | 2 / 125 (1) |

| series | h | PIT fits (K_eff) | at a bound (excluded) | where | 4-start beat the 0.003 start | median implied sd (log, to close) | median implied annualised vol |
|---|---|---|---|---|---|---|---|
| KXCOPPERD | 2 | 36 | 0 | - | 0 | 0.00273 | 0.180 |
| KXCOPPERD | 4 | 37 | 0 | - | 0 | 0.00442 | 0.207 |
| KXCOPPERD | 8 | 37 | 0 | - | 0 | 0.00884 | 0.292 |
| KXCOPPERD | 24 | 36 | 0 | - | 0 | 0.01485 | 0.284 |
| KXCOPPERW | 2 | 3 | 0 | - | 0 | 0.00282 | 0.187 |
| KXCOPPERW | 4 | 9 | 0 | - | 0 | 0.00395 | 0.185 |
| KXCOPPERW | 8 | 10 | 0 | - | 0 | 0.00804 | 0.266 |
| KXCOPPERW | 24 | 10 | 0 | - | 0 | 0.01581 | 0.302 |

## 2. PIT: width and centre of the ladder-implied lognormal (S1 mean z, S2 width)

z = (ln print - ln L)/sd on the K_eff fit; z > 0 means the print is above the ladder centre; std z = 1 means the width is right, > 1 too narrow (tails underpriced). t over day clusters. S2 is the cluster mean of z^2 - 1 against 0 (crude: z^2 is heavy tailed). The implied annualised vol of the daily fits is 0.180 / 0.207 / 0.292 / 0.284 at 2 / 4 / 8 / 24 h (median, hygiene table): it falls toward the close, as the earlier P7 note found on 5 recorded closes (0.272 at 6-12 h, 0.227 at 3-6 h, 0.177 at 1.5-3 h, `P7 note`).

| row | h | events | clusters | mean z | t | p | verdict S1 | std z [95% CI, chi-square, independent events] | mean z^2 | S2 t (z^2 vs 1) | verdict S2 | cov 68% | cov 90% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 36 | 36 | -0.17 | -0.98 | 0.336 | no edge | 1.03 [0.84, 1.35] | 1.07 | +0.17 | no edge | 0.72 | 0.94 |
| DAILY | 4 | 37 | 37 | -0.04 | -0.25 | 0.805 | no edge | 1.00 [0.81, 1.30] | 0.98 | -0.08 | no edge | 0.73 | 0.95 |
| DAILY | 8 | 37 | 37 | -0.03 | -0.15 | 0.881 | no edge | 1.03 [0.84, 1.34] | 1.03 | +0.06 | no edge | 0.76 | 0.95 |
| DAILY | 24 | 36 | 36 | -0.41 | -1.86 | 0.071 | unproven | 1.34 [1.08, 1.74] | 1.91 | +1.55 | unproven | 0.58 | 0.75 |
| WEEKLY | 2 | 3 | 3 | +0.34 | +0.93 | 0.451 | unproven | 0.64 [0.33, 4.04] | 0.39 | -1.90 | unproven | 0.67 | 1.00 |
| WEEKLY | 4 | 9 | 9 | +0.13 | +0.47 | 0.649 | unproven | 0.84 [0.57, 1.61] | 0.64 | -1.76 | unproven | 0.78 | 1.00 |
| WEEKLY | 8 | 10 | 10 | -0.50 | -1.38 | 0.200 | unproven | 1.14 [0.78, 2.07] | 1.41 | +0.72 | no edge | 0.50 | 0.90 |
| WEEKLY | 24 | 10 | 10 | -0.16 | -0.46 | 0.659 | no edge | 1.14 [0.78, 2.08] | 1.19 | +0.47 | no edge | 0.50 | 0.80 |
| ALL | 2 | 39 | 39 | -0.13 | -0.79 | 0.432 | no edge | 1.01 [0.83, 1.30] | 1.01 | +0.04 | no edge | 0.72 | 0.95 |
| ALL | 4 | 46 | 46 | -0.01 | -0.05 | 0.961 | no edge | 0.97 [0.80, 1.22] | 0.91 | -0.38 | no edge | 0.74 | 0.96 |
| ALL | 8 | 47 | 47 | -0.13 | -0.82 | 0.419 | no edge | 1.06 [0.88, 1.33] | 1.11 | +0.27 | no edge | 0.70 | 0.94 |
| ALL | 24 | 46 | 46 | -0.36 | -1.89 | 0.065 | unproven | 1.29 [1.07, 1.62] | 1.75 | +1.61 | unproven | 0.57 | 0.76 |

### 2a. Sensitivity to the rounding convention (descriptive): the same fit on raw K

| row | h | events | mean z (raw K) | t | std z (raw K) | mean z (K_eff, primary) | std z (K_eff, primary) |
|---|---|---|---|---|---|---|---|
| DAILY | 2 | 36 | +0.14 | +0.84 | 1.02 | -0.17 | 1.03 |
| DAILY | 4 | 37 | +0.16 | +0.96 | 1.00 | -0.04 | 1.00 |
| DAILY | 8 | 37 | +0.06 | +0.38 | 1.03 | -0.03 | 1.03 |
| DAILY | 24 | 36 | -0.36 | -1.60 | 1.33 | -0.41 | 1.34 |
| WEEKLY | 2 | 3 | +0.60 | +1.55 | 0.67 | +0.34 | 0.64 |
| WEEKLY | 4 | 9 | +0.32 | +1.15 | 0.83 | +0.13 | 0.84 |
| WEEKLY | 8 | 10 | -0.40 | -1.11 | 1.13 | -0.50 | 1.14 |
| WEEKLY | 24 | 10 | -0.11 | -0.30 | 1.13 | -0.16 | 1.14 |
| ALL | 2 | 39 | +0.18 | +1.11 | 1.00 | -0.13 | 1.01 |
| ALL | 4 | 46 | +0.19 | +1.34 | 0.96 | -0.01 | 0.97 |
| ALL | 8 | 47 | -0.03 | -0.22 | 1.06 | -0.13 | 1.06 |
| ALL | 24 | 46 | -0.30 | -1.59 | 1.29 | -0.36 | 1.29 |

### 2b. Signed centre gap L - print (dollars per lb and basis points of the print), split halves, lag-1 autocorrelation

First half = the first floor(n/2) clusters by close date, second half the rest.

| row | h | clusters | mean gap $ (t) | sd $ | mean gap bp of print (t) | z first half (n) | z second half (n) | gap bp first half | gap bp second half | lag-1 autocorrelation of cluster z |
|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 36 | +0.0014 (+0.46) | 0.0185 | +2.7 (+0.52) | -0.06 (18) | -0.28 (18) | +0.3 | +5.2 | -0.18 |
| DAILY | 4 | 37 | +0.0006 (+0.15) | 0.0262 | +0.8 (+0.11) | -0.16 (18) | +0.08 (19) | +5.2 | -3.4 | -0.13 |
| DAILY | 8 | 37 | -0.0037 (-0.30) | 0.0755 | -6.4 (-0.30) | -0.05 (18) | -0.00 (19) | +7.1 | -19.2 | -0.22 |
| DAILY | 24 | 36 | +0.0358 (+1.89) | 0.1135 | +61.2 (+1.89) | -0.40 (18) | -0.43 (18) | +53.4 | +68.9 | -0.19 |
| WEEKLY | 2 | 3 | -0.0069 (-1.13) | 0.0106 | -12.6 (-1.21) | -0.27 (1) | +0.65 (2) | +7.0 | -22.4 | - |
| WEEKLY | 4 | 9 | -0.0047 (-0.64) | 0.0220 | -8.7 (-0.70) | +0.15 (4) | +0.12 (5) | -5.7 | -11.1 | +0.25 |
| WEEKLY | 8 | 10 | +0.0238 (+1.31) | 0.0575 | +39.2 (+1.26) | -0.79 (5) | -0.20 (5) | +54.0 | +24.3 | +0.03 |
| WEEKLY | 24 | 10 | +0.0098 (+0.31) | 0.0991 | +16.6 (+0.31) | -0.32 (5) | -0.00 (5) | +31.8 | +1.4 | -0.34 |
| ALL | 2 | 39 | +0.0008 (+0.27) | 0.0180 | +1.6 (+0.32) | -0.07 (19) | -0.19 (20) | +0.6 | +2.4 | -0.15 |
| ALL | 4 | 46 | -0.0004 (-0.11) | 0.0253 | -1.1 (-0.17) | -0.16 (23) | +0.15 (23) | +5.5 | -7.7 | -0.06 |
| ALL | 8 | 47 | +0.0021 (+0.20) | 0.0724 | +3.3 (+0.18) | -0.21 (23) | -0.04 (24) | +17.3 | -10.1 | -0.04 |
| ALL | 24 | 46 | +0.0302 (+1.86) | 0.1100 | +51.5 (+1.86) | -0.38 (23) | -0.34 (23) | +48.7 | +54.2 | -0.08 |

Reading. DAILY at 2, 4 and 8 h: mean z within 0.17 of 0 (t -0.98, -0.25, -0.15), std z 1.03, 1.00, 1.03, coverage 0.72 / 0.73 / 0.76 at 68% and 0.94 / 0.95 / 0.95 at 90%: **nothing to trade, nothing to correct**. DAILY at 24 h: mean z -0.41 (t -1.86, p 0.071), std z 1.34 [1.08, 1.74], coverage 0.58 and 0.75, S2 +1.55: the ladder's centre sits +$0.0358/lb (+61.2 bp, t +1.89) above the print and its tails are too thin, in both halves (z -0.40 and -0.43). Whether this is real or a 24 h frame artifact is not decided by this sample: at 24 h the daily ladders have a median of 13 filtered rungs but the lowest has 1 (events with fewer than 5 have no fit), and 9 of the 37 daily closes are Mondays, whose 24 h frame falls on Sunday evening (weekday line in the hygiene section; that this matters is my hypothesis, not tested). WEEKLY rows have 3 to 10 clusters and are `unproven`.

## 3. S3: the scorer's calibration bias (the +14c of the 9-event note)

Mean over two-sided rungs (>= 3) of (res - mid), cents, mean over clusters. It is approximately (print - L)/strike step, a spacing-scaled centre gap, so it tests the same thing as mean z. The strike step is 2.00c (daily) and 3.00c (weekly).

| row | h | events | clusters | mean bias c | sd | t | p | first half (n) | second half (n) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 37 | 37 | -1.6 | 14.6 | -0.66 | 0.516 | -1.6 (18) | -1.6 (19) | no edge |
| DAILY | 4 | 37 | 37 | -0.5 | 14.6 | -0.21 | 0.833 | -2.4 (18) | +1.2 (19) | no edge |
| DAILY | 8 | 37 | 37 | +0.4 | 16.1 | +0.15 | 0.883 | +0.4 (18) | +0.4 (19) | no edge |
| DAILY | 24 | 37 | 37 | -5.3 | 28.1 | -1.14 | 0.262 | -4.8 (18) | -5.7 (19) | unproven |
| WEEKLY | 2 | 10 | 10 | +7.4 | 10.4 | +2.26 | 0.050 | +6.4 (5) | +8.5 (5) | unproven |
| WEEKLY | 4 | 10 | 10 | +5.5 | 12.4 | +1.41 | 0.192 | -0.6 (5) | +11.6 (5) | unproven |
| WEEKLY | 8 | 10 | 10 | -5.9 | 17.7 | -1.06 | 0.316 | -11.1 (5) | -0.8 (5) | unproven |
| WEEKLY | 24 | 10 | 10 | -0.1 | 24.3 | -0.02 | 0.988 | -1.7 (5) | +1.5 (5) | no edge |
| ALL | 2 | 47 | 47 | +0.3 | 14.2 | +0.17 | 0.869 | +0.2 (23) | +0.5 (24) | no edge |
| ALL | 4 | 47 | 47 | +0.8 | 14.3 | +0.37 | 0.712 | -2.0 (23) | +3.4 (24) | no edge |
| ALL | 8 | 47 | 47 | -1.0 | 16.5 | -0.40 | 0.693 | -2.1 (23) | +0.2 (24) | no edge |
| ALL | 24 | 47 | 47 | -4.2 | 27.2 | -1.05 | 0.298 | -4.1 (23) | -4.2 (24) | unproven |

DAILY at 2 h is **-1.6c (t -0.66)**; the 9-event +14c did not reproduce on copper either (and it was not copper's number: it was gold and silver, `P6 note`). WEEKLY at 2 h is +7.4c (t +2.26, p 0.050, halves +6.4 and +8.5) on 10 clusters: see the summary for why it is not a lead.

## 4. S4 and S5: leave-one-out ladder entries on the history frames

The ladder's own shape fitted to the other rungs scoring the held-out rung, taker at the quoted touch (assumed fill), net of the fee `ceil(7p(1-p)100)/100` cents (checked against `engine.fees` at all 99 prices: 0 differences), held to settlement; cluster P&L = mean over the cluster's entries. LOO-S = every two-sided rung; LOO-F = rungs with spread <= 0.10 and mid in [0.02, 0.98].

| row | h | eligible clusters | held-out rungs evaluated | entries at >= 1c | entries at 5c | NO share | clusters with entries | mean P&L c / contract | sd (clusters) | t | p | first half (n) | second half (n) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 37 | 250 | 133 | 56 | 0.36 | 28 | +0.34 | 26.3 | +0.07 | 0.945 | +2.03 (14) | -1.34 (14) | no edge |
| DAILY | 4 | 37 | 349 | 142 | 12 | 0.50 | 10 | -5.45 | 26.0 | -0.66 | 0.525 | -21.41 (5) | +10.51 (5) | no edge |
| DAILY | 8 | 37 | 563 | 111 | 9 | 0.67 | 7 | +7.01 | 38.4 | +0.48 | 0.646 | -12.44 (3) | +21.60 (4) | unproven |
| DAILY | 24 | 37 | 495 | 4 | 0 | - | 0 | - | - | - | - | - (0) | - (0) | unproven |
| WEEKLY | 2 | 3 | 17 | 9 | 4 | 0.50 | 2 | -22.36 | 0.4 | -82.83 | 0.008 | -22.63 (1) | -22.09 (1) | unproven |
| WEEKLY | 4 | 9 | 60 | 29 | 5 | 0.40 | 3 | -23.80 | 11.4 | -3.62 | 0.069 | -14.73 (1) | -28.34 (2) | unproven |
| WEEKLY | 8 | 10 | 101 | 40 | 4 | 0.50 | 2 | +5.78 | 17.3 | +0.47 | 0.719 | +18.01 (1) | -6.45 (1) | unproven |
| WEEKLY | 24 | 10 | 135 | 11 | 2 | 1.00 | 2 | +7.19 | 19.2 | +0.53 | 0.690 | +20.79 (1) | -6.40 (1) | unproven |
| ALL | 2 | 40 | 267 | 142 | 60 | 0.37 | 30 | -1.17 | 26.1 | -0.25 | 0.808 | +0.39 (15) | -2.73 (15) | no edge |
| ALL | 4 | 46 | 409 | 171 | 17 | 0.47 | 13 | -9.69 | 24.4 | -1.43 | 0.178 | -24.89 (6) | +3.35 (7) | no edge |
| ALL | 8 | 47 | 664 | 151 | 13 | 0.62 | 9 | +6.74 | 33.8 | +0.60 | 0.567 | -4.83 (4) | +15.99 (5) | unproven |
| ALL | 24 | 47 | 630 | 15 | 2 | 1.00 | 2 | +7.19 | 19.2 | +0.53 | 0.690 | +20.79 (1) | -6.40 (1) | unproven |

| row | h | eligible clusters | held-out rungs evaluated | entries at >= 1c | entries at 5c | NO share | clusters with entries | mean P&L c / contract | sd (clusters) | t | p | first half (n) | second half (n) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 36 | 241 | 132 | 53 | 0.38 | 28 | -0.79 | 27.2 | -0.15 | 0.879 | +1.33 (14) | -2.91 (14) | no edge |
| DAILY | 4 | 37 | 341 | 143 | 13 | 0.54 | 10 | +0.85 | 27.7 | +0.10 | 0.925 | -21.41 (5) | +23.11 (5) | no edge |
| DAILY | 8 | 37 | 547 | 111 | 9 | 0.78 | 7 | -17.13 | 35.6 | -1.27 | 0.251 | -12.44 (3) | -20.64 (4) | unproven |
| DAILY | 24 | 36 | 484 | 4 | 0 | - | 0 | - | - | - | - | - (0) | - (0) | unproven |
| WEEKLY | 2 | 3 | 17 | 9 | 4 | 0.50 | 2 | -22.36 | 0.4 | -82.83 | 0.008 | -22.63 (1) | -22.09 (1) | unproven |
| WEEKLY | 4 | 9 | 59 | 29 | 5 | 0.40 | 3 | -23.80 | 11.4 | -3.62 | 0.069 | -14.73 (1) | -28.34 (2) | unproven |
| WEEKLY | 8 | 10 | 101 | 40 | 4 | 0.50 | 2 | +5.78 | 17.3 | +0.47 | 0.719 | +18.01 (1) | -6.45 (1) | unproven |
| WEEKLY | 24 | 10 | 135 | 11 | 2 | 1.00 | 2 | +7.19 | 19.2 | +0.53 | 0.690 | +20.79 (1) | -6.40 (1) | unproven |
| ALL | 2 | 39 | 258 | 141 | 57 | 0.39 | 30 | -2.23 | 26.8 | -0.46 | 0.652 | -0.27 (15) | -4.19 (15) | no edge |
| ALL | 4 | 46 | 400 | 172 | 18 | 0.50 | 13 | -4.84 | 26.7 | -0.65 | 0.527 | -24.89 (6) | +12.35 (7) | no edge |
| ALL | 8 | 47 | 648 | 151 | 13 | 0.69 | 9 | -12.04 | 33.0 | -1.09 | 0.306 | -4.83 (4) | -17.80 (5) | unproven |
| ALL | 24 | 46 | 619 | 15 | 2 | 1.00 | 2 | +7.19 | 19.2 | +0.53 | 0.690 | +20.79 (1) | -6.40 (1) | unproven |

### 4a. Margin sensitivity, LOO-S (descriptive only, no verdict): entries / clusters with entries / mean P&L c (t)

| row | h | 1c | 3c | 5c |
|---|---|---|---|---|
| DAILY | 2 | 133 / 37 / +1.41 (+0.53) | 87 / 32 / -1.31 (-0.32) | 56 / 28 / +0.34 (+0.07) |
| DAILY | 4 | 142 / 36 / -0.57 (-0.23) | 45 / 24 / -2.56 (-0.54) | 12 / 10 / -5.45 (-0.66) |
| DAILY | 8 | 111 / 32 / +1.15 (+0.36) | 25 / 12 / +3.39 (+0.49) | 9 / 7 / +7.01 (+0.48) |
| DAILY | 24 | 4 / 3 / +14.13 (+1.27) | 1 / 1 / +36.35 (-) | 0 / 0 / - |
| WEEKLY | 2 | 9 / 3 / -11.06 (-6.92) | 4 / 2 / -22.36 (-82.83) | 4 / 2 / -22.36 (-82.83) |
| WEEKLY | 4 | 29 / 9 / +6.32 (+0.69) | 9 / 5 / +1.46 (+0.08) | 5 / 3 / -23.80 (-3.62) |
| WEEKLY | 8 | 40 / 8 / -3.59 (-0.62) | 10 / 5 / -0.19 (-0.02) | 4 / 2 / +5.78 (+0.47) |
| WEEKLY | 24 | 11 / 5 / -4.58 (-1.60) | 5 / 2 / -8.10 (-4.76) | 2 / 2 / +7.19 (+0.53) |
| ALL | 2 | 142 / 40 / +0.48 (+0.19) | 91 / 34 / -2.55 (-0.65) | 60 / 30 / -1.17 (-0.25) |
| ALL | 4 | 171 / 45 / +0.81 (+0.30) | 54 / 29 / -1.87 (-0.39) | 17 / 13 / -9.69 (-1.43) |
| ALL | 8 | 151 / 40 / +0.20 (+0.07) | 35 / 17 / +2.34 (+0.41) | 13 / 9 / +6.74 (+0.60) |
| ALL | 24 | 15 / 8 / +2.44 (+0.46) | 6 / 3 / +6.72 (+0.45) | 2 / 2 / +7.19 (+0.53) |

Reading. At the primary 5c margin the DAILY entries are 56 (2 h), 12 (4 h), 9 (8 h) and 0 (24 h) on 28, 10, 7 and 0 clusters: the 2 h row alone has enough clusters to say anything, and it says +0.34c (t +0.07; LOO-F -0.79c, t -0.15; ALL -1.17c, t -0.25 and -2.23c, t -0.46). The ladder's shape is internally consistent after the fee; no sign pattern across margins or horizons. WEEKLY cells have 2 to 3 clusters: the t of -82.83 is 2 clusters whose means are -22.63 and -22.09 (sd 0.4), not evidence. **S4 and S5 cannot reach 30 clusters except ALL at 2 h (30 clusters with entries in LOO-S, 30 in LOO-F), where t is -0.25 and -0.46.**

## 5. The copper perp: drift versus mispricing (S6 and the decomposition)

Notation: e = ln print - ln L (log centre error); O = ln(perp at frame / L); M = ln(perp at close / perp at frame); B = ln(print / perp at close); e = O + M + B exactly (max difference 2.83e-16). S6 = 1e4 (e - M) = O + B in bp: the centre error after removing the perp's own move. The perp price at a time is the close of the last candle that ended at or before that time (within 90 min), so closes at the half hour use the last whole hour (flagged in section 6). Perp history starts 2026-11-25, so only 18 closes have the perp at both ends at some horizon, 64 of 178 event-horizons with a z have a perp move.

| row | h | clusters with perp | mean e bp (t) | mean O bp (t) = ladder centre vs perp at frame (sign: perp above L) | mean M bp (t) = perp move frame -> close | mean B bp (t) = print vs perp at close | S6 = mean(e - M) bp | S6 t | S6 p | S6 first half (n) | S6 second half (n) | S6 verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 14 | -2.1 (-0.21) | -4.5 (-0.75) | +11.4 (+1.36) | -9.0 (-2.14) | -13.5 | -2.38 | 0.033 | -19.0 (7) | -8.0 (7) | unproven |
| DAILY | 4 | 14 | +9.9 (+0.69) | -7.8 (-1.07) | +26.6 (+1.59) | -9.0 (-2.14) | -16.8 | -1.71 | 0.111 | -29.7 (7) | -3.9 (7) | unproven |
| DAILY | 8 | 13 | +44.6 (+0.90) | +41.1 (+1.26) | +11.9 (+0.44) | -8.4 (-1.87) | +32.6 | +1.03 | 0.324 | +54.0 (6) | +14.3 (7) | unproven |
| DAILY | 24 | 10 | +41.2 (+0.77) | -2.6 (-0.24) | +54.3 (+1.15) | -10.5 (-2.01) | -13.1 | -1.03 | 0.329 | -28.2 (5) | +2.0 (5) | unproven |
| WEEKLY | 2 | 2 | +22.4 (+3.59) | +7.0 (+4.06) | -18.3 (-1.75) | +33.7 (+2.25) | +40.7 | +2.44 | 0.248 | +24.0 (1) | +57.5 (1) | unproven |
| WEEKLY | 4 | 3 | +45.5 (+18.69) | +32.2 (+1.93) | -18.6 (-1.08) | +31.8 (+3.60) | +64.1 | +4.24 | 0.051 | +82.1 (1) | +55.1 (2) | unproven |
| WEEKLY | 8 | 4 | +10.0 (+0.18) | -4.7 (-0.22) | -18.5 (-0.31) | +33.2 (+5.18) | +28.6 | +1.50 | 0.232 | -2.5 (2) | +59.6 (2) | unproven |
| WEEKLY | 24 | 4 | +58.6 (+0.70) | +20.1 (+2.46) | +5.3 (+0.06) | +33.2 (+5.18) | +53.3 | +3.90 | 0.030 | +51.9 (2) | +54.7 (2) | unproven |
| ALL | 2 | 16 | +1.0 (+0.11) | -3.1 (-0.57) | +7.7 (+0.99) | -3.7 (-0.68) | -6.8 | -0.97 | 0.347 | -5.4 (8) | -8.1 (8) | no edge |
| ALL | 4 | 17 | +16.1 (+1.33) | -0.7 (-0.10) | +18.6 (+1.28) | -1.8 (-0.33) | -2.5 | -0.22 | 0.828 | -10.3 (8) | +4.4 (9) | no edge |
| ALL | 8 | 17 | +36.4 (+0.92) | +30.3 (+1.19) | +4.8 (+0.19) | +1.4 (+0.24) | +31.7 | +1.30 | 0.212 | +39.9 (8) | +24.4 (9) | unproven |
| ALL | 24 | 14 | +46.2 (+1.07) | +3.9 (+0.47) | +40.3 (+0.97) | +2.0 (+0.29) | +5.9 | +0.46 | 0.650 | -5.3 (7) | +17.1 (7) | no edge |

### 5a. Is the centre error related to the perp's move? OLS of e on M over cluster means (descriptive)

| row | h | clusters | slope | se | t (slope = 0) | r | intercept bp | corr(e - M, M) |
|---|---|---|---|---|---|---|---|---|
| DAILY | 2 | 14 | +0.937 | 0.194 | +4.84 | +0.81 | -12.8 | -0.09 |
| DAILY | 4 | 14 | +0.688 | 0.143 | +4.81 | +0.81 | -8.5 | -0.53 |
| DAILY | 8 | 13 | +1.467 | 0.320 | +4.59 | +0.81 | +27.1 | +0.40 |
| DAILY | 24 | 10 | +1.103 | 0.088 | +12.57 | +0.98 | -18.7 | +0.38 |
| ALL | 2 | 16 | +0.729 | 0.226 | +3.23 | +0.65 | -4.7 | -0.31 |
| ALL | 4 | 17 | +0.542 | 0.162 | +3.34 | +0.65 | +6.0 | -0.59 |
| ALL | 8 | 17 | +1.301 | 0.245 | +5.32 | +0.81 | +30.2 | +0.30 |
| ALL | 24 | 14 | +0.994 | 0.088 | +11.32 | +0.96 | +6.2 | -0.02 |

Reading, in the order of the question:
- **Drift versus mispricing.** e and M move one-for-one (DAILY slope +0.937, se 0.194, r +0.81 at 2 h; +1.103, se 0.088, r +0.98 at 24 h). The mean e is small and noisy (DAILY -2.1, +9.9, +44.6, +41.2 bp, t -0.21, +0.69, +0.90, +0.77) and the mean perp move is of the same order (+11.4, +26.6, +11.9, +54.3 bp, t +1.36, +1.59, +0.44, +1.15): on the 10 to 14 closes with a perp, the centre gap is mostly the realised drift of the underlying between the quote and the close. Removing it leaves O (ladder centre vs the perp at the frame: -4.5, -7.8, +41.1, -2.6 bp, |t| <= 1.26: **no measurable ladder offset against the perp**) and B (print vs the perp's candle close: -9.0, -9.0, -8.4, -10.5 bp, t -2.14, -2.14, -1.87, -2.01 on the same 14 / 14 / 13 / 10 clusters; B depends only on the close, so the 2 h and 4 h cells are the same 14 closes). S6 is therefore `unproven` everywhere (best DAILY 2 h -13.5 bp, t -2.38, p 0.033, 14 clusters); the t at 2 h is a basis (about -0.5c of the print below the perp candle) rather than a mispriced ladder, and 14 clusters cannot establish it.
- **WEEKLY has opposite B** (+33.7, +31.8, +33.2, +33.2 bp on 2 to 4 clusters, t +2.25 to +5.18): the Friday weekly print sits above the perp candle by +33.2 bp on average over the 4 Fridays with a perp (about 1.8c at 5.5 $/lb, arithmetic). n = 4; unproven; the pre-registration did not predict it, and the cause (perp weekend closure at Friday 22:00Z, perp candle price type, or the CME settle itself) is not identified here. I do not combine it with the daily B.
- **Settle basis.** The earlier P7 note bracketed Pyth-minus-ref within [-1.5, +1.75)c on 3 closes and [-0.15, +0.43)c on 4 closes (`P7 note`). B here is print versus the perp's candle close, over 10 to 14 daily closes: -0.5c (-9.0 bp at about 5.5 $/lb) with t about -2; it is the same sign and size as the "-0.5c" the earlier notes explained by the 2-dp rule, but K_eff already takes that rule out of the ladder fit, so B is a different object. It is not adopted as a basis here.

## 6. Half-session closes (descriptive; no test)

Half-session = the close's UTC time of day is not 21:00 or 22:00. There are 2 half-session events with frames in the history (and, in sample B, the 12-24 daily and weekly, one cluster).

| h | full-session events | full mean z^2 | full std z | half-session event | close | z | z^2 | sd (log, to close) | perp window ends at close? |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 37 | 1.06 | 1.04 | KXCOPPERD-26NOV2614 | 2026-11-26 19:30Z | -0.26 | 0.07 | 0.00556 | no (last whole hour <= close) |
| 2 | 37 | 1.06 | 1.04 | KXCOPPERW-26NOV2714 | 2026-11-27 19:45Z | +0.29 | 0.08 | 0.00567 | no (last whole hour <= close) |
| 4 | 44 | 0.94 | 0.98 | KXCOPPERD-26NOV2614 | 2026-11-26 19:30Z | -0.72 | 0.51 | 0.00969 | no (last whole hour <= close) |
| 4 | 44 | 0.94 | 0.98 | KXCOPPERW-26NOV2714 | 2026-11-27 19:45Z | +0.49 | 0.24 | 0.00835 | no (last whole hour <= close) |
| 8 | 45 | 1.14 | 1.07 | KXCOPPERD-26NOV2614 | 2026-11-26 19:30Z | -0.20 | 0.04 | 0.01346 | no (last whole hour <= close) |
| 8 | 45 | 1.14 | 1.07 | KXCOPPERW-26NOV2714 | 2026-11-27 19:45Z | -1.00 | 1.00 | 0.01222 | no (last whole hour <= close) |
| 24 | 44 | 1.76 | 1.28 | KXCOPPERD-26NOV2614 | 2026-11-26 19:30Z | -0.44 | 0.20 | 0.02398 | no (last whole hour <= close) |
| 24 | 44 | 1.76 | 1.28 | KXCOPPERW-26NOV2714 | 2026-11-27 19:45Z | +1.65 | 2.71 | 0.01882 | no (last whole hour <= close) |

Width miscalibration on half-session closes is **not measurable**: 2 clusters at each horizon (the same two events), no variance estimate. What the table shows is descriptive: at 2 and 4 h their z^2 (0.07, 0.08; 0.51, 0.24) is below the full-session mean (1.06, 0.94) while their fitted sd is about twice the daily median; at 24 h one is 0.20 and the other 2.71.

## 7. Sample B: the recorded frames from 2026-12-19, OUT OF SAMPLE, descriptive only

I read the earlier P7 notes (which contain these closes' results) before writing the pre-registration, and said so there; the sample is therefore labelled and carries no verdicts. 4 clusters (the 12-24 daily and weekly are one). Recorded ladders list 11 to 16 rungs per event, not 40, so the PIT fit often has 4 to 7 filtered rungs; no fit at 24 h for D22 and D23 (4 filtered rungs).

| event | close | h | frame ts | two-sided rungs | filtered rungs | print | L (K_eff fit) | sd | z | bias c | LOO-S entries 5c / P&L c | LOO-F entries 5c / P&L c | M bp | O bp | B bp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD-26DEC2117 | 2026-12-21 22:00Z | 2 | 2026-12-21 19:43Z | 6 | 6 | 5.5 | 5.4890 | 0.00301 | +0.66 | +5.6 | 0 / - | 0 / - | +22.6 | -14.6 | +12.0 |
| KXCOPPERD-26DEC2117 | 2026-12-21 22:00Z | 4 | 2026-12-21 17:40Z | 7 | 7 | 5.5 | 5.4798 | 0.00459 | +0.80 | +11.4 | 0 / - | 0 / - | +28.3 | -3.5 | +12.0 |
| KXCOPPERD-26DEC2117 | 2026-12-21 22:00Z | 8 | 2026-12-21 13:35Z | 10 | 10 | 5.5 | 5.4923 | 0.00841 | +0.17 | +1.3 | 0 / - | 0 / - | -24.9 | +26.9 | +12.0 |
| KXCOPPERD-26DEC2117 | 2026-12-21 22:00Z | 24 | 2026-12-20 21:58Z | 6 | 6 | 5.5 | 5.4725 | 0.01310 | +0.38 | +18.5 | 0 / - | 0 / - | - | - | - |
| KXCOPPERD-26DEC2217 | 2026-12-22 22:00Z | 2 | 2026-12-22 19:50Z | 7 | 6 | 5.48 | 5.4734 | 0.00269 | +0.45 | +1.0 | 2 / -25.3 | 2 / -25.3 | +47.0 | -38.3 | +3.3 |
| KXCOPPERD-26DEC2217 | 2026-12-22 22:00Z | 4 | 2026-12-22 17:46Z | 9 | 9 | 5.48 | 5.4508 | 0.00433 | +1.23 | +13.0 | 0 / - | 0 / - | +15.9 | +34.3 | +3.3 |
| KXCOPPERD-26DEC2217 | 2026-12-22 22:00Z | 8 | 2026-12-22 13:40Z | 14 | 14 | 5.48 | 5.4307 | 0.00801 | +1.13 | +15.2 | 0 / - | 0 / - | +65.6 | +21.6 | +3.3 |
| KXCOPPERD-26DEC2217 | 2026-12-22 22:00Z | 24 | 2026-12-21 21:47Z | 4 | 4 | 5.48 | - | - | - | +21.4 | 0 / - | 0 / - | - | - | - |
| KXCOPPERD-26DEC2317 | 2026-12-23 22:00Z | 2 | 2026-12-23 19:49Z | 5 | 5 | 5.51 | 5.4745 | 0.00230 | +2.80 | +41.2 | 2 / +27.8 | 2 / +27.8 | +31.2 | -1.7 | +35.1 |
| KXCOPPERD-26DEC2317 | 2026-12-23 22:00Z | 4 | 2026-12-23 17:46Z | 7 | 7 | 5.51 | 5.4717 | 0.00436 | +1.60 | +32.1 | 1 / +7.5 | 1 / +7.5 | +115.4 | -80.7 | +35.1 |
| KXCOPPERD-26DEC2317 | 2026-12-23 22:00Z | 8 | 2026-12-23 13:41Z | 11 | 11 | 5.51 | 5.4371 | 0.00852 | +1.56 | +18.0 | 0 / - | 0 / - | +68.7 | +29.4 | +35.1 |
| KXCOPPERD-26DEC2317 | 2026-12-23 22:00Z | 24 | 2026-12-22 21:52Z | 4 | 4 | 5.51 | - | - | - | +23.8 | 0 / - | 0 / - | - | - | - |
| KXCOPPERD-26DEC2413 | 2026-12-24 18:45Z | 2 | 2026-12-24 16:15Z | 7 | 7 | 5.51 | 5.5192 | 0.00353 | -0.48 | -3.4 | 1 / -22.2 | 1 / -22.2 | -28.6 | +17.5 | -5.6 |
| KXCOPPERD-26DEC2413 | 2026-12-24 18:45Z | 4 | 2026-12-24 14:43Z | 9 | 9 | 5.51 | 5.5251 | 0.00575 | -0.48 | -5.2 | 0 / - | 0 / - | +14.9 | -36.7 | -5.6 |
| KXCOPPERD-26DEC2413 | 2026-12-24 18:45Z | 8 | 2026-12-24 10:37Z | 12 | 12 | 5.51 | 5.5090 | 0.00841 | +0.02 | +3.3 | 0 / - | 0 / - | - | - | - |
| KXCOPPERD-26DEC2413 | 2026-12-24 18:45Z | 24 | 2026-12-23 18:17Z | 5 | 5 | 5.51 | 5.4637 | 0.01439 | +0.59 | +0.8 | 0 / - | 0 / - | +117.3 | -27.3 | -5.6 |
| KXCOPPERW-26DEC2413 | 2026-12-24 18:45Z | 2 | 2026-12-24 16:15Z | 4 | 4 | 5.51 | - | - | - | -0.1 | 0 / - | 0 / - | - | - | - |
| KXCOPPERW-26DEC2413 | 2026-12-24 18:45Z | 4 | 2026-12-24 14:43Z | 5 | 5 | 5.51 | 5.5270 | 0.00547 | -0.56 | -3.9 | 0 / - | 0 / - | +14.9 | -40.1 | -5.6 |
| KXCOPPERW-26DEC2413 | 2026-12-24 18:45Z | 8 | 2026-12-24 10:37Z | 6 | 6 | 5.51 | 5.5107 | 0.00861 | -0.01 | +11.6 | 0 / - | 0 / - | - | - | - |
| KXCOPPERW-26DEC2413 | 2026-12-24 18:45Z | 24 | 2026-12-23 18:17Z | 7 | 7 | 5.51 | 5.4645 | 0.01459 | +0.57 | +31.5 | 0 / - | 0 / - | +117.3 | -28.7 | -5.6 |

| h | clusters with a z | mean z over clusters | mean z^2 | clusters with a bias | mean bias c | clusters with perp | mean (e - M) bp |
|---|---|---|---|---|---|---|---|
| 2 | 4 | +0.86 | +2.18 | 4 | +11.50 | 4 | +1.90 |
| 4 | 4 | +0.78 | +1.25 | 4 | +12.97 | 4 | -10.88 |
| 8 | 4 | +0.72 | +0.94 | 4 | +10.49 | 3 | +42.74 |
| 24 | 2 | +0.48 | +0.24 | 4 | +19.94 | 1 | -33.67 |

Reading. Mean z over the clusters is +0.86 / +0.78 / +0.72 at 2 / 4 / 8 h (+0.48 over 2 clusters at 24 h), the opposite sign from the history DAILY row, and driven by 12-23 (z +2.80 at 2 h) and 12-22 (+1.23 at 4 h). Net of the perp's move it is not a ladder offset: mean (e - M) is +1.90 / -10.88 / +42.74 bp over 4 / 4 / 3 clusters, and the perp's own move at 2 h was +22.6, +47.0, +31.2 and -28.6 bp for 12-21 / 12-22 / 12-23 / 12-24. Scorer bias +11.50 / +12.97 / +10.49 / +19.94c at 2 / 4 / 8 / 24 h (positive in every cluster at 8 h and 24 h), but those closes all ended above most strikes, which the earlier P7 note called the sample's drift (`P7 note`). LOO-S entries at 5c: 6 entries in total in 3 clusters at 2 h and 4 h (mean P&L -25.3c and +27.8c at 2 h for 12-22 and 12-23, -22.2c at 2 h for 12-24, +7.5c at 4 h for 12-23): nothing. Four clusters, no inference.

## 8. What was changed from the P6 script, and what was not

- Same: horizons 2 / 4 / 8 / 24 h and the 90 minute frame rule with the look-ahead assertion; the filter (spread <= 0.10, mid in [0.02, 0.98], >= 5 rungs); four sd starts; bounds; `loo_fair` verbatim; the fee and its check against `engine.fees`; clustering by event time (nested rungs = one bet; merged by UTC date); the verdict rule (candidate needs >= 30 clusters, a favourable mean and t >= the bar; no edge needs >= 10 clusters and |t| < 1; else unproven); the bar is the larger of 3.34 and the Bonferroni bar.
- Changed (all in the pre-registration before any output): copper series and three rows (DAILY, WEEKLY, ALL); every row clusters by close date; the PIT fit on K_eff = K + 0.005 with raw K as a descriptive sensitivity; a rung without a result stays in the fit and is skipped in scoring (none occurs in either sample); two more statistics (S2 width as a tested cell, S6 net of the perp's move) so 72 cells instead of 96; the perp decomposition, the regression, the half-session table and sample B are new.
- Bugs found while checking: none that changed a number. After the first run I removed an unused helper and an unused counter and replaced the census's cluster-count parsing by a stored value, and added one hygiene line (weekday of the close); the first and the final output differ only by that line (checked with diff).

## 9. Verdict census and the multiplicity count

| statistic | candidate | unproven | no edge |
|---|---|---|---|
| S1 mean z | 0 | 5 | 7 |
| S2 width | 0 | 4 | 8 |
| S3 bias | 0 | 5 | 7 |
| S4 LOO-S | 0 | 8 | 4 |
| S5 LOO-F | 0 | 8 | 4 |
| S6 net of perp | 0 | 9 | 3 |

- Cells counted: 72 confirmatory (S1 mean z, S2 width, S3 bias, S4 LOO-S, S5 LOO-F, S6 net of perp; DAILY, WEEKLY, ALL; 2, 4, 8, 24 h), counted whether or not the cell has enough events. Looked at but not counted: std z and coverage, the dollar and bp gap, the halves, the lag-1 autocorrelation, the raw-K sensitivity, the margin table at 1c and 3c (48 cells), the decomposition O / M / B and the regression, the half-session table, sample B. The fund bar 3.34 corresponds to about 60 two-sided looks at 5% (arithmetic); this note counted 72, so the applied bar is 3.39 (printed by the script).
- The 24 h DAILY lean (std z 1.34, mean z -0.41) is the cell I would name if asked for the best-looking one; its t's (-1.86, +1.55) are under the bar and I did not pick it before seeing the table. Nothing else in the 72 cells (or in the descriptive tables) is above |t| 2.38 with >= 10 clusters.

## 10. What it means and what would falsify it

1. **The copper daily ladder is, within what 36 to 37 clusters can show, centred on the print and priced the right width at 2 to 8 h.** No cell is a candidate; 33 of 72 are `no edge` (clusters >= 10 and |t| < 1).
2. **The 24 h daily ladder leans (centre above the print, tails too thin).** Possible mechanisms: realised drift or jump risk over the 24 h window that the ladder does not price; a thin and stale 24 h quote (the daily has a median of 13 filtered rungs at 24 h but one event has 1); the Sunday-evening frame for the 9 Monday closes (hypotheses, none tested). **Falsify:** std z returning to about 1.0 and 90% coverage to 0.90 on >= 30 recorded daily closes at 24 h; the lean vanishing when Monday closes are dropped (a split I did not pre-register and did not run); the same lean on a longer history if the 30 + 7 unquoted events gain candles.
3. **No taker edge in the ladder's own shape.** A ladder that is internally consistent does not leave a taker edge after fees (LOO +0.34c at 5c, 2 h, 28 clusters). The earlier P7 findings (no wing edge once the ladder centre is fitted; a null on the month-end ladder; the vol falls toward the close) are consistent with this, now on 37 daily closes rather than 4 to 6.
4. **The perp explains the centre error; it is news, not a mispricing.** r +0.81 at 2 to 8 h and +0.98 at 24 h with a slope near 1 (cluster means, 10 to 14 closes). What is not explained is a basis of the print below the perp's candle close (-9 bp, t -2.14, 14 clusters) and the opposite sign on the 4 Friday weeklies (+33 bp). **Falsify:** more closes with a perp (it starts 2026-11-25), or the price type of the candle (last, mark or mid) being identified; a basis that does not survive a longer perp history is an artifact of the first 14 closes.
5. **Sample B points the other way on centre (+0.86 at 2 h) but is 4 clusters, selected by being the days I had read about, and is explained by the perp's move.** It is a description.

## 11. Reproduce

`python3 -I research/notes/code/p7_hist_pit_copper.py > research/notes/p7_hist_pit_copper.out.txt` from the repo root (about 20 s). The script reads whatever `data/` holds at run time: if the backfill adds candles for the 30 + 7 unquoted events, the header counts and every table change and the note's numbers must be re-pasted from the new output; the pre-registration carries over unchanged.
