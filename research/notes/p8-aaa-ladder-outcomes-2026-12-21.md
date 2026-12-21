# P8: AAA gas and diesel ladders against settlement outcomes (2026-12-21)

Author: Quant P8. Paper only, read-only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/` was touched; no strategy was built; no account tool was called.
Script: `research/notes/p8-aaa-ladder-outcomes-2026-12-21.py` (stdlib only, about 2 s, deterministic: run twice from two directories, byte-identical).
Reproduce from the repo root: `python3 -I research/notes/p8-aaa-ladder-outcomes-2026-12-21.py`. Its full output is `p8-aaa-ladder-outcomes-2026-12-21.out.txt`;
every number below is a line of that file. The one non-ledger input is `p8-aaa-ladder-outcomes-2026-12-21.outcomes.json` (see section 0).

## Verdict (read this first)

1. **There is no outcome-based maker edge here that can be defended, and the data cannot show one either way.** The sample is **4 independent subject-days**
   (gas 12-20, gas 12-21, diesel 12-20, diesel 12-21; the daily and weekly ladders of one date are one number), 68 settled rungs on 6 ladders, and **only 8 rungs
   on 3 subject-days were ever priced inside 0.05-0.95**. Gas 12-20 has no live rung at all.
2. **The ladder mid is an excellent predictor on every decided rung and a poor one on the live rung.** All 31 rungs ever priced at 0.90 or more settled YES
   (735 frames; Wilson 95% lower bound 0.89 on rungs); 35 of 37 rungs priced at 0.10 or less settled NO. The two exceptions are **one rung**, the 3.340 strike of
   gas 12-21, on both the daily and the weekly ladder: it was quoted in 31 and 58 frames (17 and 44 of them inside the band, price 1-52c) and settled YES. Brier on in-band two-sided frames is 0.274 with that rung
   and 0.049 without it; over all 1,760 quoted rung-frames 0.0397 with it and 0.0030 without it.
3. **A naive persistence model (latest known AAA level from the previous ladder's decided rungs, uniform in its bracket, plus a random-walk step) beat the ladder on gas and lost to it on diesel,
   for every step size tried.** In-band Brier on identical frames: gas persistence 0.006-0.227 over a step s.d. of 0.1-5c against the ladder's 0.539; diesel persistence 0.117-0.144 against the ladder's 0.054.
   That is two subject-days with opposite signs: no verdict on persistence versus ladder, and the one measured step per fuel is in-sample.
4. **Maker gross on joined bids is the spread cap (+1.63c half-spread, fee 0) plus whichever side the flow happened to hit.** Fill-supported: 32 fills, 1,430 contracts, **+4.51c per contract gross = net**,
   bootstrap SE 10.15c on 2 subject-days, sign flips between them (gas 12-21 +14.57c, diesel 12-21 -13.64c). The pooled quote-level YES-bid edge of +36.2c (NO-bid -33.0c) is the single 3.340 rung;
   without it +8.4c and -4.6c on favourites that all happened to win. Print coverage is 13.2% of volume, so every fill count is a floor.
5. **No rung class shows an outcome-based edge that survives.** 16 of the one-sided class cells exceed 2 bootstrap SE, **0 of 16 are confirmed** by the calibration z that uses the right unit (one outcome per subject-day and strike).
   They are the 3.340 rung, or 2-3 favourites that all won (bootstrap SE collapses to near zero when every resampled outcome is YES).
6. **Bar for a seat:** resolving a true +1.0c per contract at 2 SE from settled outcomes needs about **6,900 independent rung-days** (s.d. 41c per rung-day), at most 2 per calendar day: **9.4 years**.
   So the seat test cannot be outcome-based. It needs a markout against an independent value on live fills (section 5) with settlement outcomes as a non-contradiction check.
7. **MAKER-806: rejected on the evidence** (the evidence is too thin to support, not strong enough to refute; it names the re-open test). Nothing promising showed, so no bot design was written.

## 0. What was measured and a correction to the brief

- **`data/meta/settled.json` holds 3 outcomes, not the AAA ladders:** `KXDIESELD-26DEC21-T5.025` (0), `-T5.020` (1) and `KXDIESELW-26DEC21-T5.02` (1). No AAA gas rung is in it
  (`data/episodes/2026-12-21/settlement.json` holds the same three). The ledger's last frame is 12-21 20:44Z and gas ladders for 12-20 and 12-21 had closed, so I pulled the missing results
  with the public `get_market` tool: **68 calls, one per rung recorded in `data/snaps` for the six ladders that had closed, field `result` (status `finalized`)**, fetched 12-21 21:20-21:21Z.
  They are transcribed into `p8-aaa-ladder-outcomes-2026-12-21.outcomes.json`. The 3 ledger outcomes match the fixture; two calls returned HTTP 429 and were repeated. `get_event_odds` returns no
  markets for a settled event (as P4 found), so only per-ticker `get_market` gives results. The 12-22 daily and 12-28 weekly ladders had not closed and are not scored (770 rung-frames).
- **Settled values (all brackets monotone, no rung disagrees with its neighbours):**

| ladder | rungs (yes/no) | AAA value in | ladder median, first frame | ladder median, last frame |
|---|---|---|---|---|
| KXAAAGASD-26DEC20 | 14 (7/7) | (3.340, 3.345] | 3.3425 | 3.3425 |
| KXAAAGASD-26DEC21 | 12 (9/3) | (3.340, 3.345] | 3.3380 | 3.3377 |
| KXAAAGASW-26DEC21 | 15 (5/10) | (3.340, 3.350] | 3.3372 | 3.3353 |
| KXDIESELD-26DEC20 | 10 (6/4) | (5.055, 5.060] | 5.0574 | 5.0575 |
| KXDIESELD-26DEC21 | 8 (4/4) | (5.020, 5.025] | 5.0268 | 5.0222 |
| KXDIESELW-26DEC21 | 9 (2/7) | (5.020, 5.040] | 5.0265 | 5.0284 |

  Gas did not move between 12-20 and 12-21 (step within -0.5c to +0.5c). Diesel fell 3.0-4.0c in one day. The ladder expected the diesel fall (median 3.1c under the previous level at the 12-20 13:19Z frame) and
  expected a 0.45c gas fall that did not happen.
- **Ledger used:** 89 snap frames (12-19 23:36Z to 12-21 20:44Z, 30-minute grid), 1,760 quoted rung-frames on the six ladders (321 two-sided, 645 bid-only, 794 ask-only), 851 prints from `data/episodes`
  (deduplicated; 1,565 on all AAA/diesel markets incl. the unscored ladders), `data/cache/kalshi_series.json` for fees. In-band = two-sided with mid 0.05-0.95: **155 rung-frames, 8 rungs, 5 ladders, 3 subject-days**
  (diesel 12-20: 7 frames; diesel 12-21: 78; gas 12-21: 70).
- **Fees:** `KXAAAGASD`, `KXAAAGASW`, `KXDIESELD`, `KXDIESELW` are fee type `quadratic`, multiplier 1.0; only `quadratic_with_maker_fees` (KXAAAGASM) charges a maker fee, and all 1,760 rung-frames carry the fee flag `['k', 1.0, 0]`.
  So **a maker pays 0**; a taker pays `ceil(0.07 C p (1-p))`.

## 1. Ladder mid against outcome

Price p is the two-sided mid; a bid-only rung uses its bid and an ask-only rung its ask (a bound). Frames are 30 minutes apart on one rung, so n counts frames, not information; "rungs" and "subject-days" are the clusters.

| p bucket | frames | rungs | subj | mean p | YES rate | rungs YES | Wilson 95% (rungs) | Brier |
|---|---|---|---|---|---|---|---|---|
| 0.00-0.02 | 601 | 36 | 4 | 0.011 | 3.0% | 2/36 | 0.02-0.18 | 0.0292 |
| 0.02-0.05 | 314 | 18 | 4 | 0.021 | 3.2% | 2/18 | 0.03-0.33 | 0.0309 |
| 0.05-0.15 | 19 | 4 | 2 | 0.078 | 78.9% | 2/4 | 0.15-0.85 | 0.6615 |
| 0.15-0.35 | 40 | 4 | 2 | 0.226 | 90.0% | 2/4 | 0.15-0.85 | 0.5491 |
| 0.35-0.65 | 13 | 3 | 2 | 0.437 | 84.6% | 2/3 | 0.21-0.94 | 0.3276 |
| 0.65-0.85 | 29 | 3 | 2 | 0.746 | 86.2% | 2/3 | 0.21-0.94 | 0.1137 |
| 0.85-0.95 | 54 | 4 | 3 | 0.919 | 100% | 4/4 | 0.51-1.00 | 0.0070 |
| 0.95-0.98 | 28 | 5 | 4 | 0.963 | 100% | 5/5 | 0.57-1.00 | 0.0015 |
| 0.98-1.00 | 662 | 30 | 4 | 0.986 | 100% | 30/30 | 0.89-1.00 | 0.0002 |

- **Favourites:** rungs priced at 0.90 or more: 31 of 31 settled YES (Wilson lower 0.89); at 0.98 or more: 30 of 30. **Longshots:** at 0.10 or less 35 of 37 rungs settled NO, and 2 of 36 rungs at 0.00-0.02.
  The 5% to 85% buckets read like a longshot-favourite pattern (YES rates of 79-90% against mean prices of 8-75%), but removing the one rung (gas 12-21 strike 3.340, D and W) empties them: 0 of 34 rungs below 0.02 settle YES,
  the 0.05-0.15 and 0.15-0.35 buckets become 0 of 2 each, and the 0.35-0.65 bucket is 1 of 2. One subject-day is the whole longshot finding.
- **By hours to close** (all quoted frames; the same without the 3.340 rung): 0-2 h 0.0302 (0.0005), 2-6 h 0.0335 (0.0003), 6-12 h 0.0508 (0.0007), 12-24 h 0.0419 (0.0079), 24 h+ 0.0404 (0.0056). In-band frames by bucket are 4, 13, 37, 79, 22 and
  each bucket is 2-7 rungs, so no hours-to-close pattern is estimable beyond "the live rung existed mostly 12 or more hours out and was mispriced all day".
- **The eight live rungs and their whole price paths** (first / min / max / last p; outcome):
  gas 3.335 daily 0.935 / 0.825 / 0.990 / 0.990 YES; **gas 3.340 daily 0.215 / 0.010 / 0.215 / 0.075 YES; gas 3.340 weekly 0.315 / 0.010 / 0.520 / 0.065 YES**; gas 3.345 daily 0.055 / 0.010 / 0.055 / 0.020 NO;
  diesel 5.055 (12-20) 0.945 / 0.910 / 0.980 / 0.980 YES; diesel 5.020 daily 0.900 / 0.875 / 0.980 / 0.875 YES; diesel 5.025 daily 0.670 / 0.015 / 0.670 / 0.025 NO; diesel 5.020 weekly 0.735 / 0.525 / 0.975 / 0.850 YES.
- **The miss:** the AAA national average was 3.341-3.345 on Dec 20 and again on Dec 21; the daily ladder priced a 0.5c fall (3.340 rung at 0.215 at 13:19Z, 0.01-0.02 from 21:58Z to 04:24Z, 0.075 at the last frame 04:54Z) and
  the weekly ladder's last-frame median sat 0.97c under the settled bracket midpoint. The 12-20 ladder's own decided rungs had shown the level since 04:40Z that morning.
  Diesel is the counter-example: the ladder priced a 3.1c fall and got 3.5c.

## 2. Naive persistence

Fair for "AAA on day d above K" = P(U + e > K) with U uniform on the latest known level bracket and e normal with s.d. s, clipped to [0.01, 0.99]. The level is the previous ladder's decided rungs (priced 0.95 or more / 0.05 or less)
at its last frames before close (12-20 04:40Z for both fuels), which is public in the ledger from that moment; the settled bracket is identical (printed check: A==B for all four anchors), so no settlement timing is leaned on. Daily 12-21 and weekly 12-21 both
anchor on the daily 12-20 level; the two 12-20 ladders have no earlier ladder in the ledger and are not scored, nor are weekly frames before 04:40Z (128 of 155 in-band frames are scored).

- **Step size.** The ledger holds one adjacent day pair per fuel: gas (-0.5c, +0.5c), diesel (-4.0c, -3.0c). Using them as s (gas 0.5c, diesel 3.5c) is **in-sample**: it is the day being scored. The only ex-ante ledger step is the 30-minute change of the
  ladder-implied median before 04:40Z scaled by sqrt(48): gas 0.14c, diesel 1.34c per day (20 changes each, an upper bound on independence). So I report a grid.
- **Result, in-band two-sided frames, identical rows:** pooled ladder 0.2815 vs persistence 0.1044 at the measured s.d. (0.0816 at the ex-ante s.d.; 0.0793-0.1726 over s of 0.1-5c). By fuel:

| s.d. (c) | gas persistence (ladder 0.5389) | diesel persistence (ladder 0.0544) |
|---|---|---|
| 0.10 | 0.0057 | 0.1442 |
| 0.50 | 0.0902 | 0.1442 |
| 1.00 | 0.1509 | 0.1442 |
| 2.00 | 0.1951 | 0.1328 |
| 3.50 | 0.2174 | 0.1169 |
| 5.00 | 0.2268 | 0.1248 |

  The ladder beat persistence on diesel 12-21 (a 3.5c move that the ladder had priced) and lost badly on gas 12-21 (the 3.340 rung; persistence 0.684 against the ladder's 0.01-0.2, outcome YES).
  Paired squared-error difference (persistence minus ladder) -0.177, bootstrap SE 0.18 on 2 subject-days (0.13 on 4 ladders): not significant, persistence "better" in 76% / 92% of resamples. On **all quoted rows**
  (including the decided tails) persistence is worse than the ladder at every s: 0.0888 vs 0.0468 at the measured s.d. (0.1175 at the ex-ante one), because the market prices decided rungs at 0.99 and the persistence fair cannot.
- **Reading:** at a one-day horizon the ladder is a random-walk fair plus a drift view from wholesale. Its drift view was right once (diesel) and wrong once (gas). This is the same picture P4 reached from EIA history
  (`p4-passthrough-calibration-2026-12-21.md`: no skill against a random walk at short horizons, a modest gain at 7 days) and the question belongs to P4's pass-through bots, not to a quoter. I did not duplicate that work.

## 3. Maker economics on joined bids, in-band rungs

- **Spread and size** (155 in-band frames): spread mean 3.26c, median 2.0c, p10 1.0c, p90 6.0c; 29.7% of frames at 1c, 45.8% at 3c or wider (gas daily mean 1.81c, gas weekly 2.55c, diesel daily 4.79c, diesel weekly 3.49c).
  Displayed size at the touch: YES bid median 93 contracts (p10 2, p90 1,122), YES ask median 1,000. **Volume** on an in-band rung in the following 30 minutes (cumulative-vol change, 151 windows): median 218, p25 46, p75 1,476, p90 3,293 contracts; 14 windows with none.
  In-band windows carry 23.5% of the 677,652 contracts traded across all scored windows of these six ladders; the rest trades on decided rungs.
- **Coverage (as MAKER-804):** the tape holds 20,985 contracts against a cumulative-volume change of 159,498 on the in-band windows, **13.2%** (diesel daily 18.2%, diesel weekly 17.4%, gas daily 16.5%, gas weekly 4.6%); 88 of 155 in-band windows (56.8%) have no recorded print.
  The weekly ladders were already trading before the ledger began, so their cumulative volume is partly outside the window; all fill counts are floors.
- **Replay rules** (`engine/broker.py`, read, not imported): a post-only bid at the best YES bid or the best NO bid (1 - ask), refreshed each frame (queue restarts; the live broker keeps queue position), hit by a taker on the other side at or through the limit, 50% of each print,
  at-level prints first consume the displayed size at the touch, 100 lots per side, window to the next frame, fee 0. No ledger fill exists on these series (`data/fills` has none), so the replay is checked by hand (two fills traced print by print), not against live fills.
  Prints stamped just after the tick start flatter fills (LESSONS: quotes go live 91-121 s later); with a quote live only 150 s after the tick start 24 fills / 989 contracts (69%) remain, edge +8.71c.
- **Quote-level, joined bid held to settlement, all 155 frames** (identity: YES-bid edge = half-spread + (outcome - mid), NO-bid = half-spread - (outcome - mid); the two average to the half-spread, 1.63c, which is a cap and not a measured edge):

| | frames | YES-bid | NO-bid | half-spread | outcome - mid |
|---|---|---|---|---|---|
| all in-band | 155 | +36.22c | -32.96c | +1.63c | +34.59c |
| gas 12-21 (D and W) | 70 | +69.77c | -67.50c | +1.14c | +68.64c |
| diesel 12-21 | 78 | +8.67c | -4.45c | +2.11c | +6.56c |
| diesel 12-20 | 7 | +7.71c | -5.29c | +1.21c | +6.50c |
| without the gas 3.340 rung | 94 | +8.40c | -4.55c | +1.93c | |

- **Fill-supported (floor):** 32 fills (15 YES-bid, 17 NO-bid), 1,430 contracts on 2 subject-days: **gross +$64.48 = +4.51c per contract, fees $0, net +4.51c** against a half-spread of 2.03c in those windows. YES-bid fills +45.09c on 769 contracts (mean limit 0.289),
  NO-bid fills -42.71c on 661 (mean limit 0.427). By subject-day: gas 12-21 +14.57c (22 fills, 920 contracts, +$134.03), diesel 12-21 -13.64c (10 fills, 510 contracts, -$69.55). Subject-day bootstrap SE 10.15c (G=2), ladder-cluster SE 19.14c.
  53% of the contracts (756 of 1,430) are on the two gas 3.340 rungs: 463 contracts bought on YES-bids (+$395.17) and 293 sold on NO-bids (-$238.68), net +$156.49 = +20.70c, which is the 170-contract imbalance of which side was hit on a rung that settled YES. Had these series charged the KXAAAGASM-style maker fee it would be $3.27, 0.23c per contract; a taker exit instead of holding would cost 0.89c per contract in fees plus the spread.
- **Who pays (every recorded print, outcome-scored, floor sample):** on prints priced 0.05-0.95 (334 prints, 40,527 contracts) the **takers** earned +12.68c per contract gross before fees, i.e. the makers lost 12.7c: gas 12-21 +16.42c (29,286 contracts, 59% taker YES buys), diesel 12-21 +2.16c, diesel 12-20 +8.29c.
  Takers who bought YES in-band earned +77.6c (mean price 0.224), takers who bought NO lost 48.5c (mean YES price 0.320). On the tails, takers net about zero before fees: 0.00-0.05 +0.30c, 0.95-1.00 -1.11c. In this sample no counterparty who keeps paying showed up in the live band;
  the sign is one subject-day's, not a finding.
- **Tails, outside the requested band (P4's re-open condition):** rung-frames with a 2c YES ask and no bid above 1c: 352 frames on 19 rungs, YES 6.2% of frames, **2 of 19 rungs settled YES** (Wilson 95% 2.9-31.4%), on 1 of 4 subject-days. P4's condition ("clearly below 1%") is **not met**;
  nor is it refuted: the interval is one subject-day wide. A 1c YES bid under those asks: quote-level +5.14c (SE 8.07c), 7 supported fills (500 contracts) at +36.8c, all from the 3.340 rung. A 1c NO bid on 0.97-0.98 favourites (selling YES at 99): -1.02c per contract, 3 fills.

## 4. Do any rung classes show an edge of at least 2 SE?

Classes: position (two lowest or highest listed strikes versus interior), moneyness (mid 0.25-0.75 versus wing), hours to close (4 buckets), fuel, tenor, spread (3c or wider versus 2c or narrower); 15 classes, tested one side at a time
(the average of the sides is the half-spread). Cluster bootstrap, 20,000 resamples, seed 20261221: resample whole subject-days (G at most 3) and, separately, whole ladders (G at most 5, overstating independence because D and W of a date are one number). A t is printed only for G of 3 or more.
Added, because the bootstrap cannot see binomial noise when resampled outcomes are all alike: **z_bin = sum(outcome - mean mid) / sqrt(sum mid (1 - mid))** with one outcome per subject-day and strike (K outcomes), a calibration test of "the mid is fair".

- **16 cells exceed 2 bootstrap SE** (YES-bid and NO-bid of: all in-band, interior, wing, more than 12 h, 6-12 h, 2-6 h, under 2 h, spread 2c or narrower), with opposite-signed YES and NO edges of about the same size. **Zero are confirmed by z_bin** (+0.51 to +1.62, K = 3 to 6; 2-6 h and under 2 h have K = 2, undefined).
  The subject-day scheme gives exactly two flagged cells (spread 2c or narrower: YES-bid +44.33c t +2.16, NO-bid -42.88c t -2.09; z_bin +1.39, K = 6). 2-6 h shows t +18.45 on three rungs that were all favourites priced about 0.93 that all won: that is a collapsed SE, not a result.
- **Without the gas 3.340 rung** (4a-ex in the output) the ladder-cluster flags that remain are favourites at 0.85-0.95 that settled YES (wing YES-bid +9.32c t +4.60; spread 2c or narrower +10.64c t +2.97) with z_bin of +0.09 and +0.31. Four favourites priced 0.83-0.94 all winning has probability about 0.64 under calibration.
- **Fill-supported by class** (4b): 11 classes have fills on 2 subject-days, none on 3, so no SE is defined; the point estimates range from -50.2c (ATM, 2 fills) to +39.6c (6-12 h), all sign-unstable by construction.
- Multiplicity: 15 classes by 2 sides by 2 schemes plus 15 fill-level cells; about 1 in 20 would exceed 2 SE by chance, and the cells are not independent.
- **Leave-one-subject-day-out** (4c): removing gas 12-21 takes the pooled YES-bid edge from +36.22c to +8.59c; removing either diesel day leaves it at +37.6c or +64.1c. The result is one subject-day.

## 5. What a seat would need

- One contract held to settlement has an outcome s.d. of 38.4c (YES bid) and 40.2c (NO bid) on these rungs (62.4c across the supported fills); the rung-level mean YES-bid edge has s.d. 41.4c across the 8 rungs.
  To resolve a true edge e at 2 SE the number of independent units is n = (2s/e)^2: **e = 0.5c: about 27,400 rung-days; 1.0c: 6,856; 2.0c: 1,714**. Independent units arrive at no more than 2 per calendar day (gas and diesel; fuels co-move through wholesale),
  so +1.0c needs at least 3,428 days = **9.4 years** of ladders; even +2.0c needs 2.3 years.
- Therefore **outcome evidence cannot be the gate for a maker here**; the gate must be a markout against an independent value on live fills, plus settled outcomes as a non-contradiction check. Concretely (re-using the thresholds the desk and P4 already wrote down, none new):
  (a) at least 200 live fills on `ctx.trades` (P4's re-open) and at least 1,500 contracts with no rung over 40% (MAKER-804's), (b) a bid-marked +1-step markout of at least +0.5c per contract with a CI above zero,
  (c) settled maker P&L not concentrated: no subject-day over half of net, and (d) the FUND.md section 6 bar for any graduate (30 days live, 50+ settled trades, Sharpe 1.5, DSR 0.95, drawdown 5%).
  Today the ledger supports 32 floor fills on 2 subject-days and 13.2% tape coverage; a live bot must call `ctx.watch` on its live rungs to see prints at all (LESSONS, P4-01).
- Capacity for context only: in-band windows carry a median 218 contracts per 30 minutes per rung at displayed size of 93 on the bid; in-band volume totals 159,498 contracts over 3 subject-days; a fee-free maker's cap is the half-spread, 1.6c on average,
  against takers who in this sample earned 12.7c per contract on the same prints.

## 6. What could not be measured

- Any statistical statement about persistence versus ladder, or about a class: the unit is a subject-day, there are 4 (2 per fuel) and one day pair per fuel for the step size.
- Adverse selection at the bot's own cadence: frames are 30 minutes, fills are replayed from a tape that holds 13.2% of volume (4.6% on the gas weekly) and no ledger fill exists on these series to validate the replay.
- Weekday versus weekend: 12-20 was a Sunday and 12-21 a Monday; all ladders here span one weekend into one Monday.
- Whether the gas 12-21 miss is a persistent ladder bias (a drift prior of about -0.5c to -1.0c per day, CROSSTENOR-403) or one wrong day; that needs consecutive outcomes, and the P4 pass-through work (EIA history) is the right instrument for the drift.
- The hours-to-close pattern: in-band frames per bucket are 4, 13, 37, 79 and 22 on 2-7 rungs.
- The fixture needs a manual `get_market` pull per new ladder; the script's `PREV` mapping is hard-coded to these six ladders and must be extended for later days.

## Sources
Ledger files read: `data/snaps/*/*.json.gz` (89), `data/episodes/*/steps.jsonl.gz`, `data/episodes/2026-12-21/settlement.json`, `data/meta/settled.json`, `data/cache/kalshi_series.json`, `data/fills/*.jsonl` (no AAA or diesel fills), `data/health.json`.
Repo files read: FUND.md, roles/_COMMON.md, LESSONS.md, STRATEGY_GUIDE.md section 5, pods/P8/CHARTER.md, `research/notes/commodity-universe-2026-12-19.md`, `research/ideas/MAKER-804.md`, `research/notes/p4-passthrough-calibration-2026-12-21.md`,
`research/notes/p4-ladder-maker-economics-2026-12-21.md`, `engine/broker.py`, `engine/fees.py`, `config/fund.json`. Public connector tools used: `get_market` (68 results, fixture), `get_event_odds` (one call, returned no markets).
