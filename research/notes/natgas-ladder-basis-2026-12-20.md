# Natgas ladders vs the HH perp: level basis and vol (P3 quant, measured 2026-12-20 ~23:15 UTC)

Read-only. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched; no account tools. Public connector reads only.
Sample: 47 snapshots `data/snaps` 12-19 23:36 to 12-20 22:59 (30 min), 46 with the perp closed, 1 open. **`data/meta/settled.json` is `{}`: no ladder has settled, so nothing here is scored against outcomes.**
Method: ladder median = strike where P(above K)=0.5, linear between rungs on mids of two-sided rungs (bid>0, ask<1) after a non-increasing isotonic fix; perp level = `ref/cs` (index, $/MMBtu). Gap = median − ref.
Caveat: snapshots drop vol24=0 rungs (daily ladder 6–14 rungs in the snaps vs 50 listed by the connector), so snapshot medians interpolate over sparse rungs.

## 0. Connector cross-check (newest)
| item | value |
|---|---|
| `get_event_odds` KXNATGASD-26DEC2117 limit 50 | fetched_at 2026-12-20T23:11:17.302Z; 50 rungs 2.900..3.145, `more_available`=true (up to 3 pages), so the wings above 3.145 are unseen |
| ladder median (isotonic mids) / LN fit median | 3.0825 / 3.0862 (40 rungs with spread ≤4c) |
| `get_perps_market` KXHHGASFUTURE | fetched_at 2026-12-20T23:11:17.336Z; reference_price 0.3207 (3.207), price 0.3204, bid/ask 0.3204/0.3208, settlement_mark 0.3185; schedule is_open=true |
| gap, ladder median − ref | **−0.1245** (−0.1020 vs the settlement mark 3.185) |
| P(above 3.140) if centred on 3.207 with the ladder's own σ_T 3.48% | 0.73; the ladder quotes 0.35/0.36 bid/ask on 3.145, 0.37/0.38 on 3.140 |

## 1. Level gap per snapshot (median − perp ref, $/MMBtu)
| series | perp | n | mean | sd | min | max |
|---|---|---|---|---|---|---|
| KXNATGASD | closed (ref frozen 3.2750) | 46 | −0.1569 | 0.0094 | −0.1766 | −0.1375 |
| KXNATGASD | open (22:59, ref 3.2190) | 1 | −0.0967 | n/a | | |
| KXNATGASD | open (connector 23:11, ref 3.207) | 1 | −0.1245 | n/a | | |
| KXNATGASW | closed | 0 | listed only 1–2 rungs per frame (no bracket of 0.5), median not measurable | | | |
| KXNATGASW | open (22:59, 5 rungs 2.999..3.499) | 1 | −0.0978 | n/a | | |
| KXNATGASMON | closed | 46 | −0.2126 | 0.0097 | −0.2305 | −0.1960 |
| KXNATGASMON | open (22:59, 7 two-sided rungs) | 1 | −0.1236 | n/a | | |
- Same on D with only spread ≤10c rungs: identical closed stats (46, −0.1569, 0.0094); at 22:59 only 1 rung is ≤10c so it cannot be measured.
- **Closed:** the ref is frozen, so all gap variation is the ladder wandering: median sd 0.94c (D), 0.97c (MON); mean abs 30-min change 0.22c (D), 0.30c (MON); D drifted 3.1100 → 3.1375 (+2.75c) over the weekend with no underlying trading.
- **Does it move with the perp?** D median 22:29 3.1375 → 22:59 3.1223 → 23:11 3.0825 (−5.5c); ref 3.2750 → 3.2190 → 3.207 (−6.8c). The gap stayed −0.14/−0.10/−0.12, so it is a level offset that moved ~1:1 with the perp, not a lag that closes. MON moved +1.6c at the reopen while ref fell 5.6c (7 wide rungs, noise). This rests on 3 time points: thin.
- The data starts 25 h after the Friday close, so whether the offset existed before the weekend cannot be measured. The perp itself last traded 3.247 at the Fri 22:00 candle vs ref 3.275 and 3.189–3.190 vs ref 3.211 at 23:07 (tape): perp-vs-ref is about −2c either way.
- D and MON medians agree within 3c at 22:59 (3.122 vs 3.095). The offset is shared by every NATGAS series, so it points to the Pyth feed 3265 / contract month vs index HHGAS1M, or to a stale anchor. **No Pyth 3265 price exists in `data/`, so this cannot be decided.**

## 2. Ladder-implied vol vs realised
Fit: lognormal CDF on rung mids, least squares on P(above K), rungs two-sided with spread ≤4c; σ_T is the fitted log-sd to the 22:00Z close; annualised = σ_T/√(T_calendar/365 d).
| source | n | σ_T | annualised |
|---|---|---|---|
| ladder D, connector 23:11 (T 22.8 h), 40 rungs, rmse 2.2c | 1 | 3.48% | 0.68 (normal fit 0.68) |
| same, only 19 rungs with ≥5 contracts on both sides, rmse 0.7c | 1 | 3.20% | 0.63 |
| ladder D, 46 closed snapshots (T 46.4→23.5 h; 6–10 rungs, all 3.10–3.145) | 46 | 3.79% (3.39–4.24) | 0.60 (0.57–0.66) |
| ladder D, 22:59 snapshot | 0 | no rung ≤4c, no fit | |
| realised, hourly perp candles, 2-day window | 44 returns | 3.13% per 23 h | 0.61 |
| realised, hourly perp candles, 10-day window | 183 returns | 3.32% per 23 h | 0.65 |
| realised, 22:00Z close-to-close daily, all / last 10 / last 2 | 14 | 3.53% / 3.70% / 4.79% | 0.67 / 0.71 / 0.92 |
| P3-01 `vol_floor` 0.50 (its σ for D at T=23 h) | | 2.56% | 0.50 |
- **perp_bars cannot give 2d/10d vol:** 48 bars (12-19 23:30 to 12-20 23:00), 46 flat because the perp was closed (excluded), 2 open (ref 3.2190 at 22:30, 3.2110 at 23:00): one open-to-open return (−0.25%). The reopen gap was −1.72% (3.2750 → 3.2190).
- Realised numbers therefore come from `data/cache/perp_candles.json` (hourly OHLC of the perp's last trades, not the ref; ends 12-18 22:00Z). 2d: 46 candles; 10d: 187 candles; only consecutive-hour pairs used (1 flat candle dropped); annualised ×√8760. Four weekend gaps in the file: +0.05%, −0.78%, −0.75%, −1.76%; five daily-break gaps rms 1.07%.
- The fitted σ_T falls from 4.2% to 3.4% while the perp is closed (T 46 → 23.5 h, trading time unchanged): the ladder decays variance by calendar time.
- Not testable: tails. Snapshot rungs sit in 3.10–3.145 and the connector range ends at 3.145; fat-tail or storage-jump claims (P3-01 mixture) cannot be checked against wing prices that I did not observe, or against outcomes.

## 3. Rung-level shape
| set | frames | rungs/frame | two-sided ≤2c / 3–4c / 5–10c / >10c | adjacent pairs, mid rises (≥1c) | 1-rung noise (mid − neighbour interp) |
|---|---|---|---|---|---|
| D connector 23:11 | 1 | 50 | 25 / 15 / 5 / 5 (of 25 ≤2c only 10 have ≥5 on the bid) | 49, 8 (4) | rms 0.98c, MAD 0.6c, max 4c |
| D snaps | 47 | 11.7 | 0.5% / 64.7% / 16.3% / 18.5% | 505, 38 (22) | rms 2.16c, MAD 1.08c, max 12.8c |
| D snap 22:59 | 1 | 12 | 0 / 0 / 1 / 11 | 11, 3 (3) | rms 1.9c |
| W snaps | 42 with a rung | 1.1 | 0% / 89.6% / 4.2% / 6.2% | 6, 0 | 3 triplets only; too few |
| W snap 22:59 | 1 | 5 | 0 / 0 / 2 / 3 | 4, 0 | rms 3.5c |
| MON snaps | 47 | 8.8 | 18.2% / 24.0% / 57.4% / 0.5% | 366, 0 | rms 4.2c (strikes 0.1–0.4 apart: curvature, not noise) |
- Hard crosses (bid of the higher strike above ask of the lower): 0 in every snapshot series; **1 on the connector**: bid 3.140 = 0.37 vs ask 3.135 = 0.35 (2c gross, bid size 1.0 contract; LESSONS puts the two-leg taker wall at 3–3.5c). Not tradable.
- Connector depth: asks are mostly 500 contracts but bids are 0.01–8 contracts on most rungs, so many "tight" spreads have a real size on one side only.
- At the 22:59 reopen frame D spreads widened to 8–22c on 11 of 12 rungs; the P3-01 fills were taken in that frame.

## 4. What P3-01 did
5 fills, all at the 22:59:37 frame, all taker BUY YES at the ask, 38 contracts, fees $0.56. Reproduced its fair to 4 decimals from the strategy code (S = 3.219, vol floor 0.50, D σ 2.59%, W σ 5.79% with storage jump), then re-centred the same model on the ladder's own median at that snapshot (D 3.1223, W 3.1212), same σ.
| rung | qty | px | bot fair | fair @ ladder median | rung mid | edge booked | = level | + vol/shape | + half-spread |
|---|---|---|---|---|---|---|---|---|---|
| W 3.099 | 2 | 0.61 | 0.750 | 0.542 | 0.540 | +0.140 | +0.208 | +0.002 | −0.070 |
| W 2.999 | 25 | 0.78 | 0.895 | 0.761 | 0.720 | +0.115 | +0.134 | +0.041 | −0.060 |
| D 3.115 | 2 | 0.58 | 0.905 | 0.534 | 0.540 | +0.325 | +0.371 | −0.006 | −0.040 |
| D 3.130 | 2 | 0.56 | 0.870 | 0.454 | 0.490 | +0.310 | +0.416 | −0.036 | −0.070 |
| D 3.145 | 7 | 0.53 | 0.826 | 0.377 | 0.425 | +0.296 | +0.449 | −0.048 | −0.105 |
- Per contract (qty-weighted): booked edge +0.171 = basis/level +0.223 + vol/shape +0.016 − half-spread 0.068. **Re-centred on the ladder median the edge is −0.052/ct before the 1.5c/ct fee, i.e. more than 100% of the booked edge was the basis.** In dollars: booked $6.49, of which level $8.48.
- Marked to the connector's D bids at 23:11 (3.115 → 0.38, 3.130 → 0.36, 3.145 → 0.35) the 11 D contracts are −$2.06 versus cost. W was not re-fetched. A settled outcome is the only real test; none exists yet.
- The bot's "edge" of 0.30–0.32 on D is the kind LESSONS says to cap and pull (booked edge several times the usual).

## 5. Verdict
- **Level edge: not proven, and the bot's version is a basis artefact.** The ladders (D, W, MON) sit 10–12.5c (open) and 14–23c (closed) below the perp ref and move with it; the data has no Pyth 3265 print, no pre-weekend frames and no settlement, so "ladder wrong" cannot be told from "Pyth is not HHGAS1M".
- **Vol/shape edge: none measurable.** Ladder-implied 0.60–0.68 annualised vs realised 0.61–0.65 (daily close-to-close 0.67); rung noise ~1c on tight rungs, inside the fee wall; the one cross is 1 contract. The bot's 0.50 floor is below both.
- **Honest centre:** use the ladder's own median (D 3.083 at 23:11) as the centre and the perp only for changes from there, or fit a basis with a stated sd (observed D gap range −0.097 to −0.177); do not centre on `ref/cs`. Size nothing on a perp-centred fair until the basis is anchored.
- **Cheapest next test:** D settles 2026-12-21 22:00Z; log the realised Pyth close next to the ladder median at 21:00Z and the perp ref at the same time; one point per day, but it is the first measure of which centre is right.
