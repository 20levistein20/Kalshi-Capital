# KXWHEN*HIT touch markets vs a reflection fair from the perp: measurement, 2026-12-25

Author: quant P5 (research subagent). Paper only. Read-only on the synced ledger (244 frames, 2026-12-19 23:36Z to 2026-12-25 04:00Z, `ok` true on all 244; `data/snaps`, `data/cache/perp_candles.json`, `data/meta/perp_bars.json`, `data/meta/rules.json`, `data/meta/settled.json`). The Kalshi connector was not used. Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ or research/ideas/ was touched. The replica is my own code (`wlib.py`): it imports neither the strategy nor the engine; I only read `engine/fees.py` for the fee rounding rule. All commands: `cd research/notes/p5-when-touch-measure-2026-12-25-scripts && ./run_all.sh` (re-run twice, outputs byte-identical).

## 0. Pre-registration (fixed in the code before any edge was printed)

- **Primary vol**: 14-day window of the perp's hourly candle closes (period END stamp <= the frame's `ts`), calendar-time annualised, sqrt(sum r^2 / sum dt * 365d), frozen candles (o=h=l=c=previous close) dropped, >= 100 points else no price. Secondary: the same on 30 days (reported next to it; the verdict is on the 14-day one). Candles are never closed bars; after the last cached candle (WTI 12-24 19:00Z, gold and silver 12-25 00:00Z) I stitch 30-min bars that end on the hour, `open == 1` and not stale (4 points for gold, 4 for silver, 0 for WTI).
- **Bracket**: vol x 0.75 and x 1.25. Touch probability is increasing in vol, so P_lo is at 0.75x, P_hi at 1.25x. Worst case for a YES buy = P_lo - cost; worst case for a NO buy = (1 - P_hi) - cost.
- **Fee**: engine rule, taker = ceil-to-cent(0.07 * mult * 100 * p(1-p)) / 100 per contract (the `cost_per` convention, a 100-lot average). Lot sizes in section 3 use the exact per-lot rounding. YES buy pays `ya` + fee(ya), NO buy pays `na` + fee(na). `mult` is 1.0 on all six rows.
- **Hurdles**: 4c, 6c, 8c net at the bracket's worst case. Every frame with a perp `ref` is priced (frames with the perp closed are flagged and also counted separately).
- **S** = `ref / cs` from the frame's perp dict (WTI cs 0.01, gold 0.001, silver 0.1; read from the data). **T** = (m.close - ts) / 365 d. **Barrier** = 2nd segment after the series name.
- **Model error** for the verdict (decided before the calibration ran): ME = max(|bias|, SE) of the calibration in section 4 at H = 24h; the test is "best worst-case net edge >= 2 x ME".

The replica agrees with a 200,000-path Monte Carlo (martingale GBM, Brownian-bridge crossing correction, 400 steps) within 1.1 SE on 6 cases (z from +1.1 to -0.7; `check_formula.out`): e.g. S 80.5 B 90 T 0.27 vol 0.30: formula 0.4479, MC 0.4472 +- 0.0011. The rules (`data/meta/rules.json`) settle WHEN on "any one-minute closing price published by Pyth" at or above B, so monitoring is discrete (1 minute), not continuous: the correction (barrier shifted by 0.5826 sigma sqrt(1 min)) lowers the touch probability by 0.05c (Jan row) to 0.12c (Feb, Apr rows) (computed, not applied). Pyth vs the perp's index is a basis risk not measured here.

## 1. Result: no row-frame clears any hurdle at the bracket's worst case

Data: 524 row-frames (a row = one market id in one frame) in 209 of the 244 frames, 6 market ids: KXWHENWTIHIT-90 with deadlines 01JAN27 (165 frames), 01FEB27 (165), 01MAR27 (98), 01APR27 (47); KXWHENGOLDHIT-4000 01APR27 (47 frames, 12-21 22:49Z to 12-22 22:23Z); KXWHENSILVERHIT-50 01APR27 (2 frames, 12-25 03:29Z and 04:00Z). 113 of the WTI row-frames are at frames where the WTI perp is closed (`open` 0, last real index quote used). No WHEN market has settled (`settled.json` has none); no barrier has touched (perp max high since the 12-14 22:00Z listing: WTI 85.04 on 12-22, gold 3729.1, silver 43.8).

Worst-case net edge >= X, all 524 row-frames (`analyze_tables.out`, `tables.md`):

| vol window | X | YES at ask | NO at ask | either | frames | perp-open only |
|---|---|---|---|---|---|---|
| 14d (primary) | 4c | 0 | 0 | 0 | 0 | 0 |
| 14d | 6c | 0 | 0 | 0 | 0 | 0 |
| 14d | 8c | 0 | 0 | 0 | 0 | 0 |
| 30d | 4c / 6c / 8c | 0 / 0 / 0 | 0 / 0 / 0 | 0 | 0 | 0 |

The best worst-case row-frame in the whole ledger is **-1.9c** for YES (14d; -0.6c on 30d) and **-5.3c** for NO (14d; -6.2c on 30d). The bracket contains the market: the market-implied vol (solved from mid on each row) lies inside [0.75, 1.25] x the 14d realised vol on 494 of 498 priced rows (1 below, 3 above; 26 rows have no mid), and inside the same band of the 30d vol on 495 of 498. A +-25% vol bracket is wider than the market's disagreement with realised vol, so no edge can clear at its worst case by construction; the table below shows how far the market is from the centre.

Per series and deadline, 14-day vol (medians over the row-frames; edges per contract net of fee; the 30d table is in `tables.md`):

| series | deadline | rows (frames) | S | T (y) | vol 14d | P at 0.75x / 1x / 1.25x | mid | ya | na | YES edge worst .. best | NO edge worst .. best | max worst-case YES / NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXWHENWTIHIT-90 | 01JAN27 | 165 (165) | 81.46 | 0.026 | 0.312 | 0.009 / 0.049 / 0.114 | 0.075 | 0.10 | 0.96 | -0.098 .. +0.004 | -0.086 .. +0.025 | -0.019 / -0.053 |
| KXWHENWTIHIT-90 | 01FEB27 | 165 (165) | 81.38 | 0.114 | 0.313 | 0.213 / 0.344 / 0.442 | 0.320 | 0.37 | 0.73 | -0.206 .. +0.021 | -0.152 .. +0.076 | -0.149 / -0.099 |
| KXWHENWTIHIT-90 | 01MAR27 | 98 (98) | 81.11 | 0.192 | 0.308 | 0.317 / 0.445 / 0.534 | 0.470 | 0.51 | 0.58 | -0.245 .. -0.023 | -0.111 .. +0.110 | -0.177 / -0.089 |
| KXWHENWTIHIT-90 | 01APR27 | 47 (47) | 84.07 | 0.272 | 0.313 | 0.559 / 0.653 / 0.713 | 0.700 | 0.75 | 0.35 | -0.203 .. -0.049 | -0.080 .. +0.074 | -0.190 / -0.056 |
| KXWHENGOLDHIT-4000 | 01APR27 | 47 (47) | 3598.1 | 0.273 | 0.249 | 0.263 / 0.393 / 0.487 | 0.450 | 0.49 | 0.59 | -0.243 .. -0.019 | -0.094 .. +0.130 | -0.224 / -0.081 |
| KXWHENSILVERHIT-50 | 01APR27 | 2 (2) | 42.62 | 0.266 | 0.388 | 0.265 / 0.392 / 0.482 | 0.455 | 0.50 | 0.59 | -0.252 .. -0.036 | -0.089 .. +0.128 | -0.252 / -0.079 |

("best" = the favourable end of the bracket: YES at P_hi, NO at P_lo; it is a bet that vol is 25% off, not an edge. Counting it anyway: best-case-end net >= 6c on 52 YES and 323 NO row-frames at 14d, which is why the bracket decides the answer.) At the centre vol with no bracket, net >= 6c is met by 3 YES row-frames and 0 NO (14d; 3 and 0 on 30d): all three are the WTI 01JAN27 row on 12-22 (frames 120-122, S 84.4-84.8 after a rally, ya 0.12 on 111/111/11 lots, centre model 0.20-0.23, centre edge +7.4c to +9.8c, worst case -1.9c to -3.7c; at frame 126 the ask was 0.19 on 10 lots with S 84.59). The best centre-vol NO (14d) is +1.1c (gold); at 30d none is positive.

Independent observations behind all of this: one barrier per underlying (WTI 90, gold 4000, silver 50), four WTI deadlines that nest on one price path (rows seen 12-19 23:36Z to 12-24 09:06Z, perp ref 80.25 to 84.81; the 01APR27 row only 12-22 12:07Z to 12-23 11:39Z), gold rows one day (12-21 22:49Z to 12-22 22:23Z, ref 3574.7 to 3627.7), silver 2 frames 31 minutes apart. Counting WTI as 4 nested rows of one bet, gold 1, silver 1, there are at most 3 independent bets, and none has settled.

## 2. Market-implied vol vs realised vs the ladder

Implied vol is solved per row from the mid (touch formula, `iv_mid`). Ladder vol: per frame and underlying, fit (sigma, forward offset) to the terminal rungs within +-8% of the perp, two-sided quotes with spread <= 0.08, >= 3 rungs (`ladder_fit.py`, 1,301 group-frame fits). Medians per row-group:

| series | deadline | n | mid-implied vol (min..max) | realised 14d | realised 30d | iv/14d | iv/30d | DIRY-fit sigma (frames, median) | iv / DIRY-fit | touch at DIRY-fit sigma minus mid |
|---|---|---|---|---|---|---|---|---|---|---|
| WTI | 01JAN27 | 165 | 0.328 (0.227..0.360) | 0.312 | 0.321 | 1.08 | 1.04 | 68, 0.362 | 0.82 | +6.2c |
| WTI | 01FEB27 | 165 | 0.313 (0.291..0.359) | 0.313 | 0.321 | 1.03 | 0.99 | 75, 0.378 | 0.87 | +6.0c |
| WTI | 01MAR27 | 98 | 0.346 (0.322..0.364) | 0.308 | 0.316 | 1.12 | 1.08 | 59, 0.362 | 0.90 | +4.0c |
| WTI | 01APR27 | 47 | 0.364 (0.343..0.408) | 0.313 | 0.321 | 1.18 | 1.15 | 16, 0.378 | 1.01 | -0.1c |
| gold | 01APR27 | 47 | 0.284 (0.268..0.289) | 0.249 | 0.289 | 1.14 | 0.98 | 47, 0.236 | 1.21 | -8.2c |
| silver | 01APR27 | 2 | 0.453 (0.447..0.459) | 0.388 | 0.518 | 1.17 | 0.88 | none | n/a | n/a |

Ladder fits by series over all frames (median sigma): KXWTIDIRY 0.332 (136 frames), KXWTI daily 0.305 (243), KXGOLDDIRY 0.226 (244), KXGOLDD daily 0.236, KXSILVERD daily 0.430. So the touch book is priced at the realised vol (+3% to +18%) and within about +-20% of the ladder's own vol; gold's touch is priced 21% above the DIRY-fit sigma (touch at DIRY-fit sigma is 8.2c under the mid; that is gold's only visible lean, a NO of 1.1c at centre vol, and it disappears at 30d vol 0.289, iv/30d 0.98). Silver has no yearly terminal ladder and no KXSILVERD rung group in its 2 frames (cannot be computed). The ladder's single-rung read at the barrier strike is a different thing: the DIRY T90 rung mid (median 0.07-0.17 across the four deadline groups) implies a terminal vol of 0.42 to 0.50 (`dir_iv`, vs 0.36 from the ATM fit), i.e. the terminal ladder has a fat right tail, a smile that the touch rows do not copy.

**Touch/terminal ratio.** The reflection ratio P(touch)/P(end above) for a driftless walk at the same horizon is 2.01 to 2.03 on every row (model, `analyze_ladder.py`). The market's ratio WHEN-mid / DIRY-same-strike-mid:

| row | DIRY horizon vs deadline | market ratio median (min..max) | model ratio at same T | model ratio WHEN-deadline touch / DIRY-horizon terminal at the ladder sigma |
|---|---|---|---|---|
| WTI 01JAN27 vs DIRY T90 (Dec 31 14:30 EST) | deadline 9.5 h later: like for like | **0.83 (0.38..1.48)** over 139 frames | 2.02 | 2.17 |
| WTI 01FEB27 | 1 month later | 4.00 (1.92..6.00) | 2.03 | 8.64 |
| WTI 01MAR27 | 2 months later | 6.57 (5.33..8.80) | 2.02 | 12.67 |
| WTI 01APR27 | 3 months later | 4.00 (2.57..7.41) | 2.03 | 6.57 |
| gold 01APR27 vs DIRY T4000 | 3 months later (DIRY mid 1-2c, at the floor) | 18.5 (16.8..22.5) | 2.01 | 130 |

On the like-for-like row the market prices touch at 0.83x the terminal rung, 94 of 139 row-frames below 1.0 and none at 2 or above, against a model bound that touch >= terminal (at ratio 1) and a driftless reflection of 2. The ratio is under 1 because the DIRY T90 rung is itself rich (8.5c median mid vs 3.9c lognormal at S 81.46, T 0.0251, vol 0.362 by my formula); the touch row sits at 7.5c. The longer deadlines are priced below the model's cross-horizon ratio (4.0 vs 8.6, 6.6 vs 12.7, 4.0 vs 6.6), but those model ratios divide by a terminal probability of 0.5-4% that the 14d/ladder fits are not able to pin (a rung floor of 1-2c). I would not trade on either number. Settlement sources differ (WHEN: Pyth 1-minute close; DIRY: exchange settlement at 14:30 EST), so touch >= terminal is not an exact bound.

## 3. Consistency across deadlines (all 244 frames)

A later deadline can never be cheaper than an earlier one: YES(early) implies YES(late). Lock = buy YES(late) at ya_l and NO(early) at 1 - yb_e; it pays at least $1 in every state, so it exists when ya_l < yb_e (before fees).

- **Nested pairs** (same barrier, two deadlines): 364 pair-frames in 172 frames, 363 with both quotes (JAN/FEB 123, JAN/MAR 58, JAN/APR 47, FEB/MAR 96, FEB/APR 40; MAR/APR never coexist in a frame). **Violations: 0** (gross), mid inversions 0, net-of-fee locks $0.00. Closest approach: ya_l - yb_e = +0.19 (FEB vs MAR, frame 5); by pair the minimum margin is 0.30 (JAN/FEB), 0.44, 0.57, 0.19, 0.25. Gold and silver have one deadline each.
- **Cross-ladder bound** (not asked, same logic): YES(WHEN, any deadline after the Dec 31 terminal) is implied by YES(DIRY same strike). Lock = YES(WHEN) + NO(DIRY): 522 pair-frames (207 frames); gross violations 8, all WTI 90 Jan-1 vs DIRY T90, at frames 160 (12-23 09:37Z), 164 (11:39Z) and 190-195 (12-24 00:55Z to 03:29Z). Net of per-lot fee at the displayed size (min of WHEN `yas` and DIRY `ybs`): 8 packages > 0, $0.02 to **$1.02** each (36 lots at ya 0.07 / yb 0.11); the $5.02 sum over the 8 frames is the same resting liquidity seen repeatedly, not additive. At 1 lot (fee rounded up to 1c each side) 6 are positive, 1c-3c per package. It is a bet on the two rule sets being equivalent (Pyth 1-minute close vs ICE settlement), so it is a near-miss, not a lock, and the money is a dollar. Gold WHEN vs DIRY T4000: 0 violations in 47 (min margin 0.44). Files: `consistency_nested.csv`, `consistency_cross.csv`.

## 4. Calibration of the formula and the vol estimate on the perps' own candle history

Test of the 14-day vol plus the reflection formula at 1 to 7 day horizons, not of a months-long horizon (the market rows have T of 0.03 to 0.27 years; this tests 0.003 to 0.019 years). For every hourly candle end t0 with 14 full days of candles behind it (vol from (t0-14d, t0] only, >= 100 non-stale points), S0 = that close, barrier S0 * exp(+-k s), s = vol sqrt(H/8760h), k in {0.5, 1, 1.5} standard-deviation distances, H in {24, 72, 168} hours, realised = any hourly candle high/low in (t0, t0+H] on the barrier. 14,190 records (up and down touches, three perps). Starts exist only from 12-09 01:00Z to 12-24 (WTI) and 12-25 (gold, silver): the 30-day cache is 11-24 to 12-25 and 14 days go to the vol.

**Effective independent samples** (non-overlapping H windows, summed over the three perps and treated as independent, which is optimistic since gold and silver are strongly correlated): H=24: 45 (15 per perp); H=72: 15 (5 per perp); H=168: 6 (2 per perp). Overlapping hourly starts give 310-716 records per cell per perp but about 15 independent days. SE = max(binomial SE with those windows, moving-block bootstrap with H-hour blocks when >= 8 blocks exist; blocks resampled jointly across perps). Bias = realised - predicted.

Pooled across the three perps (14d vol; `calib_lb14.out`; the same table restricted to windows with >= 90% of the H hours covered by candles is the `POOLED_cmpl` block in that file, bias at H=24 -4.9 / -1.4 / +1.8pp, no different in kind):

| H | k | n | predicted | realised | bias | SE bootstrap | SE binomial | windows |
|---|---|---|---|---|---|---|---|---|
| 24 | 0.5 | 1922 | 0.617 | 0.564 | -5.4pp | 5.0 | 7.3 | 45 |
| 24 | 1.0 | 1922 | 0.317 | 0.297 | -2.0pp | 3.9 | 6.9 | 45 |
| 24 | 1.5 | 1922 | 0.134 | 0.150 | +1.6pp | 2.7 | 5.1 | 45 |
| 72 | 0.5 | 1642 | 0.617 | 0.566 | -5.1pp | n/a (5 blocks) | 12.6 | 15 |
| 72 | 1.0 | 1642 | 0.317 | 0.277 | -4.1pp | n/a | 12.0 | 15 |
| 72 | 1.5 | 1642 | 0.134 | 0.095 | -3.9pp | n/a | 8.8 | 15 |
| 168 | 0.5 | 1166 | 0.617 | 0.538 | -7.9pp | n/a (2 blocks) | 19.9 | 6 |
| 168 | 1.0 | 1166 | 0.317 | 0.205 | -11.2pp | n/a | 19.0 | 6 |
| 168 | 1.5 | 1166 | 0.134 | 0.090 | -4.4pp | n/a | 13.9 | 6 |

All k together: H=24 bias -1.9pp (SE 3.5 bootstrap, 7.1 binomial); H=72 -4.3pp (12.4 binomial); H=168 -7.9pp (19.6 binomial). By perp at H=24: WTI +1.0 / +3.2 / +10.7pp (k 0.5 / 1 / 1.5; the k=1.5 cell is z 1.2 on the binomial SE, 1.95 on the bootstrap), gold -8.9 / -6.7 / -3.7, silver -6.1 / -0.9 / +0.7. The sign differs by perp (WTI under-predicted at k=1.5, gold over-predicted at every k); I did not decompose it into vol-estimate error vs formula error. Sensitivity with a 7-day vol window (`calib_lb7.out`, 22,230 records, 66 windows at H=24): all-k H=24 bias +0.6pp (SE 3.1 / 5.9), H=72 +0.7pp (10.5), H=168 -3.8pp (16.0): the sign flips with the vol window, so the vol-window choice moves the calibration by about 2.5pp, as large as the bias itself. Not computed: forward-vs-trailing vol ratio per cell.

**Reading**: no bias is distinguishable from zero (|z| <= 2 in every pooled cell at H >= 72; the largest pooled H=24 cell is -5.4pp at SE 5-7), but the resolution is +-4pp at best (H=24 bootstrap) and +-7pp to +-20pp on the longer horizons, which is the size of the 6c hurdle. This is not a test that the formula is right for a one-year touch; it only says nothing in 15 independent days contradicts it. Model error for the verdict: ME = max(|bias|, SE_bootstrap) at H=24 = **3.5pp**; 2 x ME = **7c** (14c if the binomial SE is used).

## 5. Verdict

**No.** There is no row-frame (0 of 524, 0 of 209 frames, either vol window, perp-open or not) where a taker buy clears even 4c net at the bracket's worst case; the best worst-case edge is **-1.9c** (WTI KXWHENWTIHIT-90-01JAN270000, frame 120, 12-22 ts 1797944927, S 84.81, T 0.0265, ya 0.12 on 111 lots, mid 0.105, vol 0.306, P 0.108 / 0.226 / 0.330 at 0.75x / 1x / 1.25x), against a 7c bar of 2 x ME. Without the bracket (centre vol, not the pre-registered test) the best edge is +9.8c (14d; +11.5c on 30d), 2.8 x ME, at the ask of 111 lots on that same row; these are the only 3 row-frames in 524 that reach 6c, one row on one rally, and the model there ranges 0.108 to 0.330 over the +-25% bracket against an ask of 0.12, so the +9.8c is not out-of-sample-honest. YES-at-ask is rich on every row (median worst-case -0.10 to -0.25). NO-at-ask has a positive median only at the favourable end of the bracket (+2.5c to +13c) and never clears at the worst. Deadline consistency: 0 violations on 363 nested pair-frames. The only positive-lock candidate is the cross-product WHEN vs terminal (8 frames, at most $1.02 on 36 lots after fees), conditional on two different rule sets.

Where this leaves the desk: KXWHEN has about 3 independent bets (one WTI path with four nested deadlines, gold, silver) and 5.2 days of history with nothing settled, so even a significant gap could not be told from vol-regime noise. The honest content is: the market already prices the touch at 1.03x to 1.18x the 14-day realised vol and within about 20% of the ladder's vol, inside the bracket. Re-measure after the 2027-01-01 05:00Z settlement of the Jan row and with the ledger's longer history; if a build is wanted the Jan row against the DIRY T90 rung is the only thing that ever moved, and it is worth $1.

## 6. Not computed, or limits

- Silver: 2 frames, no yearly ladder, no KXSILVERD fit in those frames; its implied-vs-ladder line is blank.
- KXWTIMAX/KXWTIMIN (strikes 115+ and 60-65) have no strike at the 90 barrier: not compared.
- WHEN rows exist in the ledger only for part of each market's life (all four WTI deadlines coexist in 22 frames; MAR and APR never): that is what the snapshots recorded, not the markets' true listing.
- The vol is calendar-time (weekends count as elapsed time); a trading-clock vol would be higher on WTI and is not tested. The forward-vs-trailing vol decomposition of the calibration bias is not computed.
- ya >= 0.97 on 2 row-frames and na >= 0.97 on 55 (dead or far-OTM books), all with negative edges; none excluded.
- The 30-day window covers 23.9 to 30.0 days at the early frames (cache starts 11-24 01:00Z); `span30` is in `rows.csv`.

Files in `p5-when-touch-measure-2026-12-25-scripts/`: `wlib.py` (replica), `run_markets.py` (-> `rows.csv`, 524 rows), `ladder_fit.py` (-> `ladder.csv`), `analyze_ladder.py` (-> `rows_ladder.csv`), `analyze_tables.py`, `analyze_iv.py`, `build_tables.py` (-> `tables.md`), `consistency.py` (-> `consistency_*.csv`, `consistency.out`), `calib.py` (-> `calib_lb14_*`, `calib_lb7_*`), `check_formula.py`, `run_all.sh`.
