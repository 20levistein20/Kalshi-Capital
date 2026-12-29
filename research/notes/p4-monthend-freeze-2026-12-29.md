# P4 month-end freeze for the 2026-12-31 AAA print (KXAAAGASM, KXDIESELMON) — written 2026-12-29 before the 12-29 print and long before the 12-31 print

**n_eff = 1 expiry (2026-12-31). Nothing here is an edge claim. A settled win or loss proves nothing.** Paper money, read-only: nothing under `data/ engine/ fund/ config/ scripts/ tests/` touched, no account tool, no order.

**Frozen table md5: `5aede26c38322d6df552a5673a32b814`** (md5 of everything between `=== FROZEN TABLE BEGIN ===` and `=== FROZEN TABLE END ===` in the `.out.txt`; whole `.out.txt` file md5 `f656e88d7157f99b672783e6e87b192b`). Freeze run at wall clock 2026-12-29T12:02:45Z; the 12-29 AAA print was not in `data/meta/settle_values.json` and the 12-31 print was not either. The re-run at 12:02:53Z was byte-identical (`cmp`), same table md5. This md5 line is read by `--score`; commit and push this file promptly, because the git commit time is what proves the order.

## Files
- `research/notes/p4-monthend-freeze-2026-12-29.py` — freeze (default) and `--score`.
- `research/notes/p4-monthend-freeze-2026-12-29.out.txt` — the frozen output (stdout of the freeze).
- this note.

Run: `python3 -I research/notes/p4-monthend-freeze-2026-12-29.py > research/notes/p4-monthend-freeze-2026-12-29.out.txt` (about 4 s; stderr carries the run-time print-presence check, so the file stays reproducible). Score: `python3 -I research/notes/p4-monthend-freeze-2026-12-29.py --score`.

## Named benchmark, in advance, and why
**B = the last-print model**: 12-28 print + an empirical 3-day change. Two variants only: **Z** zero drift, **T** trailing 10-day mean drift (3 x (S28 − S18)/10).
- Not the market mid: it is the thing being scored, so it cannot also be the standard.
- Not the ladder leave-one-out fair: it is built from the same quotes (circular), and p4-month-path-2026-12-25 §3 found it misfits by 2-4c in shape, as large as any edge.
- The last-print model uses a number that exists independently of these ladders (the printed 12-28 value) and a history fixed in advance.
- Its cost, stated: it ignores the 12-29/12-30 daily ladders and the weekend, so it is wider than the market (gas sd 3.11c against a market 90% interval of 4.5c). A gap to the market is therefore not evidence against the market.

Window (not tuned): every row of `p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv` (58 rows 10-27..12-23, bracket mids, none dropped) + ledger exact prints 12-24..12-28 = 63 rows, 60 calendar-date pairs (d, d+3), d = 10-27..12-25, about 20 independent. Demeaned empirical 3-day changes. Gas: sd 3.11c (mean −4.52c subtracted). Diesel: sd 2.29c (mean −7.11c subtracted). T drift: gas −0.76c over 3 days, diesel −7.20c over 3 days.

## Frozen headline numbers (frame 2026-12-29T11:31:16Z, age 33.7 min at the declared age clock 12:05Z)
| series | market median | market P10 / P90 | market 90% interval [P05, P95] | B(Z) median | B(T) median |
|---|---|---|---|---|---|
| KXAAAGASM-26DEC31 | **3.3253** | 3.3119 / 3.3462 | [3.3102, 3.3550] (all knots two-sided, flags OK) | **3.3350** (−0.97c vs market) | **3.3274** (−0.21c) |
| KXDIESELMON-26DEC31 | **4.8569** | 4.8109 / 4.9217 | [4.8052, 4.9652] | **4.9085** (−5.16c) | **4.8364** (+2.05c) |

- **Diesel fit caveat.** Only ONE rung (4.90, YES 0.12/0.13) is two-sided; 4.80 has a 0.99 bid and no ask, and 5.00 has a 0.02 ask and no bid. Every diesel percentile is therefore interpolated across a 10c gap with imputed one-sided knots (flag IMP+WIDE). What the quotes identify without a model: median in [4.80, 4.90], P05 in [4.80, 4.90], P95 in [4.90, 5.00]. The fitted diesel numbers are an interpolation, not a measurement.
- Gas market tails beyond 2.50 / 3.40 hold 0.5% each and are extrapolated (not located). Diesel: 0.5% left of 4.70, 0.75% right of 6.10.
- MAXM has 0 two-sided rungs of 12; MINM has 1 of 11 (3.30, YES 0.03/0.05, sizes 18/83). No fit, benchmark or edge is frozen for either. Model-free check: MINM 3.30 mid 0.040 ≥ 1 − S_M(3.30) = 0.015, consistent.
- KXDIESELW is now the 27JAN04 event (Jan 4 print), outside this freeze. KXDIESELYE/MINY/MAXY are not part of it.

## Package edges (cents per contract, taker, net of half spread and fee; C = min(100, touch size))
| cell | Z | T | touch |
|---|---|---|---|
| CROSSTENOR-616 leg A: buy M YES>3.30 at 0.99 | **−20.74** (gross vs mid −20.17, half spread 0.50, fee 0.07) | **−20.74** | 3,456 ask |
| leg B: buy M NO>3.40 | **NOT EXECUTABLE** (no YES bid, so no NO offer); as-if at 0.99: +0.93 | +0.93 | none |
| package (bracket on (3.30, 3.40], pays 2 inside, 1 outside), as-if | **−19.81** (cost 1.98, P_B(inside) 0.783, fees 0.14) | **−19.81** | not executable |
| SPREADMR-215 sell KXDIESELMON YES>5.00 | **NOT EXECUTABLE** (no YES bid); as-if at bid 0.01: +0.93 | +0.93 | none |

Z and T agree because both variants put 0 mass above 3.40 / 5.00 and the same 47 of 60 sample points above 3.30. The +0.93c as-if cells are **resolution limits, not measured edges**: a 60-pair, about 20-independent sample cannot say a tail is below ~5%. Reading: at today's quotes the CROSSTENOR-616 package is no longer cheap (the 3.30 YES ask is 0.99, and the NO leg has no offer, as K1 found in 21 frames on 12-28), and the SPREADMR-215 residual has no bid to hit.

## Kill rules (frozen)
- **K-A** (per series): WRONG if the 12-31 print lands outside the frozen 90% interval [P05, P95] of the market fit. "90% interval" is read as the central 5-95 band; P10/P90 are also frozen and scored but do not carry the rule (p4-month-path-2026-12-25 called the 10-90 band a "10-90% interval").
- **K-B**: the package returns less than the fee, i.e. realized gross return per contract (payoff − cost at the frozen touch prices) < the frozen fee per contract. Both packages are scored as-if because a leg has no quote.
- One observation of n_eff = 1: a pass is not evidence, a miss is not a miss rate.

## `--score` (tested)
Today it prints `PENDING` for both series, after checking the frozen block's md5 against the md5 line in the `.out.txt` and against this note (the md5 line above). It reads the frozen JSON, never recomputes it, and checks `K:KXAAAGASM-26DEC31` / `K:KXAAAGASD-26DEC31` (gas) and `K:KXDIESELMON-26DEC31` / `K:KXDIESELD-26DEC31` (diesel) in `settle_values.json`. It scores: K-A and the 80% interval, PIT under market / B(Z) / B(T), median errors, mean Brier over the rungs (nested rungs are one bet), and the K-B realized returns. Code path checked with synthetic prints via `--selftest-print` (inside and outside the interval; output labelled SELFTEST, not saved, not a score). A copy of the `.out.txt` with one number altered failed the md5 check as designed.

## Looks, counted
- Printed in the freeze run: **104 cells** (21 quote cells, 10 market-fit percentiles, 20 benchmark percentiles, 42 rung gaps, 6 edge cells, 2 package cells, 2 tail censuses, 1 MINM bound). Cuts of the data: 1 window, 2 drift variants, 1 horizon, 2 series, 1 frame each, 1 fit rule, 1 lot rule; none tried after a print. All 104 are one bet seen 104 ways.
- Before the script's docstring: a dump of the latest frame for ten series (M, MAXM, MINM, DIESELMON, DIESELW, DIESELYE, MINY, MAXY, GASD, DIESELD), the M/MON rung quotes of the last 14 frames, the CSV source and gap listing, and one connector read `get_market KXAAAGASM-26DEC31-3.30` (rule: strictly greater than $3.30 on Dec 31 according to AAA; quote 0.98/0.99 with sizes 7,912 / 3,437 matched the ledger frame). No benchmark number had been seen.
- Runs: one development run (cutoff 11:45Z, age clock 12:10Z) printed the numbers before the freeze; the only change after it was the age-clock constant (12:10Z to 12:05Z). No rule changed after seeing a number. Then the freeze run and one identical re-run.

## Not verified / limits
- Newest synced frame is 11:31:16Z. The ledger lagged: at 12:02Z the data branch was at tick 446 (11:57:59Z) with no 12:01 frame in it. Cutoff is 11:45Z so the table is reproducible against later syncs. The age clock (12:05Z) is 2 min after the actual run (12:02:45Z), which overstates ages by about 2 min.
- Gas history has bracket mids of 1-2c width for 12-10..12-18 (±1c); the 12-18 print (S18) therefore moves gas drift T by about ±0.3c. 12-19 and 12-20 gas rows are AAA page figures, not ladder prints (kept; none dropped).
- The history is one falling regime (diesel fell on every 3-day window), so B(Z) has no up-move in its support and B(T) extrapolates the fall; neither is calibrated for a rebound.
- The AAA 12-31 print time (~15:00Z) and the settlement source were not checked beyond the one connector read of the rule text. No quoter identity, no depth beyond the touch.
