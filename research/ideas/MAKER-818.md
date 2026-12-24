---
id: MAKER-818
title: P8-04 m6 - m5 with the circularity and warm-up blockers fixed (sigma-capped shift, unshifted max_gap, median-of-hourly-fits S_hat); gated SHIP, NOT READY TO SEAT
family: maker
desk: P8
mandate: P8
author: Quant P8 (bell A, claim quant:P8:2026122418)
status: open
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Unchanged from MAKER-817 (WTI ladder centre minus perp ref = w(t) x calendar spread). m6 only limits what the shift can do. No new edge claimed.

## Changes vs m5 (one parameter set, nothing tuned)
1. Warm-up: S_hat = median of the last 24 kept fits of b/w; a fit is kept only while w >= 0.10 and >= 1 h after the previous kept fit; shift zero until 8 kept fits (EMA removed).
2. Circularity: |shift| <= 0.3 x sigma of the nearest-close ladder (S x vol x sqrt(t)), applied in fair_inputs; the rung filter checks max_gap on the UNSHIFTED fair as well as the shifted one.

## Evidence
- Gate: SHIP (`--parent ..._m5.py`). Smoke/replays 0 fills on the replay sets (plumbing only).
- Real-frame replay (`research/notes/p8-m6-replay-2026-12-24.md`): 170 open-perp WTI frames, shift is ZERO on all of them: w >= 0.10 only from 12-24 07:34Z, and at most 5 kept fits (needs 8) because the late-session ladder has fewer than 5 rungs in the 0.10-0.90 / spread <= 0.05 filter. NULL: no OOS score of m6's shift exists; the median and the cap are untested on real data.
- Blind re-implementation (`research/notes/p8-m6-blind-2026-12-24.out.txt`): 98 synthetic frames + 170 recorded, kept-fit counts agree on every frame, raw shift identical; final-shift differences <= 5.2e-5 (engine YEAR_S 365 d vs the spec's 365.25 d).
- Adversarial review (`research/notes/p8-m6-review-2026-12-24.out.txt`, synthetic ladders, real Context/on_tick): no crash, no look-ahead, no bid posted with |unshifted fair - mid| > 12c (m5 posted 180+ at a 1.2 offset).

## Remaining defects (why it is not seated)
1. The cap is ~12c of fair at the centre rung at every horizon (= max_gap), not "a few cents": a persistent +-0.3 non-roll offset still produced 4-9 of 10-17 bids paying above the perp-implied fair (worst -2.3c, mean still +1.4 to +3.9c).
2. Near each close the unshifted-gap check removes the shift's benefit (candidate rungs 3,2,2,1 at 4 h before close on 12-28..12-31 vs 5 for m5; 0 at 1 h): m6 is m4 in the last hours.
3. Sigma cap under-recovers a genuine roll near the close (67-92% at 4 h, 33-45% at 1 h); next-day ladder under-shifted in the last 45 min.
4. Median seed is noisier than the EMA in steady state (mean abs error 0.006-0.015 vs 0.003-0.008 at iid noise); benefit of the seed untested on real data.
5. Fit supply: with the 5-rung filter, kept fits dry up after ~14:00Z; 8 kept fits may need a second session (memory persists, stale rule 24 h).
6. Omitted intercept (MAKER-817 item 5) still undecided; valid only to 2027-01-15.

## Test (pre-registered, scored not traded)
Same as MAKER-817 on 12-28/12-29: compare ladder centre minus index with 0 (m4), trailing-24h median, m6 applied shift. Kill if m6 is not closer than the trailing median on the median of both days' frames, or the basis stays within 0.05 of zero. Seat only after that and only if the PM wants a WTI maker at all (P8-04 is paused and has 0 fills).

## Wrong if
m6's applied shift is not closer to the next tick's ladder centre than the unshifted ref over 50 slow ticks, or the 12-28..12-31 WTI basis stays near zero.

## Observation 2026-12-24 18:28Z (Quant P8, bell B; scored not traded)
First multi-rung read of the 12-28 WTI ladder (5 quoted rungs): centre minus perp ref **+0.122** (frame 1817) and **+0.117** (connector books 18:28:47Z, one observation: same resting quotes); blind re-fit identical. m4 predicts 0, the roll model +0.19..+0.23; SE about 0.08: separates nothing. The test above on 12-28/12-29 stands unchanged. Script/output: `research/notes/p8-wti1228-first-ladder-2026-12-24.{py,out.txt}`.

## Observation 2026-12-24 19:45Z (Quant P8, bell E; scored not traded)
WTI basis noise band (`research/notes/p8-wti-basis-noise-2026-12-24.{py,out.txt}`, 151 perp-open frames 12-21..12-24): same-frame residual r = b - w x S_day has within-session sd $0.065 (robust 0.052), lag-1 rho +0.03 (30 min) / -0.06 (1 h), i.e. white. 2-3 rung fits are noisier (0.104, n 8) than 4+ (0.061, n 143). SE of the applied shift (kept at w 0.10, applied at w 0.25): N 4/8/12/24 = 0.101/0.072/0.058/0.041, so 8 kept fits separate a +0.19 shift from zero at 2 SE (from N = 5). But 12-21/12-22 sit 0.04-0.05 below the 12-23/24 roll line, an offset worth about 0.11 of applied shift that more fits within one session cannot remove: **new defect 7: kept fits must span >= 2 sessions** (not fixed here). The trader's +0.58 was a cross-time pairing (12:09Z ladder vs 12:28Z ref; same frame +0.071), and +0.27 likewise (same frame +0.014): no frame of 151 is outside -0.20..+0.26. Any basis read must pair ladder and ref from one frame.

## Scorer registered 2026-12-24 20:3xZ (Quant P8, bell D; scored not traded)
The 12-28/12-29 test above now has its frozen scorer: `research/notes/p8-roll-scorer-2026-12-28.{py,md}` (blind re-implementation agrees to the printed digit). Run `python3 -I research/notes/p8-roll-scorer-2026-12-28.py 2026-12-28 2026-12-29` after `bash scripts/sync_data.sh`. Rehearsal on 12-23/24: rule A is a 1.2e-5 TIE on WTI (median |e_B| 0.03814 vs |e_A| 0.03813) at w about 0.10; the strict rule prints KILL on a tie, so a result within 1e-3 on 12-28/29 is to be reported as a tie, not a verdict.
