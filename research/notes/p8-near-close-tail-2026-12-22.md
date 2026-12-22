# P8 near-close tail certainty: is the favourite side ever offered at a price with positive edge after the taker fee? — 2026-12-22 (research, read-only)

Author: researcher, desk P8 (flow and market making). A measurement, not a trading claim. Everything below is printed by `research/notes/p8-near-close-tail-2026-12-22.py` (`python3 -I research/notes/p8-near-close-tail-2026-12-22.py` from the repo root, about 2 s, deterministic, no random numbers, reads only `data/snaps`, `data/meta/settled.json`, `data/cache/perp_candles.json` and `engine/fees.py` imported read-only with bytecode off; writes nothing). The exact output is `research/notes/p8-near-close-tail-2026-12-22.out.txt`, run twice, byte-identical (md5 a0ea59f7…). Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` was touched; no network, no Kalshi tool. Numbers are script output unless tagged INFERENCE.

## 1. Verdict

**No, not on this data. The favourite side is never offered at a price that leaves a usable edge: with sigma padded for the settlement-source basis, every offered favourite ask at z >= 2 is 0.99, and at 0.99 a win nets 0.93c after the fee while a loss costs 99.07c, so you need a 99.07% hit rate (106.5 wins per loss). Whether that hit rate holds cannot be measured here: the whole sample is the 12-21 events (one settlement day) and the 4 scored z >= 2 clusters (8 rung-frames) all won, which bounds nothing (zero-loss 95% upper bound on the loss rate 52.71% against a break-even of 0.93%; it takes 321 clean clusters at ask 0.99).** The census, in 729 rung-frames (window 40 min to 3 h to close, perp open, six events, 5 frames each, WTI 3 because its perp was closed in 2): z >= 2 has 377 rung-frames of which only 14 (8 clusters, 3 events: gold, silver, copper) have any favourite ask below 1.00; z >= 3 has 286, of which 2 (2 clusters, 1 event, copper); z >= 4 has 233, of which 0. The other 363 / 284 / 233 have no ask at all: the YES side has no ask (171 at z >= 2) or the NO side has no YES bid (192), so there is nothing to take at any price. Where an ask existed the depth was median 248.50 contracts at z >= 2 (9 of 14 rows have >= 100) and 39 and 190 at z >= 3. The Gaussian model with the padded sigma gives a mean loss probability of 0.966% at z >= 2 against the 0.93% the price tolerates (mean model EV -0.04c per contract; +0.83c at z >= 3 on 2 rung-frames; Student-t df 4: -0.51c and +0.32c): at best fair, and model, not measurement. Nothing here is an edge, in either direction; it is a price schedule that leaves no room.

## 2. Counts

Rule, fixed before the run (script constants): window 40 min <= time to close <= 3 h inclusive; perp `open` == 1; S = perp `ref`/`cs`; rungs of type `greater` only (the only type in the six series: 1,653 to 2,443 rows each, all `greater`); z = |S-K| / sigma_pad with sigma_pad^2 = sigma_time^2 + b^2; sigma_time = max(ladder-fitted width, S * RMS hourly log return of the last 7 days of candles * sqrt(hours left)); the ladder fit is the basis audit's (>= 5 two-sided rungs with mid 0.03 to 0.97 and spread <= 5c, least squares on Phi((c-K)/w)); candles used only if complete at the frame (start + 3600 <= frame ts, stricter than ts <= frame); b from the brief (below). Favourite = YES if S > K (ask = YES ask), NO if S < K (ask = 1 - YES bid). Fee = taker, ceil-to-cent on a 100-lot / 100 (engine/fees.py equals the local re-implementation at all 99 prices, asserted).

**The b values.** The brief gave Brent 1.3, natgas 0.12, gold 3.0, WTI 0.3, silver 0.05, copper 0.01 as "the audit's bracket-width figures". I used them exactly as given. I could not map them one-to-one to what the basis audit prints (a Brent settle bracket $1.00 wide with a basis interval of (-1.32, -0.32]; a WTI bracket $0.50 wide; gold and copper one-sided); Brent 1.3 is close to the -1.32 end of that interval (INFERENCE). They are a pad, not a measured basis.

| step | count |
|---|---|
| frames (all ok) | 102 (12-19 23:36Z to 12-22 03:26Z) |
| events with an in-window frame | 6, all the 12-21 set (Brent, copper, gold, natgas, silver 22:00Z; WTI 23:30Z) |
| event-frames used | 28 (5 each; WTI 3, perp closed in 2) |
| rung-frames | 729; offered (a favourite ask below 1.00 exists) 213; no offer 516 |
| sigma_time set by | the candle vol in all 28 event-frames; the ladder fit exceeded it in 0 of 28; a usable fit existed in only 6 (gold 1, natgas 5) |
| b^2 share of sigma_pad^2 (median) | Brent 0.92, natgas 0.95, WTI 0.37, copper 0.16, gold 0.07, silver 0.05 |

Census by z (cumulative). Offered = a favourite ask below 1.00 exists. Cluster = (event, rung, favourite side).

| z >= | rung-frames | offered | no offer | clusters | events | distinct rungs | ask min / median / max |
|---|---|---|---|---|---|---|---|
| 0 | 729 | 213 | 516 | 57 | 6 | 55 | 0.03 / 0.83 / 0.99 |
| 1 | 564 | 63 | 501 | 26 | 5 | 26 | 0.92 / 0.99 / 0.99 |
| **2** | **377** | **14** | 363 | **8** | **3** | 8 | **0.99 / 0.99 / 0.99** |
| **3** | **286** | **2** | 284 | **2** | **1** | 2 | **0.99 / 0.99 / 0.99** |
| **4** | **233** | **0** | 233 | 0 | 0 | 0 | n/a |

By series at z >= 2 (offered / no offer): WTI 0/51, Brent 0/32, gold 6/109, silver 3/96, copper 5/30, natgas 0/45. At z >= 3 the two offered rung-frames are both copper. Favourite-ask minimum by z bucket among offered rows: z in [1,2) 0.92 (49 rows), z in [2,3) 0.99 (12 rows), z in [3,4) 0.99 (2 rows).

Why there is no offer (rung-frames): z >= 2: YES favourite with no ask 171, with ask 1.00 0; NO favourite with no YES bid 192; offered YES 10, NO 4. z >= 3: 106 / 0 / 178, offered 2 / 0. The tail is mostly unquoted, not quoted at 0.99.

Ask histogram of the offered rows (z >= 2 / 3 / 4): everything in [0.99, 1.00): 14 rung-frames (8 clusters) / 2 (2) / 0; nothing below 0.99 in any bucket.

Edge if the favourite wins, 1 - ask - fee: 0.93c for every offered row at z >= 2 and z >= 3 (share >= 1.0c: 0.00). Depth (the frame carries `yas` and `ybs`, so it is measured, top of book only, units assumed contracts, INFERENCE): z >= 2, 14 rows, min 1.00, p25 46.00, median 248.50, p75 417.25, max 1041.50; rows >= 100: 9, >= 10: 11. z >= 3, 2 rows: 39.00 and 190.00 (1 row >= 100).

Per event (offered rung-frames / clusters at z >= 2, 3, 4): copper 5/2, 2/2, 0/0; gold 6/4, 0/0, 0/0; silver 3/2, 0/0, 0/0; Brent, natgas, WTI 0/0 at all thresholds. With ask <= 0.97 or <= 0.98 at z >= 3: 0 rung-frames in every event.

## 3. Outcomes (ONE settlement day)

Results come from `settled.json` (LEDGER) and, for rungs not in it, by monotonicity of "above K" (DERIVED: K <= the highest YES rung wins YES, K >= the lowest NO rung wins NO). Brackets: Brent 12-21 settle in (88.0, 89.0]; WTI (81.49, 81.99]; gold (3618.0, no upper bound); copper (5.48, no upper bound). Of the 729 rung-frames: LEDGER 62, DERIVED 162, inside a bracket (unresolved) 120, event with no result 385 (silver and natgas have no result anywhere).

**This is one settlement day and four events with a result; it cannot prove a rate.** Offered favourites with a result (wins / losses in rung-frames; clusters; events):

| z >= | rung-frames | wins | losses | clusters | cluster losses | events | mean P&L c/contract after fee |
|---|---|---|---|---|---|---|---|
| 0 | 49 | 41 | 8 | 15 | 2 | 4 | +2.09 |
| 1 | 21 | 21 | 0 | 7 | 0 | 3 | +1.91 |
| 2 | 8 | 8 | 0 | 4 | 0 | 2 | +0.93 |
| 3 | 2 | 2 | 0 | 2 | 0 | 1 | +0.93 |
| 4 | 0 | 0 | 0 | 0 | 0 | 0 | n/a |

Exclusive bins: z in [0,1) 28 rung-frames, 20 wins, 8 losses (10 clusters, 2 lost); [1,2) 13/0 losses (5 clusters); [2,3) 6/0 (4 clusters); [3,4) 2/0 (2 clusters). The z >= 2 clusters scored: copper K 5.42 and 5.44 YES (max z 3.13 and 3.04, ask 0.99, LEDGER), gold K 3588 and 3598 YES (max z 2.41 and 2.11, ask 0.99, DERIVED). Unscored offered z >= 2: gold 3 (inside the bracket above 3618), silver 3 (no result).

The P&L column is realised after the taker fee on a 100-lot, averaged over overlapping rung-frames, so it is not independent.

### The closest near-miss

- **No favourite at z >= 1 lost** (181 scored rung-frames at z >= 1 including not-offered rows, 0 losses; 21 offered, 0 losses).
- **Every loser sits at z <= 0.392:** 8 losing rung-frames, 2 clusters: Brent K=89 YES (z 0.03 to 0.22, S 89.04 to 89.29 against a settle <= 89.0, the audit's Brent basis showing up; the ladder priced these at 0.05 to 0.12, so they were not favourites in price) and gold K=3618 NO (z 0.02 to 0.39, ask 0.49 to 0.68, S 3613.7 to 3617.8 against a settle > 3618). The smallest z of a loser is 0.021 and the largest 0.392.
- Closest OFFERED winners (settle-bracket cushion lower bound in sigma_pad units): Brent K=87.5 YES at 19:12Z, z 1.11, ask 0.99, cushion >= $0.50 = 0.36 sigma_pad (upper bound $1.50); copper K=5.46 YES at 19:12Z, z 1.06, ask 0.92, cushion >= $0.02 = 0.65 sigma_pad. At z >= 2 offered: copper K=5.44 YES at 20:44Z, z 2.21, ask 0.99, cushion >= $0.04 = 1.83 sigma_pad. Among z >= 2 winners that were not offered, the closest is Brent K=86.5 YES (z 2.03, cushion >= $1.50 = 1.12 sigma_pad).
- At the last in-window frame the perp ref against the settle bracket: Brent S 89.29 vs (88.0, 89.0] (S - hi = +0.29, outside); copper S 5.4945 vs > 5.48 (S - lo = +0.0145); gold S 3619.4 vs > 3618 (S - lo = +1.40); WTI S 81.86 at 21:47Z (h 1.71) vs (81.49, 81.99] (inside).

## 4. Worst case against the edge collected

Win pays 1 - a - fee, a loss costs a + fee, so the break-even hit rate is a + fee. Schedule (taker, 100-lot):

| ask | fee / contract | gain if win | loss if lose | break-even hit rate | wins needed per loss |
|---|---|---|---|---|---|
| 0.90 | 0.630c | 9.37c | 90.63c | 90.63% | 9.7 |
| 0.95 | 0.340c | 4.66c | 95.34c | 95.34% | 20.5 |
| 0.97 | 0.210c | 2.79c | 97.21c | 97.21% | 34.8 |
| 0.98 | 0.140c | 1.86c | 98.14c | 98.14% | 52.8 |
| **0.99** | **0.070c** | **0.93c** | **99.07c** | **99.07%** | **106.5** |

(0.92, 0.94, 0.96 are in the out file.) Every offered ask in the census at z >= 2 is on the last row. The model columns for the offered rows (MODEL outputs, with the frame's own z; Gaussian loss probability Phi(-z); t4 = unit-variance Student-t, df 4):

| z >= | n rung-frames / clusters | mean ask | break-even hit | Gaussian mean P(loss) | t4 mean P(loss) | share EV > 0 (Gauss / t4) | mean EV c (Gauss / t4) |
|---|---|---|---|---|---|---|---|
| 2 | 14 / 8 | 0.990 | 99.07% | 0.966% | 1.441% | 0.43 / 0.14 | -0.04 / -0.51 |
| 3 | 2 / 2 | 0.990 | 99.07% | 0.104% | 0.605% | 1.00 / 1.00 | +0.83 / +0.32 |
| 4 | 0 | n/a | n/a | n/a | n/a | n/a | n/a |

What a clean record could prove: with n independent clusters and zero losses the one-sided 95% bound on the loss rate is 1 - 0.05^(1/n). To get under the break-even loss rate you need zero losses in 63 clusters at ask 0.95, 106 at 0.97, 160 at 0.98, 321 at 0.99. This sample has 4 scored clusters at z >= 2 (bound 52.71%) and 2 at z >= 3 (bound 77.64%). INFERENCE: at the census rate of 8 offered z >= 2 clusters per day, of which 4 were scoreable, 321 clean clusters is on the order of 40 days if all were scoreable and 80 if half are.

## 5. Sensitivities (all from the same rows; offered rung-frames / clusters, scored wins/losses)

| variant | z >= 2 | z >= 3 | z >= 4 |
|---|---|---|---|
| base (padded) | 14/8, 8/0, ask min 0.99 | 2/2, 2/0, ask min 0.99 | 0/0 |
| no pad (b = 0) | 108/37, 14/0, ask min 0.03 median 0.89 | 66/27, 5/0, min 0.03 median 0.95 | 33/18, 0/0, min 0.08 median 0.99 |
| double pad (2b) | 11/7, 6/0 | 0/0 | 0/0 |
| candle sigma only + b | 14/8, 8/0 | 2/2, 2/0 | 0/0 |
| rows with a ladder fit only | 1/1, 1/0 | 0/0 | 0/0 |
| perp open-ok gates (spread < 60 bps, dev < 1%) | 14/8, 8/0 | 2/2, 2/0 | 0/0 |
| 1 to 3 h to close / 40 min to 2 h | 13/8, 7/0 / 8/5, 5/0 | 1/1, 1/0 / 2/2, 2/0 | 0/0 |
| WTI and Brent only | 0/0 | 0/0 | 0/0 |

The pad matters: with b = 0 there are 30 offered rung-frames at an unpadded z >= 2 whose favourite ask is below 0.50 (the ladder disagreeing with the perp), all 30 natgas, with padded z at most 0.68. Without the pad the "favourites" at z >= 4 are offered at a median 0.99, 33 rung-frames / 18 clusters, none scored. All perp quality gates pass for every window row (open-ok share 1.00 in every series), so they do not change anything.

## 6. What could not be measured

- **A rate.** One settlement day, 4 events with a result, 4 scored z >= 2 clusters. No bootstrap would add information; none is shown.
- **Silver and natgas outcomes.** No result in `settled.json` (385 rung-frames have no result); silver is 3 of the 14 offered z >= 2 rows.
- **Brent and WTI never reach z >= 2 offered.** Brent because b = 1.3 is 92% of sigma_pad^2 (median sigma_pad 1.3564 against sigma_time 0.3869) so z >= 2 needs a $2.7 distance, and its tail has no ask; WTI has only 3 usable frames and the same lack of asks. Whether Brent's tail would be offered with a tighter b is untested here.
- **WTI timing.** Its window is 20:30Z to 22:50Z; the basis audit assumed the ICE print at 19:30Z, so under that assumption the outcome was already printed in every WTI frame and z overstates the uncertainty (INFERENCE: it would make z conservative).
- **Executability.** Snapshots carry top-of-book price and size only; no queue, no fill, no latency. LESSONS and earlier P8 notes put ladder quotes at about 85 to 160 s after the frame stamp while the perp ref is at the stamp (read, not re-verified here), so a favourite ask and S are not simultaneous. Depth is assumed contracts.
- **Ladder-fitted width.** In the last 3 hours most ladders have fewer than 5 two-sided rungs in 0.03..0.97, so the fit exists in 6 of 28 event-frames and never exceeds the candle vol; the "larger of" rule reduced to the 7-day candle vol almost everywhere. The candle vol uses consecutive-hour returns only (median 105 to 164 per frame) and ignores intraday seasonality and closed hours (INFERENCE: conservative where the hours left include a closed session).
- **The settlement source.** S is the perp ref; b is the brief's pad, not a measured basis. The settle brackets are one-sided for gold and copper, so winners there have no upper cushion.
- **Unresolved rungs.** 120 rung-frames sit inside a bracket (gold above 3618, WTI between 81.49 and 81.99, Brent between 88 and 89) and are unscored.

## 7. Pre-declared kill / confirm test for the 12-22 events

**Rule (frozen; run the script unchanged after the sync).** For each 12-22 event (Brent, gold, silver, copper, natgas close 22:00Z; WTI 23:30Z) and each frame with 40 min <= time to close <= 3 h (that is 19:00Z to 21:20Z, and 20:30Z to 22:50Z for WTI), perp `open` == 1, each `greater` rung: z = |S-K| / sqrt(sigma_time^2 + b^2), with the b values, window, candle rule, ladder-fit rule and fee exactly as in the script (nothing re-tuned). A qualifying rung-frame is one with z >= k (k = 2, 3, 4) and a favourite ask below 1.00. Score only with results that exist in `settled.json` (Brent, copper at about 22:02Z, gold about 22:12Z, WTI about 23:36Z on 12-21: engine stamps quoted from the basis audit and hold-settle notes, read, not in this script's output; silver and natgas have never had results, INFERENCE from the hold-settle note, which I read) or derived by monotonicity, labelled as such. The candle cache must have been refreshed to cover the frame (the cache here is stamped 12-22 00:21Z; a stale cache freezes the vol, which must be reported).

**Expected count per day from this census** (one day, so 'expected' is a single draw): z >= 2: 14 offered rung-frames, 8 clusters, 3 events (gold, silver, copper); z >= 3: 2 rung-frames, 2 clusters, 1 event; z >= 4: 0. Scoreable on 12-21: z >= 2 8 rung-frames / 4 clusters, z >= 3 2 / 2. With ask <= 0.97: 0 at every k. The 12-22 ladders have 22 (WTI), 13 (Brent), 22 (gold), 23 (silver), 5 (copper), 16 (natgas) `greater` rungs in the latest frame.

**KILL (any one):**
1. A scored favourite at z >= 3 with an ask below 1.00 loses. One loss at ask 0.99 costs 99.07c and takes 106.5 wins to repay; the Gaussian reference for 2 clusters is 0.104% per rung-frame.
2. A scored favourite at z >= 2 with an ask below 1.00 loses (Gaussian reference 0.966% per rung-frame; the 12-21 record had 0 of 4 clusters).
3. On 12-22 the lowest offered favourite ask at z >= 3 is again 0.99 (or there is no offered rung-frame at z >= 3). The idea is then dead on price whatever the outcomes: the best case is a 0.93c win per contract. It is revived only if clusters with ask <= 0.97 appear and then needs 106 clean clusters (section 4).

**CONFIRM (weak only):** zero scored losses at z >= 2 with at least 4 scored clusters and at least 1 at z >= 3, and at least one offered z >= 2 ask at or below 0.98. That would say only "no failure yet, and a price exists"; the rate stays unproven until the section 4 cluster counts (63 / 106 / 160 / 321) are reached. If no ask at or below 0.98 shows, a clean day confirms nothing tradable.

## 8. Reproduction notes

Everything above, except the lines tagged INFERENCE, is in `p8-near-close-tail-2026-12-22.out.txt`. Nothing in the script varies between runs. The `b` values and the window are constants at the top of the script.
