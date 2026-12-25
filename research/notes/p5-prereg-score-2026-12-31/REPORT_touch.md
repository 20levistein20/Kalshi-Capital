# REPORT_touch: pre-registered scorer for the P5 touch families and the touch-vs-terminal package

Desk P5 quant. Paper money only. Read-only on `data/` (ledger synced; 277 frames, 2026-12-19 23:36Z to 2026-12-25 20:48Z, `ok` true on all). Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ was edited; the Kalshi connector was not used (the one connector fact I needed, the 73V81 `close_time`, is read from the existing `p5-race-settlement-2026-12-25-scripts/connector_reads.json`). Another helper wrote the `*_extrema*` files in this folder; I did not touch them. Every number below was printed by one of: `dryrun_touch.md`, `results_touch.md`, `validation_touch.out.txt`, `validation_touch_replication.out.txt`, `selftest_touch.out.txt`.

## 0. Read this first: two things in the brief do not match the data

1. **KXGOLDHIT, KXSILVERHIT and KXWTIHIT do not close on 12-31-2026.** Their `close` and `exp` in every frame are **2027-12-31 04:59Z** (ids carry `30DEC272359`). They settle in this window only if a barrier prints (gold 3,500 / 3,850 against 3,641 is 3.9% / 5.7% away; silver 40 / 45 against 42.62). So the 12-31 04:59Z close in the brief is, as far as the frames show, not a settlement date. The protocol handles this: a race that settles more than 7 days before its scheduled close goes to an `early` stratum, anchored on its settle time, never in the headline.
2. **The only headline-eligible settlements in the window are the three KXWHEN Jan rungs (01-01 05:00Z) and, for the package, the WTI pair (terminal 12-31 19:30Z, touch 01-01 05:00Z); the gold pair has no usable terminal bid and silver has no pair.** Details in sections 2 and 5.

## 1. What I built (all in `research/notes/p5-prereg-score-2026-12-31/`)

| file | what |
|---|---|
| `PROTOCOL_touch.md` | written first (21:05Z, before `score_touch.py` existed). Horizons, model, flags, strata, cluster unit, metrics, package metrics, both decision rules, feed-gap method; section 12 logs five clarifications made later the same evening (none changes a registered number; the last one is the 1e-6 rounding of package costs) |
| `score_touch.py` | `--dry-run` (no outcome values read; writes `dryrun_touch.md/json`) and `--score` (settled events only, unsettled skipped silently; writes `results_touch.json/md`, with the protocol SHA-256 inside). 1.8 s and 2.8 s on today's data. numpy only. Self-contained replica of `WhenTouch.p_touch` and `TouchRaceM1.race` plus the one-minute shift; vol estimator reproduces the earlier `wlib.py` to every printed digit (WTI 0.26771, gold 0.18933, silver 0.35185 at the last frame, and two earlier frames each) |
| `validate_touch.py`, `validation_touch.out.txt/.json` | validation (a), (b), (c) of the brief |
| `validate_touch_replication.py`, `validation_touch_replication.out.txt` | independent-seed replication of the two validation-(b) cases that first came out beyond 1.5 SE |
| `selftest_touch.py`, `selftest_touch.out.txt` | code-path test on **SYNTHETIC** outcomes (anchors moved to last frame + 1 h, seeded Bernoulli 0.25), 13 invariant checks, all PASS; not a result about any market. Its checks include: Brier recomputed independently, clearing arithmetic, package payout identity, frame older than target by 100 min skipped / 80 min kept, vol(t) unchanged when all later candles are removed |
| `dryrun_touch.md/json`, `results_touch.md/json` | outputs of today's runs (the results file is the no-settled-event state: `INSUFFICIENT`) |

Model summary (full text in the protocol): WHEN = martingale reflection with barrier x exp(0.5826 sigma sqrt(60 s)); RACE = the M1 price-martingale ruin with deadline, both barriers shifted outward; sigma = 14-day hourly-candle realised vol (frozen candles dropped, bars stitched after the last cached candle), no shrinkage, bracket 0.75x / 1x / 1.25x; level = perp `ref`; market price = mid if two-sided else the one quoted side; headline excludes `seen` (perp's own hourly high/low crossed the barrier since open), `stale_ref` (perp open and ref older than 1 h), `early`, `no_model`; cluster = event ticker; clearing = worst-of-bracket net edge >= 6c after the 7% p(1-p) fee (100-lot average), ask in [0.03, 0.97]; decision rules verbatim from the brief with the operationalisation of "worst basis never flips" fixed in section 9 of the protocol.

## 2. Dry-run table, as of the last frame 2026-12-25 20:48Z (counts computed by `score_touch.py --dry-run`)

Horizon cells are `have / future / missing` (rungs). No horizon row exists yet for any unsettled event, because every target time (12-29 .. 01-01) is after the last frame. The earliest targets are T-48h of the Jan rungs, **12-30 05:00Z**, and T-48h of the package, **12-29 19:30Z (WTI)** and **12-29 22:00Z (gold)**.

| series | event | rungs | closes | frames (first .. last) | frames with a two-sided rung | settled | T-48h | T-24h | T-6h | T-1h |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDHIT | 3500V3850 | 1 | 2027-12-31 04:59Z | 274 | 274 | no | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/0 |
| KXSILVERHIT | 40V45 | 1 | 2027-12-31 04:59Z | 174 | 174 | no | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/0 |
| KXWTIHIT | 73V81 | 1 | 2027-12-31 04:59Z | 77 | 9 | **yes** | 0/0/1 | 1/0/0 | 1/0/0 | 1/0/0 (anchored on the settle time) |
| KXWHENGOLDHIT | -4000 | 2 (Jan, Apr) | 01-01 05:00Z, 04-01 04:00Z | 63 | 47 | no | 0/2/0 | 0/2/0 | 0/2/0 | 0/2/0 |
| KXWHENSILVERHIT | -50 | 2 (Jan, Apr) | same | 33 | 33 | no | 0/2/0 | 0/2/0 | 0/2/0 | 0/2/0 |
| KXWHENWTIHIT | -90 | 4 (Jan, Feb, Mar, Apr) | 01-01, 02-01, 03-01, 04-01 | 222 | 182 | no | 0/4/0 | 0/4/0 | 0/4/0 | 0/4/0 |
| KXBRENTHIT, KXWHENBRENTHIT | not listed in any frame | - | - | - | - | - | - | - | - | - |

Book state per rung (frames: two-sided / ask only / bid only): **WHEN Jan rungs are one-sided**: WTI 180 frames (139 / 41 / 0), gold 16 (0 / 16 / 0), silver 14 (0 / 14 / 0). The WTI Feb, Mar, Apr rungs and the gold and silver Apr rungs are two-sided on every recorded frame (165, 98, 47; 47; 33), but the three WTI rungs have no frame after 12-23 16:14Z, 12-22 02:24Z and 12-23 11:39Z (the recorder keeps a market only within 10 days of close), none of them settles in this window, and their own T-48h to T-1h targets (late January to end of March) are far off. Races: gold 274 / 274 two-sided, silver 174 / 174, WTI race 9 / 68 ask-only / 0.

Latest-frame preview (model at the last frame, never scored): WTI Jan 90: S 80.54 (perp closed, ref 26.1 h old), sigma 0.268, T 6.34 d, P at 0.75 / 1 / 1.25 sigma 0.000 / 0.002 / 0.011 against an ask of 0.07 (no bid); gold Jan 4000: P 0.000 / 0.000 / 0.002, ask 0.06 (no bid); silver Jan 50: P 0.000 / 0.001 / 0.005, ask 0.05, **stale_ref** (silver ref 26.1 h old, perp open) so it would fall outside the headline today. Gold race 3500V3850: P(3,500 first) 0.597 against mid 0.640 (YES edge -9.8c, NO edge -1.4c). Silver race: 0.476 against 0.450, stale_ref. No row clears 6c. The WHEN Jan YES edges are WTI -7.5c, gold -6.4c, silver -5.3c, and the NO side cannot be bought (no bid).

**Package pairs found** (YES WHEN + NO terminal, same barrier, terminal close within 24 h before the touch close): **2**. (i) WTI Jan 90 + KXWTIDIRY T90 (touch close 01-01 05:00Z, terminal 12-31 19:30Z): 179 frames carry both rows, all 179 can be costed, **139 have both books two-sided**, gross cost < 1 on **8** frames (net cost after fees < 1 on the same 8, only **2** of them two-sided: 12-23 09:37Z gross 0.95 on 10 lots, 12-23 11:39Z gross 0.97 on 2 lots), min / median / latest gross 0.95 / 1.04 / 1.04. (ii) Gold Jan 4000 + KXGOLDDIRY T4000: 16 frames with both rows, only 2 costable (the DIRY T4000 has an ask only on the others), **0 two-sided**, gross 1.05. Excluded because the WHEN deadline is more than 24 h after the terminal close: 4 pairs (WTI Feb / Mar / Apr, gold Apr). No silver pair exists: no silver terminal rung at barrier 50 was found.

## 3. Validation

### (a) The pipeline on the settled KXWTIHIT 73V81 (yes_payout 0, `early` class: settled 374.5 days before its scheduled close)

Protocol anchor = the engine's settle ts 2026-12-21 15:51Z (contract open 12-14 19:00Z). Horizon rows, YES = $73 first:

| horizon | frame used (stale) | S | sigma | P at 0.75 / 1 / 1.25 sigma | market (sided) | already-seen | y | result |
|---|---|---|---|---|---|---|---|---|
| T-48h | none (first frame is 12-19 23:36Z, target 12-19 15:51Z) | - | - | - | - | - | 0 | skipped, `no_frame` |
| T-24h | 12-20 15:21Z (30 min) | 81.11 | 0.335 | undefined: S above the 81 barrier | 0.010 (ask only) | **SEEN** (candle) | 0 | no model value |
| T-6h | 12-21 09:30Z (21 min) | 80.61 | 0.305 | 0.0504 / 0.0510 / 0.0516 | 0.040 (ask only) | **SEEN** (candle) | 0 | Brier model 0.00260, market 0.00160; bias +0.051 vs +0.040; YES edge +0.8c, no row clears 6c |
| T-1h | 12-21 14:36Z (15 min) | 81.61 | 0.306 | undefined: S above 81 | 0.040 (ask only) | **SEEN** (candle) | 0 | no model value |

- **The already-seen flag fires, as it should: on every one of the 77 recorded frames.** The WTI perp's hourly candle first reached the barrier in the candle ending 12-17 15:00Z (high exactly 81.00); max high up to the settle 81.95, min low 75.16.
- The model is defined on 12 of the 77 frames (S inside both barriers) and undefined on 65 (S at or above 81). Best YES edge among the defined frames, worst of the bracket, after the fee: **+5.3c** (12-21 08:59Z, S 80.25, P_lo 0.0953, ask 0.04), below the 6c hurdle. That is the 11-frame counterfactual of the race-settlement note (+4.7c, driftless-log bot form) plus the martingale correction. Nothing clears; the one scored outcome is y = 0 and the model's P is above the market on the one defined row (0.051 vs 0.040), which is one sample.
- Sensitivity, anchor = the connector's `close_time` 15:21:18Z: same flags, T-6h frame 12-21 08:59Z (S 80.25, P 0.0953 / 0.0958 / 0.0963, market 0.040): Brier model 0.00918 vs market 0.00160, YES edge +5.3c, still below 6c.
- In the scorer's strata this event sits in `early`: 3 rows with an outcome, of which the T-6h row has a model value (hence 1 cluster and Brier 0.00260 vs 0.00160 in that line); it contributes 0 to the headline, as registered.

### (b) Reflection formula vs Monte Carlo (exact one-minute steps, martingale GBM, i.e. driftless price)

First seeds (`validation_touch.out.txt`; z = (formula - MC) / SE; "no-shift" is the continuous formula):

| case | formula | no-shift | MC | SE | z | z no-shift |
|---|---|---|---|---|---|---|
| WTI-like 85 from 80.5, 1 d, 1M paths | 0.00074 | 0.00078 | 0.00079 | 0.00003 | -1.86 | -0.35 |
| WTI Jan 90, 6.34 d, 0.27 vol, 300k | 0.00159 | 0.00163 | 0.00168 | 0.00007 | -1.17 | -0.72 |
| gold +4.4%, 3 d, 400k | 0.01244 | 0.01275 | 0.01221 | 0.00017 | +1.30 | +3.11 |
| silver 45 from 42.6, 2 d, 400k | 0.03256 | 0.03346 | 0.03311 | 0.00028 | -1.95 | +1.21 |
| WTI 0.5% away, 6 h, 400k | 0.51974 | 0.53989 | 0.51893 | 0.00079 | +1.03 | +26.5 |
| WTI down-touch 75, 2 d, 400k | 0.00204 | 0.00212 | 0.00207 | 0.00007 | -0.41 | +0.64 |
| gold +1.6%, 1 d, 400k | 0.10134 | 0.10458 | 0.10086 | 0.00048 | +1.01 | +7.82 |

**Result: 5 of 7 within 1.5 SE; the check as asked is NOT fully met.** The two outside cases are deep-tail and the formula is below the MC. Replication with independent seeds (`validation_touch_replication.out.txt`): silver pooled over 2.0M paths: formula 0.032564, MC 0.032795 (SE 0.000126), z = -1.84, formula 0.71% below MC (0.00023 absolute); WTI 85 pooled over 4.0M paths: formula 0.000738, MC 0.000767 (SE 0.000014), z = -2.09, 3.8% below (0.00003 absolute). The continuous (no-shift) formula is +5.25 SE and +0.96 SE from the same pools, so the one-minute shift is clearly needed where it is material (the 6-hour case: +26.5 SE without it), and in the far tail it may over-correct slightly; I cannot separate that from chance (Sum z^2 = 13.1 on 7 cases, p about 0.07). The largest absolute disagreement is 0.00023 of probability = 0.02c, irrelevant against a 6c hurdle. The race formula (`p_race`, M1 with the shift) against exact one-minute MC, 60k paths, SE printed as the conservative 0.5/sqrt(n) = 0.0020: 5 cases, z = +0.11, +0.01, +0.52, -0.11, -1.34 (the last is gold 3500V3850, 8 d, vol 0.30: formula 0.3781, MC 0.3808); all within 1.5, but this test has little power at the small probabilities. Both formulas equal the strategies' own code to 3e-17 (`WhenTouch.p_touch`) and 0 (`TouchRaceM1.race` with the shift off).

### (c) Venue settlement print vs the perp's hourly candle close nearest the print time (`panel.prints`, 89 usable pairs of 4 underlyings; print minus perp, observation time = event close, candle end within 35 min and not frozen)

| underlying | n | mean $ | sd $ | min $ | max $ | mean bp | sd bp | min bp | max bp |
|---|---|---|---|---|---|---|---|---|---|
| WTI (KXWTI daily 19, KXWTIW 5) | 24 | +0.216 | 0.289 | -0.440 | **+0.960** | +26.5 | 35.8 | -54.2 | +118.0 |
| gold (KXGOLDD 18, KXGOLDW 5) | 23 | -1.154 | 1.114 | -3.900 | **+1.210** | -3.2 | 3.1 | -10.9 | +3.3 |
| silver (KXSILVERD 18, KXSILVERW 5) | 23 | -0.014 | 0.022 | -0.066 | +0.034 | -3.2 | 5.2 | -15.9 | +7.8 |
| Brent (KXBRENTD 16, KXBRENTW 3) | 19 | -0.323 | 0.468 | -0.900 | +0.470 | -37.4 | 53.3 | -107.2 | +52.9 |

Linear interpolation of the two neighbouring candle closes (diagnostic): WTI +0.293 / 0.290 (n 20), gold -0.948 / 1.441, silver -0.009 / 0.030, Brent unchanged. Caveats, measured not assumed: (1) the nearest-candle method misses the print time by up to 30 min; for WTI (prints at :30) that alone adds about $0.24 of sd (hourly sd $0.344 x sqrt(0.5)), so the **residual feed-basis spread is about $0.16 to $0.23 for WTI** (nearest vs interpolated), and not separable from timing noise for gold and silver; (2) the WTI mean is not noise: +0.216 with sd/sqrt(n) = 0.059, t = 3.7 (the perp is the 1-month constant-maturity index and the ladders settle on a specific contract month; I did not test that explanation); (3) there is no KXWTIDIRY / KXGOLDDIRY print in the repo before the first 12-31 settle, so the basis for the package comes from the daily and weekly ladders of the same underlying.

**Worst case against the package payoff (YES touch + NO terminal pays 0 only if the print is above B while the touch source never printed B):**
- WTI, B = 90: worst measured gap +$0.96 (+119 bp, n = 24). Flip band: the perp's running max can finish anywhere in [89.04, 90) and the package still pays 0 if the venue print is above 90. Monte Carlo from the last frame (S 80.54, sigma 0.268, perp running max 85.04, print = perp + a gap bootstrapped from the 24 measured gaps; 60k paths): P(package pays 0) = **0.0017%**, mean payoff 1.0008; with the touch source set $0.87 below the perp (the lower bound from the one settled WTI race) 0.015%, mean payoff 1.0000; every print at the worst gap, 0.032%.
- Gold, B = 4000: worst gap +$1.21 (+3.3 bp, n = 23); band [3998.79, 4000); P(pays 0) = 0.0000% in all three MC variants (barrier 9.9% away).
- The realised price risk of the package is therefore tiny, but the **registered lock test fails by construction**: the touch source is Pyth, not the perp; no Pyth series is in the repo (the 0.87 is a one-event lower bound for WTI) and the measured venue-minus-perp gap is positive at its worst, so `score_touch.py` prints `NOT A LOCK` for both (WTI: +0.96 $; gold: +1.21 $). At today's ask-and-bid state the WTI package costs 1.04 gross (0.95 at best, 8 of 179 frames under 1), against a model payoff of 1.0008.

## 4. Other limits I can see in my own work

- The model for races (`KXGOLDHIT`, `KXSILVERHIT`, `KXWTIHIT`) is the M1 martingale ruin; its only vol dependence is through the deadline and the one-minute shift, so with a deadline a year out it is nearly vol-free. The WHEN model has the 14-day vol as its only free input; the earlier measurement found it unbiased only to about +-4 pp at 24 h with 15 independent days.
- `stale_ref` uses `ref_ts`, stored only from 2026-12-25 01:58Z; rows from earlier frames are `ref_age_unknown` and not excluded. Only silver is stale today. WTI's perp shows `open` 0 at the last frame (Dec 25) and is flagged `perp_closed`, not excluded.
- The seen flag uses candles up to the last cached candle (WTI 12-24 19:00Z, gold and silver 12-25 00:00Z in today's cache) and, after that, 30-min bar and frame refs, which can miss wicks. The candle cache must be refreshed by the engine before 12-31; if it is not, `seen_src` in each row says `candle+spot` and the seen flag is weaker for the rows after the cache edge.
- KXBRENTHIT / KXWHENBRENTHIT and any KXWHEN family not in the maps are handled by the maps but were not exercised on real rows (none is listed in the frames).
- The selftest uses synthetic outcomes by design; it proves code paths, not performance.
- Not run: the repo test suite (I changed nothing under the repo's code).

## 5. What the 12-31 / 01-01 scoring cannot answer

- **The touch-bot rule needs 6 independent events; the window offers at most 3.** Only the three KXWHEN Jan rungs (WTI 90, gold 4000, silver 50; one cluster each, clusters also not independent of each other: gold and silver move together) settle by 01-01 05:00Z; the silver one is `stale_ref` unless its ref refreshes, so the headline is expected to hold 2 clusters (WTI Jan, gold Jan), provided frames exist within 90 min of each horizon target. The rule prints `INSUFFICIENT`, not a negative result. Races cannot supply events (close 2027-12-31).
- **All three outcomes will almost surely be NO, so the Brier comparison is a bias test, not a calibration test.** The model says 0.0% to 0.2% against asks of 5c to 7c; a model below the price beats the market on every NO outcome by construction; it would only lose if one of the three touches. It cannot tell a good vol estimate from a lucky one, and says nothing about mid-range probabilities (the Feb, Mar, Apr and gold/silver Apr rungs at 0.3 to 0.55 do not settle until later, and the Jan WTI rung's price is not a mid).
- **No clearing row can exist for the Jan rungs**: they have no YES bid, so the NO side (the only side the model favours) cannot be bought, and the YES side is -5c to -8c. The "clearing rows are net positive" half of the rule has nothing to test.
- **It cannot measure the venue-vs-perp touch gap.** There is no Pyth series in the repo; a Jan WHEN settlement says only whether Pyth printed 90 / 4000 / 50, which the perp also did not, so it adds no feed-gap point. The one number we have (WTI race, at least $0.87) stays a single lower bound. A package settle gives one realised payoff (almost certainly 1 + 0 or 0 + 1 = 1.00 gross payout against a cost of about 1.04); it is one draw of a state where the flip did not occur, and the protocol says not to read it as evidence of a lock.
- **The package cannot be a lock under the registered rule** (section 3(c)); it can be called "lock-eligible" only if a future measurement shows print minus perp never positive over >= 5 settles and a Pyth series is stored. Today the measured worst gap is +$0.96 (WTI) and +$1.21 (gold).
- It cannot score the gold and silver races, the Feb to Apr WHEN rungs, or anything with a deadline after 01-01; those stay unsettled and are skipped silently.

## 6. How to run it on 12-31 / 01-01

`cd /home/claude/kalshi-capital && bash scripts/sync_data.sh` (read-only), then `python3 research/notes/p5-prereg-score-2026-12-31/score_touch.py --score` (a few seconds; add `--out DIR` to keep the files elsewhere), and read the three decision lines at the top of `results_touch.md`. Check `SHA-256` in it against `sha256sum PROTOCOL_touch.md`. Before 12-29 19:30Z, `--dry-run` shows how many horizon frames have arrived (`have` should become 1 per rung as each target time passes; a `missing` means no frame within 90 min of the target).
