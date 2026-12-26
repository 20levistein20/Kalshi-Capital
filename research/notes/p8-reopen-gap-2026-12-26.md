# P8 research: what the CME reopen does to a held commodity-ladder rung (2026-12-26)

Desk P8 (flow and market making), quant researcher. Paper money, read only on `data/`. Script: `research/notes/p8-reopen-gap-2026-12-26.py`;
raw output: `research/notes/p8-reopen-gap-2026-12-26.out.txt`. Every number below is copied from that output (tables T0-T19 at the end).

## Answer in plain language

* **The reopen reprices held rungs by a lot more than 1c, but not in a direction a symmetric maker can predict.**
  Over Sunday 22:00Z to Monday ~01:00Z (SUN22, the reopen alone; 8 weekends, 31-39 energy clusters) the mean absolute YES-mid change
  of KXWTI*/KXBRENT* rungs is **9.69c near money** (95% CI 7.95-11.27; SD 4.80; 31 clusters, 59 rungs), **6.99c on the shoulders**
  (5.73-8.27; 33 clusters, 178 rungs) and **2.63c in the wings** (1.93-3.40; 39 clusters, 219 rungs) (T1).
  The same figure for Friday 22:00Z to Monday (PRIMARY, the spec; 7 weekends, 16 energy clusters): 11.66c / 9.79c / 4.21c (T2). That window also carries the
  weekend drift and 2.5 days of time decay, so SUN22 is the cleaner reopen number.
* **Expected adverse gap per contract** (the loss half of the move; averaged over a YES and a NO holder it is half the absolute change):
  SUN22 energy near money 5.27c (YES holder) / 4.42c (NO holder); shoulders 3.77 / 3.22; wings 1.61 / 1.02 (T3).
  PRIMARY energy: near 7.66 / 4.00, wings 2.06 / 2.15 (T7).
  **So against the 1c static edge: a wing rung carries an adverse gap of about 1.0-1.6c (SUN22) or 2.1c (PRIMARY), i.e. the same order as the edge; a near-money rung carries 4-5c (SUN22) or 4-8c (PRIMARY), four to eight times the edge.**
  The share of energy rungs that moved by more than the 2c bid discount (either way) is 90% near money (79-97), 87% on shoulders and 37% in the wings (27-48) in SUN22 (T6).
* **But the average signed gap is about zero**, so there is no measured *expected* loss for a book that holds both sides: YES-holder mean change, SUN22 energy:
  near -0.86c (CI -5.29 to 3.52), shoulders -0.56c (-3.35 to 2.28), wings -0.58c (-1.67 to 0.50) (T3). With the resting bid 2c under the PRE mid, the mid-marked
  marking *cost* is negative (a gain) in energy: wings YES -1.42c (-2.50 to -0.33), NO -2.58c (-3.67 to -1.50); near money YES -1.14c (-5.52 to 3.29), NO -2.86c (-7.29 to 1.52) (T4);
  bid-marked (including rungs whose POST quote is one-sided, marked 0): wings YES -0.27c (-1.36 to 0.80), NO -1.48c (-2.58 to -0.37); near YES -0.03c (-4.41 to 4.37), NO -1.75c (-6.18 to 2.64) (T5).
  Plain reading: the gap is **variance, not drift**. Per contract the reopen can take 5-10c off a near-money lot or add it; the sample cannot separate the mean from zero for near-money lots (CIs span 0 by 4-5c).
  What it cannot show is *fill selection*: the history has no fills, so whether a bid posted during the shut hours fills disproportionately on the side the reopen then moves against is **unmeasured** (my expectation that it does is unverified).
* **A reopen is not abnormal.** Controls with the same measurement over 3 h windows with no reopen: Saturday 14:00Z (futures shut) energy mean abs change 5.80c near / 2.66c shoulder / 0.75c wing (T13; 7 Saturdays, 26-30 clusters);
  Tue-Thu 14:00Z (futures open, events with 12-30 h left) 16.99c / 11.90c / 3.74c (T14; 21-22 days). So the reopen window moves about 1.7x (near) to 3.5x (wing) a quiet shut window
  and less than an ordinary active 3 h session. Carrying a lot through the weekend is mostly carrying it into the first active hours.
* **The three live lots** (newest frame Sat 12-26 03:27Z): Brent T88.50 YES mid 0.400 (near money), WTI T81.49 NO mid 0.330 (shoulder), WTI T80.99 NO mid 0.460 (near money) (T18).
  They are near-money and shoulder, not wing, rungs: the relevant adverse gap is about 3-5c per contract, not 1-2c. The Dec 25-27 weekend itself cannot be scored yet (no POST frame; Dec 25 was a CME holiday).
* **Ladder centre**: the 0.50-crossing strike moved by more than one rung spacing in 44% (14/32 clusters) of energy weekend-events (SUN22) and 53% (34/64) of all main series (T11); PRIMARY 50% (8/16) energy, 47% (17/36) all (T12).
  Only KXWTI (53%, 9/17) has 10+ clusters on its own; every other single series is **uninformative**.
* **Does the ladder move match the perp gap?** Mostly yes for the metals and sometimes no for energy (T15-T17). Perp candles exist only from 2026-11-26, so only 4 weekends can be compared.
  PRIMARY: 11 series-weekend points (3 weekends), correlation 0.96, same sign 91%. SUN22: 26 points (4 weekends), correlation 0.84, slope 0.73, same sign 65%; mean |ladder move| 50.8bp vs mean |perp return| 50.8bp.
  Misses are mostly energy (Dec 4 WTI -33.9bp vs perp +30.3bp; Dec 18 Brent +61.2bp vs perp -6.7bp; Dec 18 WTI +38.6bp vs +2.5bp). Why (a different Brent contract month in the ladder than in the perp, or a stale perp) is **unverified**.
  Both comparisons are **uninformative** under the 10-cluster rule (3-4 independent weekends). Gold and silver perps trade 24/7, so their weekend return includes weekend drift, not just the CME gap.

## Pre-registered design (fixed before the numbers were read)

* Frames: `panel.history_frames` (hourly Kalshi candle frames, ts = end of hour, `yb`/`ya` = closing best bid/ask of that hour, only markets that traded in the hour, sizes 0, no perps; 2026-10-29 to 12-19 04:00Z) then `panel.frames` (recorded, about every 30 min, all active markets; from 12-19 23:36Z).
* Weekends: Fridays 2026-10-30 .. 2026-12-25 (9; the last has no POST yet, so 8 usable). PRE = last frame at or before Fri 22:00Z. POST = first frame at or after Mon 00:30Z (Sunday 23:30Z + 1 h; I read the brief that way). V2330 = first frame at or after Sun 23:30Z (results nearly identical, in the .out.txt).
  **SUN22 (added by me, not in the brief)**: PRE = last frame at or before Sunday 22:00Z, POST as PRIMARY. It is the reopen alone, and it is the only variant that reaches the Dec 18 weekend and the weekly events (see defects 2 and 5).
* Series: KXWTI (the daily WTI ladder; there is no KXWTID), KXWTIW, KXBRENTD, KXBRENTW, KXCOPPERD, KXCOPPERW, KXNATGASD, KXGOLDD, KXSILVERD (main); KXNATGASW, KXGOLDW, KXSILVERW as extras. The WTI/Brent non-ladder products (DIRY, HIGHM, LOWM, MAX, MIN, MON, VSBRENT) are excluded.
* Rung: two-sided quote 0 < yb <= ya < 1 at both frames, event `close` later than the POST frame. Buckets by PRE mid: near 0.40-0.60; shoulder 0.15-0.40 and 0.60-0.85; wing 0.03-0.15 and 0.85-0.97.
* Cluster = (weekend, event); 4000 draws, seed 826, percentile 95% interval of the mean over rungs of the resampled clusters. Fewer than 10 clusters = **uninformative**. Pooled rows also get a weekend-clustered interval (8 weekends, which is below 10 and so strictly uninformative: all commodities and the nested daily events of one weekend share the gap); e.g. SUN22 energy wings [1.86, 3.82], near [7.01, 11.62].
* Maker: buy the held side at PRE mid - 2c, hold to POST; mid-marked or bid-marked (POST best bid of the held side); cost = -P&L in cents per contract, no fees, no fill model.
* Per-series informativeness: only pooled ENERGY, pooled ALL and KXWTI (SUN22) reach 10 clusters in every bucket; every other single series row is **uninformative**. Series rows (including the SD and CI per bucket) are in T1 and T2.

## Data defects (all printed in T0 and T19)

1. History frames are one closing quote per hour for markets that traded that hour, no depth. PRIMARY PRE frames hold 119-337 markets (Nov 27: 145, Thanksgiving). Staleness and spread: spreads at PRE reach a 99th percentile of 95c in KXCOPPERD and 67c in KXNATGASD (PRIMARY); a SPREAD10 variant (spread <= 10c at both ends) is in the .out.txt.
2. History holds only markets that settled before 2026-12-19, so events open at POST of the Dec 18 weekend are absent from the Friday 22:00Z history frame: **PRIMARY has 0 clusters for Dec 18** and 7 usable weekends. SUN22 uses recorded frames for that weekend (8 weekends).
3. The Dec 25 weekend has no POST yet (newest frame Sat 12-26 03:27Z) and is excluded. Dec 25 was a CME holiday.
4. Gaps: hist to recorded 19.6 h (Sat 12-19 04:00 to 23:36); recorded Mon 12-21 01:03 to 01:50 (0.8 h), after the POST frame (Mon 00:32) so it does not touch the reopen frames. 1229 of 1229 hourly history frames present, all aligned; no frame has ok != True.
5. Weekly events open after Friday's close, so they are absent from the Fri 22:00Z PRE frame: PRIMARY has 0 KXWTIW clusters and 1 each (Oct 30 only) for KXBRENTW, KXCOPPERW, KXNATGASW. KXWTIW is mostly a bracket ladder (in the Dec 17 history frames 313 'B' rung-appearances vs 23 'T'), so it has almost no ladder centre, and has not been seen since Thu 12-24 19:18Z (its Dec 25 weekly is gone; I did not check whether it was renamed - unverified).
6. Mixed sources on Dec 18 (PRIMARY PRE is a hist candle frame, POST is a recorded frame), and the history's POST frame is the closing quote of the Mon 00:00-01:00 hour; the 00:30Z cut is therefore 01:00Z in 7 of 8 weekends.
7. Rungs dropped for a one-sided quote: PRIMARY 127 (two-sided PRE, one-sided POST) + 23 + 56; SUN22 52 + 29 + 106. Rungs that lose their bid after the reopen are exactly the collapsed wings, so the two-sided mid statistics understate the wing gap; T5/T9 mark a missing bid at 0 (energy wings: 1% of YES holders and 0% of NO holders in SUN22 have no POST bid; PRIMARY 11% / 5%).
8. Perp candles start 2026-11-26 02:00Z: no perp comparison for the Oct 30 - Nov 20 weekends. Nov 27 energy candles stop 2 h before the 22:00Z close (early close). No Sun 23:00 candle exists for energy perps (so no isolated reopen-hour return); candles for energy end 2026-12-24 19:00Z. Gold/silver perps trade 24/7.
9. Frozen ref: in the recorded frames the `ref` of the WTI, Brent, HH, copper and silver perps is unchanged between consecutive frames in 98% of shut-window pairs (56 pairs) vs 25-29% otherwise; gold's ref moves (21% unchanged). Only 561 of 3190 perp records carry a `ref_ts`. I did not use `ref`.
10. Ticker pattern: no change of pattern inside the window for the main series (all first seen 10-29), except the KXWTIW disappearance in item 5. KXBRENTMON, KXBRENTHIGHM and similar families appear only in recorded frames (not used).
11. Time decay and time to close differ between PRE and POST, and the PRIMARY window is 59 h: the PRIMARY mids contain weekend drift and decay as well as the gap. The SUN22 window is 3 h (2.57 h on Dec 18).
12. Control caveat: the midweek control uses events with 12-30 h to close, the Saturday control all open events (Monday events have about 45 h), so neither matches the reopen's 20 h exactly.

## Reproduce

    python3 -I research/notes/p8-reopen-gap-2026-12-26.py > research/notes/p8-reopen-gap-2026-12-26.out.txt     # deterministic (two runs gave identical output)

Cross-check from an earlier P8 note (`p8-reopen-gap-2026-12-22.md`, read not recomputed): on the Dec 20 reopen the Brent ladder centre moved +0.42 while the Brent perp ref moved -0.18, i.e. the same sign mismatch as my Dec 18 Brent row; that note's n is 6 reopens.

Not verified here: whether P8-05's real fills in the shut hours are adversely selected (no fill data in the history); the Brent contract-month question; whether KXWTIW was renamed.




## Tables (copied verbatim from the .out.txt the script prints; every number above comes from these)


## 0. Weekend frame choice (PRE = last frame <= Fri 22:00Z; SUN22 PRE = last frame <= Sun 22:00Z; POST = first >= Mon 00:30Z; P23 = first >= Sun 23:30Z)
| weekend (Fri) | PRE frame | src | markets | SUN22 frame | src | markets | POST frame | src | markets | P23 frame | src | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-10-30 | Fri 10-30 22:00 | hist | 337 | Sun 11-01 22:00 | hist | 273 | Mon 11-02 01:00 | hist | 381 | Mon 11-02 00:00 | hist |  |
| 2026-11-06 | Fri 11-06 22:00 | hist | 328 | Sun 11-08 22:00 | hist | 336 | Mon 11-09 01:00 | hist | 409 | Mon 11-09 00:00 | hist |  |
| 2026-11-13 | Fri 11-13 22:00 | hist | 299 | Sun 11-15 22:00 | hist | 245 | Mon 11-16 01:00 | hist | 348 | Mon 11-16 00:00 | hist |  |
| 2026-11-20 | Fri 11-20 22:00 | hist | 322 | Sun 11-22 22:00 | hist | 276 | Mon 11-23 01:00 | hist | 349 | Mon 11-23 00:00 | hist |  |
| 2026-11-27 | Fri 11-27 22:00 | hist | 145 | Sun 11-29 22:00 | hist | 234 | Mon 11-30 01:00 | hist | 303 | Mon 11-30 00:00 | hist |  |
| 2026-12-04 | Fri 12-04 22:00 | hist | 251 | Sun 12-06 22:00 | hist | 247 | Mon 12-07 01:00 | hist | 338 | Mon 12-07 00:00 | hist |  |
| 2026-12-11 | Fri 12-11 22:00 | hist | 235 | Sun 12-13 22:00 | hist | 282 | Mon 12-14 01:00 | hist | 352 | Mon 12-14 00:00 | hist |  |
| 2026-12-18 | Fri 12-18 22:00 | hist | 119 | Sun 12-20 21:58 | rec | 522 | Mon 12-21 00:32 | rec | 590 | Sun 12-20 23:30 | rec | PRE hist-candle / POST recorded: mixed sources |
| 2026-12-25 | Fri 12-25 21:50 | rec | 629 | Fri 12-25 21:50 | rec | 629 | - | - | - | - | - | EXCLUDED: no POST frame yet (weekend not finished) |

## 0b. Rungs entering each variant (two-sided at both frames, event still open, before bucketing)
PRIMARY: 876 rungs, 46 clusters (weekend,event), 7 weekends ['2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11']; by series {'KXBRENTD': 119, 'KXBRENTW': 17, 'KXCOPPERD': 97, 'KXCOPPERW': 13, 'KXGOLDD': 160, 'KXGOLDW': 22, 'KXNATGASD': 105, 'KXNATGASW': 7, 'KXSILVERD': 158, 'KXSILVERW': 11, 'KXWTI': 167}
   hours between PRE quote and the weekend's PRE target: median 0.00 max 0.00 (ASOF only is stale); POST quote after the 00:30 target: median 0.50 max 0.50
SUN22: 1515 rungs, 102 clusters (weekend,event), 8 weekends ['2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11', '2026-12-18']; by series {'KXBRENTD': 124, 'KXBRENTW': 76, 'KXCOPPERD': 122, 'KXCOPPERW': 92, 'KXGOLDD': 163, 'KXGOLDW': 161, 'KXNATGASD': 223, 'KXNATGASW': 52, 'KXSILVERD': 151, 'KXSILVERW': 66, 'KXWTI': 247, 'KXWTIW': 38}
   hours between PRE quote and the weekend's PRE target: median 0.00 max 0.02 (ASOF only is stale); POST quote after the 00:30 target: median 0.50 max 0.50
V2330: 894 rungs, 46 clusters (weekend,event), 7 weekends ['2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11']; by series {'KXBRENTD': 119, 'KXBRENTW': 17, 'KXCOPPERD': 102, 'KXCOPPERW': 15, 'KXGOLDD': 158, 'KXGOLDW': 22, 'KXNATGASD': 110, 'KXNATGASW': 7, 'KXSILVERD': 160, 'KXSILVERW': 15, 'KXWTI': 169}
   hours between PRE quote and the weekend's PRE target: median 0.00 max 0.00 (ASOF only is stale); POST quote after the 00:30 target: median -0.50 max -0.50
ASOF: 971 rungs, 46 clusters (weekend,event), 7 weekends ['2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11']; by series {'KXBRENTD': 129, 'KXBRENTW': 17, 'KXCOPPERD': 131, 'KXCOPPERW': 15, 'KXGOLDD': 168, 'KXGOLDW': 22, 'KXNATGASD': 112, 'KXNATGASW': 7, 'KXSILVERD': 177, 'KXSILVERW': 15, 'KXWTI': 178}
   hours between PRE quote and the weekend's PRE target: median 0.00 max 6.00 (ASOF only is stale); POST quote after the 00:30 target: median 0.50 max 2.50
SPREAD10: 828 rungs, 46 clusters (weekend,event), 7 weekends ['2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11']; by series {'KXBRENTD': 117, 'KXBRENTW': 17, 'KXCOPPERD': 80, 'KXCOPPERW': 13, 'KXGOLDD': 160, 'KXGOLDW': 22, 'KXNATGASD': 76, 'KXNATGASW': 7, 'KXSILVERD': 158, 'KXSILVERW': 11, 'KXWTI': 167}
   hours between PRE quote and the weekend's PRE target: median 0.00 max 0.00 (ASOF only is stale); POST quote after the 00:30 target: median 0.50 max 0.50

#### T1 SUN22 (PRE = Sun 22:00Z): absolute YES-mid change, all series
### SUN22 -- absolute YES-mid change, cents (rung-level mean and SD; 95% cluster-bootstrap interval of the mean)
| series | bucket | weekends | events | clusters | rungs | mean abs | SD abs | 95% CI of mean (clusters = weekend,event) | 95% CI with WEEKEND as the cluster (a stricter test: all commodities and nested daily events of one weekend share the gap) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 8 | 16 | 16 | 34 | 9.88 | 4.55 | [7.64, 12.00] | [7.23, 12.22] (8 weekends) | |
| KXWTI | shoulder | 8 | 17 | 17 | 104 | 7.41 | 4.69 | [5.73, 9.23] | [5.34, 9.91] (8 weekends) | |
| KXWTI | wing | 8 | 16 | 16 | 95 | 3.36 | 3.66 | [2.34, 4.66] | [2.24, 5.12] (8 weekends) | |
| KXWTIW | near | 0 | 0 | 0 | 0 | - | - | - | - | no data |
| KXWTIW | shoulder | 0 | 0 | 0 | 0 | - | - | - | - | no data |
| KXWTIW | wing | 7 | 7 | 7 | 35 | 0.51 | 0.48 | [0.33, 0.67] | [0.33, 0.67] (7 weekends) | **uninformative** (<10 clusters) |
| KXBRENTD | near | 8 | 8 | 8 | 17 | 11.35 | 4.79 | [7.54, 13.39] | [7.54, 13.39] (8 weekends) | **uninformative** (<10 clusters) |
| KXBRENTD | shoulder | 8 | 8 | 8 | 46 | 8.01 | 4.71 | [5.56, 10.66] | [5.56, 10.66] (8 weekends) | **uninformative** (<10 clusters) |
| KXBRENTD | wing | 8 | 8 | 8 | 53 | 3.73 | 3.90 | [2.39, 5.29] | [2.39, 5.29] (8 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | near | 7 | 7 | 7 | 8 | 5.31 | 3.42 | [3.07, 7.64] | [3.07, 7.64] (7 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | shoulder | 8 | 8 | 8 | 28 | 3.73 | 2.30 | [2.44, 5.06] | [2.44, 5.06] (8 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | wing | 8 | 8 | 8 | 36 | 1.15 | 1.12 | [0.78, 1.47] | [0.78, 1.47] (8 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | near | 8 | 8 | 8 | 20 | 11.00 | 6.94 | [6.19, 15.52] | [6.19, 15.52] (8 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | shoulder | 8 | 8 | 8 | 59 | 6.98 | 5.35 | [4.46, 9.78] | [4.46, 9.78] (8 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | wing | 8 | 8 | 8 | 43 | 1.86 | 2.58 | [1.20, 2.74] | [1.20, 2.74] (8 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | near | 7 | 7 | 7 | 21 | 4.38 | 2.79 | [2.42, 6.29] | [2.42, 6.29] (7 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | shoulder | 8 | 8 | 8 | 52 | 4.07 | 2.69 | [2.48, 5.54] | [2.48, 5.54] (8 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | wing | 5 | 5 | 5 | 19 | 1.82 | 1.58 | [0.60, 2.00] | [0.60, 2.00] (5 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | near | 7 | 7 | 7 | 68 | 17.34 | 7.40 | [11.99, 22.68] | [11.99, 22.68] (7 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | shoulder | 7 | 7 | 7 | 106 | 10.71 | 5.77 | [7.28, 14.95] | [7.28, 14.95] (7 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | wing | 5 | 5 | 5 | 48 | 2.74 | 2.43 | [1.93, 4.39] | [1.93, 4.39] (5 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | near | 7 | 7 | 7 | 23 | 14.78 | 12.97 | [6.05, 25.26] | [6.05, 25.26] (7 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | shoulder | 7 | 7 | 7 | 64 | 12.44 | 10.79 | [5.65, 19.67] | [5.65, 19.67] (7 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | wing | 7 | 7 | 7 | 71 | 4.72 | 5.98 | [2.15, 8.39] | [2.15, 8.39] (7 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | near | 8 | 8 | 8 | 19 | 18.34 | 9.97 | [12.10, 25.00] | [12.10, 25.00] (8 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | shoulder | 8 | 8 | 8 | 69 | 13.51 | 9.91 | [8.60, 19.86] | [8.60, 19.86] (8 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | wing | 8 | 8 | 8 | 61 | 4.93 | 5.81 | [2.43, 7.73] | [2.43, 7.73] (8 weekends) | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | near | 8 | 31 | 31 | 59 | 9.69 | 4.80 | [7.95, 11.27] | [7.01, 11.62] (8 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 8 | 33 | 33 | 178 | 6.99 | 4.62 | [5.73, 8.27] | [5.03, 9.17] (8 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 8 | 39 | 39 | 219 | 2.63 | 3.35 | [1.93, 3.40] | [1.86, 3.82] (8 weekends) | |
| ALL main | near | 8 | 68 | 68 | 210 | 13.10 | 8.68 | [10.50, 15.60] | [9.95, 15.94] (8 weekends) | |
| ALL main | shoulder | 8 | 71 | 71 | 528 | 8.96 | 7.29 | [7.37, 10.66] | [7.05, 10.84] (8 weekends) | |
| ALL main | wing | 8 | 72 | 72 | 461 | 3.16 | 4.20 | [2.45, 4.00] | [2.40, 3.94] (8 weekends) | |
| KXNATGASW | near | 6 | 6 | 6 | 9 | 6.78 | 4.29 | [4.12, 10.21] | [4.12, 10.21] (6 weekends) | **uninformative** (<10 clusters) |
| KXNATGASW | shoulder | 8 | 8 | 8 | 26 | 6.40 | 3.55 | [4.17, 8.17] | [4.17, 8.17] (8 weekends) | **uninformative** (<10 clusters) |
| KXNATGASW | wing | 7 | 7 | 7 | 16 | 3.09 | 2.68 | [1.80, 4.50] | [1.80, 4.50] (7 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | near | 8 | 8 | 8 | 23 | 7.70 | 7.06 | [3.48, 12.97] | [3.48, 12.97] (8 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | shoulder | 8 | 8 | 8 | 64 | 6.60 | 5.58 | [3.10, 10.35] | [3.10, 10.35] (8 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | wing | 8 | 8 | 8 | 72 | 2.86 | 3.09 | [1.41, 4.49] | [1.41, 4.49] (8 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | near | 6 | 6 | 6 | 8 | 8.94 | 5.42 | [4.93, 13.25] | [4.93, 13.25] (6 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | shoulder | 8 | 8 | 8 | 29 | 6.66 | 4.13 | [4.14, 9.34] | [4.14, 9.34] (8 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | wing | 7 | 7 | 7 | 28 | 2.86 | 2.69 | [1.67, 3.94] | [1.67, 3.94] (7 weekends) | **uninformative** (<10 clusters) |

#### T2 PRIMARY (spec: PRE = Fri 22:00Z): absolute YES-mid change, all series
### PRIMARY -- absolute YES-mid change, cents (rung-level mean and SD; 95% cluster-bootstrap interval of the mean)
| series | bucket | weekends | events | clusters | rungs | mean abs | SD abs | 95% CI of mean (clusters = weekend,event) | 95% CI with WEEKEND as the cluster (a stricter test: all commodities and nested daily events of one weekend share the gap) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 7 | 8 | 8 | 19 | 12.87 | 7.21 | [8.19, 17.88] | [8.07, 17.98] (7 weekends) | **uninformative** (<10 clusters) |
| KXWTI | shoulder | 7 | 8 | 8 | 66 | 9.64 | 6.42 | [7.48, 11.74] | [7.14, 11.68] (7 weekends) | **uninformative** (<10 clusters) |
| KXWTI | wing | 7 | 8 | 8 | 68 | 4.08 | 2.59 | [3.21, 4.95] | [3.30, 5.09] (7 weekends) | **uninformative** (<10 clusters) |
| KXWTIW | near | 0 | 0 | 0 | 0 | - | - | - | - | no data |
| KXWTIW | shoulder | 0 | 0 | 0 | 0 | - | - | - | - | no data |
| KXWTIW | wing | 0 | 0 | 0 | 0 | - | - | - | - | no data |
| KXBRENTD | near | 7 | 7 | 7 | 22 | 10.86 | 7.18 | [6.70, 15.82] | [6.70, 15.82] (7 weekends) | **uninformative** (<10 clusters) |
| KXBRENTD | shoulder | 7 | 7 | 7 | 62 | 10.06 | 6.59 | [7.32, 12.82] | [7.32, 12.82] (7 weekends) | **uninformative** (<10 clusters) |
| KXBRENTD | wing | 7 | 7 | 7 | 35 | 4.99 | 3.18 | [3.69, 6.31] | [3.69, 6.31] (7 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | near | 1 | 1 | 1 | 2 | 9.00 | 2.83 | [9.00, 9.00] | [9.00, 9.00] (1 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | shoulder | 1 | 1 | 1 | 5 | 8.30 | 1.64 | [8.30, 8.30] | [8.30, 8.30] (1 weekends) | **uninformative** (<10 clusters) |
| KXBRENTW | wing | 1 | 1 | 1 | 9 | 2.22 | 1.92 | [2.22, 2.22] | [2.22, 2.22] (1 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | near | 6 | 6 | 6 | 14 | 13.14 | 10.85 | [5.96, 21.47] | [5.96, 21.47] (6 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | shoulder | 7 | 7 | 7 | 43 | 9.19 | 8.48 | [4.49, 16.41] | [4.49, 16.41] (7 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERD | wing | 7 | 7 | 7 | 40 | 3.30 | 2.96 | [1.70, 4.53] | [1.70, 4.53] (7 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | near | 1 | 1 | 1 | 2 | 3.75 | 0.35 | [3.75, 3.75] | [3.75, 3.75] (1 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | shoulder | 1 | 1 | 1 | 7 | 3.14 | 1.38 | [3.14, 3.14] | [3.14, 3.14] (1 weekends) | **uninformative** (<10 clusters) |
| KXCOPPERW | wing | 1 | 1 | 1 | 4 | 0.75 | 1.50 | [0.75, 0.75] | [0.75, 0.75] (1 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | near | 3 | 3 | 3 | 35 | 21.74 | 13.90 | [2.14, 33.67] | [2.14, 33.67] (3 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | shoulder | 4 | 4 | 4 | 64 | 13.45 | 9.21 | [11.00, 24.64] | [11.00, 24.64] (4 weekends) | **uninformative** (<10 clusters) |
| KXNATGASD | wing | 3 | 3 | 3 | 6 | 4.17 | 2.64 | [3.00, 9.50] | [3.00, 9.50] (3 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | near | 6 | 6 | 6 | 21 | 11.52 | 9.12 | [4.97, 18.25] | [4.97, 18.25] (6 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | shoulder | 6 | 6 | 6 | 61 | 9.27 | 6.46 | [4.85, 13.46] | [4.85, 13.46] (6 weekends) | **uninformative** (<10 clusters) |
| KXGOLDD | wing | 6 | 6 | 6 | 75 | 3.38 | 2.48 | [2.57, 4.09] | [2.57, 4.09] (6 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | near | 7 | 7 | 7 | 22 | 15.36 | 8.64 | [9.27, 21.62] | [9.27, 21.62] (7 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | shoulder | 7 | 7 | 7 | 61 | 11.72 | 7.33 | [7.17, 16.32] | [7.17, 16.32] (7 weekends) | **uninformative** (<10 clusters) |
| KXSILVERD | wing | 7 | 7 | 7 | 65 | 3.90 | 3.22 | [2.50, 5.27] | [2.50, 5.27] (7 weekends) | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | near | 7 | 16 | 16 | 43 | 11.66 | 7.04 | [8.63, 15.16] | [7.40, 15.94] (7 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 7 | 16 | 16 | 133 | 9.79 | 6.37 | [8.09, 11.46] | [7.26, 11.97] (7 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 7 | 16 | 16 | 112 | 4.21 | 2.82 | [3.51, 5.05] | [3.50, 5.35] (7 weekends) | |
| ALL main | near | 7 | 39 | 39 | 137 | 14.85 | 10.86 | [9.74, 19.84] | [8.15, 20.13] (7 weekends) | |
| ALL main | shoulder | 7 | 41 | 41 | 369 | 10.46 | 7.50 | [8.81, 12.09] | [7.91, 12.83] (7 weekends) | |
| ALL main | wing | 7 | 40 | 40 | 302 | 3.77 | 2.86 | [3.27, 4.30] | [3.17, 4.51] (7 weekends) | |
| KXNATGASW | near | 1 | 1 | 1 | 1 | 7.00 | nan | [7.00, 7.00] | [7.00, 7.00] (1 weekends) | **uninformative** (<10 clusters) |
| KXNATGASW | shoulder | 1 | 1 | 1 | 4 | 5.00 | 2.45 | [5.00, 5.00] | [5.00, 5.00] (1 weekends) | **uninformative** (<10 clusters) |
| KXNATGASW | wing | 1 | 1 | 1 | 2 | 0.25 | 0.35 | [0.25, 0.25] | [0.25, 0.25] (1 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | near | 1 | 1 | 1 | 3 | 5.67 | 1.89 | [5.67, 5.67] | [5.67, 5.67] (1 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | shoulder | 1 | 1 | 1 | 6 | 6.67 | 2.93 | [6.67, 6.67] | [6.67, 6.67] (1 weekends) | **uninformative** (<10 clusters) |
| KXGOLDW | wing | 1 | 1 | 1 | 11 | 2.50 | 1.61 | [2.50, 2.50] | [2.50, 2.50] (1 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | near | 1 | 1 | 1 | 2 | 9.00 | 1.41 | [9.00, 9.00] | [9.00, 9.00] (1 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | shoulder | 1 | 1 | 1 | 4 | 6.50 | 2.04 | [6.50, 6.50] | [6.50, 6.50] (1 weekends) | **uninformative** (<10 clusters) |
| KXSILVERW | wing | 1 | 1 | 1 | 3 | 2.50 | 0.50 | [2.50, 2.50] | [2.50, 2.50] (1 weekends) | **uninformative** (<10 clusters) |

#### T3 SUN22 held-side change and adverse part (pooled and KXWTI)
### SUN22 -- held-side change (cents) and adverse part; YES holder = +dMid, NO holder = -dMid
| series | bucket | clusters | rungs | YES-holder mean change [95% CI] | NO-holder mean change | mean adverse gap (YES / NO holder) [95% CI of YES] | flag |
|---|---|---|---|---|---|---|---|
| KXWTI | near | 16 | 34 | -1.29 [-6.91, 4.14] | 1.29 | 5.59 / 4.29 [2.66, 8.92] | |
| KXWTI | shoulder | 17 | 104 | -0.41 [-4.20, 3.46] | 0.41 | 3.91 / 3.50 [1.92, 6.12] | |
| KXWTI | wing | 16 | 95 | -0.57 [-2.50, 1.38] | 0.57 | 1.96 / 1.39 [0.97, 3.12] | |
| ENERGY (KXWTI*,KXBRENT*) | near | 31 | 59 | -0.86 [-5.29, 3.52] | 0.86 | 5.27 / 4.42 [3.03, 7.70] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 33 | 178 | -0.56 [-3.35, 2.28] | 0.56 | 3.77 / 3.22 [2.32, 5.37] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 39 | 219 | -0.58 [-1.67, 0.50] | 0.58 | 1.61 / 1.02 [0.98, 2.30] | |
| ALL main | near | 68 | 210 | 0.00 [-4.94, 5.75] | -0.00 | 6.55 / 6.55 [3.32, 9.62] | |
| ALL main | shoulder | 71 | 528 | 2.64 [-0.35, 5.52] | -2.64 | 3.16 / 5.80 [1.89, 4.49] | |
| ALL main | wing | 72 | 461 | 1.10 [0.04, 2.21] | -1.10 | 1.03 / 2.13 [0.68, 1.46] | |

#### T4 SUN22 maker marking cost (pooled and KXWTI)
### SUN22 -- hypothetical maker: buy the held side at PRE mid - 2c, hold to POST. Marking COST in cents per contract (positive = loss; negative = gain)
| series | bucket | clusters | rungs | YES mid-marked [95% CI] | YES bid-marked [95% CI] | NO mid-marked [95% CI] | NO bid-marked [95% CI] | flag |
|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 16 | 34 | -0.71 [-6.14, 4.91] | 0.38 [-5.07, 6.03] | -3.29 [-8.91, 2.14] | -2.21 [-7.86, 3.16] | |
| KXWTI | shoulder | 17 | 104 | -1.59 [-5.46, 2.20] | -0.37 [-4.25, 3.46] | -2.41 [-6.20, 1.46] | -1.19 [-5.04, 2.67] | |
| KXWTI | wing | 16 | 95 | -1.43 [-3.38, 0.50] | -0.37 [-2.33, 1.52] | -2.57 [-4.50, -0.62] | -1.51 [-3.46, 0.48] | |
| ENERGY (KXWTI*,KXBRENT*) | near | 31 | 59 | -1.14 [-5.52, 3.29] | -0.03 [-4.41, 4.37] | -2.86 [-7.29, 1.52] | -1.75 [-6.18, 2.64] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 33 | 178 | -1.44 [-4.28, 1.35] | -0.28 [-3.13, 2.48] | -2.56 [-5.35, 0.28] | -1.39 [-4.17, 1.50] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 39 | 219 | -1.42 [-2.50, -0.33] | -0.30 [-1.39, 0.77] | -2.58 [-3.67, -1.50] | -1.47 [-2.57, -0.37] | |
| ALL main | near | 68 | 210 | -2.00 [-7.75, 2.94] | -0.59 [-6.54, 4.50] | -2.00 [-6.94, 3.75] | -0.58 [-5.37, 5.00] | |
| ALL main | shoulder | 71 | 528 | -4.64 [-7.52, -1.65] | -2.98 [-6.09, 0.16] | 0.64 [-2.35, 3.52] | 2.29 [-0.62, 5.08] | |
| ALL main | wing | 72 | 461 | -3.10 [-4.21, -2.04] | -1.69 [-2.83, -0.61] | -0.90 [-1.96, 0.21] | 0.50 [-0.58, 1.61] | |

#### T5 SUN22 bid-marked cost including one-sided POST quotes (pooled and KXWTI)
### SUN22 -- BID-MARKED cost INCLUDING rungs whose POST quote is one-sided (a missing held-side bid is marked 0): hypothetical bid at PRE mid - 2c, cents per contract, positive = loss
| group | bucket | clusters | rungs | share YES-holder has no POST bid | share NO-holder has no POST bid | YES bid-marked cost [95% CI] | NO bid-marked cost [95% CI] | flag |
|---|---|---|---|---|---|---|---|---|
| ENERGY (KXWTI*,KXBRENT*) | near | 31 | 59 | 0% | 0% | -0.03 [-4.41, 4.37] | -1.75 [-6.18, 2.64] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 33 | 178 | 0% | 0% | -0.28 [-3.13, 2.48] | -1.39 [-4.17, 1.50] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 39 | 223 | 1% | 0% | -0.27 [-1.36, 0.80] | -1.48 [-2.58, -0.37] | |
| ALL main | near | 68 | 210 | 0% | 0% | -0.59 [-6.54, 4.50] | -0.58 [-5.37, 5.00] | |
| ALL main | shoulder | 71 | 536 | 1% | 0% | -2.67 [-5.88, 0.65] | 2.37 [-0.45, 5.12] | |
| ALL main | wing | 72 | 492 | 3% | 3% | -1.57 [-2.73, -0.45] | 0.79 [-0.27, 1.84] | |
| KXWTI | near | 16 | 34 | 0% | 0% | 0.38 [-5.07, 6.03] | -2.21 [-7.86, 3.16] | |
| KXWTI | shoulder | 17 | 104 | 0% | 0% | -0.37 [-4.25, 3.46] | -1.19 [-5.04, 2.67] | |
| KXWTI | wing | 16 | 98 | 3% | 0% | -0.29 [-2.28, 1.56] | -1.57 [-3.47, 0.44] | |

#### T6 SUN22 share of rungs moving more than 1c / 2c (pooled and KXWTI)
### SUN22 -- share of rungs whose absolute YES-mid change exceeds 1c and 2c (2c = the discount of the resting bid below PRE mid); 95% cluster-bootstrap interval
| series | bucket | clusters | rungs | share abs-chg > 1c [95% CI] | share abs-chg > 2c [95% CI] | flag |
|---|---|---|---|---|---|---|
| KXWTI | near | 16 | 34 | 0.97 [0.90, 1.00] | 0.94 [0.81, 1.00] | |
| KXWTI | shoulder | 17 | 104 | 0.93 [0.86, 1.00] | 0.88 [0.76, 0.97] | |
| KXWTI | wing | 16 | 95 | 0.68 [0.55, 0.80] | 0.52 [0.38, 0.66] | |
| ENERGY (KXWTI*,KXBRENT*) | near | 31 | 59 | 0.93 [0.85, 0.98] | 0.90 [0.79, 0.97] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 33 | 178 | 0.92 [0.86, 0.97] | 0.87 [0.78, 0.93] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 39 | 219 | 0.55 [0.45, 0.65] | 0.37 [0.27, 0.48] | |
| ALL main | near | 68 | 210 | 0.93 [0.86, 0.97] | 0.90 [0.82, 0.96] | |
| ALL main | shoulder | 71 | 528 | 0.91 [0.86, 0.94] | 0.86 [0.80, 0.91] | |
| ALL main | wing | 72 | 461 | 0.59 [0.52, 0.66] | 0.44 [0.36, 0.51] | |

#### T7 PRIMARY held-side change (pooled and KXWTI)
### PRIMARY -- held-side change (cents) and adverse part; YES holder = +dMid, NO holder = -dMid
| series | bucket | clusters | rungs | YES-holder mean change [95% CI] | NO-holder mean change | mean adverse gap (YES / NO holder) [95% CI of YES] | flag |
|---|---|---|---|---|---|---|---|
| KXWTI | near | 8 | 19 | -3.61 [-14.25, 6.73] | 3.61 | 8.24 / 4.63 [2.09, 15.43] | **uninformative** (<10 clusters) |
| KXWTI | shoulder | 8 | 66 | -2.89 [-8.76, 3.64] | 2.89 | 6.27 / 3.38 [2.62, 9.79] | **uninformative** (<10 clusters) |
| KXWTI | wing | 8 | 68 | -0.39 [-1.25, 1.02] | 0.39 | 2.24 / 1.85 [1.55, 2.88] | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | near | 16 | 43 | -3.66 [-10.05, 2.67] | 3.66 | 7.66 / 4.00 [3.62, 12.15] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 16 | 133 | -2.28 [-6.20, 2.07] | 2.28 | 6.03 / 3.75 [3.74, 8.29] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 16 | 112 | 0.09 [-0.95, 1.42] | -0.09 | 2.06 / 2.15 [1.46, 2.65] | |
| ALL main | near | 39 | 137 | 2.25 [-6.74, 10.44] | -2.25 | 6.30 / 8.55 [1.56, 12.63] | |
| ALL main | shoulder | 41 | 369 | 3.83 [0.63, 6.86] | -3.83 | 3.31 / 7.15 [1.87, 5.04] | |
| ALL main | wing | 40 | 302 | 1.65 [0.76, 2.50] | -1.65 | 1.06 / 2.71 [0.68, 1.49] | |

#### T8 PRIMARY maker marking cost (pooled and KXWTI)
### PRIMARY -- hypothetical maker: buy the held side at PRE mid - 2c, hold to POST. Marking COST in cents per contract (positive = loss; negative = gain)
| series | bucket | clusters | rungs | YES mid-marked [95% CI] | YES bid-marked [95% CI] | NO mid-marked [95% CI] | NO bid-marked [95% CI] | flag |
|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 8 | 19 | 1.61 [-8.73, 12.25] | 2.24 [-8.03, 12.88] | -5.61 [-16.25, 4.73] | -4.97 [-15.63, 5.35] | **uninformative** (<10 clusters) |
| KXWTI | shoulder | 8 | 66 | 0.89 [-5.64, 6.76] | 1.55 [-5.08, 7.49] | -4.89 [-10.76, 1.64] | -4.23 [-10.06, 2.22] | **uninformative** (<10 clusters) |
| KXWTI | wing | 8 | 68 | -1.61 [-3.02, -0.75] | -0.84 [-2.37, 0.19] | -2.39 [-3.25, -0.98] | -1.62 [-2.45, -0.25] | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | near | 16 | 43 | 1.66 [-4.67, 8.05] | 2.62 [-3.68, 8.90] | -5.66 [-12.05, 0.67] | -4.71 [-11.20, 1.70] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 16 | 133 | 0.28 [-4.07, 4.20] | 1.14 [-3.23, 5.03] | -4.28 [-8.20, 0.07] | -3.42 [-7.36, 0.97] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 16 | 112 | -2.09 [-3.42, -1.05] | -1.14 [-2.47, -0.04] | -1.91 [-2.95, -0.58] | -0.96 [-1.98, 0.38] | |
| ALL main | near | 39 | 137 | -4.25 [-12.44, 4.74] | -2.97 [-11.22, 6.01] | 0.25 [-8.74, 8.44] | 1.53 [-7.44, 9.73] | |
| ALL main | shoulder | 41 | 369 | -5.83 [-8.86, -2.63] | -4.44 [-7.57, -1.21] | 1.83 [-1.37, 4.86] | 3.23 [-0.02, 6.28] | |
| ALL main | wing | 40 | 302 | -3.65 [-4.50, -2.76] | -2.54 [-3.37, -1.67] | -0.35 [-1.24, 0.50] | 0.76 [-0.15, 1.65] | |

#### T9 PRIMARY bid-marked cost including one-sided POST quotes (pooled and KXWTI)
### PRIMARY -- BID-MARKED cost INCLUDING rungs whose POST quote is one-sided (a missing held-side bid is marked 0): hypothetical bid at PRE mid - 2c, cents per contract, positive = loss
| group | bucket | clusters | rungs | share YES-holder has no POST bid | share NO-holder has no POST bid | YES bid-marked cost [95% CI] | NO bid-marked cost [95% CI] | flag |
|---|---|---|---|---|---|---|---|---|
| ENERGY (KXWTI*,KXBRENT*) | near | 16 | 43 | 0% | 0% | 2.62 [-3.68, 8.90] | -4.71 [-11.20, 1.70] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 16 | 133 | 0% | 0% | 1.14 [-3.23, 5.03] | -3.42 [-7.36, 0.97] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 16 | 133 | 11% | 5% | -0.86 [-2.22, 0.17] | -1.16 [-2.19, 0.28] | |
| ALL main | near | 39 | 137 | 0% | 0% | -2.97 [-11.22, 6.01] | 1.53 [-7.44, 9.73] | |
| ALL main | shoulder | 41 | 396 | 3% | 4% | -4.56 [-8.21, -0.63] | 4.13 [0.27, 7.60] | |
| ALL main | wing | 40 | 365 | 13% | 5% | -1.81 [-2.83, -0.73] | 1.05 [0.05, 2.16] | |
| KXWTI | near | 8 | 19 | 0% | 0% | 2.24 [-8.03, 12.88] | -4.97 [-15.63, 5.35] | **uninformative** (<10 clusters) |
| KXWTI | shoulder | 8 | 66 | 0% | 0% | 1.55 [-5.08, 7.49] | -4.23 [-10.06, 2.22] | **uninformative** (<10 clusters) |
| KXWTI | wing | 8 | 82 | 13% | 4% | -0.45 [-1.84, 0.48] | -1.93 [-2.75, -0.61] | **uninformative** (<10 clusters) |

#### T10 PRIMARY share of rungs moving more than 1c / 2c (pooled and KXWTI)
### PRIMARY -- share of rungs whose absolute YES-mid change exceeds 1c and 2c (2c = the discount of the resting bid below PRE mid); 95% cluster-bootstrap interval
| series | bucket | clusters | rungs | share abs-chg > 1c [95% CI] | share abs-chg > 2c [95% CI] | flag |
|---|---|---|---|---|---|---|
| KXWTI | near | 8 | 19 | 1.00 [1.00, 1.00] | 0.95 [0.82, 1.00] | **uninformative** (<10 clusters) |
| KXWTI | shoulder | 8 | 66 | 0.86 [0.78, 0.94] | 0.83 [0.73, 0.92] | **uninformative** (<10 clusters) |
| KXWTI | wing | 8 | 68 | 0.90 [0.75, 0.99] | 0.72 [0.52, 0.86] | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | near | 16 | 43 | 1.00 [1.00, 1.00] | 0.91 [0.81, 1.00] | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 16 | 133 | 0.90 [0.85, 0.95] | 0.86 [0.79, 0.93] | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 16 | 112 | 0.87 [0.77, 0.95] | 0.71 [0.58, 0.84] | |
| ALL main | near | 39 | 137 | 0.96 [0.90, 1.00] | 0.88 [0.78, 0.97] | |
| ALL main | shoulder | 41 | 369 | 0.94 [0.91, 0.97] | 0.88 [0.82, 0.93] | |
| ALL main | wing | 40 | 302 | 0.82 [0.76, 0.88] | 0.64 [0.54, 0.73] | |

#### T11 SUN22 ladder-centre move (all series)
### SUN22 -- ladder-centre move PRE -> POST (centre = strike where YES mid crosses 0.50)
| series | weekends | events | clusters with centre at both | share moved > 1 rung | mean abs move / spacing | mean signed move (strike units) | mean signed move bp of centre | flag |
|---|---|---|---|---|---|---|---|---|
| KXWTI | 8 | 17 | 17 | 53% (9/17) | 0.97 | -0.032 | -1.3 | |
| KXWTIW | 0 | 0 | 0 | n/a | n/a | n/a | n/a | no centre (bracket or too sparse) |
| KXBRENTD | 7 | 7 | 7 | 71% (5/7) | 1.02 | -0.059 | -5.2 | **uninformative** (<10 clusters) |
| KXBRENTW | 8 | 8 | 8 | 0% (0/8) | 0.28 | -0.148 | -12.9 | **uninformative** (<10 clusters) |
| KXCOPPERD | 8 | 8 | 8 | 50% (4/8) | 1.09 | 0.014 | 23.1 | **uninformative** (<10 clusters) |
| KXCOPPERW | 6 | 6 | 6 | 33% (2/6) | 0.63 | 0.010 | 15.4 | **uninformative** (<10 clusters) |
| KXNATGASD | 3 | 3 | 3 | 100% (3/3) | 6.64 | -0.007 | -13.5 | **uninformative** (<10 clusters) |
| KXGOLDD | 7 | 7 | 7 | 71% (5/7) | 2.26 | 22.076 | 57.3 | **uninformative** (<10 clusters) |
| KXSILVERD | 8 | 8 | 8 | 75% (6/8) | 2.35 | 0.589 | 127.0 | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | 8 | 32 | 32 | 44% (14/32) | 0.80 | -0.067 | -5.0 | |
| ALL main | 8 | 64 | 64 | 53% (34/64) | 1.45 | 2.457 | 23.3 | |
| KXNATGASW | 6 | 6 | 6 | 17% (1/6) | 0.51 | -0.044 | -119.1 | **uninformative** (<10 clusters) |
| KXGOLDW | 7 | 7 | 7 | 43% (3/7) | 0.99 | 19.839 | 52.0 | **uninformative** (<10 clusters) |
| KXSILVERW | 7 | 7 | 7 | 14% (1/7) | 0.49 | 0.522 | 110.4 | **uninformative** (<10 clusters) |

#### T12 PRIMARY ladder-centre move (all series)
### PRIMARY -- ladder-centre move PRE -> POST (centre = strike where YES mid crosses 0.50)
| series | weekends | events | clusters with centre at both | share moved > 1 rung | mean abs move / spacing | mean signed move (strike units) | mean signed move bp of centre | flag |
|---|---|---|---|---|---|---|---|---|
| KXWTI | 7 | 8 | 8 | 62% (5/8) | 1.20 | -0.216 | -18.0 | **uninformative** (<10 clusters) |
| KXWTIW | 0 | 0 | 0 | n/a | n/a | n/a | n/a | no centre (bracket or too sparse) |
| KXBRENTD | 7 | 7 | 7 | 43% (3/7) | 1.29 | -0.131 | -8.3 | **uninformative** (<10 clusters) |
| KXBRENTW | 1 | 1 | 1 | 0% (0/1) | 0.57 | -1.139 | -100.7 | **uninformative** (<10 clusters) |
| KXCOPPERD | 5 | 5 | 5 | 20% (1/5) | 1.23 | 0.020 | 34.7 | **uninformative** (<10 clusters) |
| KXCOPPERW | 1 | 1 | 1 | 0% (0/1) | 0.54 | 0.016 | 24.8 | **uninformative** (<10 clusters) |
| KXNATGASD | 2 | 2 | 2 | 50% (1/2) | 5.17 | 0.023 | 81.7 | **uninformative** (<10 clusters) |
| KXGOLDD | 6 | 6 | 6 | 50% (3/6) | 1.77 | 17.658 | 46.3 | **uninformative** (<10 clusters) |
| KXSILVERD | 6 | 6 | 6 | 67% (4/6) | 1.98 | 0.496 | 106.6 | **uninformative** (<10 clusters) |
| ENERGY (KXWTI*,KXBRENT*) | 7 | 16 | 16 | 50% (8/16) | 1.20 | -0.237 | -18.9 | |
| ALL main | 7 | 36 | 36 | 47% (17/36) | 1.63 | 2.925 | 27.1 | |
| KXNATGASW | 1 | 1 | 1 | 0% (0/1) | 0.37 | 0.037 | 128.6 | **uninformative** (<10 clusters) |
| KXGOLDW | 1 | 1 | 1 | 0% (0/1) | 0.93 | 18.667 | 48.0 | **uninformative** (<10 clusters) |
| KXSILVERW | 1 | 1 | 1 | 0% (0/1) | 0.67 | 0.669 | 135.6 | **uninformative** (<10 clusters) |

#### T13 Control SAT (futures shut, 3 h) absolute change (pooled and KXWTI)
### CONTROL SAT -- absolute YES-mid change, cents (rung-level mean and SD; 95% cluster-bootstrap interval of the mean)
| series | bucket | weekends | events | clusters | rungs | mean abs | SD abs | 95% CI of mean (clusters = weekend,event) | 95% CI with WEEKEND as the cluster (a stricter test: all commodities and nested daily events of one weekend share the gap) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 7 | 13 | 13 | 45 | 7.20 | 11.38 | [2.28, 12.08] | [1.94, 11.87] (7 weekends) | |
| KXWTI | shoulder | 7 | 14 | 14 | 108 | 2.61 | 1.80 | [1.78, 3.41] | [1.49, 3.53] (7 weekends) | |
| KXWTI | wing | 7 | 14 | 14 | 80 | 0.94 | 1.10 | [0.56, 1.43] | [0.47, 1.62] (7 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | near | 7 | 26 | 26 | 68 | 5.80 | 9.52 | [2.42, 9.79] | [1.81, 9.93] (7 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 7 | 26 | 26 | 165 | 2.66 | 1.93 | [1.92, 3.36] | [1.46, 3.65] (7 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 7 | 30 | 30 | 153 | 0.75 | 1.01 | [0.45, 1.11] | [0.33, 1.44] (7 weekends) | |
| ALL main | near | 7 | 59 | 59 | 195 | 3.55 | 6.71 | [1.92, 5.92] | [1.47, 6.24] (7 weekends) | |
| ALL main | shoulder | 7 | 59 | 59 | 441 | 3.09 | 3.95 | [2.13, 4.26] | [1.94, 4.50] (7 weekends) | |
| ALL main | wing | 7 | 58 | 58 | 323 | 1.19 | 2.18 | [0.75, 1.77] | [0.64, 2.03] (7 weekends) | |

#### T14 Control MIDWEEK (futures open, 3 h, 12-30 h to close) absolute change (pooled and KXWTI)
### CONTROL MIDWEEK -- absolute YES-mid change, cents (rung-level mean and SD; 95% cluster-bootstrap interval of the mean)
| series | bucket | weekends | events | clusters | rungs | mean abs | SD abs | 95% CI of mean (clusters = weekend,event) | 95% CI with WEEKEND as the cluster (a stricter test: all commodities and nested daily events of one weekend share the gap) | flag |
|---|---|---|---|---|---|---|---|---|---|---|
| KXWTI | near | 19 | 19 | 19 | 44 | 16.20 | 10.61 | [11.75, 21.99] | [11.75, 21.99] (19 weekends) | |
| KXWTI | shoulder | 19 | 19 | 19 | 135 | 12.47 | 10.81 | [8.82, 17.17] | [8.82, 17.17] (19 weekends) | |
| KXWTI | wing | 19 | 19 | 19 | 186 | 4.10 | 7.73 | [2.30, 6.81] | [2.30, 6.81] (19 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | near | 21 | 36 | 36 | 83 | 16.99 | 11.31 | [13.02, 21.41] | [11.87, 22.87] (21 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | shoulder | 22 | 49 | 49 | 257 | 11.90 | 11.10 | [9.18, 15.04] | [8.30, 16.25] (22 weekends) | |
| ENERGY (KXWTI*,KXBRENT*) | wing | 22 | 50 | 50 | 359 | 3.74 | 6.18 | [2.63, 5.21] | [2.46, 5.45] (22 weekends) | |
| ALL main | near | 24 | 88 | 88 | 241 | 15.46 | 10.71 | [12.96, 18.02] | [12.47, 18.54] (24 weekends) | |
| ALL main | shoulder | 24 | 106 | 106 | 689 | 11.41 | 9.44 | [9.75, 13.22] | [9.16, 13.90] (24 weekends) | |
| ALL main | wing | 24 | 113 | 113 | 858 | 3.94 | 5.30 | [3.21, 4.71] | [3.00, 5.02] (24 weekends) | |

#### T15 Perps
### Perp gap per weekend (candle closes; candle ts = END of the hour).  ret_00 = Mon 00:00 candle / Fri 22:00 candle - 1 (Friday close to reopen + 1 h);
ret_post = last candle <= the PRIMARY POST frame ts, from the Fri 22:00 candle; ret_sun = last candle <= the SUN22 PRE ts to last candle <= POST ts; ret_rh = Mon 00:00 / Sun 23:00 candle (the reopen hour; n/a without a Sun 23:00 candle).
Weekends of Oct 30, Nov 6, 13, 20: no perp candles exist before Thu 11-26 02:00 (data defect). Weekend of Dec 25 has no POST yet.
| weekend (Fri) | perp | ret_00 bp | ret_post bp | ret_sun bp | ret_rh bp | Fri22 candle age h | Mon00 candle age h | note |
|---|---|---|---|---|---|---|---|---|
| 2026-11-27 | KXBRENTFUTURE | -57.1 | -36.3 | -36.3 | n/a | 2 | 0 | early close: last candle 2 h before 22:00Z; no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-11-27 | KXCOPPERPERP | 47.6 | 55.1 | 55.1 | n/a | 2 | 0 | early close: last candle 2 h before 22:00Z; no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-11-27 | KXGOLDPERP | 113.2 | 106.9 | 98.4 | 101.9 | 0 | 0 |  |
| 2026-11-27 | KXHHGASFUTURE | -254.5 | -314.6 | -314.6 | n/a | 2 | 0 | early close: last candle 2 h before 22:00Z; no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-11-27 | KXSILVERPERP | 146.3 | 190.9 | 173.0 | 119.0 | 0 | 0 |  |
| 2026-11-27 | KXWTIFUTURE | -15.6 | -31.3 | -31.3 | n/a | 2 | 0 | early close: last candle 2 h before 22:00Z; no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-04 | KXBRENTFUTURE | -9.9 | 9.9 | 9.9 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-04 | KXCOPPERPERP | 41.8 | -6.2 | -6.2 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-04 | KXGOLDPERP | 39.2 | -4.2 | -12.1 | 35.8 | 0 | 0 |  |
| 2026-12-04 | KXHHGASFUTURE | -182.1 | -199.5 | -199.5 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-04 | KXSILVERPERP | 116.0 | 60.4 | 60.8 | 127.8 | 0 | 0 |  |
| 2026-12-04 | KXWTIFUTURE | 0.0 | 30.3 | 30.3 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-11 | KXBRENTFUTURE | 41.8 | 130.1 | 130.1 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-11 | KXCOPPERPERP | 4.2 | 7.1 | 7.1 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-11 | KXGOLDPERP | 22.5 | 9.9 | 14.5 | 22.0 | 0 | 0 |  |
| 2026-12-11 | KXHHGASFUTURE | -241.6 | -265.8 | -265.8 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-11 | KXSILVERPERP | 28.8 | 40.4 | 39.0 | 20.5 | 0 | 0 |  |
| 2026-12-11 | KXWTIFUTURE | 43.2 | 129.6 | 129.6 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-18 | KXBRENTFUTURE | -6.7 | -6.7 | -6.7 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-18 | KXCOPPERPERP | 35.8 | 35.8 | 35.8 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-18 | KXGOLDPERP | 42.9 | 42.9 | 46.2 | 52.0 | 0 | 0 |  |
| 2026-12-18 | KXHHGASFUTURE | -209.4 | -209.4 | -209.4 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |
| 2026-12-18 | KXSILVERPERP | 98.3 | 98.3 | 107.0 | 105.2 | 0 | 0 |  |
| 2026-12-18 | KXWTIFUTURE | 2.5 | 2.5 | 2.5 | n/a | 0 | 0 | no Sun 23:00 candle (no trade in the hour before the reopen) |

ret_post = last candle <= the PRIMARY POST frame ts, from the Fri 22:00 candle; ret_sun = last candle <= the SUN22 PRE ts to last candle <= POST ts; ret_rh = Mon 00:00 / Sun 23:00 candle (the reopen hour; n/a without a Sun 23:00 candle).

#### T16 Ladder-centre vs perp, PRIMARY
### Ladder-centre move vs perp, variant PRIMARY: per (weekend, series) mean over events of centre move / centre_PRE in bp, against the mapped perp's return over the SAME interval (candle closes at or before the variant's PRE and POST frame ts)
| weekend | series | perp | clusters with centre | ladder centre move bp (mean) | perp ret bp | same sign | ladder/perp |
|---|---|---|---|---|---|---|---|
| 2026-11-27 | KXBRENTD | KXBRENTFUTURE | 1 | -9.9 | -36.3 | yes | 0.27 |
| 2026-11-27 | KXWTI | KXWTIFUTURE | 1 | -12.3 | -31.3 | yes | 0.39 |
| 2026-12-04 | KXBRENTD | KXBRENTFUTURE | 1 | 52.5 | 9.9 | yes | 5.31 |
| 2026-12-04 | KXCOPPERD | KXCOPPERPERP | 1 | -19.5 | -6.2 | yes | 3.16 |
| 2026-12-04 | KXGOLDD | KXGOLDPERP | 1 | 6.3 | -4.2 | no | -1.49 |
| 2026-12-04 | KXSILVERD | KXSILVERPERP | 1 | 61.4 | 60.4 | yes | 1.02 |
| 2026-12-04 | KXWTI | KXWTIFUTURE | 1 | 42.4 | 30.3 | yes | 1.40 |
| 2026-12-11 | KXBRENTD | KXBRENTFUTURE | 1 | 124.4 | 130.1 | yes | 0.96 |
| 2026-12-11 | KXGOLDD | KXGOLDPERP | 1 | 14.8 | 9.9 | yes | 1.49 |
| 2026-12-11 | KXSILVERD | KXSILVERPERP | 1 | 51.9 | 40.4 | yes | 1.28 |
| 2026-12-11 | KXWTI | KXWTIFUTURE | 1 | 114.3 | 129.6 | yes | 0.88 |
points n=11 (weekends 3, series-weekends are NOT independent: daily and weekly ladders of one underlying and all commodities share a weekend, so the effective n is closer to the weekend count): corr(ladder move, perp ret) = 0.96; slope through origin = 0.93; share same sign = 91%; sd perp ret 56.9 bp, sd ladder move 48.9 bp; mean |ladder move| 46.3 bp vs mean |perp ret| 44.4 bp

#### T17 Ladder-centre vs perp, SUN22
### Ladder-centre move vs perp, variant SUN22: per (weekend, series) mean over events of centre move / centre_PRE in bp, against the mapped perp's return over the SAME interval (candle closes at or before the variant's PRE and POST frame ts)
| weekend | series | perp | clusters with centre | ladder centre move bp (mean) | perp ret bp | same sign | ladder/perp |
|---|---|---|---|---|---|---|---|
| 2026-11-27 | KXBRENTD | KXBRENTFUTURE | 1 | 2.4 | -36.3 | no | -0.07 |
| 2026-11-27 | KXBRENTW | KXBRENTFUTURE | 1 | 5.2 | -36.3 | no | -0.14 |
| 2026-11-27 | KXCOPPERD | KXCOPPERPERP | 1 | 30.6 | 55.1 | yes | 0.56 |
| 2026-11-27 | KXCOPPERW | KXCOPPERPERP | 1 | 41.9 | 55.1 | yes | 0.76 |
| 2026-11-27 | KXSILVERD | KXSILVERPERP | 1 | 170.6 | 173.0 | yes | 0.99 |
| 2026-11-27 | KXWTI | KXWTIFUTURE | 2 | -12.1 | -31.3 | yes | 0.39 |
| 2026-12-04 | KXBRENTD | KXBRENTFUTURE | 1 | -6.8 | 9.9 | no | -0.69 |
| 2026-12-04 | KXBRENTW | KXBRENTFUTURE | 1 | -49.3 | 9.9 | no | -4.98 |
| 2026-12-04 | KXCOPPERD | KXCOPPERPERP | 1 | -39.9 | -6.2 | yes | 6.47 |
| 2026-12-04 | KXCOPPERW | KXCOPPERPERP | 1 | -39.6 | -6.2 | yes | 6.42 |
| 2026-12-04 | KXGOLDD | KXGOLDPERP | 1 | -5.2 | -12.1 | yes | 0.43 |
| 2026-12-04 | KXSILVERD | KXSILVERPERP | 1 | 47.5 | 60.8 | yes | 0.78 |
| 2026-12-04 | KXWTI | KXWTIFUTURE | 2 | -33.9 | 30.3 | no | -1.12 |
| 2026-12-11 | KXBRENTW | KXBRENTFUTURE | 1 | 122.0 | 130.1 | yes | 0.94 |
| 2026-12-11 | KXCOPPERD | KXCOPPERPERP | 1 | -13.6 | 7.1 | no | -1.92 |
| 2026-12-11 | KXCOPPERW | KXCOPPERPERP | 1 | -7.9 | 7.1 | no | -1.12 |
| 2026-12-11 | KXGOLDD | KXGOLDPERP | 1 | 2.9 | 14.5 | yes | 0.20 |
| 2026-12-11 | KXNATGASD | KXHHGASFUTURE | 1 | -136.5 | -265.8 | yes | 0.51 |
| 2026-12-11 | KXSILVERD | KXSILVERPERP | 1 | 47.0 | 39.0 | yes | 1.20 |
| 2026-12-11 | KXWTI | KXWTIFUTURE | 2 | 97.8 | 129.6 | yes | 0.75 |
| 2026-12-18 | KXBRENTD | KXBRENTFUTURE | 1 | 61.2 | -6.7 | no | -9.09 |
| 2026-12-18 | KXBRENTW | KXBRENTFUTURE | 1 | 65.0 | -6.7 | no | -9.65 |
| 2026-12-18 | KXCOPPERD | KXCOPPERPERP | 1 | 35.1 | 35.8 | yes | 0.98 |
| 2026-12-18 | KXGOLDD | KXGOLDPERP | 1 | 69.8 | 46.2 | yes | 1.51 |
| 2026-12-18 | KXSILVERD | KXSILVERPERP | 1 | 137.8 | 107.0 | yes | 1.29 |
| 2026-12-18 | KXWTI | KXWTIFUTURE | 2 | 38.6 | 2.5 | yes | 15.65 |
points n=26 (weekends 4, series-weekends are NOT independent: daily and weekly ladders of one underlying and all commodities share a weekend, so the effective n is closer to the weekend count): corr(ladder move, perp ret) = 0.84; slope through origin = 0.73; share same sign = 65%; sd perp ret 79.0 bp, sd ladder move 65.1 bp; mean |ladder move| 50.8 bp vs mean |perp ret| 50.8 bp

#### T18 The three live lots in the newest frame
```
newest frame Sat 12-26 03:27
  K:KXBRENTD-26DEC2817-T88.50 T88.5 (K:KXBRENTD-26DEC2817, held YES): yb 0.39 ya 0.41 mid 0.400 -> bucket near; held-side entry at mid-2c would be 38.0 c
  K:KXWTI-26DEC2818-T81.49 T81.49 (K:KXWTI-26DEC2818, held NO): yb 0.31 ya 0.35 mid 0.330 -> bucket shoulder; held-side entry at mid-2c would be 65.0 c
  K:KXWTI-26DEC2818-T80.99 T80.99 (K:KXWTI-26DEC2818, held NO): yb 0.44 ya 0.48 mid 0.460 -> bucket near; held-side entry at mid-2c would be 52.0 c
```

#### T19 Data diagnostics (verbatim)
```
rung-level drops (quote invalid or event closed):
  MIDWEEK: rung dropped: ok at PRE / one-sided at POST = 1006
  MIDWEEK: rung dropped: one-sided at PRE / ok at POST = 103
  MIDWEEK: rung dropped: one-sided at PRE / one-sided at POST = 1592
  PRIMARY: rung dropped: ok at PRE / one-sided at POST = 127
  PRIMARY: rung dropped: one-sided at PRE / ok at POST = 23
  PRIMARY: rung dropped: one-sided at PRE / one-sided at POST = 56
  SAT: rung dropped: one-sided at PRE / ok at POST = 9
  SAT: rung dropped: one-sided at PRE / one-sided at POST = 90
  SUN22: rung dropped: ok at PRE / one-sided at POST = 52
  SUN22: rung dropped: one-sided at PRE / ok at POST = 29
  SUN22: rung dropped: one-sided at PRE / one-sided at POST = 106
  V2330: rung dropped: ok at PRE / one-sided at POST = 148
  V2330: rung dropped: one-sided at PRE / ok at POST = 23
  V2330: rung dropped: one-sided at PRE / one-sided at POST = 68

centre undefined counts:
  PRIMARY: KXCOPPERD: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 2
  PRIMARY: KXNATGASD: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 4
  PRIMARY: KXSILVERD: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 1
  SUN22: KXBRENTD: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 1
  SUN22: KXCOPPERW: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 2
  SUN22: KXGOLDW: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 1
  SUN22: KXNATGASD: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 4
  SUN22: KXNATGASW: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 2
  SUN22: KXSILVERW: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 1
  SUN22: KXWTIW: centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs) = 3

series first/last seen, frame-appearances, distinct events (all frames since 2026-10-29):
  KXWTI      first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 63260 events 42
  KXWTIW     first Thu 10-29 00:00 last Thu 12-24 19:18 market-appearances 18374 events 9
  KXBRENTD   first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 27107 events 32
  KXBRENTW   first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 15982 events 10
  KXCOPPERD  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 27264 events 34
  KXCOPPERW  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 22885 events 10
  KXNATGASD  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 51622 events 31
  KXGOLDD    first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 45803 events 34
  KXSILVERD  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 37588 events 34
  KXNATGASW  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 15068 events 10
  KXGOLDW    first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 35521 events 10
  KXSILVERW  first Thu 10-29 00:00 last Sat 12-26 03:27 market-appearances 17729 events 10

clusters per series per weekend entering PRIMARY (to spot ticker / pattern changes and holes)
| weekend | KXWTI | KXWTIW | KXBRENTD | KXBRENTW | KXCOPPERD | KXCOPPERW | KXNATGASD | KXGOLDD | KXSILVERD |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-30 | 2 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-11-06 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| 2026-11-13 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| 2026-11-20 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| 2026-11-27 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 1 |
| 2026-12-04 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| 2026-12-11 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 1 |
| 2026-12-18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-25 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

clusters per series per weekend entering SUN22 (to spot ticker / pattern changes and holes)
| weekend | KXWTI | KXWTIW | KXBRENTD | KXBRENTW | KXCOPPERD | KXCOPPERW | KXNATGASD | KXGOLDD | KXSILVERD |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-30 | 3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-11-06 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-11-13 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-11-20 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-11-27 | 2 | 0 | 1 | 1 | 1 | 1 | 0 | 0 | 1 |
| 2026-12-04 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-12-11 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-12-18 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2026-12-25 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

frame gaps (consecutive hist frames > 1.6 h apart, recorded > 40 min apart, or a hist -> recorded switch):
  Sat 12-19 04:00 -> Sat 12-19 23:36 (hist -> rec, 19.6 h)
  Mon 12-21 01:03 -> Mon 12-21 01:50 (rec -> rec, 0.8 h)
frames with ok != True: 0
hist frames: 1229, hour-aligned 1229; expected hourly count 1229 (first Thu 10-29 00:00 last Sat 12-19 04:00)
history_frames hold only markets settled before the engine's first frame (Dec 19): events closing after Dec 19 23:36Z cannot be in a hist PRE frame.
PRIMARY rungs with an event closing after 2026-12-19 23:36Z: 0

spread (ya-yb, cents) of rungs at PRE and POST: percentiles 10/50/90/99
  PRIMARY KXWTI      n=167 PRE [1.0, 3.0, 4.0, 4.0] POST [1.0, 1.0, 3.0, 4.0]
  PRIMARY KXBRENTD   n=119 PRE [1.0, 4.0, 7.0, 10.8] POST [1.0, 2.0, 4.0, 4.0]
  PRIMARY KXBRENTW   n=17 PRE [3.0, 3.0, 4.0, 4.0] POST [1.6, 3.0, 3.0, 3.8]
  PRIMARY KXCOPPERD  n=97 PRE [3.0, 4.0, 33.6, 95.0] POST [2.0, 4.0, 4.0, 4.4]
  PRIMARY KXCOPPERW  n=13 PRE [1.0, 3.0, 3.0, 3.9] POST [3.0, 3.0, 3.8, 4.0]
  PRIMARY KXNATGASD  n=105 PRE [4.0, 4.0, 39.6, 66.8] POST [2.0, 4.0, 9.8, 28.9]
  PRIMARY KXGOLDD    n=160 PRE [1.0, 3.0, 4.0, 4.0] POST [1.0, 2.0, 3.0, 4.0]
  PRIMARY KXSILVERD  n=158 PRE [1.0, 3.0, 4.0, 4.0] POST [1.0, 2.0, 3.0, 4.0]
  SUN22 KXWTI      n=247 PRE [2.0, 4.0, 4.0, 4.0] POST [1.0, 2.0, 4.0, 4.0]
  SUN22 KXWTIW     n=38 PRE [2.0, 3.0, 4.0, 4.0] POST [2.0, 3.0, 4.0, 4.0]
  SUN22 KXBRENTD   n=124 PRE [1.0, 3.0, 4.0, 4.0] POST [1.0, 2.0, 4.0, 4.0]
  SUN22 KXBRENTW   n=76 PRE [2.0, 3.0, 4.0, 4.0] POST [1.0, 2.0, 3.0, 4.0]
  SUN22 KXCOPPERD  n=122 PRE [3.0, 4.0, 4.0, 4.0] POST [3.0, 4.0, 4.0, 4.0]
  SUN22 KXCOPPERW  n=92 PRE [2.0, 3.0, 4.0, 4.1] POST [2.0, 3.0, 4.0, 4.0]
  SUN22 KXNATGASD  n=223 PRE [4.0, 4.0, 10.0, 33.8] POST [2.0, 4.0, 11.0, 30.6]
  SUN22 KXGOLDD    n=163 PRE [1.0, 3.0, 4.0, 5.1] POST [1.0, 2.0, 3.0, 4.0]
  SUN22 KXSILVERD  n=151 PRE [1.0, 3.0, 4.0, 4.0] POST [1.0, 2.0, 4.0, 4.0]

rungs with identical PRE and POST quote (yb and ya both unchanged) -- stale-quote check:
  PRIMARY KXWTI      5/167 = 3%
  PRIMARY KXBRENTD   0/119 = 0%
  PRIMARY KXBRENTW   1/17 = 6%
  PRIMARY KXCOPPERD  2/97 = 2%
  PRIMARY KXCOPPERW  3/13 = 23%
  PRIMARY KXNATGASD  0/105 = 0%
  PRIMARY KXGOLDD    5/160 = 3%
  PRIMARY KXSILVERD  3/158 = 2%
  SUN22 KXWTI      15/247 = 6%
  SUN22 KXWTIW     11/38 = 29%
  SUN22 KXBRENTD   1/124 = 1%
  SUN22 KXBRENTW   12/76 = 16%
  SUN22 KXCOPPERD  15/122 = 12%
  SUN22 KXCOPPERW  4/92 = 4%
  SUN22 KXNATGASD  7/223 = 3%
  SUN22 KXGOLDD    3/163 = 2%
  SUN22 KXSILVERD  2/151 = 1%

perp 'ref' in recorded frames (561 of 3190 perp records carry a ref_ts): share of consecutive recorded-frame pairs with an UNCHANGED ref, CME-shut window (Fri 22:00 - Sun 23:00Z) vs the rest
  P:KXWTIFUTURE    shut-window pairs 56 unchanged 98% | other pairs 231 unchanged 25%
  P:KXBRENTFUTURE  shut-window pairs 56 unchanged 98% | other pairs 231 unchanged 28%
  P:KXHHGASFUTURE  shut-window pairs 56 unchanged 98% | other pairs 231 unchanged 29%
  P:KXCOPPERPERP   shut-window pairs 56 unchanged 98% | other pairs 231 unchanged 26%
  P:KXGOLDPERP     shut-window pairs 56 unchanged 21% | other pairs 231 unchanged 3%
  P:KXSILVERPERP   shut-window pairs 56 unchanged 98% | other pairs 231 unchanged 25%
(recorded frames exist only from Sat 12-19 23:36: the shut windows seen are Dec 19-20 and the current weekend, which includes the Dec 25 CME holiday)

weekends excluded (no POST frame yet): ['2026-12-25']
```
