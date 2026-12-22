---
id: BARRIER-505
title: P5-03 mutant M3 - running-extreme window from the rules text, extremes seeded from hourly closes (fixes B1)
family: barrier
desk: P5
mandate: P5
author: "quant P5 (evolve, parent P5-03)"
status: gated
claimed_by: null
created: 2026-12-22
parent: P5-03
---

## Hypothesis
BARRIER-501's reflection model prices monthly high/low markets from the matching perp's level, vol and the running extreme already printed. Bug B1: the running-extreme window started at the first day of the month of the close time (2027-01-01) instead of the market's own window start (after 5:20 PM ET on 2026-12-09, i.e. the UTC day 2026-12-09), so the "already touched" and "touched but ambiguous, stand aside" branches never fired and the extremes memory held only the days since the engine's own bars began (12-19). Mutant M3 changes exactly one thing: the window. It parses the start from `ctx.rules(m.id)`, seeds the per-day extremes memory from `ctx.perp_hist(pk, "mid", "hourly", n=720, und=True)` (hourly closes, a subset of the one-minute closes the markets settle on) plus the existing 30-minute bars, uses days >= start for the stand-aside check and days >= start+1 for the strict `hit` check, and prices no monthly market whose rules text is empty or unparseable. Vol (M1's hourly estimator, x1.15), sizing, exits and thresholds are unchanged. This is a risk-removal fix of a known loss mechanism, not a new source of edge.

## Mechanism (why the edge exists and who is on the other side)
Unchanged from BARRIER-501: retail buys far-barrier YES as lottery tickets and the books are thin. What M3 adds is not edge but correctness of the input: a barrier the perp has already printed through must not be priced as "not yet touched" (which is what the live P5-03 did on Brent HIGHM T90 YES at 0.72, 0.19% inside the perp's own window high). The settlement source is Pyth one-minute closes, not the perp, so a touch on the perp is only evidence of a touch on Pyth: M3 stands aside inside the buffer (0.4%) and prices `hit` (0.97-1.00) beyond it. Who is on the other side of a `hit` trade is exactly the unmeasured question (see Risks): if the Pyth feed did not close beyond the barrier, the other side is a seller who knows the settlement source and we are the longshot buyer.

## Markets and data
- Series: KXWTIHIGHM/LOWM, KXBRENTHIGHM/LOWM, KXGOLDHIGHM/LOWM, KXSILVERHIGHM/LOWM, KXCOPPERHIGHM/LOWM, KXNATGASHIGHM/LOWM (monthly: window start parsed from `ctx.rules`), KXWTIMAX/MIN (yearly: no start date in the text, all stored days, unchanged). Perps: KXWTIFUTURE, KXBRENTFUTURE, KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP, KXHHGASFUTURE.
- Data: `ctx.rules(id)` (first 500 chars; every monthly market in data/meta/rules.json carries 'after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027'), `ctx.perp_hist(pk, "mid", "hourly", n=720, und=True)` (30 days of hourly closes), the engine's 30-minute bars, the live perp tick. Hourly high/low are not exposed: ops/requests/P5-hourly-hilo.md.
- Clock: slow (barriers move on days).

## Expected edge net of fees and spread, and capacity
No new edge is claimed. M3 removes one error source of M1. The reflection edge arithmetic is BARRIER-501's (entry needs >= `min_edge` after the fee `ceil(0.07*C*P*(1-P))` with spread <= 0.15; the seated bot runs `min_edge` 0.08, `size_usd` 20). Measured on the 98 recorded frames (12-19 23:36Z to 12-22 01:23Z) with the real `on_tick` (research/notes/p5-evolve-m3-replay-2026-12-22.md): best net edge among model-mode rungs -0.023 (M1: +0.119, the Brent HIGHM T90 YES that M3 stands aside from); in `hit` mode +0.843 on one NATGAS rung, which is a settlement-basis bet, not a measured edge. Capacity: `size_usd` x `max_open` 4, i.e. under $160 notional at defaults.

## Kill condition (pre-declared)
Retire M3 if: any fill in `hit` mode on a market whose YES bid is more than 0.30 below the model's P(YES) lower bound at fill (the market contradicts the perp); first 8 fills average <= 0 marked at the bid 1 h later; life P&L <= -$50; any fill booking edge >= 0.15 (pause and audit); fewer than 5 fills by 2027-01-31; or after 30 settled trades net P&L < 0 or the sold-side hit rate more than 10 points over the model (BARRIER-501's rule).

## Risks and failure modes
- **Hit mode trades the perp-vs-Pyth gap.** On the recorded frames M3 places 10 orders (isolated replay, 1 sequential), all NATGAS HIGHM T3.7 YES at 0.12-0.14 on a fair of 0.985 (HH perp hourly closes to 3.798) against a market bid of 0.03-0.05. The sequential run's one fill (50 @ 0.14) is marked 0.03. M1's note (section 5) predicted this. A guard (skip `hit` YES buys when the market bid is far below the hit price) is a different mutant and was not built (one change).
- Gold LOWM T3750 is in `hit` mode for 19 frames (perp hourly closes 3.5-3.8% below the barrier, YES bid 0.79-0.95, no ask); if an ask appears at or below about 0.90, M3 buys it.
- Seeds are hourly closes, not highs/lows (the ctx exposes none): the window extreme is understated by a median 0.15-0.56% per day on the cache, so a perp wick through a barrier is missed unless it also closed there; the 0.4% buffer is a guess. Request filed: ops/requests/P5-hourly-hilo.md.
- Candle `ts` is the candle's open: a close is attributed to its open hour's UTC day (conservative for the strict check, one hour early for the stand-aside).
- The first partial UTC day (12-09 before 22:20Z) is ambiguous by construction; it makes Brent HIGHM T90 and gold HIGHM T3850 stand aside on pre-window closes (gold 3851.5).
- ET -> UTC uses a hand-written US DST rule, checked against zoneinfo for 2026-2028 (7,672 cases). Texts without 'ET' return None and the market is not priced.
- Lessons it could repeat: P5-01's phantom-edge NO buys (vol floor) are not reintroduced (vol unchanged from M1); the replay shows 0 NO orders.

## Results (all numbers I got)
- Unit-style check research/backtests/p5-m3-window-start-check.py: 36 of 36 pass (all 95 monthly markets in rules.json parse to 2026-12-09; None on empty text; 7,672-case sweep vs zoneinfo).
- Acceptance replay on the 12-21 23:20Z frame, no position, empty memory: 0 buys on Brent HIGHM T90, gold HIGHM T3850 and gold LOWM T3600 (all three `ambiguous`); total orders in the frame 0 (M1: 1, Brent T90 YES 53 @ 0.74). Per-frame counts of monthly rungs hit / ambiguous / clear over 98 frames: 29 / 136 / 475 rung-frames (383 not evaluated: perp closed); M1: 0 / 0 / 640.
- Over all 98 frames: M3 10 orders isolated / 1 sequential, all NATGAS HIGHM T3.7 YES (`hit`); M1 23 isolated / 1 sequential, all Brent HIGHM T90 YES. Best net edge, model-mode rungs only: M3 -0.023, M1 +0.119.
- Gate: `admit.py ... --parent P5-03` REWORK (similarity 0.901 to M1; `--parent` expects a file path, ops/requests/P6-gate-mutant-similarity.md); `--parent strategies/p5_path/p5_reflect_extremum_m1.py` SHIP, warning "never traded in three synthetic worlds".
- Backtester (`scripts/backtest.py`): default, {"min_edge":0.08,"size_usd":20}, {"hit_buf":0.03}: sim (2 x 480 steps), snaps (98), candles (716): 0 fills, pnl 0.0, errors 0 in every mode and variant. Plumbing only: snaps mode has no candle cache (hourly vol None), candles mode has no path markets.
- Parameter variants tried (all of them): A = {"min_edge":0.08,"size_usd":20} (the seated settings); B = {"hit_buf":0.03} (0 orders in the replay, but 419 of 640 evaluated monthly rung-frames become stand-asides). No other parameter set was run.
- No outcome data: nothing settles before 2026-12-31. No edge is measured.

## Sources (each opened by the author; the reviewer opens them again)
- data/meta/rules.json (the engine's copy of Kalshi's rules_primary for each market) - monthly path markets count one-minute Pyth closes 'after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027'; yearly KXWTIMAX/MIN count ICE front-month settles 'between Issuance and Dec 31, 2026'.
- research/notes/p5-evolve-2026-W52-m1-backtest.md, section 5 - bug B1 and the naive-fix hazard; pods/P5/desk/2026-12-21.md - the trader's four requests and the acceptance test.
- research/notes/p5-evolve-m3-replay-2026-12-22.md - this mutant's replay.
