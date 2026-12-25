# P6 multi-day gold and silver ladders: IV vs realised vol, level offset, model-edge census, calibration, power (measurement note, 2026-12-25)

Desk P6 (precious metals), quant research. **Measurement only.** Paper fund; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/`, `pods/` touched; no orders; no Kalshi account tools; nothing committed. The only external input is 4 public `get_market` reads (of the 8 allowed; no HTTP 429) of the finalized weekly rungs, fetched 2026-12-25T02:54Z, flagged EXTERNAL below. Every number below is printed by `research/notes/code/p6_multiday_ladders.py` (`python3 -I research/notes/code/p6_multiday_ladders.py`, numpy + scipy only, about 20 s, deterministic: two runs byte-identical); its full output is `research/notes/code/p6_multiday_ladders.out.txt`. Tables here are pasted from that output, not retyped.

## 0. Summary

- **What the ledger holds.** 241 frames, 2026-12-19 23:36Z to 12-25 02:28Z (30-minute cadence, one 47-minute gap). Each of KXGOLDW, KXSILVERW, KXGOLDMON, KXSILVERMON, KXGOLDDIRY is **one event** (weekly close Thu 12-24 18:45Z; month-end and year-end both 12-31 22:00Z). 178 of the 241 frames are *live* (outside the weekend closure Fri 22:00Z - Sun 23:00Z and outside the Christmas gap I flag as HOL = 12-24 18:30Z to 12-25 22:00Z); the other 63 are excluded from the live statistics (47 closure + 16 HOL).
- **IV/RV, weekly (1 event each).** Gold, ladder-implied vol over trailing-7d RV: 0.81 (<6 h), 0.90 (6-24 h), 1.06 (24-72 h), 0.89 (>72 h); silver 0.95, 0.92, 1.06 (no silver fit >72 h: 1 rung). Over 14d RV the ratios are 0.71-0.84 and over 30d RV 0.57-0.76. Within the one gold weekly event the 7d ratio goes 0.91, 0.89, 1.06, 1.06, 0.86 on consecutive days: it crosses 1.
- **IV/RV, Dec-31 ladders (1 event each, nothing closed).** Over 7d RV: gold month-end 1.20 [p10 1.10, p90 1.26], silver month-end 1.17, gold year-end 1.10 (1.32 / 1.27 / 1.20 if the Christmas gap is removed from the horizon, section 2c). Over 14d RV 0.90-0.97; over 30d RV 0.79-0.86. Only the >72 h bucket exists for them (all live frames are 123-214 trading hours from the close (the HOL frames, 114-123 h, are excluded)).
- **Independent events per bucket: 1 for every populated cell** (gold and silver weekly share one close minute). So **no corner shows IV/RV persistently away from 1 across independent events**: the sample is one event per cell. The ratio depends on the RV window chosen (7d vs 14d vs 30d moves it by 0.2-0.3) more than on tenor.
- **Level offset (fit level minus perp ref, same snapshot, sigma fixed at 7d RV).** Weekly gold: -0.2 / +0.04 dollars under 24 h to close (scatter sd 1.7 dollars, strike spacing 20 dollars), then +2.6 and +2.7 dollars at 24-72 h and >72 h (87-89% of frames positive). Weekly silver about 0 (scatter 0.03-0.06 on 1.00 spacing). Month-end gold +7.8 dollars (93% positive), month-end silver +0.17 (99% positive), year-end gold +18.3 dollars (92% positive, scatter 13). Resolution: the quote-noise bound is 0.2-1.6 dollars but the measured frame-to-frame scatter is 1.7-13 dollars (the fit rmse is 1.3-4.3 cents of probability, several times the quote noise), so the offset locates the ladder centre to roughly one-tenth of a rung spacing, not better.
- **Census (7d vol, taker at the touch, live frames): 19.4% of 16,596 rung-side-frames beat ask + fee + half-spread; 5.8% under the conservative min-of-three-vols fair.** The literal reading of the brief (lowest vol for the YES side, highest for the NO side) is anti-conservative for in-the-money sides and flags 18.6%; on the one closed weekly its flagged mid-price sides lost 6.8-27.8 cents per contract.
- **Settled so far (EXTERNAL reads): 1 weekly close (gold S* in (3622.99, 3642.99], silver in (41.99, 42.99]), 0 monthly, 0 year-end.** One draw per series, so scoring is a description, not a test. At the weekly close, favourites priced at 0.90 or more beat their ask by 3.6-9.9 cents (all won); sides priced 0.10-0.90 fell short of their ask by 1.1-4.2 cents; longshots at 0.10 or less lost (2.0-5.6 cents of ask). Census-flagged sides (7d vol): +1.9 to +5.4 cents per contract in the 0.90+ zone, -2.0 to -25.4 cents in the 0.10-0.90 zone, -5.5 to -10.6 cents at 0.10 or less.
- **Power.** At 80% power, one-sided 5%: a 3-cent net edge needs **795 independent clusters** at the per-contract sd 0.34 (EXTERNAL figure from an earlier census; my own measured sds 0.374 mid-zone / 0.254 flagged-pooled give 961 / 445); a 5-cent edge needs **286** (346 / 161). Weekly gold alone is 52 clusters a year: 15.3 years for 3 cents, 5.5 years for 5 cents (7.6 / 2.8 if gold and silver counted as two clusters per week, which their correlation does not support); month-end 66 / 24 years; year-end 795 / 286 years. **There is no outcome-testable corner on any ledger timescale; only within-snapshot, outcome-free relations (offset, IV vs RV, cross-rung consistency) can be measured now.**

## 1. Data, clocks and definitions

Inputs: `data/snaps/*/*.json.gz` (all 241 frames), `data/cache/perp_candles.json` (hourly, `ts` = candle END; 714 candles 11-25 01:00Z to 12-25 00:00Z), `data/meta/perp_bars.json` (engine hourly marks, used only after the last candle; this affects only HOL frames, which are not in the live statistics; candle close vs engine mark on the 120-candle overlap: median |diff| 7.1 bps gold, 11.7 bps silver), `data/meta/settled.json` (no KXGOLDW / KXSILVERW / MON / DIRY rung in it; it has 3 KXGOLDD rungs, all YES).

- **Trading clock.** Calendar hours minus the weekend closure (the bot's `closed_seconds`). Tenor bucket = trading hours from the frame to the close: <6, 6-24, 24-72, >72. **Holiday gap flagged:** 12-24 18:30Z (CME early close; the silver ref is frozen at 4.2621 from the 18:48Z frame, the gold ref moves only 3.6380-3.6410 from then to 02:28Z) to 12-25 22:00Z. The primary clock still counts those hours as trading (the brief's clock); section 2c re-runs the Dec-31 ladders with them removed. 12-25 and 1-1 are the only holidays inside the horizon; 1-1 is after the 12-31 close.
- **Spot** = `ref / cs` of the same frame (gold cs 0.001, silver 0.1). **Rungs in a fit:** `greater` strikes with both sides quoted, ask minus bid at most 0.10, mid in [0.02, 0.98]. P(YES) = Phi((ln(L/K) - sd^2/2)/sd), sd = sigma sqrt(h/8760), zero drift. Fit A: L = ref, sigma free (n >= 3 rungs). Fit B: sigma = trailing 7d RV, L free (n >= 3). Fit C: both free (n >= 5, a cross-check). These choices were fixed before any outcome was read; none was tuned.
- **RV:** close-to-close log returns of consecutive hourly closes outside the closure, zero-mean, annualised sqrt(mean r^2 x 8760); trailing 7/14/30 days of candles with `ts` <= the frame. The candle file begins 11-25 01:00Z, so the 30d window is 29.96 days at most (coverage printed 0.98 of its trading hours, every live frame).
- **Caveat from an earlier note, not re-measured here (external input):** `gold-vol-calibration-2026-12-20.md` found hourly-return vol does not scale as sqrt(time) beyond about 12 h (realised 0.36 at 12 h, 0.27 at 46 h, 0.23 at 94 h). An IV/RV ratio below 1 against hourly RV at multi-day tenors is therefore the expected sign of that effect, and a ratio near 1 on the monthly ladders is a ratio of a multi-day implied vol to an hourly-return RV; the two are not like for like.

## 2. Ladder-implied vol vs realised vol, by tenor (live frames)

| series | bucket (trading h) | frames fit / live | events | rungs med | IV med [p10,p90] | RV7 med | IV/RV7 med [p10,p90] | IV/RV14 med [p10,p90] | IV/RV30 med [p10,p90] | rmse c med | IV at grid edge |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDW | <6 | 8 / 11 | 1 | 4 | 0.187 [0.122, 0.217] | 0.232 | 0.81 [0.53, 0.93] | 0.71 [0.47, 0.82] | 0.57 [0.38, 0.67] | 3.35 | 0 |
| KXGOLDW | 6-24 | 33 / 36 | 1 | 8 | 0.212 [0.189, 0.242] | 0.234 | 0.90 [0.81, 1.03] | 0.77 [0.70, 0.88] | 0.65 [0.58, 0.74] | 1.86 | 0 |
| KXGOLDW | 24-72 | 93 / 93 | 1 | 11 | 0.252 [0.221, 0.270] | 0.239 | 1.06 [0.92, 1.13] | 0.84 [0.75, 0.91] | 0.76 [0.66, 0.81] | 1.79 | 0 |
| KXGOLDW | >72 | 38 / 38 | 1 | 8 | 0.226 [0.219, 0.231] | 0.255 | 0.89 [0.88, 0.91] | 0.74 [0.72, 0.76] | 0.66 [0.64, 0.68] | 1.33 | 0 |
| KXSILVERW | <6 | 4 / 11 | 1 | 3 | 0.407 [0.402, 0.422] | 0.429 | 0.95 [0.94, 0.99] | 0.83 [0.82, 0.86] | 0.67 [0.66, 0.69] | 2.36 | 0 |
| KXSILVERW | 6-24 | 32 / 36 | 1 | 4 | 0.395 [0.353, 0.412] | 0.428 | 0.92 [0.82, 0.96] | 0.75 [0.67, 0.83] | 0.65 [0.57, 0.67] | 1.93 | 0 |
| KXSILVERW | 24-72 | 81 / 93 | 1 | 5 | 0.443 [0.395, 0.488] | 0.423 | 1.06 [0.93, 1.16] | 0.81 [0.72, 0.89] | 0.72 [0.63, 0.79] | 1.70 | 0 |
| KXSILVERW | >72 | 0 / 38 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| KXGOLDMON | >72 | 175 / 178 | 1 | 12 | 0.286 [0.275, 0.298] | 0.239 | 1.20 [1.10, 1.26] | 0.97 [0.92, 1.05] | 0.86 [0.82, 0.90] | 2.21 | 0 |
| KXSILVERMON | >72 | 176 / 178 | 1 | 10 | 0.493 [0.460, 0.555] | 0.427 | 1.17 [1.06, 1.30] | 0.93 [0.87, 1.02] | 0.79 [0.75, 0.88] | 2.20 | 0 |
| KXGOLDDIRY | >72 | 178 / 178 | 1 | 8 | 0.267 [0.231, 0.286] | 0.239 | 1.10 [0.99, 1.17] | 0.90 [0.83, 0.95] | 0.80 [0.71, 0.85] | 4.30 | 0 |

Cells: median [p10, p90] over frames. 30d RV is a 29.96-day window for every live frame (coverage 0.98). "events" counts distinct closes with at least one fit in the bucket: **1 everywhere** (gold and silver weekly close the same minute). The frames in a bucket are overlapping 30-minute looks at that one event (e.g. 93 gold-weekly frames at 24-72 h span 3 days of one path), so frame counts are not sample sizes.

### 2b. The same event on consecutive days (not independent)

| series | day (UTC) | frames | median hours-to-close | IV med | RV7 med | IV/RV7 med |
|---|---|---|---|---|---|---|
| KXGOLDW | 12-20 | 1 | 91.2 | 0.227 | 0.250 | 0.91 |
| KXGOLDW | 12-21 | 47 | 78.7 | 0.225 | 0.252 | 0.89 |
| KXGOLDW | 12-22 | 47 | 54.6 | 0.252 | 0.240 | 1.06 |
| KXGOLDW | 12-23 | 47 | 30.6 | 0.251 | 0.237 | 1.06 |
| KXGOLDW | 12-24 | 30 | 10.9 | 0.202 | 0.234 | 0.86 |
| KXSILVERW | 12-22 | 45 | 54.1 | 0.438 | 0.426 | 1.04 |
| KXSILVERW | 12-23 | 47 | 30.6 | 0.437 | 0.419 | 1.04 |
| KXSILVERW | 12-24 | 25 | 12.2 | 0.400 | 0.430 | 0.93 |
| KXGOLDMON | 12-20 | 1 | 213.5 | 0.274 | 0.250 | 1.10 |
| KXGOLDMON | 12-21 | 47 | 200.9 | 0.280 | 0.252 | 1.14 |
| KXGOLDMON | 12-22 | 47 | 176.9 | 0.288 | 0.240 | 1.20 |
| KXGOLDMON | 12-23 | 47 | 152.8 | 0.294 | 0.237 | 1.24 |
| KXGOLDMON | 12-24 | 33 | 130.9 | 0.279 | 0.234 | 1.20 |
| KXSILVERMON | 12-20 | 1 | 213.5 | 0.490 | 0.445 | 1.10 |
| KXSILVERMON | 12-21 | 47 | 200.9 | 0.534 | 0.445 | 1.23 |
| KXSILVERMON | 12-22 | 47 | 176.9 | 0.529 | 0.425 | 1.24 |
| KXSILVERMON | 12-23 | 47 | 152.8 | 0.486 | 0.419 | 1.17 |
| KXSILVERMON | 12-24 | 34 | 131.6 | 0.459 | 0.430 | 1.07 |
| KXGOLDDIRY | 12-20 | 1 | 213.5 | 0.290 | 0.250 | 1.16 |
| KXGOLDDIRY | 12-21 | 47 | 200.9 | 0.279 | 0.252 | 1.10 |
| KXGOLDDIRY | 12-22 | 47 | 176.9 | 0.270 | 0.240 | 1.14 |
| KXGOLDDIRY | 12-23 | 47 | 152.8 | 0.267 | 0.237 | 1.13 |
| KXGOLDDIRY | 12-24 | 36 | 131.6 | 0.231 | 0.234 | 0.99 |

### 2c. Holiday sensitivity (Dec-31 ladders)

| series | frames | median h | median h without HOL | IV primary | IV without HOL | RV7 primary | RV7 without HOL | IV/RV7 primary | IV/RV7 without HOL |
|---|---|---|---|---|---|---|---|---|---|
| KXGOLDMON | 175 | 168.7 | 141.2 | 0.286 | 0.314 | 0.239 | 0.239 | 1.20 | 1.32 |
| KXSILVERMON | 176 | 168.4 | 140.9 | 0.493 | 0.541 | 0.427 | 0.427 | 1.17 | 1.27 |
| KXGOLDDIRY | 178 | 167.9 | 140.4 | 0.267 | 0.292 | 0.239 | 0.239 | 1.10 | 1.20 |

Frames inside the weekend closure (47 per event; ref frozen or near-frozen) are excluded from all of the above; pooled over the five series they give median IV/RV7 1.10 (see `.out.txt`).

**Reading.** Weekly gold and silver: the ladder implies roughly the trailing 7-day vol (0.8-1.06) and less than the 14d / 30d vol, with no tenor trend that is larger than the day-to-day swing inside the single event. Month-end and year-end ladders: 1.1-1.2 of the 7d vol, 0.8-1.0 of the 14d and 30d vol. Nothing here is persistent across independent events because there is exactly one event per cell. With 1 event the right statement is: the IV/RV ratio medians in this one week ranged from 0.57 to 1.20 depending on the RV window and ladder, and the choice of RV window, not the market, accounts for most of that range.

## 3. The ladders' own level offset (fit level minus ref, dollars)

| series | bucket | frames B / C | offset B med [p10,p90] $ | share B>0 | offset C med [p10,p90] $ | IV C med | quote-noise resolution med $ | empirical scatter sd $ = (p90-p10)/2.56 | spacing $ | spacing / empirical sd | ref-level $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDW | <6 | 8 / 4 | -0.20 [-1.94, 2.42] | 0.50 | -0.19 [-1.04, 1.99] | 0.208 | 0.17 | 1.70 | 20.00 | 11.8 | 3638.80 |
| KXGOLDW | 6-24 | 33 / 32 | 0.04 [-2.69, 1.78] | 0.52 | 0.05 [-2.75, 1.80] | 0.212 | 0.21 | 1.75 | 20.00 | 11.5 | 3630.60 |
| KXGOLDW | 24-72 | 93 / 93 | 2.63 [-0.53, 5.72] | 0.87 | 2.58 [-0.35, 5.56] | 0.250 | 0.36 | 2.44 | 20.00 | 8.2 | 3600.70 |
| KXGOLDW | >72 | 38 / 38 | 2.66 [0.07, 5.28] | 0.89 | 1.76 [-0.71, 4.09] | 0.227 | 0.53 | 2.04 | 20.00 | 9.8 | 3648.20 |
| KXSILVERW | <6 | 4 / 0 | 0.00 [-0.05, 0.04] | 0.50 | n/a [n/a, n/a] | n/a | 0.00 | 0.03 | 1.00 | 29.5 | 42.51 |
| KXSILVERW | 6-24 | 32 / 5 | 0.00 [-0.05, 0.05] | 0.53 | -0.02 [-0.04, 0.00] | 0.403 | 0.01 | 0.04 | 1.00 | 26.3 | 42.14 |
| KXSILVERW | 24-72 | 81 / 57 | 0.01 [-0.04, 0.12] | 0.59 | 0.02 [-0.04, 0.09] | 0.450 | 0.01 | 0.06 | 1.00 | 15.7 | 41.37 |
| KXGOLDMON | >72 | 175 / 175 | 7.82 [0.91, 12.10] | 0.93 | 7.53 [2.03, 11.18] | 0.283 | 1.60 | 4.37 | 40.00 | 9.1 | 3615.60 |
| KXSILVERMON | >72 | 176 / 176 | 0.17 [0.08, 0.39] | 0.99 | 0.18 [0.09, 0.32] | 0.491 | 0.04 | 0.12 | 1.00 | 8.3 | 42.00 |
| KXGOLDDIRY | >72 | 178 / 178 | 18.26 [6.69, 41.09] | 0.92 | 18.15 [6.83, 41.04] | 0.262 | 1.21 | 13.44 | 100.00 | 7.4 | 3617.05 |

Fit B holds sigma at the 7d RV; fit C frees it (the two agree within about 1 dollar on gold and 0.02 on silver). "quote-noise resolution" assumes noise uniform across each rung's bid-ask (an assumption, not a measurement); "empirical scatter sd" is (p90 - p10)/2.56 of the offset over frames, which is what the offset actually moves by from one 30-minute frame to the next and is the honest resolution. Strike spacing is 20 dollars (gold weekly), 40 (gold month-end), 100 (gold year-end, median over the event's strikes), 1.00 (silver weekly and month-end).

**Resolution.** Under 24 h the gold weekly offset is indistinguishable from 0 (median -0.2 and +0.04, scatter 1.7 dollars: about 5 bps of ref, about 12 times finer than the 20-dollar rung spacing). At 24 h and beyond it sits at +2.6 to +2.7 dollars, 1.1-1.3 scatter-sds above zero in 87-89% of frames. Month-end gold +7.8 dollars (0.21% of ref) and year-end gold +18.3 dollars (0.5%) are positive in 92-93% of frames. The sign is consistent but this note cannot say why: the model is zero-drift and the offset also contains the perp-ref-to-settle-source basis (KXGOLDDIRY settles on Pyth XAU/USD feed 346, the weekly and month-end gold ladders on feed 3712, per `barrier-bounds-2026-12-21.md`; the perp ref is the gold index), any carry the market puts into forwards (not measured here), and the sigma error. Year-end's offset (+18 dollars) is more than twice month-end's at the same horizon, which a carry story alone does not explain; I did not test the feed-346 basis. **No closed event exists for the monthly or year-end ladders, so none of these offsets has been checked against a settlement.**

## 4. Model-edge census (taker at the touch, live frames)

Rule: fair minus ask > fee + half-spread per contract (fee = ceil(7 p (1-p) 100)/100/100, 100-lot, multiplier 1.0; half-spread = (ask - bid)/2 of the side, bid 0 if absent). Each frame counts every quoted rung twice (YES side, NO side). Variants: **7d** (7d RV), **lit** (the brief's literal wording: YES side at the lowest of 7/14/30d vol, NO side at the highest), **worst** (minimum over the three vols of the side's own fair; the conservative reading). `lit` is not conservative for in-the-money sides: a lower vol raises P(YES) when P(YES) > 0.5, so lit flags more, not fewer.

| series | bucket | zone (side ask) | rung-side-frames | share 7d | share lit | share worst | of 7d-flagged: share YES side | mean 7d edge net c (flagged) | events |
|---|---|---|---|---|---|---|---|---|---|
| KXGOLDW | <6 | <=0.10 | 114 | 0.079 | 0.140 | 0.079 | 0.33 | 3.34 | 1 |
| KXGOLDW | <6 | 0.10-0.90 | 33 | 0.364 | 0.364 | 0.333 | 0.42 | 5.87 | 1 |
| KXGOLDW | <6 | >=0.90 | 27 | 0.148 | 0.148 | 0.037 | 1.00 | 0.64 | 1 |
| KXGOLDW | 6-24 | <=0.10 | 242 | 0.083 | 0.343 | 0.083 | 0.60 | 2.14 | 1 |
| KXGOLDW | 6-24 | 0.10-0.90 | 312 | 0.189 | 0.288 | 0.170 | 0.47 | 2.41 | 1 |
| KXGOLDW | 6-24 | >=0.90 | 161 | 0.168 | 0.075 | 0.000 | 0.44 | 0.52 | 1 |
| KXGOLDW | 24-72 | <=0.10 | 296 | 0.014 | 0.095 | 0.014 | 0.50 | 1.20 | 1 |
| KXGOLDW | 24-72 | 0.10-0.90 | 1488 | 0.127 | 0.244 | 0.042 | 0.13 | 1.89 | 1 |
| KXGOLDW | 24-72 | >=0.90 | 254 | 0.307 | 0.028 | 0.000 | 0.09 | 1.02 | 1 |
| KXGOLDW | >72 | <=0.10 | 87 | 0.080 | 0.575 | 0.080 | 0.00 | 0.51 | 1 |
| KXGOLDW | >72 | 0.10-0.90 | 502 | 0.209 | 0.321 | 0.203 | 0.28 | 0.94 | 1 |
| KXGOLDW | >72 | >=0.90 | 71 | 0.000 | 0.000 | 0.000 | n/a | n/a | 1 |
| KXSILVERW | <6 | <=0.10 | 48 | 0.021 | 0.167 | 0.021 | 0.00 | 1.92 | 1 |
| KXSILVERW | <6 | 0.10-0.90 | 12 | 0.333 | 0.333 | 0.333 | 0.75 | 2.83 | 1 |
| KXSILVERW | <6 | >=0.90 | 17 | 0.412 | 0.412 | 0.235 | 1.00 | 1.85 | 1 |
| KXSILVERW | 6-24 | <=0.10 | 122 | 0.098 | 0.303 | 0.098 | 0.83 | 1.71 | 1 |
| KXSILVERW | 6-24 | 0.10-0.90 | 137 | 0.219 | 0.248 | 0.219 | 0.33 | 1.49 | 1 |
| KXSILVERW | 6-24 | >=0.90 | 81 | 0.284 | 0.259 | 0.025 | 0.91 | 1.05 | 1 |
| KXSILVERW | 24-72 | <=0.10 | 198 | 0.025 | 0.338 | 0.025 | 1.00 | 0.61 | 1 |
| KXSILVERW | 24-72 | 0.10-0.90 | 511 | 0.137 | 0.245 | 0.047 | 0.49 | 1.79 | 1 |
| KXSILVERW | 24-72 | >=0.90 | 166 | 0.578 | 0.235 | 0.000 | 0.41 | 0.94 | 1 |
| KXSILVERW | >72 | 0.10-0.90 | 144 | 0.264 | 0.333 | 0.264 | 0.47 | 1.18 | 1 |
| KXSILVERW | >72 | >=0.90 | 8 | 0.000 | 0.000 | 0.000 | n/a | n/a | 1 |
| KXGOLDMON | >72 | <=0.10 | 924 | 0.000 | 0.037 | 0.000 | n/a | n/a | 1 |
| KXGOLDMON | >72 | 0.10-0.90 | 2888 | 0.114 | 0.100 | 0.026 | 0.12 | 1.95 | 1 |
| KXGOLDMON | >72 | >=0.90 | 698 | 0.752 | 0.301 | 0.090 | 0.28 | 1.75 | 1 |
| KXSILVERMON | >72 | <=0.10 | 724 | 0.001 | 0.177 | 0.001 | 0.00 | 0.53 | 1 |
| KXSILVERMON | >72 | 0.10-0.90 | 2174 | 0.135 | 0.156 | 0.027 | 0.10 | 3.30 | 1 |
| KXSILVERMON | >72 | >=0.90 | 679 | 0.361 | 0.108 | 0.019 | 0.24 | 1.73 | 1 |
| KXGOLDDIRY | >72 | <=0.10 | 1321 | 0.008 | 0.084 | 0.008 | 0.80 | 0.64 | 1 |
| KXGOLDDIRY | >72 | 0.10-0.90 | 1188 | 0.343 | 0.323 | 0.181 | 0.08 | 4.02 | 1 |
| KXGOLDDIRY | >72 | >=0.90 | 969 | 0.633 | 0.314 | 0.143 | 0.36 | 0.78 | 1 |

By tenor only:

| bucket | rung-side-frames | share 7d | share lit | share worst |
|---|---|---|---|---|
| <6 | 251 | 0.147 | 0.203 | 0.120 |
| 6-24 | 1055 | 0.162 | 0.263 | 0.111 |
| 24-72 | 2913 | 0.152 | 0.216 | 0.033 |
| >72 | 12377 | 0.208 | 0.172 | 0.058 |

Counts are rung-side-frames of one event per series (30-minute frames overlap in horizon), so every share is a share of a single path, not of independent trials. Largest shares are the favourites (ask 0.90 or more) on the month-end and year-end ladders (7d: 75% gold month-end, 63% gold year-end, 36% silver month-end): the ladder's IV is 1.1-1.2 of 7d RV, so the 7d model thinks the favourites are underpriced; under the min-of-three vol that share falls to 9-14% (gold) and 2% (silver), because the 30d vol (about 0.33-0.35 gold, backed out of the IV/RV30 ratios) is higher than the ladder's. Longshots (ask 0.10 or less) are flagged under 1% on the monthly ladders and 1-10% on weeklies under 7d and worst vol. The census says where the model and the touch disagree; it does not say the model is right (section 5).

## 5. Settled events: calibration (EXTERNAL outcomes)

Direct outcomes (EXTERNAL, public `get_market`, status finalized, fetched 2026-12-25T02:54Z, 4 of 8 allowed calls): KXGOLDW-26DEC2413-T3622.99 yes, T3642.99 no; KXSILVERW-26DEC2413-T41.99 yes, T42.99 no. So gold S* in (3622.99, 3642.99] and silver S* in (41.99, 42.99]; every other rung of those events is INFERRED by monotonicity (adjacent strikes). **That is 1 weekly close, 0 monthly, 0 year-end.** Every rung-side of one event is a deterministic function of the single number S*, so each table below is one draw per series.

| series | bucket | zone | rung-side-frames | mean outcome | mean ask | mean fair 7d | outcome - ask | outcome - fair7 | mean net P&L/ct if bought at touch incl fee |
|---|---|---|---|---|---|---|---|---|---|
| KXGOLDW | <6 | <=0.10 | 114 | 0.000 | 0.020 | 0.011 | -0.020 | -0.011 | -0.021 |
| KXGOLDW | <6 | 0.10-0.90 | 33 | 0.455 | 0.472 | 0.471 | -0.018 | -0.017 | -0.029 |
| KXGOLDW | <6 | >=0.90 | 27 | 1.000 | 0.961 | 0.934 | 0.039 | 0.066 | 0.036 |
| KXGOLDW | 6-24 | <=0.10 | 242 | 0.000 | 0.039 | 0.025 | -0.039 | -0.025 | -0.041 |
| KXGOLDW | 6-24 | 0.10-0.90 | 312 | 0.465 | 0.499 | 0.472 | -0.034 | -0.007 | -0.047 |
| KXGOLDW | 6-24 | >=0.90 | 161 | 1.000 | 0.964 | 0.951 | 0.036 | 0.049 | 0.034 |
| KXGOLDW | 24-72 | <=0.10 | 296 | 0.000 | 0.054 | 0.029 | -0.054 | -0.029 | -0.058 |
| KXGOLDW | 24-72 | 0.10-0.90 | 1488 | 0.481 | 0.494 | 0.485 | -0.012 | -0.004 | -0.026 |
| KXGOLDW | 24-72 | >=0.90 | 254 | 1.000 | 0.940 | 0.945 | 0.060 | 0.055 | 0.056 |
| KXGOLDW | >72 | <=0.10 | 87 | 0.000 | 0.053 | 0.051 | -0.053 | -0.051 | -0.056 |
| KXGOLDW | >72 | 0.10-0.90 | 502 | 0.480 | 0.493 | 0.485 | -0.013 | -0.005 | -0.026 |
| KXGOLDW | >72 | >=0.90 | 71 | 1.000 | 0.929 | 0.904 | 0.071 | 0.096 | 0.067 |
| KXSILVERW | <6 | <=0.10 | 48 | 0.000 | 0.028 | 0.011 | -0.028 | -0.011 | -0.030 |
| KXSILVERW | <6 | 0.10-0.90 | 12 | 0.417 | 0.440 | 0.442 | -0.023 | -0.025 | -0.033 |
| KXSILVERW | <6 | >=0.90 | 17 | 1.000 | 0.954 | 0.952 | 0.046 | 0.048 | 0.043 |
| KXSILVERW | 6-24 | <=0.10 | 122 | 0.000 | 0.044 | 0.025 | -0.044 | -0.025 | -0.047 |
| KXSILVERW | 6-24 | 0.10-0.90 | 137 | 0.453 | 0.494 | 0.458 | -0.042 | -0.006 | -0.054 |
| KXSILVERW | 6-24 | >=0.90 | 81 | 1.000 | 0.960 | 0.956 | 0.040 | 0.044 | 0.037 |
| KXSILVERW | 24-72 | <=0.10 | 198 | 0.000 | 0.056 | 0.033 | -0.056 | -0.033 | -0.059 |
| KXSILVERW | 24-72 | 0.10-0.90 | 511 | 0.487 | 0.498 | 0.490 | -0.011 | -0.003 | -0.024 |
| KXSILVERW | 24-72 | >=0.90 | 166 | 1.000 | 0.945 | 0.954 | 0.055 | 0.046 | 0.051 |
| KXSILVERW | >72 | 0.10-0.90 | 144 | 0.472 | 0.487 | 0.479 | -0.014 | -0.007 | -0.028 |
| KXSILVERW | >72 | >=0.90 | 8 | 1.000 | 0.901 | 0.876 | 0.099 | 0.124 | 0.093 |

(per-contract P&L column = outcome - ask - fee at the touch; "outcome - ask" and "outcome - fair7" are in probability units.) Flagged-side scoring by variant is in section 4b of `.out.txt`; the key lines: 7d-flagged gold weekly sides earned +1.9, +3.0 and +5.4 cents per contract (0.90+ zone, <6 h, 6-24 h, 24-72 h; every one won) and lost 6.5, 6.4, 2.1 and 5.9 cents (0.10-0.90 zone; shares winning 17%, 24%, 59%, 19%) and 5.5-9.1 cents (0.10 or less); `lit`-flagged gold sides at 24-72 h in the 0.10-0.90 zone won 6% of 363 frames and lost 22.6 cents per contract; the pooled flagged-side payoff sd is 0.254. Terminal move against the model's sd:

| series | bucket | frames | median z_model (S* lo .. hi) | median z_ladder (S* lo .. hi) |
|---|---|---|---|---|
| KXGOLDW | <6 | 8 | -0.91 .. 0.24 | -1.13 .. 0.43 |
| KXGOLDW | 6-24 | 33 | -0.22 .. 0.35 | -0.27 .. 0.37 |
| KXGOLDW | 24-72 | 93 | 0.38 .. 0.73 | 0.35 .. 0.68 |
| KXGOLDW | >72 | 38 | -0.27 .. -0.06 | -0.31 .. -0.06 |
| KXSILVERW | <6 | 4 | -1.23 .. 1.09 | -1.31 .. 1.15 |
| KXSILVERW | 6-24 | 32 | -0.19 .. 1.04 | -0.21 .. 1.21 |
| KXSILVERW | 24-72 | 81 | 0.53 .. 1.31 | 0.48 .. 1.27 |

The realised weekly closes sit within about 1.3 sds of the ref in every bucket, so one draw neither supports nor contradicts the model's or the ladder's sd.

**What the one close shows and does not show.** Favourites bought at the touch made money, longshots and mid-priced sides lost, and the net P&L of census-flagged sides depended on the price zone, not on the model's flag. That is a description of where S* landed in (3623, 3643] relative to a ladder centred on about 3634-3638; it is not evidence of a favourite-longshot pattern. One cluster has no variance.

## 6. Power: clusters needed (80% power)

n = ceil(((z_alpha + z_beta) sd / edge)^2), z_alpha = 1.6449 one-sided or 1.96 two-sided, z_beta = 0.8416.

| sd used | edge 3c one-sided | edge 3c two-sided | edge 5c one-sided | edge 5c two-sided |
|---|---|---|---|---|
| measured pooled flagged 0.254 | 445 | 565 | 161 | 204 |
| measured mid-zone 0.374 | 961 | 1219 | 346 | 439 |
| EXTERNAL 0.34 | 795 | 1009 | 286 | 363 |

Where the sds come from: 0.254 is the sd of per-contract net P&L over every flagged rung-side-frame scored (n = 2,405; within-cluster; not a cluster sd: it treats every rung-side-frame as an independent draw, which they are not); 0.374 is the same over all 3,139 mid-zone (0.10-0.90) rung-sides scored; **a between-cluster sd cannot be measured from one close** (the two cluster means, gold and silver weekly mid-zone at 20-28 trading hours to close, are both -2.5 cents, and they share a close minute). 0.34 is the figure quoted in `spreadmr-metals-20261225-census.out.txt` (from LADDERFAIR-108), EXTERNAL here and not re-measured.

How long that takes at the listing cadence (52 weekly clusters a year per series, 12 monthly, 1 year-end; gold and silver weekly close the same minute and correlate 0.16-0.36 per the external LADDERFAIR-108 figure, so the independent count per date is between 1 and 2):

| clusters needed | weekly gold only (52/y) | weekly gold+silver as 2/date (104/y) | monthly (12/y) | year-end (1/y) |
|---|---|---|---|---|
| 795 (3c, sd 0.34) | 15.3 y | 7.6 y | 66.2 y | 795 y |
| 286 (5c, sd 0.34) | 5.5 y | 2.8 y | 23.8 y | 286 y |

## 7. Path markets (KXGOLDHIGHM/LOWM, KXSILVERHIGHM/LOWM): reflection-principle bound comparison only

**Not a lognormal fit and not a price.** Bound used: for a barrier B above spot, P(max >= B) <= 2 P(S_T >= B); below spot P(min <= B) <= 2 P(S_T <= B), with P(S_T..) interpolated linearly in strike from the same frame's KXGOLDMON / KXSILVERMON mids (frame 12-24 18:17Z, the last live frame). A path-market BID above the bound would be a rich path price; none is.

| path market | strike B | path yes bid / ask | terminal-ladder P (interp) | 2*P bound | bid <= bound? | ask <= bound? | barrier touched by the perp's hourly candles since 2026-12-09 22:20Z? |
|---|---|---|---|---|---|---|---|
| KXGOLDHIGHM T3850 | 3850.0 | 0.04/0.14 | 0.045 | 0.091 | yes | NO | no hourly close through it (closest close 3829.70) |
| KXGOLDHIGHM T3900 | 3900.0 | 0.01/0.09 | outside the terminal rung range (3526.99..3886.99) | | | | no hourly close through it (closest close 3829.70) |
| KXGOLDLOWM T3400 | 3400.0 | 0.01/0.1 | outside the terminal rung range (3526.99..3886.99) | | | | no hourly close through it (closest close 3572.70) |
| KXGOLDLOWM T3600 | 3600.0 | 0.7/None | 0.390 | 0.779 | yes | no ask | hourly CLOSE touched (3572.70 at 12-22 13:00Z); candle WICK touched (3505.00 at 12-23 23:00Z) |
| KXGOLDLOWM T3650 | 3650.0 | 0.95/None | 0.551 | 1.000 | yes | no ask | hourly CLOSE touched (3572.70 at 12-22 13:00Z); candle WICK touched (3505.00 at 12-23 23:00Z) |
| KXGOLDLOWM T3800 | 3800.0 | 0.95/None | 0.911 | 1.000 | yes | no ask | hourly CLOSE touched (3572.70 at 12-22 13:00Z); candle WICK touched (3505.00 at 12-23 23:00Z) |
| KXSILVERHIGHM T49 | 49.0 | None/0.07 | outside the terminal rung range (37.99..47.99) | | | | no hourly close through it (closest close 46.99) |
| KXSILVERLOWM T37 | 37.0 | None/0.08 | outside the terminal rung range (37.99..47.99) | | | | no hourly close through it (closest close 40.80) |

HIGHM T3850: bid 0.04 below the 0.091 bound (the ask 0.14 is above it; selling at the bid earns nothing the bound supports). The other gold HIGHM, both silver rows and LOWM T3400 lie outside the terminal rung range, so no bound is available. **Gold LOWM T3600 / T3650 / T3800 (bids 0.70 / 0.95 / 0.95, no ask): the perp's hourly closes since the window opened already include 3572.70 (12-22 13:00Z), below all three barriers.** Perp hourly closes are not Pyth 1-minute closes, and I did not open the path market's rules text (window opens 2026-12-09 17:20 ET per `barrier-bounds-2026-12-21.md`), so I cannot say these markets are certain yes; but with no ask there is nothing to take either way. A single-candle wick to 3505.0 at 12-23 23:00Z (open 3628.1, close 3622.4) is probably a perp artefact. The earlier P6 note `p6-rung-fit-basis-2026-12-24.md` records an EXTERNAL read that KXGOLDD-26DEC2217 settled T3590 yes / T3600 no (I did not re-read it); that would put the Pyth gold level at or below 3600 on 12-22, so I flag these rows to desk P5 as worth a rules check.

## 8. What this measurement cannot do

- **No test of any claim.** One weekly close for each of two correlated series and zero monthly or year-end closes: every IV/RV, offset and census share is a description of one path per cell.
- **IV/RV compares a multi-day implied vol to hourly-return RV** (see the caveat in section 1); no multi-day-return RV was built, so the ratio's level (not only its spread) is biased toward below 1 at long tenor by an effect I cite from an earlier note and did not re-measure.
- **Resolution** of the offset is the frame-to-frame scatter, not a confidence interval; a systematic quote skew across the whole ladder moves every frame together and is not in the scatter.
- Fits use mids with a spread cap of 0.10 and mid in [0.02, 0.98]; the weekly silver ladder had 1-3 usable rungs at short tenor (4 fit frames <6 h, none >72 h), so its IV is thin.
- Maker quotes, fill probabilities, rung depth (sizes) and exits are not modelled; the census is touch-price taker only.
- Settlement source: the weekly/monthly ladders settle on Pyth (feed 3712 gold) 1-minute closes, the year-end on a different Pyth gold symbol (feed 346, per an earlier note); the perp ref basis to those feeds is not measured here.
- The Christmas gap is flagged and sensitivity-tested for the Dec-31 ladders only; the ledger ends 12-25 02:28Z, before the 12-28 reopen, so no frame sees a live Dec-31 ladder under 114 trading hours, and the <6, 6-24, 24-72 buckets exist only for the weeklies.
