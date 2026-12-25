# LADDERFAIR-110: leave-one-out ladder fair on the crude threshold ladders (research note, 2026-12-25)

Script `research/notes/ladderfair-110-loo-2026-12-25.py`, raw output `ladderfair-110-loo-2026-12-25.out.txt` (two runs byte-identical, bootstrap and placebo seed 110), sensitivity run `ladderfair-110-loo-2026-12-25.sens.out.txt` (`python3 -I ... sens`). Every number below is copied from those files.

## Verdict

**VERDICT (C = 10, pooled over the three pre-declared margins): not supported.** n = 9 settled ladder-days with a signal at m = 0.02, 4 at m = 0.04, 2 at m = 0.06 (9 evaluable ladder-days, 4 settle dates: 12-21, 12-22, 12-23, 12-24). m = 0.04 and 0.06 are insufficient on their own (n < 5). At m = 0.02 the ladder-day mean is **-4.06c** per contract after fee (90% bootstrap interval -13.16c to +4.22c) and the real signal does not beat the matched placebo (placebo B share of shuffles at or above real: 0.884). Not supported is not disproved: the interval is wide. A +1c effect at the observed per-ladder-day sd of 16.9c needs about 1,763 ladder-days (one-sided 5%, 80% power), 1,754 more than now; that is far beyond anything the ledger will hold soon. No edge is claimed and no bot should be built from this.

The mispricing is small against the cost to take it: mean |r_k| is 0.98c (median 0.76c, p99 4.36c, max 10.86c), the mean cost wall is 2.42c, and only 10.9% of rung-frames (341 of 3,120) have |r_k| above their own wall.

## Setup (pre-declared in the script docstring)

KXWTI, KXWTIW, KXBRENTD, KXBRENTW, strike type `greater`, `m['series']` compared exactly. **KXWTIW in the ledger is type `between` (brackets), so it has zero events**; the test is KXWTI (4 settled days), KXBRENTD (4) and KXBRENTW (1). Frame qualifies if >= 8 rungs have yb and ya with spread <= 6c and >= 4 of those have mid in 0.08-0.92. For each two-sided rung the other rungs' mids are fitted by 1 - Phi((K-c)/w), weighted least squares in probability space, weight 4m(1-m) + 0.02; needs >= 3 other mids in the band. Evaluated if 0.10 <= fair <= 0.90. Signal: YES if fair - ask - fee >= m, NO if yb - fair - fee >= m, fee = ceil(0.07 C P (1-P)) / C at the price paid (the engine's formula, multiplier 1.0), top-of-book size >= 1. Hold to settlement. First-signal = first frame per rung per side. One ladder-day (event) = one cluster = mean of its first-signal trades; bootstrap resamples ladder-days (10,000 draws). Frames at or after the settle clock are dropped (KXWTI settle = close - 4 h = 19:30Z, the LADDERFAIR-104 inference, not verified from rule text; Brent settle = close 22:00Z). Frames: 243, 12-19 23:36Z to 12-25 03:29Z; 505 of 1,000 (frame, event) groups qualify; 32 groups dropped as at/after settle; 3,120 evaluable rung-frames.

### Outcome inference
Outcome = settled result inferred from the last frame of the event (YES rung bid >= 0.90, NO rung ya <= 0.10, YES iff strike <= highest YES strike, as in the wti-m2 replay). Of the 27 rungs of these events that sit in `data/meta/settled.json`, **the inference agrees on 27, disagrees on 0**. Two things differ from the WTI replay: (a) Brent has no post-settle frame: its last frame is 7-13 min before the 22:00Z close, with every rung bracketed 0.97-0.99 or 0.01-0.03 except one (below), so a Brent outcome is "decided to within 8 min of the settle", not observed after it; (b) Brent 12-22 had one live rung at the last frame (T91.5, 0.49/0.53), which has no ledger outcome and is **dropped** from the main run. Sensitivity run setting it YES from the repo note `ladderfair-109-favourites.py` INTERVAL (a connector read by another author, not the ledger): every real-signal number is identical (that rung never had a signal); only placebo shuffles move (placebo B share at m 0.02 is 0.865 instead of 0.884). WTI 12-28 and 12-29 are not settled and their 40 rung-frames are dropped.

## Main table (C = 10; first-signal trades, 1 contract each, net of entry fee, held to settlement)

| m | signal rung-frames | first-signal rung-sides (YES/NO) | ladder-days with a signal / evaluable | trade-pooled net mean | ladder-day mean net [90% interval] | n | realised (outcome - cost) vs stated (fair - cost), trade-pooled | placebo B mean [5th, 95th] | share of placebo B >= real | share of placebo A >= real |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.02 | 44 | 32 (12/20) | 9 / 9 | +2.00c (sum +64.0c) | **-4.06c** [-13.16, +4.22] | 9 | +3.19c vs +4.52c | +3.10c [-6.58, +14.34] | 0.884 | 0.901 |
| 0.04 | 10 | 8 (4/4) | 4 / 9 | -8.45c (sum -67.6c) | **-13.80c** [-33.01, +3.71] | 4 | -7.13c vs +6.68c | -8.62c [-33.41, +16.20] | 0.643 | 1.000 |
| 0.06 | 2 | 2 (1/1) | 2 / 9 | -54.75c (sum -109.5c) | **-54.75c** [-82.10, -27.40] | 2 | -53.50c vs +9.00c | +13.89c [-49.55, +78.80] | 0.973 | 1.000 |

By ladder-day at m = 0.02 (net cents per contract, trades in brackets): BRENTD 12-21 -7.43 (3), 12-22 +9.38 (4), 12-23 +15.00 (1), 12-24 -15.90 (1); BRENTW 12-24 -37.10 (2); WTI 12-21 -9.20 (4), 12-22 +11.36 (12), 12-23 +9.02 (4), 12-24 -11.70 (1). Pooled over trades the mean is positive only because WTI 12-22 contributes 12 of 32 trades; by ladder-day it is negative (sd 16.9c). By settle date (all series pooled, trade mean): 12-21 -8.44, 12-22 +10.86, 12-23 +10.22, 12-24 -25.45; four dates, and WTI and Brent co-move, so the effective n is closer to 4 than 9.

Realised-minus-stated: stated edge (fair - cost) +4.52c vs realised +3.19c trade-pooled at m 0.02 (gap -1.33c); on ladder-day means stated +4.24c vs realised -2.96c. At 0.04: stated +6.68c, realised -7.13c. At 0.06: stated +9.00c, realised -53.50c (2 trades). The larger the stated edge, the worse it was delivered, the P1-02 signature.

**C = 100** (same table, in the output file): m 0.02: 46 signal rung-frames, 34 first-signal, 9 ladder-days, ladder-day mean **-0.73c** [-7.36, +5.89], placebo B share 0.767; m 0.04: 4 ladder-days, -13.77c [-33.00, +3.75]; m 0.06: 2 ladder-days, -54.72c. Same conclusion.

## Splits (C = 10; ladder-day mean [90% interval]; n = ladder-days; "insufficient" when n < 5)

| cell | m 0.02 | m 0.04 | m 0.06 |
|---|---|---|---|
| KXWTI | -0.13c [-9.83, +9.61], n 4, 21 trades (insufficient) | -11.08c, n 2 | -82.10c, n 1 |
| KXWTIW | no events | no events | no events |
| KXBRENTD | +0.26c [-9.58, +10.78], n 4, 9 trades (insufficient) | +1.50c, n 1 | none |
| KXBRENTW | -37.10c, n 1 | -34.55c, n 1 | -27.40c, n 1 |
| >6h to settle | -2.50c [-12.53, +6.79], n 9, 28 trades | -13.80c, n 4 | -54.75c, n 2 |
| 2-6h to settle | -10.90c [-23.30, +1.50], n 2, 4 trades | none | none |
| <2h to settle | no signal | none | none |
| >6h / 2-6h / <2h to close | -4.06c [-13.16, +4.22] n 9 / none / none | -13.80c n 4 / none / none | -54.75c n 2 / none / none |
| within 1 w of c (LOO fit) | -13.49c [-26.59, +0.85], n 6, 17 trades | -6.35c, n 4 | -27.40c, n 1 |
| beyond 1 w of c | +6.80c [-1.58, +14.90], n 7, 15 trades | -32.10c, n 2 | -82.10c, n 1 |

No signal ever fired inside 2 h of settle: after the late rungs go to 0.01 or 0.99 fewer than 4 mids stay in 0.08-0.92, so the ladder stops qualifying. "Beyond 1 w" at m 0.02 is the only positive cell (+6.80c, interval spans 0); it is one of about 30 cells I report, I did not choose it, and I do not read it as a finding. Nothing was selected after seeing results; all cells above are the pre-declared ones.

## Placebo

1,000 shuffles per cell, same rule and clustering. A (literal: rung k gets the fair of a random other rung) is easy to lose to because the strike is wrong, so it only shows the real signal is not worse than nonsense at 0.02 for C = 100 (share 0.000) and is no better than it elsewhere; **B (matched: mid_k plus the residual of a random other rung of the same frame, same displacement sizes)** is the real test. Real vs B, C = 10: m 0.02 real -4.06c vs placebo mean +3.10c, share of shuffles >= real 0.884; m 0.04 -13.80c vs -8.62c, 0.643; m 0.06 -54.75c vs +13.89c, 0.973. **The real signal does not beat its placebo at any margin; the rule requires p <= 0.05.**

## Stability of r_k (item 6) and quote noise

All 3,120 evaluable rung-frames: the sign of r_k is the same at t+1, t+2, t+3 for 71.5%, 67.8%, 66.1% of rungs present, and at all three in 45.8%. For the 44 signal rung-frames at m 0.02: same sign 72.7%, 68.3%, 59.5%; median |r| ratio 0.23, 0.14, 0.10 (the displacement decays to about a tenth within 3 frames); the same side is still a signal at t+1 for only 22.7%, at t+2 9.8%, at t+3 5.4%. The mid of the held side is +2.70c / +3.00c / +4.93c above the entry ask at t+1/t+2/t+3 (n 44/41/37; overlapping frames, not independent), i.e. quotes do move toward the fit within 30 min, by about the 2.4c cost wall. A holder to settlement does not collect that; a round trip would pay the wall again; I did not test an exit (outside the declared design). Signs persist more than half the time but the size does not, so the displacement is mostly short-lived quote noise.

## Cost wall (item 7)

C = 10: mean spread/2 1.07c + mean fee 1.35c = **2.42c** (median 2.30c) vs mean |r| 0.98c; share of rung-frames with |r| above their own wall **10.9%** (341 of 3,120); above wall + 0.02 / 0.04 / 0.06: 1.4% / 0.3% / 0.1%. By series: KXWTI wall 2.45c, mean |r| 0.91c, share 10.2%; KXBRENTD 2.36c, 1.03c, 12.2%; KXBRENTW 2.77c, 1.16c, 6.1%. C = 100: wall 2.37c, share 11.6%.

## Look-ahead audit

`build_rows` (the fit, fair, r and the signal inputs) reads only `yb`, `ya`, `ybs`, `yas`, `strike.floor`, `close`, `series`, `event`, `status` and `fee` of the **same frame**; outcomes are joined afterwards from the last frame of the event and are never an input to fair, r or the signal. Test in the script: `build_rows` re-run on histories truncated at frames 60, 120, 180 and 242 returns rows identical (id, ts, fair, c, w, yb, ya) to the full run's rows for the same frames (1,510 / 3,312 / 4,943 / 5,586 rows): PASS. First-signal flags use only the rung's own past frames.

## Caveats

- **n.** 9 evaluable ladder-days on 4 dates (about 4 independent draws, since WTI and Brent co-move); one Brent weekly (the weekly ladder here settles the same day as the daily). Two of three margins have n < 5. A 5-cluster bootstrap is not an interval worth trusting; ladder-day sd 16.9c vs a 2.4c wall.
- **Outcome inference:** Brent from a frame 7-13 min before the close; WTI 19:30Z clock inferred (P1-03). Brent 12-22 T91.5 dropped (sensitivity: identical real results).
- **Fill realism:** quotes are fetched 91-121 s after the frame `ts` (LADDERFAIR-109); top-of-book size only, no depth. First-signal trades had median top size 3 contracts at m 0.02 (share with size >= 10: 0.34, >= 100: 0.12), so the C = 10 fee (and the ask) is the price of a lot the book often cannot fill at the touch.
- **Fit:** mids of spread <= 6c, WLS weights 4m(1-m) + 0.02, 0.10-0.90 fair band, are my declared choices; the fitted w is 0.94-1.82 USD (p5-p95). I did not test other weights.
- Weights, margins and verdict rule were fixed in the script docstring before any outcome was joined. Placebo p-values move by about 0.02 between the main and sensitivity runs because the rung set differs.
- Nothing here edited `data/`, engine, fund, config, scripts, tests or strategies; no connector tool was called; no git commit.

## Reproduce
`python3 -I research/notes/ladderfair-110-loo-2026-12-25.py > research/notes/ladderfair-110-loo-2026-12-25.out.txt` (about 70 s); `... sens` for the sensitivity.
