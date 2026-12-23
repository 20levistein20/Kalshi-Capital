# P7: EIA crude and SPR pre-registrations scored against the 2026-12-23 print (quant P7, bell D, written ~22:45Z)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/, tests/ or pods/ edited; no orders; no account tools. Kalshi reads were
public `get_market` only, one ticker at a time (two 429s, waited 20 s, no loop). Scratch calc: `scratchpad/score.py` (normal CDF, not stored in repo).

## 0. The first-print numbers, and how well they are sourced
**eia.gov/petroleum/supply/weekly/ and ir.eia.gov/wpsr/wpsrsummary.pdf were NOT opened**: the fetch tool refused both (`PROVENANCE_REQUIRED`,
"do not retry"), so I did not retry. Every EIA number below is therefore secondary (news pages that cite EIA); the exact thousand-bbl values
were not read from Table 1. Same limitation as the earlier P7 notes.

| item (week ending 2026-12-18; EIA release 12-23 15:30Z) | value | sources |
|---|---|---|
| Commercial crude excl. SPR, change | **+828,000 bbl** (consensus -1.0M per Longbridge) | boereport (Reuters text), econotimes, longbridge, globaleye24 (828K), finscans/gazewire (+0.8M) |
| Commercial crude level | **423.3 M bbl** (derived 423.309 = 422.481 + 0.828) | boereport, finscans, gazewire, archyde |
| SPR level / change | **259.4 M bbl, -3.66M** (10th straight weekly fall, record low) | longbridge (Wallstreetcn text), econotimes; globaleye24 "-3.7M to 259M" |
| Gasoline | +877,000 bbl to 227.2M (boereport); consensus +2M | boereport, longbridge, econotimes |
| Distillate | +1.66-1.7M bbl to ~115M (boereport); consensus +1M | boereport, longbridge, econotimes |

- Independent news items: boereport.com republishes Reuters; econotimes, longbridge (Wallstreetcn), finscans, gazewire, archyde, globaleye24 agree.
- **Outlier rejected**: gsmglobalnews.com says crude "fell 0.4M to 424.2M" (gasoline +1.1M, distillate -0.7M). It conflicts with six other pages and with the
  422.5 prior level, so I did not use it. Flag if anyone sees an EIA-side revision; none seen.
- Level 423.309 is my sum, not a page figure. Prior week 422.481 comes from `p7-api-eia-holdout-2026-12-23.md` (cumulative-sum check against stated 422.5).
- Cross-check of SPR: 263.1 (12-11 level in the 12-21 note) - 3.66 = 259.4 -> consistent. The DOE Monday figure was draw 3.708 to 259.4; the EIA print is draw 3.66.

Retrieval times (WebFetch-stated "stored copy" times; my session clock was ~22:25-22:45Z): boereport 16:58Z, econotimes 16:12Z, finscans 17:29Z, gazewire 17:40Z,
archyde 20:28Z, globaleye24 17:09Z, gsmglobalnews 16:11Z; longbridge not stated. URLs:
- https://boereport.com/2026/12/23/eia-says-us-crude-stocks-gasoline-and-distillate-inventories-rise/
- https://econotimes.com/U-S-Commercial-Crude-Stocks-Rise-as-Cushing-Supplies-Rebound-1789305
- https://longbridge.com/en/news/309621544
- https://finscans.com/news/2026/12/23/wti-and-brent-slide-as-us-crude-inventories-climb-by-800000
- https://gazewire.com/energy-climate/oil-gas-petrochemicals/eia-us-crude-stocks-edge-up-to-five-year-average-as-products-build
- https://www.archyde.com/eia-crude-inventories-rose-800-000-barrels-match-five-year/
- https://globaleye24.com/news/us-crude-stocks-rise-strategic-reserve-hits-record-low-6722
- (rejected) https://gsmglobalnews.com/article/d20261223-gap0727-eiawpsr1.html
- investing.com item from the search was rate-limited and not read.

## 1. Where the four frozen means come from (all written before 15:30Z)
| mean | beta | where |
|---|---|---|
| 423.49 (423.5) | 0.4 (judgement), sd 4.0 | `p7-eia-crude-preregistered-2026-12-23.md` (01:15Z): 422.5 + 0.4 x 2.484 |
| 424.46 | 0.79 (42-wk fit), sd 3.9 | `p7-api-eia-beta-measured-2026-12-23.md` (frozen 01:35Z): 422.5 + 0.79 x 2.484; also pods/P7/NOTES.md line ~74 |
| 423.71 | 0.486 (8-wk holdout) | `p7-api-eia-holdout-2026-12-23.md` "Added for the scoring": 422.5 + 0.486 x 2.484 |
| 424.39 | 0.76 (pooled 50 wk) | same holdout note |
Holdout note gives sd 1.85-3.9 for the last two; I use 3.9 (the frozen one) for them and say so. Falsification band 423.5 +- 8 = [415.5, 431.5].

## 2. Score: crude level
L = 423.3 (423.309). Change +0.828 vs API +2.484 (pass-through 0.33).
| model | mean | error L - mean (M bbl) | in sd units | change forecast | change error |
|---|---|---|---|---|---|
| judgement 0.4 | 423.49 | -0.18 | -0.05 (sd 4.0) | +0.99 | -0.17 |
| holdout 0.486 | 423.71 | -0.40 | -0.10 | +1.21 | -0.38 |
| pooled 0.76 | 424.39 | -1.08 | -0.28 | +1.89 | -1.06 |
| frozen 0.79 | 424.46 | -1.15 | -0.30 | +1.96 | -1.13 |
- Inside the 423.5 +- 8 band by a wide margin (0.18 from the centre): **not falsified** (it could not have been, one print). All four are within 0.3 sd.
- Ranking by error: 0.4 < 0.486 < 0.76 < 0.79. This matches the direction of the holdout (lower beta did better), but the gap between best and worst is 1.0M against
  a residual sd of 1.85-3.9M: **n=1 cannot separate any of them.** The one thing it does say is that the print landed on the low-beta side of the range, as did
  the 10-30 and 11-06 large-API weeks (API over-passed). Market consensus was -1.0M; every model (build 1.0-2.0) was above consensus, and the print (+0.83) was
  between consensus and our models.

## 3. Kalshi KXEIACRUDEW-26DEC23 (public get_market, fetched 22:25Z; all `status` finalized, close 2026-12-23T15:29:00Z, first EIA publication governs)
| rung (YES = level > X) | result | side | last price (pre-close; trade time not exposed) | P(YES) 0.4 / 0.486 / 0.76 / 0.79 | earlier last trade (notes, 01:09-01:27Z) |
|---|---|---|---|---|---|
| T420 | yes | YES (423.3 > 420) | 0.99 | 0.81 / 0.83 / 0.87 / 0.87 | 0.87 |
| T422 | yes | YES | 0.98 | 0.65 / 0.67 / 0.73 / 0.74 | 0.65 |
| T423 | yes | YES (423.3 > 423, margin 0.3) | 0.57 | 0.55 / 0.57 / 0.64 / 0.65 | not read |
| T424 | no | NO (423.3 < 424) | 0.27 | 0.45 / 0.47 / 0.54 / 0.55 | 0.32 |
(T421/T425+ not read; the rungs above bracket the print.)

Brier (mean squared error to the outcome, lower is better), 4 rungs T420/422/423/424, and the 3 rungs the notes quoted (T420/422/424):
| forecaster | 4 rungs | 3 rungs |
|---|---|---|
| model 0.4 (423.49, sd 4.0) | 0.142 | 0.122 |
| model 0.486 | 0.136 | 0.120 |
| model 0.76 | 0.128 | 0.127 |
| model 0.79 (424.46) | 0.128 | 0.128 |
| market last price at close | **0.065** | **0.024** |
| market earlier last trades 01Z (T420/T422/T424 only) | - | 0.081 |
- **The market beat every one of our models**, on the last price at close (0.024-0.065 vs 0.12-0.14) and on the 01Z last trades (0.081 vs 0.12-0.13). Its edge is in sharpness:
  T420/T422 at 0.98-0.99 against our 0.65-0.87, i.e. our sd 3.9-4.0 is too wide for this ladder; the market's sd was roughly 1.5-2 (not fitted).
  Where we are better: nowhere, bar the 01Z T420 print being equal to the model (0.87 vs 0.87).
- The model's T424 view (P 0.45-0.55, vs market 0.27-0.32) was the largest "edge" claimed (23c at 0.79 in the 01:35Z note); it was wrong: T424 settled NO.
  Had a taker bought YES at the 0.37 ask, the loss would be the whole premium. (No order was placed; no bot reads the API number.) That is one rung, one subject.
- Caveats: last prices are last trades, thin (T422 24h vol 17, T423 15, T424 206, T420 465 lots); `get_market` gives no trade time, so the "close" price may be from earlier
  than 15:29Z. The four rungs are one outcome (one level) so they are not independent: n_eff = 1.

## 4. Score: SPR (KXSPRLVL-26DEC23, pre-registered 2026-12-21 and in INVENTORY-704)
- Level 259.4 M bbl: **inside the 259-260 band** (and in (259, 260]). Draw 3.66 vs pre-registered 3.7 +- 0.8: error -0.04 M bbl = 0.05 sd. The draw was the mean of two earlier draws
  (3.4, 4.0): a point forecast right to 0.04; luck at n = 1, not skill (the measured series since 11-06 has week-to-week sd 0.35, so 0.04 is well within noise).
- Kalshi (fetched 22:25:25-22:25:50Z, status finalized, close 2026-12-23T15:29:00Z): **T259 result yes** (last 0.91), **T260 result no** (last 0.03). 259.4 > 259, not > 260. T258/T261 not read.
- Model P(YES) from the 12-21 note: T259 0.67, T260 0.21 (my recompute with mean 263.1-3.7 = 259.4, sd 0.8: 0.69 / 0.23; 258 0.96, 261 0.02). Last prints at close: 0.91 / 0.03.
  Brier: model T259 0.095 (0.67: 0.109), T260 0.051 (0.21: 0.044); market T259 0.008, T260 0.001. **Market again better**, and the 12-21 note's "market too confident" claim is wrong:
  the persistence/anchoring market (T259 0.99, T260 0.03 on 12-21 at 22:49Z; 0.91/0.03 at close) was right. The note's own rule ("level in (259, 260] again -> persistence/market wins,
  idea rejected") applies: INVENTORY-704 stays rejected (its status already is). The sd 0.8 was too wide; the measured sd since the regime shift is ~0.35 (draw-persistence note).
- The 12-21 DOE Monday figure (259.4) already told us this (see `p7-spr-draw-series-2026-12-23.md` section 4): the EIA print confirms it to within 0.05 (draw 3.66 vs 3.708).
- INVENTORY-704's full kill condition also requires the next two weekly levels to sit within 0.3 of last-draw persistence: next test the week ending 12-25 (KXSPRLVL-26DEC30).

## 5. What this does and does not show (n = 1)
- Does show: the print is consistent with all four API-beta variants and the pre-registered SPR draw; the falsification bands held. The market, not the model, was sharper on both
  ladders at close. Neither model had an edge a bot could use; the "no bot, no trade" decisions were right.
- Does not show: which beta is right (one 1.0M separation vs an sd of 1.9-3.9M), whether our sd is too wide in general (one print), or anything about the SPR forecast beyond "persistence of the last
  draw worked this week". Brier gaps on 3-4 rungs of one outcome are not statistically meaningful.
- The Brier loss versus the market is the more informative negative: do not trade the API-beta model against T-rungs without evidence the market lags the API print (it didn't here).

## 6. Pair table
New file `research/notes/code/p7_api_eia_pairs_d1223.json` holds only (week 2026-12-18, API +2.484, EIA +0.828) with sources and caveats. The old `p7_api_eia_pairs.json` (42 pairs) and
the holdout script were not edited. Pooled with the 8 holdout weeks the pass-through this week (0.33) is below even the 0.486 holdout beta; not refit here.

## 7. What is next
1. Next EIA print Wed 12-30 15:30Z (week ending 12-25; KXEIACRUDEW-26DEC30 / KXSPRLVL-26DEC30 now listed): record API (12-29 ~21:30Z) and EIA again; add to the new pair file; need >= 8 live pairs before refitting beta.
2. Try to read the EIA Table 1 itself (eia.gov refused today) so levels are first-print, not news text; if still refused, take Reuters/Bloomberg Table 1 quotes from two pages.
3. If any crude-ladder idea uses an API signal, require the market-lag test first: compare model P and market last trade to the outcome on >= 8 weeks of rungs (here 1 week: market 0.024-0.065 vs model 0.12-0.14).
4. SPR: record the 12-25 level; the persistence view of ~3.7 draw/wk to January then a taper (STEO Dec: end-Q1 241.4). A ladder bot needs a prior sd of 0.35, not 0.8.
