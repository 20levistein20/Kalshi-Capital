# P8: do the daily commodity ladders lag the perps by an hour? (2026-12-25, research only, no edge claimed, nothing seated)

Author: quant researcher, desk P8. Script `research/notes/p8-hist-leadlag-2026-12-25.py`; its full output is `research/notes/p8-hist-leadlag-2026-12-25.out.txt` (run `python3 research/notes/p8-hist-leadlag-2026-12-25.py`, about 40 s, deterministic, no random numbers). **Every number below is printed by that script.** Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was touched; no network, no connector call, no account tool.

## 0. Verdict

**Null. An hourly lag of the daily ladders behind the perps is not established for any of the six underlyings, and where the measured gap closes it closes by far less than one round trip costs.**

- Regression L(h+1) on perp return P(h), gap gt(h), ladder return L(h), test sample (events closing 12-01 or later), perp field `ref`, 1h: b_P is +0.395 (t 3.2) for WTI, and **−0.68 (gold), −0.55 (silver), −0.05 (copper), −0.07 (Brent), −0.00 (natgas)**, all |t| < 1.5. Test R² is 0.007 to 0.042. Out-of-sample R² with the train coefficients is ≤ +0.05 for every underlying and negative for five of six.
- The one positive, WTI, does not survive its own checks: train b_P is +0.05 (t 0.1, n = 120); in the test sample it is +0.38 (t 2.6, n = 503) on the candle hours but **−0.42 (t −1.4, n = 99) on the recorded frames** (§1c); at 2h it falls to +0.25 (t 1.2). Copper does the opposite split (candles −0.09, recorded frames +0.82, t 2.7, 4 days). A lag that flips sign between two sources is not a lag.
- Economics: after hours where the centre is more than 2x the train median |gap| from the perp, the centre moves **toward** the perp by +0.3 to +12 bp over the next 1 to 2 hours in the test sample for silver, copper, WTI, Brent and natgas (day-clustered SE 3 to 17 bp), and by +2.7 to +22.9 bp for gold on only 8 to 13 signal hours, against a round trip of **about 20 to 46 bp of the underlying** (§2). Net of cost it is negative in 23 of 24 test cells (6 underlyings x 2 perp fields x 2 horizons); the one exception is gold at 2h with `mid` (n = 13 hours, 7 days, +3.3 bp; the same cell with `ref` is −1.7 on 8 hours). An unconditional "toward" drift of +1 to +9 bp already exists on all hours, so the conditional edge is smaller still.
- Nothing here is a reason to seat a bot. WTI (HIST only) is the single lead worth a pre-registered forward score on recorded frames; section 5 says exactly what to fix first.

## 1. Data, definitions, counts (details in the script docstring)

- **Ladders**: daily series only (`KXGOLDD`, `KXSILVERD`, `KXCOPPERD`, `KXWTI`, `KXBRENTD`, `KXNATGASD`), 'greater' rungs, one event = one close. Two sources: **HIST** = `panel.history_frames` (hourly closing best bid/ask, only for rungs that traded in the hour, no sizes) from 2026-11-25 01:00Z (first perp candle) to 2026-12-19 04:00Z; **REC** = recorded 30-minute frames from 2026-12-19 23:36Z to 12-25 20:17Z, thinned to about hourly snapshots (every second frame, 3300 s minimum spacing, consecutive means ≤ 4500 s apart; ~61 min typical).
- **Centre**: unweighted least squares of rung mids on Phi((c − K)/s), two-sided quotes, 0.03 < mid < 0.97, ≥ 4 rungs, else skip. Three QC rules I added and fixed before looking at results, not in the pre-registration: rung spread ≤ 5c, fit rms ≤ 0.08, c inside [Kmin − span, Kmax + span] and s off its bounds.
- **Perp**: level = price/cs in the ladder's units. HIST hours use the candle close at the hour end (candle ts is the period end). REC snapshots use `ref` or `mid` = (bid + ask)/2 from the same frame as the ladder quote. **Candles carry neither mid nor ref, so in HIST hours the variants `ref` and `mid` are the same number**; they differ only on REC snapshots (68 to 99 of 208 to 722 regression rows, `ref`). The ref-vs-mid comparison is therefore weak by construction.
- **Closed or stale rule** (excluded): HIST: no candle, volume 0, or high = low; REC: perp `open` = 0; every source: the hour/instant overlaps the underlying's closure (Fri 22:00Z to Sun 23:00Z, daily break 22:00 to 23:00Z; metals perps print candles through those windows); REC per variant: value identical to the previous frame's, or spread > 8x the median of the last 96 usable spreads. A regression row needs fits at k−1, k, k+1 and a fresh perp at k−1 and k.
- **Train** = events closing before 2026-12-01 (candles start 11-25, so train is **11-25 to 11-30, six UTC days**); **test** = on/after. g relative to its own train mean per underlying and variant; the signal threshold is 2x the train median |gt|.
- Regression: OLS per underlying, intercept, SE clustered by UTC day (CR1), bp units.

**Usable hours per underlying** (script §0 and §4; event-hour = one event at one hour; several daily events can overlap an hour):

| underlying | event-hours with ladder quotes (HIST + REC) | with a usable centre fit | distinct clock hours with a fit | regression rows (ref): train / test | UTC days (rows) | main loss |
|---|---|---|---|---|---|---|
| gold | 552 + 156 | 519 + 135 = 654 | 540 | 44 / 410 | 21 | fewer than 4 rungs inside 0.03..0.97 |
| silver | 631 + 155 | 594 + 127 = 721 | 606 | 69 / 399 | 21 | same |
| copper | 630 + 148 | 553 + 121 = 674 | 578 | 48 / 367 | 20 | same (70 + 27) and 156 hours with no perp candle |
| WTI | 1042 + 271 | 983 + 213 = 1196 | 695 | 120 / 602 | 22 | 317 hours with no candle, 107 REC stale |
| Brent | 598 + 156 | 556 + 138 = 694 | 588 | 43 / 388 | 20 | 164 no candle |
| natgas | 546 + 145 | 263 + 119 = 382 | 375 | **16 / 192** | 13 | 117 fits on a bound (steps too coarse for the fitted s) + 187 too few rungs |

Candle close vs the recorded bar at identical timestamps (§0b): close − mid mean +1.6, −3.9, −1.0, +1.5, +3.6, −1.8 bp (gold, WTI, Brent, copper, silver, natgas) but **sd 15 to 39 bp**: the candle close is a last trade, not a mid, and P(h) carries that bounce noise. Natgas candle close sits −53 bp below the bar `ref` on average (a last-trade-to-ref offset, not the print basis).

## 1a. Regressions, test sample, 1h forward move (b_P is the lag coefficient)

| underlying | field | n (days) | b_P (t) | b_g (t) | b_L (t) | R² | oos R² |
|---|---|---|---|---|---|---|---|
| gold | ref / mid | 410 (19) | −0.684 (−1.4) / −0.510 (−1.1) | 1.316 (3.0) / 1.001 (3.2) | 0.577 / 0.407 (1.1 / 0.8) | 0.025 / 0.022 | 0.047 / 0.030 |
| silver | ref / mid | 399 (18) | −0.549 (−0.6) / −0.565 (−0.7) | 1.602 (1.6) / 1.621 (1.7) | 0.528 / 0.544 (0.6) | 0.011 / 0.012 | −0.037 / −0.032 |
| copper | ref / mid | 367 (17) | −0.049 (−0.3) / −0.056 (−0.3) | 0.320 (1.4) / 0.310 (1.4) | −0.067 / −0.062 (−0.3) | 0.025 / 0.025 | −0.184 / −0.183 |
| WTI | ref / mid | 602 (19) | **+0.395 (3.2)** / +0.366 (3.0) | 0.222 (3.1) / 0.207 (2.8) | −0.387 / −0.353 (−3.0 / −2.9) | 0.042 / 0.038 | −0.003 / −0.005 |
| Brent | ref / mid | 388 (18) | −0.067 (−0.4) / −0.033 (−0.2) | 0.011 (0.2) / 0.014 (0.3) | 0.148 / 0.110 (0.7 / 0.5) | 0.007 / 0.006 | −0.072 / −0.066 |
| natgas | ref / mid | 192 (12) | −0.001 (0.0) / −0.041 (−0.2) | −0.020 (−1.0) | 0.010 / 0.036 | 0.012 / 0.012 | −0.836 / −0.809 |

2h forward move (test, ref / mid, b_P with t): gold +0.673 (0.7) / +0.858 (1.0); silver −1.082 (−0.9) / −1.115 (−1.1); copper −0.325 (−1.4) / −0.328 (−1.4); WTI +0.249 (1.2) / +0.257 (1.3); Brent −0.295 (−2.1) / −0.265 (−1.9); natgas +0.009 / +0.010. Brent's −0.30 is the only |t| > 2 at 2h and has the wrong sign for a lag.

Train sample (11-25 to 11-30), ref 1h: b_P gold −0.35 (−0.7), silver +1.07 (1.9), copper +0.30 (1.1), WTI +0.05 (0.1), Brent +0.45 (2.4), natgas +0.07 (t not defined: one day, n = 16). Train n is 16 to 120, G is 1 to 4 days, so these t-stats are not usable inference; they are printed because the pre-registration asked for them. Brent's train +0.45 reverses to −0.07 in test.

**What b_g and b_L mean here.** b_g is +1.0 to +1.6 for the metals in test, which would read as "the centre closes more than the whole gap next hour". That is the signature of fit noise in c_k, not of a lag: c_k enters g_k with a minus sign and L(h+1) = c_{k+1}/c_k − 1 with a minus sign, so noise in the centre mechanically gives b_g ≈ +1. The metals' sd(g) is 4 to 12 bp and the implied centre-noise sd from cov(L_k, L_{k+1}) is 4 to 12 bp (§1b), the same size. So the metals' gap coefficient cannot be told apart from noise reversion; it also means the centre sits within ~4 bp (gold) of the perp at hour ends, i.e. it is not lagging by anything near the 20 to 45 bp the round trip costs.

## 1c. Test sample split by source (ref, 1h): candle-hour rows vs recorded-frame rows

| underlying | HIST n (days) b_P (t) | REC n (days) b_P (t) |
|---|---|---|
| gold | 319 (14) −0.518 (−0.8) | 91 (5) −0.987 (−1.2) |
| silver | 317 (14) +0.683 (0.5) | 82 (4) −1.345 (−1.4) |
| copper | 298 (13) −0.086 (−0.4) | 69 (4) **+0.819 (2.7)** |
| WTI | 503 (15) **+0.384 (2.6)** | 99 (4) −0.424 (−1.4) |
| Brent | 306 (14) −0.110 (−0.7) | 82 (4) +0.396 (0.5) |
| natgas | 124 (8) −0.018 (−0.1) | 68 (4) +0.046 (0.1) |

The rule in `roles/_COMMON.md` (a result found on candles is a lead to confirm on recorded frames) is applied: neither nominal positive (WTI on candles, copper on recorded frames) replicates in the other source. With 12 cells and 4-day REC clusters, two |t| > 2 cells of opposite source is what chance gives.

## 2. Economics: gap signal, forward move toward the perp, against one round trip

Signal hours: |gt| > 2 x the train median |gt| (threshold: gold 11.7 bp, silver 7.9, copper 16.7, WTI 10.0, Brent 45.2, natgas 175.7). Toward move = sign(gt) x (c(k+j) − c(k))/c(k), j = 1 or 2 snapshots, in bp. Cost: the rung whose mid is nearest 0.5 in that hour's fit, half-spread hs = (ya − yb)/2, fee 0.07 p (1 − p), **round trip = 2 x (hs + fee) dollars per contract**. Conversion to bp of the centre: a mid-rung's price moves by the normal density at the centre per unit of centre, **delta = phi(0)/s x c x 1e-4 dollars per bp** (phi(0) = 0.39894, s the fitted scale and c the fitted centre in the underlying's units), so **cost_bp = 2 (hs + fee) / delta**, computed per signal hour and averaged. Typical level over all fitted hours (§3, median, bp): gold 17.5, silver 40.1, copper 25.0, WTI 34.4, Brent 31.6, natgas 52.8 (median half-spread 1.0 to 2.0c, fee 1.75c at p = 0.5, median fitted s/c 137 to 341 bp).

Test sample, signal hours (`toward` mean bp with day-clustered SE; `cost` mean bp; all-hours = same statistic on every hour with a fit):

| underlying | variant | n (days) | toward 1h (se) | cost | net 1h | all-hrs 1h | toward 2h (se) | net 2h | all-hrs 2h |
|---|---|---|---|---|---|---|---|---|---|
| gold | ref | 8 (5) | +2.7 (10.6) | 21.5 | −18.8 | +2.4 | +19.9 (11.0) | −1.7 | +4.1 |
| gold | mid | 13 (7) | +7.4 (7.3) | 19.6 | −12.2 | +2.0 | +22.9 (9.3) | **+3.3** | +3.8 |
| silver | ref | 92 (16) | +5.8 (6.6) | 37.5 | −31.7 | +3.4 | +10.2 (13.5) | −28.0 | +6.8 |
| silver | mid | 91 (17) | +6.5 (6.4) | 37.6 | −31.2 | +4.6 | +12.3 (14.0) | −26.2 | +7.7 |
| copper | ref | 65 (11) | +9.4 (5.7) | 27.1 | −17.6 | +1.7 | +12.1 (6.5) | −15.0 | +3.7 |
| copper | mid | 65 (11) | +9.4 (5.7) | 27.1 | −17.6 | +1.6 | +12.1 (6.5) | −15.0 | +3.4 |
| WTI | ref | 571 (19) | +6.4 (2.8) | 30.1 | −23.6 | +4.5 | +11.8 (5.3) | −18.8 | +8.6 |
| WTI | mid | 574 (19) | +6.2 (2.8) | 30.1 | −23.9 | +4.4 | +11.4 (5.3) | −19.3 | +8.1 |
| Brent | ref | 217 (15) | +3.0 (3.1) | 31.6 | −28.6 | +1.1 | +5.5 (5.8) | −27.1 | +1.4 |
| Brent | mid | 212 (15) | +2.9 (3.2) | 31.8 | −28.9 | +1.0 | +5.1 (6.0) | −27.7 | +1.1 |
| natgas | ref | 150 (10) | +1.6 (8.0) | 44.5 | −42.9 | +1.6 | +0.9 (16.5) | −44.8 | +2.6 |
| natgas | mid | 145 (9) | +0.6 (8.2) | 44.7 | −44.1 | +1.3 | +0.3 (17.1) | −45.7 | +2.1 |

Reading: outside gold, no toward move reaches half its cost; the best cell by t is WTI (6.4 bp, t about 2.3, against a cost of 30 bp). Gold's 2h cells are the only ones near or above cost and sit on 8 hours (`ref`: +19.9 bp, net −1.7) and 13 hours (`mid`: +22.9 bp, SE 9.3, net +3.3), from 5 and 7 days. The signal sets are tiny for gold because its gap is within ±4 bp (sd of g) while the threshold is 11.7 bp. Train-sample signal cells have n = 5 to 30 and G = 1 to 4 and are in the output only for completeness (gold train +45 bp on n = 5, one day, is not evidence).

**Arithmetic, not a backtest**: at the WTI test b_P = +0.395, a perp move of 2 sd (about 91 bp) implies about +36 bp of later centre move, against a median round trip of 34 bp (§1b). So even taking the WTI coefficient at face value, only perp moves of about 2 sd or more would clear cost, before slippage on a closing quote that was not necessarily executable. That is the size of the lead; it is not the claim.

## 3. The confound: the settle print vs `ref` (research/notes/p8-settle-print-anchor-2026-12-25.md, numbers only)

That note finds print − ref about 0 for metals, **−53 to −71 bp (Brent) and −198 to −265 bp (natgas)**, WTI +23 bp (unresolved). The level of g in this study agrees in sign and rough size with a ladder centred on the print: g (perp − centre, ref) train mean / test mean: gold +2.3 / +0.3 bp, silver +5.2 / +1.0, copper +12.1 / +12.0, **WTI −14.3 / −36.6, Brent +35.8 / +39.0, natgas +149.8 / +371.2** (§5). Hence g is measured against its own train mean (`gt`), as asked. Two consequences:

1. For the metals the train mean carries out of sample (changes of 1 to 4 bp). For **WTI (−22 bp) and natgas (+221 bp) the test mean moved away from the train mean**, so `gt` has a standing offset in test: 571 of 651 WTI test hours are "signal hours" (threshold 10 bp against a test sd(g) of 31 bp) and natgas 150 of 215. For these two the signal is a drifting-basis detector, not a gap detector, and their `toward` numbers should be read as "drift in the direction of the basis", with the null result carrying more weight than the point estimates. I did not re-centre on a trailing mean because that is a variant the pre-registration did not allow.
2. Brent g sits at +36 to +39 bp where the other note's print basis is 53 to 71 bp, and natgas at +150 (train) to +371 (test) where it is 198 to 265; the samples differ (4 closes vs 25 days, contract roll), so I only note the sign agreement and that natgas moved a lot between periods.

## 4. Limits

- **Hourly closing quotes only.** HIST ladder prices are the last best bid/ask of an hour for rungs that traded, with no sizes, so costs use a spread nobody was necessarily able to hit, and a quote from minute 59 against a perp candle close at 60 has an unknown phase.
- **Train is six days (11-25 to 11-30)**, n = 16 (natgas) to 120 (WTI); natgas train has one cluster, so no t. The pre-registered split puts 6 of ~25 days in train; I did not move it.
- **ref = mid in HIST rows**, so the perp-field variants are identical for 67% (natgas) to 86% (WTI) of the regression rows; the 1h/2h variants are the only real second axis.
- REC snapshots are ~61 min apart (variable), not 60; P(h) and L(h) are over the actual snapshot interval. Candle closes are last trades with 15 to 39 bp of bounce relative to the 30-minute bar mid, which attenuates b_P toward zero (a true lag could hide in that noise: with sd(P) about 45 bp and noise sd about 15 to 39 bp the power against a true b_P of 0.2 is low; I did not compute it).
- Test coefficients come from 12 to 22 UTC days; there is little to cluster on and p-values are not evidence. 6 underlyings x 4 variants x 2 splits is 48 regression cells; in the test sample (ref, 1h) |t| ≥ 3 occurs for WTI (b_P, b_g, b_L) and for gold's b_g, which is the fit-noise term, not a lag.
- Fit QC (spread ≤ 5c, rms ≤ 0.08, bounds) and the closure windows were chosen by me before any result and not tuned, but they are not the pre-registration. Natgas loses 117 candle fits to bounds because its strike steps are coarse relative to the fitted s.
- Overlapping daily events in the same hour (WTI especially: 1196 event-hours over 695 clock hours) are not independent; day clustering handles most of it, not all.
- No settlement outcomes are used; only quotes and later quotes.

## 5. What would change the answer, in order

1. Forward score on recorded frames only: REC gives 68 to 99 regression rows per underlying over 4 to 5 days (about 20 a day for WTI), so roughly 25 more days are needed to match the 500 WTI candle rows; pre-register b_P for WTI = +0.39 at 1h and require t > 2 on REC alone.
2. Re-run this script with a perp quote that carries a mid in the candle period (the engine only keeps close) or with 30-minute bars once 30 days of them exist (`perp_bars.json` starts 12-19 23:30Z); that removes the ref = mid collapse and the last-trade bounce.
3. A trailing-mean `g` (previous 24 hours) for WTI and natgas, as a labelled new variant, since their train mean does not carry (§3).
4. A noise model of c_k (e.g. leave-one-rung-out fit error) to separate b_g from fit noise.
