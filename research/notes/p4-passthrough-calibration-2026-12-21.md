# P4 pass-through calibration from public EIA history (2026-12-21)

Author: Quant P4 subagent. Paper only, read-only. No file under `data/ engine/ fund/ config/ scripts/ tests/ strategies/` or another
desk's files was touched. No connector tool was called. Scripts, transcribed data and raw results are in
`research/notes/p4-passthrough-calibration-2026-12-21/` (`cal.py` main, `extra.py`, `diag2.py`, `margin_tables.py`, `data/`, `results/`).
Reproduce: `cd` into that folder, `python3 cal.py gas|diesel; python3 extra.py gas|diesel; python3 diag2.py gas|diesel; python3 margin_tables.py gas|diesel`
(about 2 min each, fixed seed 20261221; I re-ran everything from the repo copy and the numbers are identical to my first run).

## 0. Verdict (read this first)

1. **Priors vs evidence.** On EIA 2019-2026 data the live gas speeds (k_up 0.10, k_down 0.05 per day) are about **2x too fast**; the fitted values
   are **k_up 0.051, k_down 0.022** (90% block-bootstrap 0.036-0.075 and 0.014-0.034; P(k_up>k_down) = 98%). Lag: **6 days (bootstrap 6-7)**
   from the change-on-change estimator; the live model's own level form cannot pin the lag (flat 0-4 days), so the prior of 5 is not contradicted.
   Diesel is **not** rockets-and-feathers in the forecast form: k_up 0.017 (0.008-0.036) < k_down 0.064 (0.047-0.111), unstable across years.
2. **Margin is the weak point, as the desk found.** Retail minus NYH spot (lag 6 d): gas median **0.92** (5-95%: 0.75-1.18), by-year medians
   0.85 to 1.10, 26-week rolling median 0.79-1.13; diesel median **1.29** (1.07-1.60), by-year 1.11 to 1.37. The weekly margin has autocorrelation 0.7 at
   1 week and 0.1 at 13 weeks, so it is a long-run level plus a transient that is itself caused by pass-through. **Both live priors were
   set on a transient high** (retail still above a wholesale that fell about 42% since the September peak): gas now 1.10 vs long-run 0.92, diesel now 1.61 vs 1.29.
3. **Out of sample (fit 2019-2023, test 2024-01 to 2026-12, 151 weekly origins, no look-ahead), RMSE vs random walk from the last print.**
   - **The live priors (lag 5, 0.10/0.05, margin = median of last 8 prints) do NOT beat the random walk at any horizon on gas** (ratio 1.18 / 1.12 / 1.06 / 1.09 / 1.10
     at 1 / 3 / 7 / 10 / 14 d; in the h = 1 case the loss is significant, DM t = -2.0).
   - Same form with the fitted speeds and an 8-week margin: ratio 1.00 / 1.00 / 0.99 / 1.01 / 1.02. **Null result: no skill vs random walk.**
   - Fitted speeds with a **fixed or long-window (26-52 week) margin**: ratio 0.86-0.90 at 7 d (gas 7.14c vs 7.94c RW, 90% CI of the ratio 0.82-0.97, DM t 2.1;
     diesel ratio 0.92-0.94, CI upper bound below 0.97, DM t about 3). This is a modest, regime-dependent gain (details in section 4) that comes from
     mean reversion of the retail-minus-wholesale spread toward a long-run level, not from a short-window "measured margin".
   - **1-day and 3-day horizons cannot be tested with weekly retail prints** (see 2.4): their numbers are the 7-day result rescaled and carry no independent evidence.
4. **Edge verdict.** A lead-lag edge from wholesale pass-through can exist only at multi-day horizons (the weekly W ladders and events whose settlement is
   at least several days after the live print). At 1 day the model's drift is 0.4-0.9 c/day, below the uncertainty it inherits from the margin (0.2-0.5 c/day), while the ladders
   see live AAA. Section 5.
5. **Margin vs the perp is not identified from EIA.** EIA's NYMEX series stops on 2024-04-05, so the margin above is vs NYH spot. The 4 overlapping days with the ledger
   perp show **RBOB perp - NYH conventional spot = +0.19 to +0.22**, ULSD perp - NYH ULSD spot = -0.04 to 0.00. If that holds, the long-run margin vs the perp is about **0.70 (gas)** and **1.43 (diesel)**,
   not the live 0.95 and 1.70. Low confidence: four days of basis (section 6).

## 1. Sources opened (all by WebFetch, session date 2026-12-20; the shell cannot reach eia.gov or fred.stlouisfed.org, proxy 403)

The fetch tool returns an LLM-written answer, not the raw page, and refuses to print a multi-thousand-row table in one answer. I therefore asked for
**one to three calendar years at a time** and **typed the returned rows into text files** (`data/`). That is a transcription chain; integrity checks are in 1.2.

| Series | URL (as opened) | Coverage used | Stored-copy date shown by the tool |
|---|---|---|---|
| EIA weekly US regular all-formulations retail gasoline, $/gal, Monday (EMM_EPMR_PTE_NUS_DPG) | https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W | 2019-01-07 to 2026-10-19 | 2026-10-26 |
| EIA weekly US No 2 diesel retail (on-highway, all types, EMD_EPD2D_PTE_NUS_DPG) | https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=emd_epd2d_pte_nus_dpg&f=w | 2019-01-07 to 2026-10-19 | 2026-10-27 |
| EIA retail gas + diesel, six latest weeks | https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm | 2026-11-09 to 2026-12-14 (10-26 and 11-02 are not on any page I opened: gaps) | current |
| EIA daily NYH conventional gasoline spot FOB, $/gal (EER_EPMRU_PF4_Y35NY_DPG) | https://www.eia.gov/dnav/pet/hist/eer_epmru_pf4_y35ny_dpgD.htm | 2019-01-07 to 2026-12-15 (1,985 daily prints) | current |
| EIA daily NYH ULSD spot, $/gal (EER_EPD2DXL0_PF4_Y35NY_DPG) | https://www.eia.gov/dnav/pet/hist/eer_epd2dxl0_pf4_y35ny_dpgD.htm | 2019-01-07 to 2026-12-15 (1,985 daily prints) | current |
| EIA weekly NYH gasoline and ULSD spot (week ending Friday = mean of the daily prints), integrity check only | https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=eer_epmru_pf4_y35ny_dpg&f=w ; https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EER_EPD2DXL0_PF4_Y35NY_DPG&f=W | 2023 and 2026 YTD | 2026-10-13 / 2026-10-26 |
| AAA fuel prices page (Yesterday/Week/Month/Year ago only) | https://gasprices.aaa.com/?region=US | 12/20/26 snapshot, section 6 | current |
| FRED GASREGW series page (read only to confirm the last 5 EIA weeks; **no FRED data used in any estimate**, because DATA_SOURCES.md says FRED terms forbid scraping/AI use) | https://fred.stlouisfed.org/series/GASREGW/ | 2026-11-16 to 2026-12-14 | 2026-12-20 |

**Not obtained.** (a) NYMEX RBOB / HO futures: EIA's futures pages say prices after 2024-04-05 are not available, so the benchmark is NYH spot for the whole sample.
(b) Gulf Coast spot (DGASUSGULF): not fetched. (c) A daily AAA history: not public on any page I could open. (d) FRED CSV downloads: the fetch of the CSV/TXT endpoints
was refused, and the fund's data policy excludes FRED anyway. (e) Anything before 2019: the fetch tool needs one answer per few years and I stopped at 2019-01 to bound the
transcription (so covid 2020, Russia 2022 and the 2026 spring spike are all in).

### 1.2 Transcription integrity checks
- My typed daily NYH gas file reproduces EIA's separately fetched **weekly** NYH gas series (mean of Mon-Fri prints) for 92 weeks (all of 2023 and 2026 to 10-02):
  mean abs difference 0.00027 $/gal, max 0.0005 (3-decimal rounding), **0 weeks above 0.0016**. ULSD: 94 weeks, mean 0.00025, max 0.0005, 0 above 0.0016.
  So 2023 and 2026 daily wholesale are verified against a second EIA page; **2019-2022 and 2024-2025 daily wholesale and all retail rows are not independently checked**
  (spot checks I could make: the last six retail weeks match FRED's page; I recognise 2022-06-13 gas 5.006 and 2020-04-27 gas 1.773 as EIA's published values).
- The 2026 values postdate my training; I rely on the tool's page content.
- Series structure to know: NYH conventional spot has grade/RVP steps that retail does not follow (e.g. +21c on 2026-01-02, -25c on 2026-02-13). They are in the data untouched.
- Counts: retail 413 weekly prints per product (2 missing weeks), 407 usable 7-day-ahead origins (first 2019-02-04, last 2026-12-07).

## 2. Method (exact)

### 2.1 Model form tested (the live form)
Daily recursion on calendar days, wholesale `W` forward-filled over weekends and holidays:
`A[s] = A[s-1] + k * (W[s-L] + m - A[s-1])`, with `k = k_up` if the target `W[s-L] + m` is above `A[s-1]` and `k_down` otherwise.
For a forecast from origin `t` (a Monday, retail print `A[t]` known): wholesale **only up to day t-1** (Friday's close) is allowed; any `W[s-L]` after t-1 is replaced by `W[t-1]`
(the live bot's `rbob_at` does the same: "latest level for any time after the data"). Diesel also tested in the live EMA form (target = EMA of wholesale with time constant tau, tau grid 1,2,3,4,6,8,10,14 d).

### 2.2 Estimation (strict time split, pre-declared before any test number was computed)
- **Fit set**: origins whose 7-day target date is on or before 2023-12-31: 255 origins, 2019-02-04 to 2023-12-25. **Test set**: origins from 2024-01-01 to 2026-12-07 (targets to 2026-12-14): 151 origins. No test target is inside the fit window.
- Parameters (L integer 0..21, k_up, k_down, m) minimise the squared 7-day-ahead error, restarting every origin from the observed Monday print (what the live bot does with its last settled print). Nelder-Mead, 3 starts per L.
- **Lag cross-check that does not depend on the level form**: correlation of the 7-day retail change (t to t+7) with the 7-day wholesale change ending at t+7-L, L = 0..14, on all 407 origins; "calm" = weeks where |wholesale 7-day change| < 20c at both ends (305 weeks), "shock" = the other 102. Bootstrap (block 8 weeks, 300 reps) of the argmax lag.
- Uncertainty: block bootstrap (blocks of 8 consecutive weeks, 120 reps on the fit window, 100 on the full sample) refitting everything including L.
- Margin statistics: `m_t = retail(Monday t) - wholesale(t-L)` at L = 5 and 6, rolling 8 and 26-week medians, by year, by season, fit vs test.
- Out-of-sample forecasts at h = 1, 3, 7, 10, 14 days from each Monday origin; RMSE in $/gal against the random walk `A[t+h] = A[t]`; Diebold-Mariano t on squared-error differences (Newey-West, lag 2; positive = model better); 90% interval of the RMSE ratio from a 6-week block bootstrap (1,000 reps).
- Also run: walk-forward with annual refits (fit through Dec 31 of year y-1, test year y, for 2022..2026; pooled).

### 2.3 Forecasters compared (all of them, nothing dropped)
`RW`; `MOM` (A[t] + (h/7)(A[t]-A[t-7])); `LIVE_PRIOR` (L 5, 0.10/0.05, margin = median of the last 8 Monday margins incl. the origin, known at t);
`FIT_fixed` (L, k_up, k_down, m all fitted on the fit window); `FIT_adaptive8` (fitted speeds, 8-week median margin); `FIT_m26`, `FIT_m52` (fitted speeds, 26 / 52-week median margin);
variant #8 `SYM_fixed` (one k fitted on the fit window, fixed m; run after seeing the others, so treat it as post hoc); diesel only: `EMA_fit_fixed`, `EMA_fit_adaptive`, `LIVE_DIESEL_FORM` (tau 6, 0.08/0.04, 8-week margin).
That is 7 candidates against RW on gas and 10 on diesel, each at 5 horizons (horizons are nearly the same test, see 2.4). With a Bonferroni-style bar over 7 candidates a one-sided t of about 2.6 is needed; **only the diesel fixed-margin variants (t 2.2-3.2) clear it; gas FIT_fixed (t 2.1) does not.**

### 2.4 What the data can and cannot say about 1, 3 and 10 days (important)
The only public retail histories are **weekly** (EIA Monday). The AAA daily history is not public. For h = 7 and 14 the target is an observed print. For h = 1 and 3 the target is the linear
interpolation between this Monday and next Monday; for h = 10 between Mon+7 and Mon+14. A smooth model path against a linear-interpolated target gives, mechanically, almost the same ratio at 1, 3 and 7
days (gas FIT_fixed 0.899, 0.899, 0.899; diesel 0.915, 0.917, 0.920). **Those three numbers are one observation, not three.** The same applies to the lag: weekly prints plus daily wholesale leave lags of 1-3 days indistinguishable (Fri/Sat/Sun carry the same price).

## 3. Results: lag, speeds, margin

### 3.1 Lag (days)
Correlation of the retail 7-day change with the wholesale 7-day change ending t+7-L (all 407 weeks):

| L | 0 | 1-3 | 4 | 5 | **6** | 7 | 8-10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Gas, all | 0.38 | 0.52 | 0.55 | 0.60 | **0.67** | 0.63 | 0.54 | 0.50 | 0.42 | 0.34 | 0.24 |
| Gas, calm weeks | 0.37 | 0.42 | 0.44 | 0.50 | 0.55 | **0.60** | 0.49 | 0.46 | 0.35 | 0.35 | 0.31 |
| Gas, shock weeks | 0.40 | 0.57 | 0.62 | 0.67 | **0.75** | 0.66 | 0.57 | 0.54 | 0.48 | 0.34 | 0.19 |
| Diesel, all | 0.45 | 0.60 | 0.61 | **0.62** | 0.60 | 0.55 | 0.42 | 0.37 | 0.30 | 0.21 | 0.19 |
| Diesel, calm | 0.43 | 0.47 | 0.48 | 0.45 | **0.53** | 0.51 | 0.36 | 0.30 | 0.19 | 0.21 | 0.27 |

Bootstrap argmax: gas all 6 (264 of 300) or 7 (36); gas calm 7 (245), 6 (50), 5 (4); **diesel all: 5 (117), 4 (65), 1 (51), 6 (51), 7 (16): wide; diesel calm 6 (125), 7 (88), then 0-5.**
**Best lag: gas 6 days (6-7), diesel 5-6 (4-7, poorly pinned).** The live prior of 5 is within the noise; moving to 6 is supported, not demanded.
The level (partial-adjustment) form does not locate the lag: capped fit-window 7-day RMSE by L (gas, cents): L 0-4 = 6.00 (identical, because wholesale after Friday is unknown),
5 6.02, 6 6.06, 7 6.16, 8 6.31, 10 6.71, 12 6.85 (RW 6.91). With the look-ahead (descriptive only) uncapped fit it prefers L = 0 because retail moves in the same week as a wholesale shock
(rocket weeks): shock weeks fit k_up 0.126 and L 0-1, calm weeks k_up 0.04. So **effective lag is state dependent: about a week in normal conditions, shorter in shocks.**

### 3.2 Speeds (per day) and rockets-and-feathers
| Gas | L | k_up | k_down | m (vs NYH spot) | 7-d RMSE in sample | RW |
|---|---|---|---|---|---|---|
| Fit window 2019-2023 | 0-4 (flat) | 0.054 | 0.023 | 0.882 | 6.00c | 6.91c |
| Fit window, bootstrap 5/50/95% | 0 / 0 / 4 | 0.033 / 0.052 / 0.069 | 0.013 / 0.023 / 0.032 | 0.848 / 0.885 / 0.927 | | |
| Full sample 2019-2026 (n 407) | 4 | **0.051** | **0.022** | **0.906** | 6.42c | 7.30c |
| Full sample, bootstrap 5/50/95% | 0 / 0 / 4 | 0.036 / 0.053 / 0.075 | 0.014 / 0.023 / 0.034 | 0.864 / 0.906 / 0.958 | | |
| Symmetric (one k), fit window | | 0.034 | 0.034 | 0.918 | 6.08c | |
| Prior in live bot | 5 | 0.10 | 0.05 | 0.95 (vs perp) | | |

Half-lives: k_up 0.051 is 13 days, k_down 0.022 is 31 days (prior: 6.6 and 13.5 days). P(k_up > k_down) over 120 bootstrap refits = 98%, difference median 2.9 pp/day (5-95%: 0.4-5.4).
But the asymmetry buys little (RMSE 6.00 vs 6.08c symmetric) and **is not stable by year**: per-year fits (gas): 2019 0.068/0.054, 2020 0.002/0.048, 2021 0.045/0.013, 2022 0.076/0.030, 2023 0.041/0.032, **2024 0.031/0.044, 2025 0.006/0.038, 2026 0.048/0.063**. Rockets and feathers hold in 2019-2023, not in 2024-2026.
Walk-forward refits (fit through each prior year-end) are stable: k_up 0.048-0.054, k_down 0.016-0.023, m 0.88-0.90.

| Diesel (NYH ULSD) | L | k_up | k_down | m | 7-d RMSE | RW |
|---|---|---|---|---|---|---|
| Fit window | 0-4 (flat) | 0.0097 | 0.0628 | 1.446 | 7.69c | 8.44c |
| Fit window, bootstrap 5/50/95% | 0 / 4 / 5 | 0.004 / 0.012 / 0.023 | 0.029 / 0.050 / 0.091 | 1.27 / 1.40 / 1.52 | | |
| Full sample | 4 | **0.017** | **0.064** | **1.40** | 9.53c | 10.47c |
| Full sample bootstrap 5/50/95% | 0 / 4 / 5 | 0.008 / 0.017 / 0.036 | 0.047 / 0.064 / 0.111 | 1.34 / 1.40 / 1.45 | | |
| Symmetric, fit window | | 0.021 | 0.021 | 1.286 | 7.85c | |
| EMA form, fit window | tau 1 (grid min) | 0.0097 | 0.064 | 1.445 | 7.69c | |
| Prior in live bot | EMA tau 6 | 0.08 | 0.04 | 1.70 (vs perp) | | |

P(k_up > k_down) = 1% (bootstrap). The EMA time constant is not identified (RMSE 7.69-8.40c across tau 1-14). Per-year diesel fits swing wildly (2024: L 12, k_up 0.95). Treat diesel speeds as unidentified beyond "about 0.02-0.06 per day and not faster up than down".

### 3.3 Margin over lagged wholesale, and how stable it is
Retail Monday minus NYH spot 6 days earlier ($/gal; q25-q75 in brackets):

| | Gas | Diesel |
|---|---|---|
| All 407 weeks: median (5%-95%) | **0.924** (0.754-1.182) | **1.292** (1.07-1.60) |
| Fit 2019-2023 / Test 2024-2026 median | 0.893 / 1.003 | 1.227 / 1.346 |
| By year 2019 / 20 / 21 / 22 / 23 / 24 / 25 / 26 | 0.85 / 0.94 / 0.89 / 0.87 / 0.91 / 0.97 / **1.10** / 0.91 | 1.11 / 1.23 / 1.22 / 1.31 / 1.36 / 1.34 / 1.34 / 1.37 |
| Interquartile range, whole sample | 0.17 | 0.21 |
| Season medians DJF / MAM / JJA / SON | 0.865 / 0.930 / 0.929 / 0.955 | 1.24 / 1.35 / 1.30 / 1.28 |
| Rolling 26-wk median: min / max / last | 0.786 / 1.133 / 0.948 | 1.095 / 1.503 / 1.420 |
| Rolling 8-wk median: min / max / last | 0.76 / 1.29 / 1.27 | 1.02 / 1.56 / 1.53 |
| Week-to-week change, s.d. | 0.10 | 0.17 |
| Autocorrelation at 1 / 13 weeks | 0.72 / 0.14 | 0.58 / 0.06 |
| Last 6 weeks (11-09 to 12-14) | 1.27, 1.39, 1.31, 1.27, 1.12, 1.10 | 1.30, 1.73, 1.60, 1.68, 1.46, 1.61 |
| Regression of margin on the wholesale level (margin at 1-day lag, the fit's L*) | slope -0.075 per $ (corr -0.31) | slope -0.005 (corr -0.02) |

Reading: gas margin is a level near 0.90-0.95 with a +/-0.10 year-to-year wander (2025 sat 20c above 2019) and +/-0.1-0.2 transients lasting a few weeks; there is a mild winter (DJF) low.
**The weekly margin is dominated by the pass-through transient itself**: after a wholesale fall retail is above the long-run margin until it catches up (the six weeks above), after a spike it is below (2022 minimum 0.37).
Diesel margin is higher, more volatile in shocks (2022 weekly s.d. 0.38) and has been about 1.34-1.37 since 2023.
Consequence for the model: **a margin measured from recent prints is a mix of level and transient, so a short window removes exactly the signal the model is meant to trade.**

## 4. Out-of-sample forecast error (test: 151 weekly origins 2024-01-01 to 2026-12-07)

RMSE in cents per gallon, ratio = model RMSE / random-walk RMSE (below 1.00 = beats RW), DM t (positive = better), [90% bootstrap interval of the ratio].
**h = 1, 3, 10 are interpolation proxies (2.4); h = 7 and 14 are exact.**

### 4.1 Gasoline
| Forecaster | h1 (proxy) | h3 (proxy) | **h7** | h10 (proxy) | **h14** |
|---|---|---|---|---|---|
| RW RMSE (c) | 1.13 | 3.40 | **7.94** | 10.13 | 13.79 |
| MOM | 0.97 | 0.97 | 0.97 (t 0.2) | 1.05 | 1.11 |
| **LIVE_PRIOR** (L5, 0.10/0.05, 8-wk margin) | **1.18** (t -2.0) | 1.12 (t -1.3) | **1.06** (t -0.7) [0.92, 1.23] | 1.09 | 1.10 |
| FIT_adaptive8 (fitted speeds, 8-wk margin) | 1.00 | 1.00 | **0.99** (t 0.3) [0.93, 1.05] | 1.01 | 1.02 |
| FIT_fixed (m 0.882 from fit window) | 0.90 (t 1.9) | 0.90 (t 2.0) | **0.90 (t 2.1)** [0.82, 0.97] | 0.92 (t 1.7) | 0.94 (t 1.4) |
| FIT_m26wk | 0.88 (t 1.4) | 0.87 (t 1.5) | **0.86 (t 1.7)** [0.80, 0.99] | 0.87 | 0.89 |
| FIT_m52wk | 0.89 | 0.88 | **0.87 (t 1.6)** [0.79, 1.00] | 0.88 | 0.90 |
| SYM_fixed (post hoc) | 0.91 | 0.91 | **0.91 (t 1.9)** [0.82, 0.99] | 0.93 | 0.95 |

Walk-forward with annual refits, 2022-2026 pooled (n 255): FIT_fixed 0.90 / 0.90 / 0.90 / 0.92 / 0.94 (h 1,3,7,10,14), FIT_adaptive8 0.96 / 0.95 / 0.95 / 0.96 / 0.98 (t at h7 1.8), LIVE_PRIOR 1.16 / 1.08 / 1.02 / 1.05 / 1.05.
In sample on the fit window FIT_fixed is 0.87 at h7 (t 3.1) and LIVE_PRIOR 0.96 (t 0.65).

**Does the model beat the random walk out of sample, gas?** Live priors: no, at every horizon (worse at 1 day, significantly). Fitted speeds with the live-style short-window margin: no (tie).
Fitted speeds with a fixed or 26-52 week margin: yes by about 10-14% in RMSE at 3-10 days, borderline significant (t 1.4-2.1, below the multiple-testing bar), and not uniform:

| 7-day RMSE, FIT_fixed vs RW (cents) | n | model | RW |
|---|---|---|---|
| 2024 | 53 | 3.65 | 3.98 |
| 2025 | 52 | **4.32** | **3.73** (worse; margin 1.10 vs the fixed 0.88) |
| 2026 Jan-Feb | 8 | 3.92 | 3.77 |
| 2026 Mar-Jun (shock, wholesale +$1.2) | 18 | 15.81 | 17.88 |
| 2026 Jul-Dec | 20 | 8.33 | 10.19 |
| Test first half (to 2025-06) / second half | 75 / 76 | ratio 1.04 / 0.88 | |

So the gain sits in the 2026 shock and fall (when retail lagged wholesale by weeks) and is **lost in 2025 when the margin level shifted 20c**. The 26/52-week margin variants do better in 2025 (52-wk 3.74 vs RW 3.73) but not in Jan-Feb 2026 (8.3 vs 3.8).
Predicted-vs-realised 7-day change on the test set (FIT_fixed): predicted s.d. 3.4c vs realised s.d. 7.9c, correlation 0.49, regression slope 1.15, sign hit rate 63%, |predicted| above 2c in 55% of weeks and above 4c in 27%.
At 1 day (proxy): predicted s.d. 0.54c, mean |.| 0.44c, never above 2c.

### 4.2 Diesel
| Forecaster | h1 (proxy) | h3 (proxy) | **h7** | h10 (proxy) | **h14** |
|---|---|---|---|---|---|
| RW RMSE (c) | 1.89 | 5.67 | **13.23** | 16.32 | 22.18 |
| MOM | 1.07 | 1.07 | 1.07 (t -0.8) | 1.16 | 1.20 |
| LIVE_DIESEL_FORM (EMA tau 6, 0.08/0.04, 8-wk margin) | 0.97 (t 1.0) | 0.97 | **0.97 (t 1.2)** [0.93, 1.01] | 0.97 | 0.97 |
| LIVE_PRIOR gas-form (L5, 0.10/0.05, 8-wk margin) | 0.94 | 0.92 (t 1.7) | 0.92 (t 1.9) [0.84, 0.99] | 0.92 | 0.93 |
| FIT_adaptive8 | 0.99 | 0.99 | **0.98 (t 0.7)** | 0.99 | 1.00 |
| FIT_fixed (0.010/0.063, m 1.446) | 0.92 (t 2.9) | 0.92 (t 3.0) | **0.92 (t 3.1)** [0.84, 0.96] | 0.92 (t 2.6) | 0.93 (t 2.2) |
| FIT_m26wk | 0.93 | 0.93 | **0.93 (t 2.3)** [0.83, 0.98] | 0.94 | 0.95 |
| FIT_m52wk | 0.92 | 0.92 | **0.92 (t 2.6)** [0.79, 0.97] | 0.92 | 0.93 |
| SYM_fixed (k 0.021, m 1.286; post hoc) | 0.93 (t 3.2) | 0.93 | **0.94 (t 3.2)** [0.87, 0.97] | 0.94 | 0.94 (t 2.5) |

Walk-forward 2022-2026 pooled: FIT_fixed 0.93 / 0.93 / 0.93 / 0.94 / 0.95; FIT_adaptive8 0.96 ... 0.98; the gas-form LIVE_PRIOR 1.16 / 1.10 / 1.05 / 1.07 / 1.06 (so its 0.92 on 2024-26 is not robust: in-sample 2019-2023 it is 1.21 at h7).
7-day subperiods FIT_fixed vs RW (cents): 2024 4.97 vs 5.04; 2025 5.35 vs 5.50; Jan-Feb 2026 5.74 vs 6.65; Mar-Jun 2026 26.07 vs 28.06; Jul-Dec 2026 18.80 vs 21.18 (better in all five).
Test first / second half 0.98 / 0.92.
**Does the diesel model beat RW out of sample?** With a fixed (or symmetric fixed) margin, yes by 6-8% at 7-14 days, t about 3 (clears the multiplicity bar) and in every sub-period; with the live-style 8-week margin, no (0.98, t 0.7). The gain is small in dollars (about 1 cent at 7 days when RW is 13c), and the parameters are poorly identified.

### 4.3 What these results mean for the existing bots
- The existing bots' speeds (2x too fast on gas) and their short margin window together lose to a random walk out of sample. This is a model problem independent of the plumbing bugs in `p4-live-bot-audit-2026-12-21.md`.
- The signal that exists is "retail-minus-wholesale spread mean-reverts toward its long-run level at about 2-5% of the gap per day". It needs a margin estimate that is not contaminated by the current gap (long window or an external prior), which the live margin routine (median of up to the last 20 daily prints, prior weight 3) does not provide.

## 5. Lead-lag edge: what it could and could not be at 1 vs 7 days (relative to the AAA ladders, which see live AAA)

Costs (engine/fees.py, read only): taker fee `ceil(0.07 C p (1-p))` = 1.75c per contract at p = 0.5, and per the other P4 note maker orders on the AAA D/W series pay no fee (quoted: 0.0175 maker rate applies only where the series flags it), plus half a spread of 0.5-1c.

**1 day.** (a) The ladder is re-anchored every day to the live AAA print, so a "stale last print" edge is not available; only the *drift* can differ. (b) Model drift is 0.4-0.9 c/day on the test set
(mean |.| 0.44c), and the only clean ladder observation in the ledger (D-20 3.3425 to D-21 3.3380) already prices -0.45 c/day; the eligibility note found anchor-minus-later-ladder shifts of 0.1-0.3c, never 2c.
(c) Our uncertainty on that drift is `k * (margin error)` = 0.02-0.05 x 0.10 = **0.2-0.5 c/day** from the margin alone. A near-the-money daily rung (s.d. of a 1-day AAA move about 1.1c in the interpolated series, probably an understatement of true daily noise and so an overstatement of this sensitivity) changes by about 0.36 probability per cent of centre shift,
so 0.3c of centre error is about 11c of probability, against a break-even of roughly 0.07c (2.5c fee plus half-spread) to be sure of the sign. **We cannot know the drift to 0.07c, so a 1-day edge is not demonstrable and any trade at that horizon is a bet on the margin estimate.** This agrees with 4.1: the 1-day RMSE gain is the 7-day result rescaled, and untestable here.
**7 days and beyond.** Predicted 7-day moves have s.d. 3-4c (gas) against a realised s.d. of 7.9c, up to 4-6c when retail is far from wholesale (today: -4.9c over 7 days at the fitted gas parameters, see 6), versus a margin-driven uncertainty of about 1-3c (0.1 x k x 7 days).
Signal-to-noise is about one, the OOS gain is 10-14% of RMSE, and it needs the ladder to be anchored to the live print rather than to the print plus drift. That is where an edge could live: weekly (W) ladders and events settling at least about 5 days after the live print (and the monthly M ladder).
It is also exactly where margin error and basis error dominate, and where **the market's own centre, not the random walk, is the benchmark: this note cannot say whether the ladders already price the drift** (no ladder history long enough in the ledger).

## 6. Recommended parameters, with honest uncertainty

Evidence-based values (EIA NYH-spot basis) and what the bot should do with them. "vs perp" values add the **unverified** basis.

| Parameter | Live now | Recommend | 90% range | Confidence / note |
|---|---|---|---|---|
| Gas lag_days | 5 | **6** | 5-7 | medium; 5 is acceptable; shorter in shocks |
| Gas k_up | 0.10 | **0.05** | 0.036-0.075 | medium-high (stable in walk-forward) |
| Gas k_down | 0.05 | **0.022** | 0.014-0.034 | medium (stable in walk-forward; asymmetry failed 2024-26) |
| Gas margin vs NYH spot | n/a | 0.91 (0.88 fit window) | 0.86-0.96 statistical; 0.80-1.10 year to year | the level is stable only to about +/-0.10 |
| Gas margin_prior vs perp | 0.95 | **0.70-0.75** | 0.60-0.95 | **low**: needs basis +0.19 to +0.22 (4 days only) |
| Gas prior_w / margin window | 3 / last 20 prints | **prior_w >= 20 (about 26 weeks of prints), or window >= 26 weeks** | | OOS: 8-wk 0.99, 26-wk 0.86, fixed 0.90 (h7 ratio) |
| Diesel lag | EMA tau 6 | lag 5-6 days (the EMA time constant is unidentified) | 4-7 | low |
| Diesel k_up / k_down | 0.08 / 0.04 | **symmetric 0.02-0.03** | 0.01-0.06 | low; fitted asymmetry is reversed and year-unstable; symmetric 0.021 OOS 0.94 |
| Diesel margin vs NYH ULSD | n/a | 1.30 (1.29 median; 1.35 since 2023) | 1.20-1.45 | medium |
| Diesel margin_prior vs perp | 1.70 | **1.30-1.45** | 1.2-1.6 | **low**: perp - ULSD spot is -0.04 to 0.00 on 4 days |
| Max drift to trust | | cap model drift at about 0.1 x gap per week | | in 2025 a 20c margin shift swamped the drift |

Why the priors were off: the desk set them when AAA gas was 3.34 and RBOB perp (lag 5) about 2.34 (margin 1.00) and diesel at 5.0-5.1 against 3.35 (1.65-1.70). Both sit just after the biggest wholesale fall in the sample (EIA, September peak to 12-15 or 12-14: NYH gas 3.686 to 2.12 = -42%, NYH ULSD 5.365 to 3.163 = -41%; retail gas 4.478 to 3.393 = -24%, retail diesel 6.529 to 5.015 = -23%), when retail had caught up with only part of it. In the same four ledger days the perp sat 0.19-0.22 above NYH gas spot, so margin vs perp now is roughly 1.10 - 0.20 = 0.90-1.00 (consistent with the desk's 1.00), against a long-run 0.92 - 0.20 = 0.70-0.75.

Current model state at the last EIA origin (2026-12-14, full-sample fit, gas): retail 3.393, wholesale 2.12-2.145, target = 2.145 + 0.906 = 3.051, gap -34c; the model path is 3.385 (1d), 3.371 (3d), 3.344 (7d), 3.325 (10d), 3.302 (14d), i.e. -4.9c over 7 days.
AAA printed 3.3424 on 12/20 (page above), -5.1c from EIA's 12/14 value (AAA and EIA differ by about +/-2c; one data point, not evidence of skill). Diesel: EIA 5.015 on 12/14, model path 4.872 at 7d (-14c); AAA diesel printed **5.0557** on 12/20, +4c above EIA's 12/14 value although EIA diesel was falling 27c a week, and AAA's "week ago" figure (12/13) was 5.2756, close to EIA's value a week earlier (12/07: 5.286) and about 22c above EIA's interpolated 12/13 level (about 5.05). One snapshot suggests **AAA diesel may trail the EIA survey by about a week in this fall, or measure something different**; if so, parameters fitted on EIA are too fast for AAA. I could not test this (no AAA history).

## 7. Recommended kill criteria (pre-declare before any more tuning)

For the pass-through bots (P4-03 gas, P4-05 diesel, or any replacement). "First N prints" counts AAA prints the bot inferred.
1. **Forecast skill gate, per bot, evaluated after 60 inferred AAA prints (about 9 weeks of daily prints) and at every 20 after**: compute the bot's own 7-day-ahead forecast RMSE vs the random walk from the last print. **Retire (or freeze the margin-based trades) if ratio >= 1.00**, and require ratio <= 0.95 before any size above the minimum. Pre-registered expectation from this note: gas 0.86-0.99, diesel 0.92-0.98; a ratio persistently above 1.05 reproduces what the priors did out of sample.
2. **Margin gate**: stop trading if the learned margin vs the perp leaves **0.55-1.10 (gas)** or **1.15-1.75 (diesel)** or moves by more than 0.15 in 10 days (the weekly s.d. is 0.10-0.17, so moves in this band are noise); and block any trade where |model centre - ladder centre| is less than 2x the margin-induced drift error (k x 0.10 x days to settle, 1-3c at 7 days). In particular never trade a 1-day D ladder on pass-through drift alone.
3. **Basis gate (until 60 days of perp history exist)**: the margin prior cannot be taken from EIA. Re-estimate the perp-minus-NYH-spot basis weekly from the ledger (needs `data/cache/perp_candles.json` plus EIA daily spot) and halt if |basis| moves more than 0.10 in a week or the sign of the model drift flips when the basis changes by +/-0.10.
4. **Realised edge** (existing pre-declaration): after 40 settled trades realised edge at fill below +1c per contract, or net P&L below zero after 21 days, retire. After 20 trades with realised edge below zero and no improvement in the skill gate, pause.
5. **Regime check**: if AAA diesel's lag to EIA turns out to be about a week (section 6), halve k_up and k_down for diesel and re-run this note's script on the first 60 AAA prints from the ledger (`settled.json`) in place of EIA retail.
6. Drift cap: no position whose thesis exceeds about 4c of pass-through drift over 7 days without the weekly check above passing.

## 8. What could not be verified, and caveats
- **The data are transcribed from a summarising fetch tool**, not downloaded files. 2023 and 2026 daily wholesale verified against EIA weekly pages (0 mismatches over 186 weeks); the rest and all retail rows are unverified. A transcription error in a few rows would not change the aggregates, but I cannot rule it out. Please re-run with raw EIA XLS/CSV from a machine that can reach eia.gov (the script takes the same `Mon..Fri` and weekly formats).
- **2026 values** postdate my training and are accepted as shown by the pages. The March 2026 spike (+$1.2 in NYH gasoline in 6 weeks) is the largest observation in the test set and drives the gains in 4.1 and 4.2.
- **EIA, not AAA, retail, weekly, not daily.** Horizons 1, 3, 10 are interpolation proxies; the daily-resolution lag, the AAA-vs-EIA offset and AAA diesel's apparent lag cannot be measured without AAA history. FRED GASREGW/GASREGCOVW and DGASNYH/DGASUSGULF were not opened as data (policy and the 403s); Gulf Coast spot and any pre-2019 history are not used.
- **Wholesale is NYH conventional spot, not NYMEX RBOB/HO** (EIA futures end 2024-04-05). Spot has RVP/grade steps that futures do not; margins and the basis to the perps are therefore only roughly transferable, and the perp-spot basis rests on four overlapping days (2026-12-10, 11, 14, 15: +0.195, +0.198, +0.193, +0.216 gas; +0.001, -0.020, -0.044, -0.026 diesel).
- **Multiple testing**: 7 gas / 10 diesel forecasters, one post-hoc (SYM). Gas FIT_fixed's t of 2.1 does not clear the correction; diesel's t of 2.2-3.2 does. Parameters were fitted once on the fit window; the test set was not used to choose anything except the post-hoc SYM variant.
- Margin and wholesale are correlated with the time period (2020 covid and 2022-26 spikes); with only 7.9 years the year-level margin drift (2019 0.85, 2025 1.10) cannot be separated from structural change (taxes, ethanol, RVP seasonality).
- The ladders' own pricing of the drift was not tested; the only statement is the single D-20 to D-21 observation from `p4-ladder-anchor-eligibility-2026-12-21.md`.
- The live gas bot is currently blind (regex bug) per `p4-live-bot-audit-2026-12-21.md`; none of this note's evidence depends on that, but any recalibration of P4-03 should wait for that fix.

## 9. Files
- `research/notes/p4-passthrough-calibration-2026-12-21/cal.py`: loader, integrity check, estimation, OOS, walk-forward, per-year fits, bootstraps. `extra.py`: lag by regime, asymmetry bootstrap, last-origin path. `diag2.py`: predicted-vs-realised diagnostics. `margin_tables.py`: margin tables and the SYM variant. `show.py`: prints `results/out_*.json`.
- `.../data/`: `nyh_gas_spot_daily.txt`, `nyh_ulsd_spot_daily.txt` (Mon..Fri rows, `-` = no print), `retail_gas_weekly.txt`, `retail_diesel_weekly.txt`, `chk_*_weekly.txt` (integrity check targets). `.../results/`: all raw outputs.
