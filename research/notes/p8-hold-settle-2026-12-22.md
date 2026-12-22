# P8 hold-to-settlement of the simulated passive fills, and the calibration of the ladders — 2026-12-22 (research, read-only)

Author: researcher, desk P8 (flow and market making). A measurement, not a trading claim. Everything below is printed by `research/notes/p8-hold-settle-2026-12-22.py` (`python3 -I research/notes/p8-hold-settle-2026-12-22.py` from the repo root, about 20 s, deterministic, fixed seeds, reads only `data/` plus `engine/fees.py` imported read-only with bytecode off, writes nothing). The exact output is `research/notes/p8-hold-settle-2026-12-22.out.txt` (run twice, byte-identical, md5 fc67aefc…). Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was touched; no network, no Kalshi tool. Numbers are script output unless tagged INFERENCE.

## 1. Verdict

**Held to settlement the simulated fills lost money on this one day, but the loss is not distinguishable from zero at the requested clustering, it is mostly the day's drift on a net-short-YES book rather than evidence of adverse selection, and the ladder is not detectably better or worse calibrated than the perp-implied fair. Nothing here is edge, in either direction.**

1. **Hold P&L.** Variant A (one tick inside the touch, fill at or through, 10 lots, the markout script's base) has 208 fills; **75 fills / 530 contracts** sit on rungs with a result in `data/meta/settled.json`: **54 fill-runs, 46 (event, frame) clusters, 4 ladder-events (Brent, copper, gold, WTI of 12-21), 13 distinct settled rungs, one settlement day (2026-12-21)**. Gross hold-to-settlement P&L is **-11.02c per contract** (cluster-bootstrap 95% by event x rung-run: -22.80 to +1.98; by event x rung, 13 clusters: -23.24 to -0.20; event-level t interval on the 4 event means, which is the honest one: -30.88 to +2.77). Maker fee is 0 (market `fee` field `['k', 1.0, 0]`); a taker would add 1.31c. The ladder's own price at posting implied **+0.40c**. The next-frame-mid markout on the same fills is -4.58c [-7.37, -1.99], so holding to settlement was 2.4x worse than the 30-minute mark.
2. **Why it is negative.** The result beat the ladder mid on both sides: realised YES frequency minus posting mid is **+15.9c on bid fills** (long YES, 26 fills) and **+26.2c on ask fills** (short YES, 49 fills; CI +14.8 to +36.2). The sim ended net **short 158 YES contracts** (186 long, 344 short) on a day on which YES won on 10 of the 14 settled rungs. Bid fills earned +16.25c, ask fills -25.76c; weighting the two sides equally gives -4.75c. INFERENCE: this is the day's upward drift hitting an unbalanced book, not a measured flow cost.
3. **Calibration.** On the 14 settled rungs (46 two-sided rung-frames at 12/6/3/1h before close, 4 events) the ladder mid has **Brier 0.0790**, naive 50% 0.2500 (a trivial benchmark: most rungs are far from the money), perp-implied lognormal fair (raw ref) **0.0881**, perp fair with a causal offset **0.0872** (45 rung-frames, 14 rungs). Ladder minus raw perp fair: -0.0073 [-0.0658, +0.0340]; minus perp+offset: -0.0065 [-0.0247, +0.0089]. **Neither difference is distinguishable from zero.**
4. **Longshots.** Untestable: mid <= 0.10 at 3h/1h has 2 rung-frames (0 YES, 0.11 expected); mid >= 0.90 has 9 (9 YES, 8.69 expected). Nothing to report beyond "consistent with calibrated, no power".
5. **Scope.** One settlement day, 4 events, 13-14 rungs, and the rungs are the ones `settled.json` happens to hold (those next to the settle). Several intervals use few clusters (the event-level percentile bootstrap on 4 clusters is too narrow and is shown only next to the t interval). The earliest more data exists: 12-22 ladders settle 22:00Z (WTI 23:30Z) and the engine writes them to `settled.json` about 2 minutes later (12-21 stamps: 22:01:59Z Brent/copper, 22:11:59Z gold, 23:36:00Z WTI); Thursday 12-24 adds the weekly identities. See section 7 for what would decide it.

## 2. Counts

| step | variant A | B | C |
|---|---|---|---|
| quote-sides posted | 9,180 | 9,180 | 6,562 |
| fills (original markout script) | 208 (1,474 ctrcts) | 188 | 110 |
| reproduction check | 208 / 1,474 match the original out file (assert in the script) | | |
| fills on a rung with a result in `settled.json` | **75 (530 ctrcts)** | 66 (481) | 44 (328) |
| (event, frame) clusters / fill-runs | 46 / 54 | 45 / 47 | 32 / 34 |
| ladder-events / distinct settled rungs | 4 / 13 | 4 / 13 | 4 / 12 |

`settled.json` has 17 ids; 14 are in the six series (Brent 88 YES, 89/89.50/90 NO; copper 5.42/5.44/5.46/5.48 YES; gold 3608, 3618 YES; WTI 80.49/80.99/81.49 YES, 81.99 NO); 3 are diesel/AAA (not in scope). The newest processing stamp is 12-21 23:36Z, so **no 12-22 ladder has a result yet** and the whole sample is the 12-21 events. 133 of 208 fills are dropped because their rung is not in `settled.json` (23 of them silver/natgas, which have no result anywhere). Kept fills were posted on 12-20 and 12-21 (UTC) and all settle on 12-21. By series: gold 8 fills / 2 rungs, WTI 33 / 4, Brent 15 / 3, copper 19 / 4, silver and natgas 0.

A fill-run is a run of consecutive frames with a fill on one rung and side (a gap of more than 2 frames starts a new run). Fills in a run share one outcome, so the run is the smallest honest cluster; events are the largest.

## 3. Hold-to-settlement P&L (variant A, cents per contract, contract-weighted)

Hold = result - L for a YES buy at L, (1 - result) - (1 - L) for a NO buy at 1 - L. "Implied" = the ladder mid at the posting frame minus the fill price, side-signed: what the ladder said the fill was worth. "Hold - implied" = side-signed (result - mid): the ladder's miss at the fill. CIs are 95% percentile cluster bootstraps by run (10,000 draws).

| row | fills | ctrcts | runs | events | implied | hold [95% CI] | hold - implied [95% CI] |
|---|---|---|---|---|---|---|---|
| all | 75 | 530 | 54 | 4 | +0.40 | -11.02 [-22.70, +2.02] | -11.42 [-23.10, +1.57] |
| bid fills (long YES) | 26 | 186 | 19 | 4 | +0.37 | +16.25 [-1.87, +34.20] | +15.88 [-1.75, +34.22] |
| ask fills (long NO) | 49 | 344 | 35 | 4 | +0.43 | -25.76 [-35.72, -15.00] | -26.18 [-35.92, -14.88] |
| gold | 8 | 71 | 7 | 1 | +0.59 | -14.25 [-42.45, +16.75] | |
| WTI | 33 | 229 | 23 | 1 | +0.27 | +0.37 [-20.22, +20.86] | |
| Brent | 15 | 109 | 13 | 1 | +0.43 | -17.54 [-32.13, -3.92] | |
| copper | 19 | 121 | 11 | 1 | +0.52 | -24.79 [-37.51, -5.96] | |
| >12h to close | 18 | 122 | 17 | 4 | +0.52 | -16.10 [-33.98, +4.42] | |
| 3-12h | 49 | 334 | 34 | 4 | +0.31 | -4.20 [-19.41, +11.53] | |
| <3h | 8 | 74 | 4 | 3 | +0.64 | -33.41 [-54.25, -8.00] | |

Cluster levels for the pooled -11.02c: event x rung-run (requested) 54 clusters [-22.80, +1.98]; event x rung 13 clusters [-23.24, -0.20]; event 4 clusters [-23.06, -2.08] by percentile bootstrap (too narrow with 4 clusters: P(a resample is all WTI) is small, so the lower end cannot be trusted) and [-30.88, +2.77] by a t interval on the unweighted event means (-17.54, -24.79, -14.25, +0.37). Taker-fee-net: -12.32 [-24.14, +0.63]. Variants: B -10.41 [-23.17, +3.50] (66 fills), C -14.57 [-26.13, -1.73] (44 fills); the same answer.

**Reading.** Fill price was one tick inside the touch, so the ladder's own pricing says a fill is worth about +0.4c (half-spread-like); the realised value is -11c with an interval that includes both 0 and -23. By sign, the loss is concentrated in ask fills, and an ask fill is a short-YES position that loses when the underlying drifts up through the rung, which it did (Brent perp 88.18 to 89.2 over the last 12 h, WTI 81.04 to 81.67 by 3h). A sample that fills 49 asks and 26 bids on a rising day loses by construction of the book, whatever the flow. The only direction-free number here is the side-balanced -4.75c, and its uncertainty is as wide as the others.

**Sensitivity: derived results.** `settled.json` holds only the rungs next to the settle, which selects fills on the outcome. For Brent (settle in (88, 89]) and WTI (settle in (81.49, 81.99]) the results of every other rung follow by monotonicity of the "above K" rule; adding the 12 variant-A fills on such rungs (100 contracts, 5 rungs, 10 runs) gives -14.18c [-28.73, -0.85] for those fills alone and **-7.41c [-19.53, +5.44]** for all 60 Brent+WTI fills (bid +13.04 [-7.74, +34.10], ask -18.95 [-29.68, -7.46]). Same sign and size, still not distinguishable from zero. These derived results are not in `settled.json`; the script labels them.

## 4. Calibration of the ladder (12h / 6h / 3h / 1h before close)

**Sample S1 (primary):** the 14 settled rungs, one row per rung-frame at the snapshot nearest close-12/6/3/1h (all within 24 min of target; actual offsets +0.6, +8.6, +12.8 and -15.1 min for Brent/copper/gold, +3.0, +10.6, +14.9 and -12.0 min for WTI): 56 rung-frames, of which 46 have a two-sided mid (the rest are deep in the money with a bid and no ask). 4 events, 14 clusters (event x rung; the same rung appears at up to four horizons).

Reliability, five bins by mid, pooled over horizons:

| mid bin | n | clusters | mean mid | YES freq | freq - mid |
|---|---|---|---|---|---|
| [0.0, 0.2) | 11 | 4 | 0.090 | 0/11 | -9.0c |
| [0.2, 0.4) | 3 | 2 | 0.317 | 3/3 | +68.3c |
| [0.4, 0.6) | 3 | 3 | 0.447 | 3/3 | +55.3c |
| [0.6, 0.8) | 10 | 6 | 0.682 | 10/10 | +31.8c |
| [0.8, 1.0) | 19 | 8 | 0.919 | 19/19 | +8.1c |

Per-horizon tables (counts of 1 to 4 per bin) are in the out file. The ladder separated YES from NO perfectly at 0.2 in this sample, and every bin from 0.2 up resolved YES, so the level was too low on a day that finished above where it was centred. 14 clusters on one day cannot say whether that is miscalibration or the day.

Brier (clipped to [0.01, 0.99] for the fairs; difference CIs are cluster bootstraps by event x rung, negative = ladder better):

| comparison | n (clusters) | ladder | other | ladder minus other [95% CI] |
|---|---|---|---|---|
| naive 0.50 | 46 (14) | 0.0790 | 0.2500 | -0.1710 [-0.2134, -0.1259] |
| perp fair, raw ref | 45 (14) | 0.0807 | 0.0881 | -0.0073 [-0.0658, +0.0340] |
| perp fair + causal offset | 45 (14) | 0.0807 | 0.0872 | -0.0065 [-0.0247, +0.0089] |

By horizon (S1, rung-frames; ladder / perp raw / perp+offset): 12h n=14 0.1153 / 0.0827 / 0.1139; 6h n=14 0.0891 / 0.0875 / 0.0999; 3h n=9 0.0309 / 0.0725 / 0.0552; 1h n=8 0.0616 / 0.1160 / 0.0545 (the WTI 1h frame at 22:17Z has the perp closed, so no fair). By series (ladder / perp raw): Brent 0.0568 / 0.1103, WTI 0.1373 / 0.1605, gold 0.0783 / 0.0602, copper 0.0635 / 0.0368. Mean (ladder mid - raw perp fair): Brent -0.182, WTI +0.030, gold -0.050, copper -0.060.

INFERENCE: the raw perp fair is better than the ladder at 12h (the ladder centre sat low and the day rose) and worse at 3h and 1h, where the ladder has absorbed the settle-source information the perp ref lacks (Brent worst: ref 89.22 at 1h against a settle at most 89.00). That crossover is two-event, one-day pattern, not an estimate.

**Sample S2 (sensitivity, derived results for Brent and WTI full ladders):** 42 two-sided rung-frames, 21 clusters, 2 events: ladder 0.0615, naive 0.2500, perp raw 0.0732 (41 rows), perp+offset 0.0716; ladder minus perp raw -0.0103 [-0.0686, +0.0365], minus perp+offset -0.0086 [-0.0247, +0.0043]. Same picture. At 12h perp raw 0.0529 vs ladder 0.0883 (n=21); at 3h ladder 0.0065 vs 0.0856 (n=5).

### How the perp fair was built (no look-ahead; asserted in the script)

- Fair = P(S_T > K) = 1 - Phi((ln(K/F) + sigma^2 T / 2) / (sigma sqrt(T))), zero drift, F = snapshot perp `ref`/`cs` at the frame, T = (market `close`/`exp` - frame ts) in clock hours. Perp must be `open`, with spread < 60 bps and |mid - ref| < 1%.
- sigma = RMS of the last 48 consecutive-hour log returns of the perp's hourly candle closes, using only candles complete at the frame (candle start + 1 h <= frame ts; asserted). Brent 0.29 to 0.31% per hour, WTI 0.27 to 0.28%, gold 0.15 to 0.16%, copper 0.20 to 0.22%. The newest hour is not yet in it.
- **Basis problem.** The ladders settle on a Pyth 1-minute candle (ICE settle for WTI per the earlier assumption), not on the perp ref. The earlier basis audit [read: p8-basis-audit-2026-12-22.md] found Brent centring about -0.67 below the ref (settled bracket (88, 89] against ref 89.32 at 22:00Z), WTI about 0 when the perp is open, gold about +0.5, natgas -0.11 (no settled rung). A raw ref-based fair carries that basis straight into P(YES); for Brent it is worth about 18c of probability on average.
- **Causal offset.** F + median(ladder-fit centre - ref/cs) over EARLIER frames only (strictly earlier timestamps, same series, front event, perp open-ok, >= 5 two-sided rungs with mid 0.03 to 0.97, centre from a least-squares fit of mid on Phi((c - K)/w), copied from the basis audit). At the targets the offset used 20 to 88 earlier fits (Brent -0.747 at 12h to -0.690 at 1h, n 20 to 41; WTI -0.040 to -0.027, n 23 to 44; gold +0.49 to +0.54, n 67 to 88; copper -0.0077 to -0.0067, n 20 to 39), above the script's minimum of 6, so the sample is not too small by that test, but every earlier frame is from the same two days and the same regime. It is also not independent of the ladder: the offset is the ladder's own earlier centre minus the ref, so "perp + offset" is a hybrid that borrows the ladder's earlier pricing and cannot beat it by much by construction.
- WTI timing: the `close` field is 23:30Z but the ICE print is assumed 19:30Z. With T measured to 19:30Z (floored at 5 min) the WTI raw fair Brier is 0.1617 against 0.1605 with T to close, so it does not change the result; frames at 20:44Z and 22:17Z are after the assumed print.
- Timing noise: ladder quotes in a frame were fetched about 85 to 160 s after the stamp while the perp ref is at the stamp [read, earlier P8 notes; not re-verified].

## 5. Longshot check (mid <= 0.10 or >= 0.90, 3h and 1h before close)

| sample, cell | n (clusters) | mean mid | YES | expected YES | freq - mid |
|---|---|---|---|---|---|
| S1, mid <= 0.10, 3h+1h | 2 (2) | 0.053 | 0 | 0.11 | -5.25c |
| S1, mid >= 0.90, 3h | 3 (3) | 0.955 | 3 | 2.87 | +4.50c |
| S1, mid >= 0.90, 1h | 6 (6) | 0.970 | 6 | 5.82 | +3.00c |
| S1, mid >= 0.90, 3h+1h | 9 (6) | 0.965 | 9 | 8.69 | +3.50c [+2.17, +5.09] |
| S2, mid <= 0.10, 3h+1h | 2 (2) | 0.053 | 0 | 0.11 | -5.25c |
| S2, mid >= 0.90, 3h+1h | 4 (3) | 0.975 | 4 | 3.90 | +2.50c |
| one-sided-quote bound, price <= 0.10, S1 | 7 (4) | 0.038 | 0 | 0.27 | -3.79c |
| one-sided-quote bound, price >= 0.90, S1 | 14 (8) | 0.968 | 14 | 13.54 | +3.25c |
| one-sided-quote bound, price <= 0.10, S2 | 37 (19) | 0.027 | 0 | 1.00 | -2.72c |
| one-sided-quote bound, price >= 0.90, S2 | 35 (18) | 0.981 | 35 | 34.35 | +1.86c |

The CIs in the cells where every outcome agrees are the spread of the resamples, not coverage. The one-sided-quote rows use the only quote present as the price (a bound, not a mid). Under the ladder's own prices the expected YES count in the low cells is 0.1 to 1.0 and in the high cells the expected NO count is 0.3 to 0.7, so a calibrated ladder produces exactly what was seen with probability 0.36 to 0.96 (independence assumed, which is generous). **No evidence of longshot mispricing in either direction, and no power to find any.**

## 6. What is and is not shown

- Shown: on this day the fills' hold-to-settlement value, gross and after maker fees, was negative on average with a wide interval, and the ladder's mids at 12h to 1h were more accurate than a flat 50% by a wide margin and indistinguishable from the perp-implied fair.
- Not shown: any edge, positive or negative, in resting passive quotes or in fading/following the ladder against the perp. One settlement day; 4 events (the effective independent sample for P&L is closer to 4 than 54); selection of rungs by what `settled.json` holds; the markout script's fills are a thin sample of true flow (tape coverage 3 to 25% [read: earlier P8 notes]) at a 50% print fraction; the paper broker's fill rule, not exchange queue priority, decides fills.
- Not tested: silver and natgas (no result anywhere), natgas having by far the largest ref offset.
- The comparison with the markout note: the original -2.88c pooled M_mid is over all 208 fills at the next frame; on the 75 settled fills the next-frame mark is -4.58c and the hold is -11.02c. The gap between mark and hold is what happened after the next frame, mostly the late up-move on the net-short side.

## 7. What more days would decide, and when

- **12-22 events** (Brent, gold, copper, silver, natgas at 22:00Z; WTI at 23:30Z, with the engine writing `settled.json` about 2 to 12 minutes after the first four and about 6 minutes after WTI, per the 12-21 stamps): the earliest new data is the evening of **2026-12-22 (about 23:40Z)**. It gives the first second day, silver and natgas results for the first time, and one more event per series, which would show whether the sign of the hold P&L follows the day's drift (it should flip with it if the book is again net one-sided) or the side-balanced number stays negative.
- **Thursday 2026-12-24** adds the weekly identities (more rungs per event with a common outcome); still one more day, not independent days.
- My rough judgment (not computed): an event-level interval worth stating needs on the order of 10 settled events across the series with fills, i.e. several more settlement days beyond the first two. Whether the passive-quote hold P&L is zero should not be called on fewer than that.
- The Brier comparison needs a settled value or every rung's result, not only the rungs next to the settle: today `settled.json` holds 4, 4, 2 and 4 rungs per event, which both selects on the outcome and drops silver and natgas. Recording the settle value for each closed event would remove the derived-result workaround (an Engineering ask; I did not touch anything).

## 8. Reproduce

`cd /home/claude/kalshi-capital && python3 -I research/notes/p8-hold-settle-2026-12-22.py > /tmp/out.txt` (about 20 s). Fixed seeds; 10,000 bootstrap draws; run gap 2 frames; offset needs >= 6 earlier fits; sigma window 48 hourly returns (min 24); fair clip [0.01, 0.99]. The script asserts that its copied fill simulation reproduces the original 208 fills / 1,474 contracts and that no candle used ends after its frame.
