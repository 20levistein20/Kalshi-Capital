# P5: shape-aware fairs for the CPI threshold ladders, Brier filter + maker replay on the Nov 2026 print

*2026-12-11, P5 researcher (Opus), for the P5 PM. Read-only on `data/`. Script (new; the old one is unchanged):
`pods/P5/research/cpi_ladder_shape_replay.py`, run from the repo root. Section 1 was written at 01:30Z, before the
script existed and before any candidate was scored.*

## 1. Pre-declared rules (written before any result was computed)

**Question.** The neighbour-strike probit fair of `2026-12-10-cpi-ladder-maker-replay.md` lost to the strike's own
mid on Brier (0.0701 vs 0.0652). Is there a fair built from the distribution's shape, never from strike k's own book,
that beats the own mid on the same snapshots?

**Data, outcomes, windows, quotes, fills and scoring: identical to the old replay.** Snapshots
`data/snaps/2026-12-09` and `2026-12-10`, the same 71 frames with Nov-ladder markets. The FINAL dict (post-settlement
`get_market` reads from 2026-12-10 19:51-19:52Z) is copied unchanged. Outcomes: headline MoM -0.1, core MoM 0.2,
YoY 3.7, core YoY 2.9. Quote rule (Q 25, edge >= 2c after the maker fee, 1c inside else join), the STRICT fill rule
(floor(min(25, 0.5 x dvol - queue ahead)) when `last(t+1)` is at or through the quote), the engine-like upper bound,
settlement P&L and the 60-min markout are copied line for line. Only the fair function changes.

**Anchor rule (all candidates).** An anchor is a market in the same snapshot, two-sided, with spread <= 2c. Ladder
anchors are the OTHER strikes of strike k's ladder. Strike k's own book is never read by any fair. A fair needs at
least one anchor strictly below k and one strictly above (except candidate b, defined below). No fair, no quote.

**Baseline (B0), reproduced, not a candidate.** The old probit interpolation between the nearest anchors. It must
reproduce 730 rows, Brier 0.0701 vs 0.0652 and 49 strict fills / 1,026 lots / -$164.31, or the new script is wrong.

**Candidate A: linear CDF interpolation in probability space.**
`fair = p_lo + (k - lo)/(hi - lo) x (p_hi - p_lo)`, with p = anchor mid and lo/hi the nearest anchors below/above.
No normality; it puts uniform mass between the anchors.

**Candidate B: exact-bucket bridge (MACRO-007 books).** The KXECONSTAT exact buckets settle on the same 1-dp number:
P(>k-0.1) = P(=k) + P(>k), so
- from below: `f_dn = mid(ladder T(k-0.1)) - mid(exact k)`,
- from above: `f_up = mid(ladder T(k+0.1)) + mid(exact k+0.1)`.

Each leg needs its ladder rung AND its exact bucket to pass the anchor rule (two-sided, spread <= 2c) in the same
snapshot. fair = the mean of the available legs, clipped to [0, 1]. One leg is enough (this is the only candidate not
requiring both sides, because it does not interpolate). Pairing: KXECONSTATCPI to KXCPI, KXECONSTATCPICORE to
KXCPICORE, KXECONSTATCPIYOY to KXCPIYOY, KXECONSTATCORECPIYOY to KXCPICOREYOY. The bucket value is read from the
ticker suffix (the snaps carry no `strike` for these). Coverage is expected to be thin: the engine's snapshot list
carries only some exact buckets, in some frames.

**Candidate C: local-curvature (monotone cubic) interpolation in probit space.** Knots = all ladder anchors of the
snapshot (k excluded), values z = Phi^-1(mid) (mid clamped to [1e-4, 1 - 1e-4], as in B0). Interpolate z at k with a
PCHIP (Fritsch-Butland) cubic Hermite: the slope at each knot is the weighted harmonic mean of the secants on both
sides (0 at a local extremum), using the next-neighbour anchors, and the end knots use the standard one-sided
three-point formula with its monotonicity limits (the `scipy.interpolate.PchipInterpolator` rule, coded by hand).
fair = Phi(z(k)). It stays between the two neighbour mids (monotone) and lets the ladder's local curvature, i.e. its
peakedness, bend the curve. With only two anchors it reduces to B0.

**Metrics, per candidate, on its own (strike, snapshot) set** (rows where the candidate has a fair and the own book is
two-sided, as in B0): n; Brier(fair) vs Brier(own mid); mean |fair - mid|; the same on the own mid in 3-97c; per
ladder. Also the four-way common set (rows where B0, A and C all exist; B on its own, smaller set, with B0 on that set
too). Then the maker replay: quotes, STRICT fills, lots, net P&L, per lot, edge at fill, 60-min markout; the
engine-like rule as an upper bound.

**Pass rule (the only use of this replay).** This is one release: four ladders, four independent outcomes (fewer, as
core MoM and core YoY come from one core print). It cannot establish an edge. It is a filter:
- A candidate whose primary Brier (all rows) is not strictly below the own mid's on the same rows is dead.
- One that is below earns a shadow log at the Dec CPI release (Jan 13 2027), not a bot.
- P&L is reported but does not decide anything.

## 2. Results (`python3 pods/P5/research/cpi_ladder_shape_replay.py`, run 2026-12-11 ~01:35Z)

**Reproduction check: passed.** B0 gives 730 rows, Brier 0.0701 vs 0.0652, and strict 49 fills / 1,026 lots /
-$164.31, the same as the 2026-12-10 replay. 71 frames, 71 windows, edge 2c, Q 25.

**Independent outcomes: one release, four ladders.** That is at most four outcomes, and fewer in practice: core MoM and
core YoY both come from the same core print. Every row below shares those outcomes. Hundreds of (strike, snapshot)
rows do not make hundreds of observations, and **one release cannot establish an edge**.

### Brier filter (each candidate on its own set; lower is better)
| fair | rows | strikes | Brier fair | Brier own mid | fair - mid | mean \|fair - mid\| | rows, mid 3-97c | Brier fair / mid, 3-97c | filter |
|---|---|---|---|---|---|---|---|---|---|
| B0 probit (old) | 730 | 16 | 0.0701 | 0.0652 | +0.0048 | 3.68c | 684 | 0.0744 / 0.0696 | dead (already) |
| A linear-prob | 730 | 16 | 0.1167 | 0.0652 | +0.0514 | 10.09c | 684 | 0.1235 / 0.0696 | **dead** |
| B exact-bucket bridge | 362 | 18 | **0.0466** | 0.0483 | **-0.0018** | 2.35c | 290 | 0.0580 / 0.0603 | **passes (narrowly)** |
| C probit-PCHIP | 730 | 16 | 0.0675 | 0.0652 | +0.0023 | 3.46c | 684 | 0.0719 / 0.0696 | **dead** |

**B on the 265 rows where B0 also has a fair:** own mid 0.0650, B 0.0626, B0 0.0680, A 0.1111, C 0.0660. B also
beats the mid on this subset. 97 of B's rows are strikes with no B0 fair (for example YoY T3.4 and headline T-0.3),
because B needs only one adjacent rung.

**Per ladder (Brier fair vs own mid):**
| ladder | B0 | A | B (rows) | C |
|---|---|---|---|---|
| KXCPI (headline MoM) | 0.0661 vs 0.0472 | 0.1113 vs 0.0472 | 0.0257 vs 0.0218 (29) | 0.0588 vs 0.0472 |
| KXCPICORE (core MoM) | 0.0829 vs 0.1122 | 0.1367 vs 0.1122 | **0.0797 vs 0.1068** (66) | 0.0917 vs 0.1122 |
| KXCPIYOY | 0.0628 vs 0.0492 | 0.1024 vs 0.0492 | 0.0408 vs 0.0371 (207) | 0.0590 vs 0.0492 |
| KXCPICOREYOY | 0.0743 vs 0.0705 | 0.1265 vs 0.0705 | 0.0401 vs 0.0357 (60) | 0.0699 vs 0.0705 |

**B's pass rests on one ladder.** Without KXCPICORE, B scores 0.0392 vs 0.0353 for the mid (296 rows), so it loses.
B beats the mid only on core MoM: its T0.1 and T0.2 rows, both driven by the exact 0.2 bucket trading rich (41-45c)
against the ladder. That is the same single fact the preprint scoring found (exact book right on core 0.2). Dropping
any other ladder leaves B ahead. C beats the mid on core MoM and, by 0.0006, on core YoY, and loses on both headline
ladders.

### Maker replay (rules of the old replay; edge >= 2c, Q 25)
| fair | quotes | STRICT fills | lots | net P&L (fees) | per lot | edge@fill | 60-min markout (lots) | late (<3h) fills, P&L | engine-like: fills / lots / P&L |
|---|---|---|---|---|---|---|---|---|---|
| B0 | 542 | 49 | 1,026 | -$164.31 ($2.11) | -16.01c | +4.50c | -0.17c (832) | 10, -$16.78 | 54 / 1,128 / -$182.25 |
| A | 671 | 73 | 1,609 | -$325.97 ($3.24) | -20.26c | +10.34c | -0.15c (1,309) | 15, -$60.75 | 82 / 1,807 / -$370.30 |
| B | 213 | 19 | 435 | -$24.42 ($0.76) | -5.61c | +3.55c | +0.26c (410) | 2, -$12.17 | 20 / 460 / -$17.51 |
| C | 567 | 51 | 1,130 | -$98.60 ($2.57) | -8.73c | +4.80c | +0.16c (955) | 9, -$24.95 | 55 / 1,231 / -$108.07 |

**Per ladder, strict:**
- B: KXCPI 3 fills / 51 lots / -$5.13; KXCPICORE 2 / 50 / +$10.00; KXCPIYOY 10 / 250 / -$19.88; KXCPICOREYOY 4 / 84 /
  -$9.41.
- C: KXCPI 14 / 302 / -$75.32 (identical to B0: the 13 KXCPI T-0.2 NO fills, -$75.06, are still there); KXCPICORE
  7 / 175 / +$17.25; KXCPIYOY 20 / 480 / -$35.30; KXCPICOREYOY 10 / 173 / -$5.23.

Every fair loses money at settlement. B loses least, but on 19 fills sharing four outcomes. B's largest loser is
KXCPIYOY T3.6 NO (3 fills, -$24.30), the same rung that cost B0 -$48.40. The 60-min markouts are all within
+-0.3c: no candidate is picking off informed flow, and none is being picked off.

**Hand-check row (candidate B).** Snapshot `data/snaps/2026-12-09/0540.json.gz` (12-09 05:40Z), strike
KXCPICORE-26NOV-T0.2:
- Inputs: ladder T0.1 82/83 (mid 0.825), exact KXECONSTATCPICORE-26NOV-T0.2 44/45 (mid 0.445). The up leg is absent:
  T0.3 is 4/5, but exact 0.3 is not in that snapshot.
- B fair = 0.825 - 0.445 = **0.380**. Own mid (T0.2 43/44) = **0.435**. Outcome 0 (core printed 0.2, so ">0.2" is
  NO).
- Same row: B0 0.3518, A 0.4350, C 0.4067.
- Note the exact bid there is 1 contract (`ybs` 1.0). The anchor rule checks spread, not size.

## 3. Limits
- **One release, four outcomes, at most.** The Brier gap that passes B (-0.0018) comes from one ladder. It is a
  filter result, not evidence of edge.
- **B's coverage is set by the engine's snapshot universe.** Exact buckets appear only in some frames. None appear
  12-09 20:28-21:29Z, and the core exact buckets drop out for long stretches. B is scored on 362 rows, against 730
  for the others, so B's set leans to the YoY ladder (207 rows). A live B fair would need the exact books polled
  alongside the ladder.
- **Thin anchors.** The 2c rule ignores size. Exact-bucket touches of 1 contract (as in the hand-check row) count as
  anchors. A size floor was not pre-declared, so none is applied here.
- All the fill-rule generosity of the old replay applies unchanged (whole-window volume credited to our side, about
  5x on the one tape-checked strike).

## 4. Verdict (for the PM)
A (linear) and C (probit-PCHIP) fail the pre-declared Brier filter and are dead. C halves B0's gap (+0.0023 vs
+0.0048) but still loses to the mid. **B, the exact-bucket bridge, passes narrowly:** 0.0466 vs 0.0483 on 362 rows,
and 0.0626 vs 0.0650 on the 265 rows shared with B0. The pass comes entirely from core MoM. Without that ladder B
loses (0.0392 vs 0.0353). Its maker P&L is still negative (-$24.42 strict). B earns a shadow log only.

**Jan 13 shadow log (Dec CPI), record:** every 30-min snapshot from T-36h to close, for each threshold strike:
- the B fair, each leg separately (down / up), with its ladder rung's and exact bucket's bid, ask and sizes;
- the own bid/ask;
- B0 and C (as controls);
- the settled outcome.

Pre-declare the pass as Brier(B) < Brier(mid), with the without-core-MoM cut also reported.
