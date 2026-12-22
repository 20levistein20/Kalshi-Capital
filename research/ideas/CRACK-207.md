---
id: CRACK-207
title: Brent-anchored cracks and the diesel-RBOB switch spread on the product perps - REJECTED, the Brent leg trims hourly hedge noise by only 4% and no spread's oracle ceiling beats a random walk; 0 of 30 causal cells clear the bar and the best one is chance (family-wise p 0.24)
family: crack
desk: P2, P4
mandate: P2
author: "Research subagent (bell B)"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
CRACK-202/203 hedge the product perps with WTI and fit an OU mean to the crack's own history. Three untested variants were on the table: (a) hedge with the **Brent** leg instead (EIA itself defines US cracks against Dated Brent), (b) trade the **gasoline/distillate switch spread** 42 x (diesel - RBOB) that has no crude leg at all, (c) a seasonal/holiday/weekday or roll-week structure in the product perps. The claim tested: **at least one of the spreads DB = 42 x diesel - Brent, RB = 42 x RBOB - Brent, SW = 42 x (diesel - RBOB) has mean-reversion gross of more than its taker round trip (about $0.51-0.70 per barrel-matched pair, 56-58 bps of leg notional) on the data the engine holds, with an interval that clears it.** Result: it does not. (c) cannot be tested at all (section "Dropped").

Two structural points that make the question smaller than it looks:
1. **A Brent-anchored crack is not a new object.** In dollars per barrel DB = DW - BW and RB = RW - BW, where DW and RW are the WTI cracks the bots already trade and BW = Brent - WTI is SPREADMR-201's spread. Trading DB instead of DW is a re-weighting of two things the fund already has; it can only matter through the hedge weight.
2. **The weight barely matters.** Hourly, the Brent hedge leaves 3.7% (diesel) and 4.4% (RBOB) less noise than the WTI hedge (section 2); the optimal blends are not distinguishable from "Brent".

## Mechanism (why the edge would exist, and who is on the other side)
What would have to be true: the product perps (RDIESEL and RRBOB indices, `Commodities.Index.RDIESEL/USD`, `RRBOB/USD` on the connector) move off the crude legs on product-specific headlines (a refinery outage, a cold snap, export data) and refiners, who can swing yield between gasoline and distillate (EIA: gasoline yield averaged under 45% of runs in Jan-Aug 2026, below the five-year low in every month, with distillate above its five-year average), pull the spread back over days to weeks. **That mechanism lives at a weeks horizon and is already traded by the whole refining and futures market; at the hourly horizon the perps can test, no named counterparty keeps paying.** Who is on the other side of an hours-scale fade is the speculative flow in the NYMEX product and ICE/NYMEX crude futures the indices track; the perp mid sits within a few bps of the index (CRACK-204: sd $0.06/bbl against a $0.5-0.65 hurdle), so a paper taker is trading the futures market's own noise, not a perp-specific quote. I could not name a counterparty with a structural reason to pay, which by LESSONS ("a mean-reversion bot needs a named counterparty and a markout") is enough to reject by itself; the numbers below say the same thing.

## Markets and data
- Perps (all four verified in `data/cache/perp_candles.json` and on the connector at 2026-12-22T13:37Z): KXDIESELFUTURE (`RDIESEL`, cs 1, $/gal x 42), KXRBOBFUTURE (`RRBOB`, cs 1, $/gal x 42), KXWTIFUTURE and KXBRENTFUTURE (`BRENT1M`, "Brent Crude Oil 1M Future", cs 0.01). Connector depth: diesel top ask 0.86 contracts (bid 18,000), RBOB 25,000 / 25,000; open interest notional diesel $439,969, RBOB $131,648, Brent $812,920; 24 h notional volume diesel $741k, RBOB $322k, Brent $1,011k.
- Sample: hourly candles (label = END of the hour), joint bars of all four legs: **167 bars, 157 consecutive 1-hour steps, 10 segments, 8 calendar days (2026-12-10 16:00Z to 12-22 00:00Z)**. Product candles do not exist before 12-10, so no earlier week, month or holiday is observable. Frozen copy: `research/notes/crack-207-candles-2026-12-22.json.gz` (the live cache keeps about 30 days, so the product bars age out about 2027-01-09). Cross-check: the merged 2-minute tape `research/notes/basismr304_tape_merged.json.gz` (Dec 19 23:36Z to Dec 22 10:14Z, 3 calendar days, 67 joint open 30-minute grid points).
- Event contracts: none. There is no wholesale product or crack ladder on Kalshi (CRACK-204, CRACK-206), so nothing here can be hedged or crossed with a ladder.
- Clock: slow (hourly).
- Scripts and outputs (read `data/` and `config/` only; `python3 -I` from the repo root; deterministic): `research/notes/crack-207-ceiling.py` -> `crack-207-ceiling.out.txt`; `crack-207-walkforward.py` -> `crack-207-walkforward.out.txt`; the same with a start date -> `crack-207-walkforward.notyet.out.txt`; `crack-207-snapshot.py` -> `crack-207-snapshot.out.txt`.

## Cost wall (computed, not assumed)
Paper broker taker only, `config/fund.json` perps.fees.taker_bps = 12 per fill, 4 fills per two-leg round trip, plus each leg's median quoted spread (live 24 h tape, open book <= 30 bps: WTI 2.44, Brent 4.50, RBOB 5.66, diesel 4.75 bps of mid) crossed once. Median leg notionals $/bbl: WTI 78.38, Brent 85.81, RBOB 101.41, diesel 137.20.

| spread | fee | spread | round trip $/bbl | bps of mean leg notional |
|---|---|---|---|---|
| DW diesel-WTI | 0.517 | 0.084 | **0.602** | 55.8 |
| DB diesel-Brent | 0.535 | 0.104 | **0.639** | 57.3 |
| RW RBOB-WTI | 0.432 | 0.077 | **0.508** | 56.5 |
| RB RBOB-Brent | 0.449 | 0.096 | **0.545** | 58.3 |
| SW diesel-RBOB | 0.573 | 0.123 | **0.695** | 58.3 |
| BW Brent-WTI (control) | 0.394 | 0.058 | 0.452 | 55.0 |

(The one source I could not open for the 12 bps figure is Kalshi's fee-schedule PDF: refused, see Sources. 12 bps is the repo's own broker setting and agrees with CRACK-204/205.)

## Test (what I ran)
### 1. Oracle ceiling: how much could a perfect-foresight trader take out of each spread, net of the wall?
Perfect-foresight long/short/flat on the hourly spread, inside each segment, flat at every closure, paying cost/2 on entry and exit; compared with 1,000 sign-flip random-walk draws with the same step magnitudes (script header declares the verdict rule before any result). $/bbl over the 8 days:

| spread | step sd | oracle net (trades) | null mean / p95 | P(null >= real) | per calendar day | 10% capture per day |
|---|---|---|---|---|---|---|
| DW | 0.513 | 29.84 (34) | 30.76 / 34.49 | 0.65 | 3.73 | 0.37 |
| DB | 0.495 | 26.18 (27) | 27.56 / 31.06 | 0.73 | 3.27 | 0.33 |
| RW | 0.281 | 10.07 (18) | 11.23 / 13.22 | 0.84 | 1.26 | 0.13 |
| RB | 0.269 | 7.70 (15) | 10.02 / 12.20 | 0.96 | 0.96 | 0.10 |
| SW | 0.438 | 18.51 (20) | 21.42 / 24.78 | 0.93 | 2.31 | 0.23 |
| BW | 0.108 | 1.23 (7) | 1.69 / 2.57 | 0.82 | 0.15 | 0.015 |

The ceilings are big in dollars (perfect foresight on a $108 pair makes about $30 in 8 days), which is exactly why the number is not evidence: **every real ceiling is at or below the random-walk null's mean**, so the spreads zigzag no more capturably than a random walk of the same size. Pre-declared rule (ceiling above null p95 AND 10% capture above $0.10 per day): 0 of 6 pass. At maker-like costs (x0.6, x0.2 of taker) the ceilings grow (DW 38.87 / 52.33, SW 26.60 / 41.02) but the null's does too; the maker regime is not available in the paper broker anyway (taker-only, CRACK-205). On the 3-day merged tape at 30-minute sampling the same picture: DW 4.58 vs null mean 5.38 (p95 7.00), DB 3.43 / 4.47, RW 1.18 / 1.88, RB 0.67 / 1.50, SW 2.04 / 2.91, BW 0.03 / 0.23, P(null >= real) 0.76-0.95.

### 2. Which crude leg hedges the product better? (hourly steps, day-cluster 95% intervals, 8 clusters)
| product | step sd | sd(P - WTI) | sd(P - Brent) | ratio WTI/Brent [95% CI] | OLS betas WTI / Brent, R2 | optimal Brent weight a [CI] |
|---|---|---|---|---|---|---|
| diesel | 0.660 | 0.513 | 0.495 | **1.037** [1.006, 1.071] | 0.17 / 1.22, 0.47 | 1.28 [0.58, 2.08] |
| RBOB | 0.419 | 0.281 | 0.269 | **1.044** [1.008, 1.067] | 0.22 / 0.78, 0.59 | 0.78 [0.54, 1.10] |

Brent is the statistically better hedge (lower bound just above 1) and corr(P, Brent) beats corr(P, WTI) (diesel 0.69 vs 0.66, RBOB 0.77 vs 0.74), but the gain is **about 4% of the hourly noise left after hedging** (sd 0.495 vs 0.513 and 0.269 vs 0.281 $/bbl), while the round-trip cost ($0.51-0.70) is 1.0-2.6 hourly steps of the spread, so the hedge choice cannot move a spread across the wall. At 30 minutes on the 3-day tape the ratios are 1.093 (diesel) and 1.083 (RBOB), 64 steps in 3 calendar days (no cluster interval is meaningful). WTI and Brent are 0.95 correlated hourly, so the two betas are not separately identified (the blend interval for diesel spans 0.58 to 2.08). The switch spread SW has hourly step correlation of only 0.28 with WTI and 0.30 with Brent: it is nearly crude-free, which is the one structural difference from the cracks, and it costs the most to trade ($0.695, two product books).

### 3. Is any spread mean-reverting at hourly horizons? (bots' regression ds = a + b s on consecutive pairs; finite-sample null from sign-flip random walks)
| spread | b | t | half-life h | stationary sd $/bbl | cost $/bbl | null 5% t | p |
|---|---|---|---|---|---|---|---|
| DW | -0.038 | -1.83 | 17.9 | 1.87 | 0.60 | -1.91 | 0.07 |
| DB | -0.048 | -2.09 | 14.1 | 1.61 | 0.64 | -1.87 | 0.03 |
| RW | -0.097 | -2.80 | 6.8 | 0.64 | 0.51 | -2.21 | 0.01 |
| RB | -0.161 | -3.74 | 4.0 | 0.48 | 0.55 | -2.19 | 0.00 |
| SW | -0.041 | -1.90 | 16.4 | 1.53 | 0.70 | -1.80 | 0.04 |
| BW | -0.058 | -2.46 | 11.6 | 0.32 | 0.45 | -2.07 | 0.02 |

The Brent crack of RBOB is the most reverting series (t -3.74, half-life 4.0 h; WTI version t -2.80) and DB beats DW slightly, so the Brent leg does look like the better anchor, **but RB's whole stationary sd ($0.48) is below its own round-trip cost ($0.545)**: a perfect 2-sd entry reverting to 0.3 sd earns about 1.7 x 0.48 = $0.82 gross in the in-sample OU world, and the trade needs 2 sd = $0.96 of displacement, 3.6 hourly steps, to begin. Six spreads, 8 days, 157 steps: this is a description, not a test (CRACK-205 section 1 shows the in-sample sd overstates what reverts out of sample for the cracks: in-sample OU gross 110-373 bps at z = 2 against walk-forward gross of about 0 to +68 bps).

### 4. Causal (leak-free) event study, all 30 cells printed
Rule fixed before any number: signal at bar t uses bars <= t only (expanding mean and sd over all earlier joint bars, minimum 36); event = |z| >= z_in in {1.5, 2.0}; outcome = -sign(z) x change over h in {2, 4, 8} hours inside one segment; net = gross - round trip; intervals resample calendar days of the signal bar (4,000 draws); pass = net lower bound > 0 with >= 10 day clusters.

| cell | n | clusters | gross $/bbl [95% day-CI] | net |
|---|---|---|---|---|
| SW 1.5, 2 h | 39 | 6 | +0.134 [+0.011, +0.319] | -0.561 [-0.685, -0.377] |
| SW 1.5, 4 h | 36 | 6 | +0.362 [+0.069, +0.742] | -0.333 [-0.626, +0.047] |
| **SW 1.5, 8 h (best)** | 28 | 6 | **+0.973 [+0.136, +1.813]** | **+0.278 [-0.559, +1.118]** |
| DB 1.5, 2 / 4 / 8 h | 26 / 24 / 18 | 5 | +0.181 / +0.259 / +0.603 (all CIs include 0) | -0.458 / -0.381 / -0.036 |
| DW 1.5, 2 / 4 / 8 h | 26 / 24 / 20 | 4 | +0.019 / +0.055 / +0.417 | -0.582 / -0.547 / -0.185 |
| RW 1.5, 2 / 4 / 8 h | 22 / 18 / 11 | 4 / 3 / 2 | +0.086 / +0.213 / -0.189 | -0.422 / -0.295 / -0.697 |
| RB 1.5, 2 / 4 / 8 h | 21 / 15 / 5 | 4 / 4 / 3 | +0.164 / +0.186 / +0.588 | -0.381 / -0.359 / +0.042 |
| z 2.0, every spread | 2-11 | 1-4 | +0.01 to +1.13 | -0.59 to +0.62 (n of 2-6 where positive) |

**0 of 30 cells pass** (the largest has 6 day clusters against the 10 required). Cells with a positive net point estimate all have n <= 6 or an interval spanning zero. The best cell, SW at z 1.5 and 8 h, is a selection from 30: under the sign-flip null (all four legs flipped by one common random sign each hour, which keeps the cross-leg correlation, 1,000 draws) **P(some cell of 30 shows a gross-to-cost ratio at least this large) = 0.236**; the single cell alone has P = 0.045 before the selection is charged. Its +0.278 per barrel on a $2,500 diesel leg (18 barrels) is about +$5 per event, on events that overlap inside 6 days.

## Dropped before writing, each with the reason
- **Seasonal gasoline/distillate switch, RVP grade change, holiday behaviour.** Not testable: 8 days of product candles in one season (Dec 10-22), 0 holidays, 0 grade switches. Any seasonal claim would be fabricated. A spot-price seasonal from outside data would also be the wrong object: the perp tracks a forward index, and a seasonal already sits in the forward curve, so a spot seasonal says nothing about a perp's P&L. The shell has no route to EIA/FRED (403), so I did not build a long history by transcription.
- **Weekday / roll-week structure of the product perps' ref vs mid.** The merged tape holds 3 calendar days (Sunday night reopen, Mon, Tue) and the live tape 24 h, so a weekday has at most one observation. CRACK-204 already measured the mid-to-ref gap (sd $0.06/bbl) and the Dec 31 roll question is pre-registered in CRACK-205 (window 2026-12-30..2027-01-02, kill 2027-01-09). Nothing to add.
- **Two-minute lead/lag of products behind crude.** The perp mid is within a few bps of its index (CRACK-204), and the index follows futures that trade together; a lag would have to be in the index itself. Not tested at 2 minutes: the tape has 3 days.

## Expected edge net of fees and spread, and capacity
Negative or unmeasurable: best cell net +$0.278/bbl [-0.56, +1.12] (6 clusters, one of 30 cells, family-wise p 0.24); every other cell below zero or with n <= 6. Arithmetic for the best cell: SW round trip = 0.0012 x 2 x (137.20 + 101.41) = $0.573 fee + (4.75 bps x 137.20 + 5.66 bps x 101.41) = $0.123 spread = $0.695; gross +0.973 -> net +0.278 per barrel pair. Capacity is not the constraint but is thin: a $2,500 leg is 0.6% of diesel and 1.9% of RBOB open-interest notional, and diesel's displayed top ask was 0.86 contracts (about $3) at 13:37Z, so a taker order walks the book.

## Kill condition (pre-declared)
The trade claim is rejected today by the numbers above (0 of 6 spreads pass the oracle rule, 0 of 30 causal cells pass the day-cluster rule, and the Brent hedge gain is 4%). **Reopen only on fresh data, one pre-named cell, one date window:** run `python3 -I research/notes/crack-207-walkforward.py 2026-12-23` between 2027-01-13 and 2027-01-20 (the 30-day candle cache still holds the bars; after about 2027-01-22 the first fresh bars start to age out). Reopen to `open` iff the SW 1.5 / 8 h cell has at least 10 day clusters of signals dated 2026-12-23 or later AND its net 95% day-cluster lower bound is above 0 AND the family-wise null in the same script is below 0.05 AND a named counterparty with a structural reason to pay has been found. If the script prints NOT YET (fewer than 10 events at or after the start) or any of the three conditions fails, the idea stays rejected and is not extended. The current `notyet` output is saved: `crack-207-walkforward.notyet.out.txt`.

## Risks and failure modes
- **8 calendar days, 8 day-clusters, one regime** (a $7.5-9 Brent-WTI differential, falling pump prices, product candles from 12-10). "Rejected" means no evidence of a positive lower bound at the taker cost, not proof of zero edge. The oracle comparison is more robust to that (it asks whether the real series zigzags more than a random walk of the same size) but has the same 8 days.
- Candle closes are a proxy for the index (the closing definition of a perp candle is not confirmed); half spreads come from one 24 h tape and exclude depth: a taker order walks the book on diesel (ask 0.86 contracts), so real costs are above these.
- The sign-flip nulls keep each step's magnitude and cross-leg correlation but break volatility clustering across hours, and in the family-wise null levels carry across closure gaps with zero change; both can shift the null's level; I did not size the direction or the amount.
- The index roll of RDIESEL/RRBOB at the month end is unverified (CRACK-204/205); a Dec 31 step could fake a z in SW or the cracks. Nothing here uses data after 12-22.
- LESSONS it would repeat if seated: price-pattern takers with no structural payer (first-36-hours review); "a mean-reversion bot needs a named counterparty and a markout"; the 8-day sample is shorter than the 96-bar warm-up the seated bots need (P2-01/02 post-mortems). No bot is proposed.
- For P2 (not an instruction, the idea changes no code): if CRACK-202/203 are ever re-pointed, the Brent leg is a defensible default for RBOB only by a 4% noise margin; it is not worth an engine or strategy change.

## Sources (each opened by the author on 2026-12-22; WebFetch returns a model-written answer from a stored copy, so values are transcriptions)
- [EIA Today in Energy, "Petroleum markets responded to disruptions in the Middle East in the second quarter", 2026-07-15](https://www.eia.gov/todayinenergy/detail.php?id=67865) - crack spreads defined as NY Harbor RBOB, ultra-low sulfur diesel and jet fuel spot minus Dated Brent; 2Q26 gasoline crack up 60% on the year, distillate and jet cracks more than doubled; distillate exports 1.56 million b/d, 30% above the five-year average. Used for: Brent is the benchmark EIA itself uses for cracks, and the crack levels are in a disrupted, volatile regime.
- [EIA Today in Energy, "Refineries have shifted production away from gasoline to middle distillates", 2026-11-05](https://www.eia.gov/todayinenergy/detail.php?id=68424) - gasoline yield typically 45-50% of crude runs, under 45% on average Jan-Aug 2026 and below the five-year low in every month; distillate yield above the five-year average in every month; jet yield at or above 12% from March. Used for: the refiner yield-switch mechanism exists and is slow (months), not hourly. The page gives no crack numbers and does not mention Brent or WTI.
- Kalshi connector, public `get_perps_market` for KXBRENTFUTURE, KXDIESELFUTURE, KXRBOBFUTURE (fetched 2026-12-22T13:37Z) - underlyings `BRENT1M`, `RDIESEL`, `RRBOB`; contract sizes 0.01 / 1 / 1; open interest notional $812,920 / $439,969 / $131,648; 24 h notional volume $1.011M / $741k / $322k; diesel top ask 0.86 contracts; reference prices Brent 0.9204, diesel 3.4503, RBOB 2.5267. No account tool was called.
- Kalshi connector, public `get_market` for KXDIESELMON-26DEC31-T5.00 and KXDIESELYE-26DEC31-T5.00 (13:33Z) - the monthly diesel contract is a point price on 12-31 with no source named in its rules (not an average), so there is no partly-observed aggregate to build on; used only to close that lead.
- Blocked, not cited: https://kalshi.com/docs/kalshi-fee-schedule.pdf (refused, PROVENANCE_REQUIRED); fred.stlouisfed.org and www.eia.gov are not reachable from the shell (proxy 403).
- Repo evidence read (not web): `config/fund.json` perps.fees (taker_bps 12), `data/cache/perp_candles.json`, `data/meta/perp_tape.json`, `research/notes/basismr304_tape_merged.json.gz`, `research/ideas/CRACK-202/203/204/205/206`, `SPREADMR-201/207`, `RATIOMR-603`, `PASSTHROUGH-401/402/404/405/406`, `research/notes/p2-event-spread-2026-12-22.md`, `crack_product_spread_2026_12_22.out.txt`, `LESSONS.md`.

## Review (source check, 2026-12-22, Head of Research bell B)
VERIFIED. I opened both EIA pages again. id=67865 defines the cracks as NY Harbor RBOB, ULSD and jet minus Dated Brent, and gives 2Q26 gasoline crack +60% on the year, distillate and jet cracks more than double, and distillate exports of 1.56 million b/d, 30% above the five-year average. id=68424 gives a gasoline yield under 45% in Jan-Aug 2026 (below the five-year low every month), distillate yield above the five-year average every month, and jet yield at or above 12% since March. The idea uses these only for the slow-mechanism argument, and they support exactly that. The perps 12 bps taker fee agrees with the Kalshi fee schedule PDF (opened: tier 0 is 12.0 bps). The Kalshi connector reads and the unverified candle-close definition are the idea's own stated limits. Status stays `rejected`; the reopen rule (`crack-207-walkforward.py 2026-12-23`, 2027-01-13 to 01-20) stands.
