# P8 / OVERREACT-806: trigger census on every frame in data/snaps (2026-12-22)

Independent re-derivation of the frozen rule. Read-only, stdlib, deterministic; every number below is printed by
`research/notes/p8-806-trigger-census-2026-12-22.py` into `.out.txt` (sha256 `dba878b4…479a`; two runs, one from `/`, byte-identical).
**No edge is claimed.** n is tiny, the cell was selected by the earlier researcher, and nothing here is testable (5 ladder clusters, need 12).

Reproduce: `cd /home/claude/kalshi-capital && python3 -I research/notes/p8-806-trigger-census-2026-12-22.py > research/notes/p8-806-trigger-census-2026-12-22.out.txt`

## Data
113 frames, 12-19 23:36Z to 12-22 09:02Z (gaps: 34 x 30 min, 75 x 31, 2 x 32, one 46.6 min at 12-21 01:03 to 01:50Z). The earlier note used the
first 95 frames (last 12-21 23:50Z); 18 frames (00:20Z to 09:02Z on 12-22) are new. 13 ladders (events), 876 ladder-frames.
Integrity: snapshot perp `ref` equals the 24 h tape ref at the same ts in 282 of 282 checkable cases; the snapshot `open` flag equals the 30-min bar flag in
676 of 678.

## Reading used (the most literal; the full text is the script's docstring)
Fit by least squares on (c, s), c in [0.9S, 1.1S], s in [0.03, 3], start (S, 0.3), anchors mid 3-97c / spread <= 5c / >= 5 anchors. b = ln(c/S), S = ref/cs.
d = b_k - b_(k-1) (previous recorded frame, gap <= 2700 s). Rung = nearest 50c among rungs with mid 30-70c, spread <= 3c, **yes-bid size >= 25** (filter first, then
nearest). Overshoot = |P(c) - P(c e^-d)| at the frame-k sigma, trigger >= 4.0c. Perp share = dS/dc (signed log changes), trigger needs **share < 0.5**.
>= 2 h to close, perp open at k-1 and k, lockout through the exit frame index (k+1 is locked, next entry k+2). Buy 25 at the frame-k ask, sell at the next recorded
frame's bid, fee ceil-to-cent(0.07 x 25 x p(1-p)) per fill (integer arithmetic), crossing the spread.

Choices where the text was silent (all stated, none tuned): integer-cent comparisons (the earlier scripts used float `ya-yb <= 0.03`, which wrongly rejects 1,166 of
9,866 exact-3c-spread rows); "bid size" = the rung's yes-bid size `ybs`; no fit-rms cap; the exit uses the next recorded frame even if that gap exceeds 2700 s (one case);
exit frame is locked.
**The one alternative reading** (section 8): the earlier script's perp classification, "confirmed" only if dS x d > 0 and |dS| >= 0.5|dc|, i.e. share in [0.5, 1). The two readings differ for share >= 1 (the perp moved
MORE than the ladder in the same direction, so the ladder lagged): literal says explained, skipped; earlier script says unconfirmed, traded. That one choice moves the
trigger count from 8 to 20. The rms cap (> 4c) was checked and is moot: max fit rms over every frame that passed G7 and its predecessor is 3.10c.

## (1) Fit failures and funnel (primary reading, S = ref)
Fit failures: **0 non-convergences** of 748 attempted fits; 128 ladder-frames had < 5 anchors (no fit attempted: GOLD 12, SILVER 11, WTI 47, BRENT 10, COPPER 35, NATGAS 13); 0 frames without S; none at a box bound;
1 fit with rms > 4c (a NATGAS frame 0.2 h before close, outside the 2 h gate); median rms 0.97c, p90 1.90c.

| gate (cumulative ladder-frames; ladders in brackets) | GOLD | SILVER | WTI | BRENT | COPPER | NATGAS | TOTAL |
|---|---|---|---|---|---|---|---|
| G0 ladder-frame | 135 (2) | 133 (2) | 220 (3) | 136 (2) | 126 (2) | 126 (2) | 876 (13) |
| G1 >= 5 anchors | 123 | 122 | 173 | 126 | 91 | 113 | 748 (12) |
| G2 fit converged | 123 | 122 | 173 | 126 | 91 | 113 | 748 |
| G3 k-1 fitted, gap <= 2700 s (d defined) | 120 | 118 | 166 | 121 | 85 | 109 | 719 |
| G4 >= 2 h to close | 120 | 118 | 166 | 121 | 85 | 105 | 715 |
| G5 perp open k-1 and k | 120 | 118 | 95 | 73 | 58 | 60 | 524 |
| G6 ATM rung (30-70c, spread <= 3c, bid size >= 25) | 102 | 109 | 50 | 42 | 34 | 25 | 362 |
| G7 overshoot >= 4c | 3 | 11 | 9 | 4 | 2 | 2 | 31 (11) |
| G8 perp share < 0.5 (signal) | 1 | 3 | 4 | 1 | 0 | 0 | 9 (6) |
| G9 no open position (ENTRY) | 1 | 3 | 3 | 1 | 0 | 0 | **8 (6)** |

22 frames (10 ladders) passed G7 but were perp-confirmed (share >= 0.5): the skipped set.

## (2) The 8 entries and the next-frame outcome (25 lots, taker in and out)
| frame | ladder | side | ask | ask size | overshoot | share | next-frame |
|---|---|---|---|---|---|---|---|
| 12-20 22:59Z | KXSILVERD-26DEC2117 | YES | 55c | 40 | 4.53c | -0.716 | mid +18.5c, net **+12.76c** |
| 12-21 01:03Z | KXSILVERD-26DEC2117 | YES | 49c | 1025 | 5.47c | -6.947 | mid -6.0c, net -10.48c (exit frame 46.6 min later) |
| 12-21 07:26Z | KXWTI-26DEC2118 | YES | 52c | 518 | 6.38c | 0.282 | mid -1.0c, net -7.52c |
| 12-21 15:07Z | KXBRENTD-26DEC2117 | NO | 63c | 523 | 4.23c | 0.478 | mid +11.0c, net +5.92c |
| 12-21 16:39Z | KXWTI-26DEC2118 | YES | 36c | 500 | 7.23c | 0.4995 | mid 0.0c, net -5.24c |
| 12-21 18:11Z | KXWTI-26DEC2218 | YES | 57c | **4** | 4.24c | -0.565 | mid +9.5c, net +3.64c (ask size < 25) |
| 12-22 07:30Z | KXSILVERD-26DEC2217 | YES | 47c | 40 | 6.49c | -3.515 | mid -12.0c, net **-17.32c** |
| 12-22 09:02Z | KXGOLDD-26DEC2217 | NO | 44c | 524 | 5.48c | 0.406 | pending (last frame in the archive) |

Marked 7 of 8, unmarked 0, pending 1. Mean mid-to-mid reversion **+2.86c**, mean net **-2.61c** per contract (fees 3.32c, mean entry spread 2.12c), 3 of 7 winners. One entry (WTI 18:11Z) had 4 lots on the ask; the census still assumes a 25-lot fill at that price. Two entries
(12-21 15:07 share 0.478, 16:39 share 0.4995) sit on the 0.5 threshold. 1 of 9 unconfirmed signals was blocked by the lockout. No overshoot > 12c.

## (3) Skipped perp-confirmed triggers (kill condition 2)
22 frames (20 marked, 2 pending), 10 ladders: mean **mid reversion +3.45c** (bootstrap 90% [-1.08c, +6.56c], 10 clusters), mean net -1.90c. One per ladder (own lockout): 18 frames, mid +2.78c, net -2.68c.
**Kill-2 threshold is >= +1c, and +3.45c is above it** (so, read literally, the claim "confirmed moves do not revert" is not supported on this sample; with 10 clusters the interval includes zero, so it is also not rejected). Of the 22, 15 have share >= 1 (the ladder lagged a perp move, a different
trade from an overreaction fade) and 7 have share in [0.5, 1).

Share bins over all 31 frames that passed G7 (overlapping, descriptive): share < 0: n 5, mid +1.60c, net -3.69c; 0-0.5: n 4, mid +3.33c, net -2.28c; 0.5-1: n 7, mid +2.50c, net -2.87c; >= 1: n 15, mid +3.96c, net -1.38c.
Reversion does not separate by share in this sample.

## (4) Clusters and bootstrap
By ladder: SILVERD-26DEC2117 2, WTI-26DEC2118 2, BRENTD-26DEC2117 1, GOLDD-26DEC2217 1, SILVERD-26DEC2217 1, WTI-26DEC2218 1. By UTC date: 12-20 1, 12-21 5, 12-22 2. 4 underlyings.
Ladder-clustered 90% bootstrap (seed **20261222**, B = 10,000, resample whole ladders, percentile 5%/95% of the pooled mean): net per contract **[-8.07c, +2.54c] over 5 clusters**; mid-to-mid [-2.36c, +7.86c].
**5 clusters < 12: not testable.** Leave-one-ladder-out net: -4.03c / -4.10c / -0.15c / -1.10c / -3.65c (every one negative; dropping SILVERD-26DEC2217 leaves -0.15c). Kill-1 needs 40 entries over >= 5 UTC days and >= 12 ladders; here 8 entries, 3 dates, 6 ladders.
Ladder clustering also treats same-underlying ladders on one day as independent, which they are not (WTI-26DEC2118 and -26DEC2218 share the perp).

## (5) Out-of-sample split (earlier note ended 12-21 23:50Z)
Entries on frames <= cutoff: 6 (4 ladders), mid +5.33c, net -0.15c. Entries on 12-22 frames: **2** (1 marked: SILVERD-26DEC2217 net -17.32c; 1 pending). Skipped-confirmed: 15 before (mid +5.53c, net +0.30c), 7 on 12-22 (5 marked, mid -2.80c, net -8.50c).
18 new frames, 107 ladder-frames reached G5. Alternative reading: 14 entries <= cutoff (net +0.40c, mid +5.79c) and 6 on 12-22 (5 marked, mid -4.50c, net -10.06c). The 12-22 morning sample is negative under both readings; it is 1 to 5 marked trades and says nothing statistically.

## (6) Second input: perp MID/cs instead of REF/cs (whole pipeline refit)
ref and mid differ by a median -0.012% (perp-open frames; max |.| 0.72%). Primary S = ref: 8 entries, net **-2.61c**. S = mid: 9 entries (7 ladders; 8 marked), net **-3.48c** (bootstrap [-8.37c, +1.07c], 6 clusters, not testable). **Sign does not change; the trigger set does**: 6 common, 2 ref-only, 3 mid-only (the ref-only
pair are the two with share 0.478 and 0.4995). Common-set net -3.78c (n = 5). Both inputs come from the same exchange's perp quote, so this is a weak independence check.

## (7) First possible entry after a seat
`config/fund.json` `tick.history_ticks` = 48, slow 30 min. `engine/runner.py` loads the last 48 recorded snapshots (ts < now) and appends the live frame: 49 frames, about 24 h; the rule needs 2. Frame k-1 is the previous slow-tick snapshot, recorded
whether or not the bot existed, and the runner seats a bot before the strategy loop of the same tick, so the **first possible entry is the seating tick itself if it is a slow tick, otherwise the next slow tick (<= 30 min)**; there is no warm-up
(contrast P2-01's 96 bars). Cautions: history frames are the compacted ones (markets with vol24 = 0 are dropped) while the live frame is unfiltered, so a live fit at k can see extra dead-wing rungs the census never had; `ctx.hist` carries markets only, so S at k-1 comes from
`ctx.perp_hist` (24 h tape; the snapshot ref matched it 282/282) and the perp open flag at k-1 exists only in `perp_hist.bars` row[4] (`series()` does not return it).
Rate in this archive: 8 entries in 113 slow frames (0.071 per tick; 5 on the one full weekday, 12-21). Under the literal reading the idea file's "20-50 entries before 12-27" is not supported: at about 2 to 5 a day expect roughly 8 to 20, so 40 entries by 12-27 is unlikely, and 12 distinct ladders needs triggers on most of the ~6 to 7 live ladders on two or more days.

## What was and was not verified
- Fit: my stdlib LM matches the earlier scipy `least_squares` fit on 549 of 550 shared ladder-frames (rel. centre diff <= 2e-4; the 4 above 1e-4 are scipy's looser stopping tolerance); the first version of my LM stuck at a box corner on 3 NATGAS frames and was fixed with a step limit. A coarse global grid finds a lower SSE than my fit on 1 of 748 frames (NATGAS 12-21, 0.2 h to close, excluded by G4). These cross-checks used numpy/scipy and the earlier scripts in a scratch directory; they are NOT in the deliverable script.
- Comparison with the earlier note is approximate: it had 18 non-overlapping trades at >= 4c with +1.44c on 100 lots; the differences are float spread tests, no size gate, the perp-open-at-exit requirement, 100 vs 25 lots, and the classification above.
- Not verifiable here: fills in size (displayed ask size 4, 40 and 40 lots on 3 of 8 entries), that the live bot sees the same frame as the recorded one, ladder trade tape, counterparty, whether the earlier note's "unconfirmed" set was intended to include share >= 1.
