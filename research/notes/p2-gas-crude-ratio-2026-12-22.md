# P2 natural gas against crude: HH perp vs WTI (and Brent) ratio, hourly (2026-12-22)

Desk P2 quant research. Read-only on the repo: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or another desk's files was touched, no Kalshi tool of any kind was called, nothing was committed. Every number below is printed by `research/notes/p2_gas_crude_ratio.py`; raw output is `research/notes/p2_gas_crude_ratio.out.txt` (run `python3 -I research/notes/p2_gas_crude_ratio.py`; it is deterministic, seeds fixed, about 10 s).

## 0. Verdict: NO EDGE (measured); slow reversion is UNPROVEN because the sample cannot see it

- **The ratio behaves like a random walk at every horizon the data can test.** Hourly AR(1) on the open-book series: b = -0.0056, t = -0.86, fitted half-life 123 h, stationary sd 764 bps; against 4,000 bootstrapped random walks on the same grid the empirical one-sided p is **0.76** and the finite-sample 5% critical t is -2.80. The sample covers 29 calendar days; the unit-root test has **power 0.78 for a true half-life of 24 h, 0.28 for 48 h, 0.19 for 72 h, 0.07 for 168 h**. So "no reversion" is only established for half-lives under about a day; a 3 to 7 day reversion can neither be seen nor excluded.
- **The cost hurdle is not the obstacle; the missing reversion is.** Round trip = 4 fills x 12 + HH spread 6.3 + WTI spread 2.5 = **56.7 bps** of per-leg notional (64.1 at p90 spreads), which is only 0.70 of one hourly sd of the ratio (81 bps). The ratio sits more than 1.5 hurdles from its trailing 7-day mean in **93% of hours** (a random walk does that), and when it does, the next 1, 4 and 24 hours **continue** the move (slopes +0.009, +0.028, +0.188, NW t 1.4, 1.7, 1.3; 41% of 24-h forward moves in the reverting direction).
- **The walk-forward replay made 0 trades in all three variants** (and 0 on HH vs Brent): the OU fit is "usable" (t <= -1.5) on only 22% of bars and never when |z| >= 2 (max |z| on usable bars 1.93). That is 0 episodes, so there is no P&L to report. A self-test shows the same code trades and profits on synthetic mean-reverting spreads (section 3.4), and on bootstrapped random walks it trades 1.3 times per path with 25% of paths at zero, so zero trades is neither bug nor evidence.
- **HH is the ratio.** 84% of the variance of the hourly ratio return comes from the HH leg and 32% from WTI (covariance term -15%); a regression of HH on WTI has R^2 = 0.022, so 98% of HH's hourly variance is its own. Hourly lead/lag HH to WTI shows nothing beyond lag 0 (rho 0.148) apart from one marginal lag (+3 h, rho 0.107, band +/-0.100, one of six off-zero lags).
- **No idea file written** (`research/ideas/SPREADMR-205.md` does not exist): the numbers do not support a hypothesis with a pre-declared "Wrong if". The only lead, a sub-hourly reversion in the 30-minute bars and 2-minute tape, rests on one session (section 1.4) and is listed as a re-test, not an idea.

## 1. Is log(HH/WTI) mean-reverting?

**Series.** s = ln(HH_px / WTI_px) of hourly candle closes (dollar-neutral: long $1 HH, short $1 WTI earns the change in s). Contract sizes WTI 0.01 and HH 0.1 (docs/PERPS_SPEC.md l.17-20), so HH_und = px/0.1 in $/MMBtu and WTI_und = px/0.01 in $/bbl; the energy-equivalent ratio ER = WTI/(HH x 5.8) satisfies ln ER = -s + constant (printed check: range 5.6e-16), so they are the same series. ER ranged 3.48 to 4.44 (first 3.98, last 4.39; last HH $3.214, WTI $81.80): there is no parity anchor near 1 in this window.

**Open-book hourly grid.** 472 joint HH+WTI bars, Mon 11-23 00:00 to Tue 12-22 00:00Z, 446 exactly-consecutive 1-hour steps, 25 closed-period steps removed from every regression: the nightly crude break (no candle labelled 23:00, 16 occurrences Mon-Thu), the weekend (Fri 20:00 or 22:00 to Mon 00:00, 4), Thanksgiving Thursday 20:00-00:00 (1) and **a Thursday 09:00-10:00 hole that hits all of HH, WTI and Brent on 4 of 4 Thursdays** (cause unknown; I did not look it up). Candle labels are period ENDS; the evidence in the file is that HH volume peaks 12x at the candle labelled 20:00 (19:30Z is the NYMEX 14:30 ET settle), consistent with end-labelling but not proof. The engine's 30-minute bars cover only 12-19 23:30 to 12-22 02:00; of 102 bars, 53 pass the clean test (both open flags 1, both spreads <= 50 bps; 46 HH / 49 WTI / 49 Brent closed-book bars excluded).

### 1.1 AR(1), OLS `ds = a + b s`, consecutive pairs only

| variant | n | b | t | phi | half-life h | stationary sd |
|---|---|---|---|---|---|---|
| all consecutive pairs (primary) | 446 | -0.00562 | -0.86 | 0.9944 | 123.0 | 764 bps |
| drop pairs starting at a reopen bar | 421 | -0.00502 | -0.74 | 0.9950 | 137.9 | 819 |
| drop 6-MAD steps | 440 | -0.00282 | -0.48 | 0.9972 | 245.0 | 961 |
| drop 11-24 and 11-25 (suspected NG expiry, section 6) | 402 | -0.00370 | -0.61 | 0.9963 | 186.8 | 851 |
| drop reopen pairs and 6-MAD steps | 415 | -0.00208 | -0.34 | 0.9979 | 333.4 | 1129 |

The stationary sd (764 to 1129 bps) is larger than the sample sd of s (588 bps): the fitted "mean" is not pinning anything. Under the null the mean of b is -0.0107 (downward bias), so the bias-corrected b is **+0.0051, i.e. no reversion**. HH vs Brent: b = -0.0026, t = -0.35, half-life 267 h.

**Small-sample caveat, stated plainly.** 29 days is 5.7 half-lives only if the fitted half-life were true; the unit-root test has little power (table below), so a non-rejection is not evidence of a unit root either.

| true half-life | 6 h | 12 h | 24 h | 48 h | 72 h | 123 h (fitted) | 168 h |
|---|---|---|---|---|---|---|---|
| power at 5% (600 OU paths) | 1.00 | 1.00 | 0.78 | 0.28 | 0.19 | 0.10 | 0.07 |

### 1.2 Stability by calendar week (null from the same number of bootstrapped pairs)

| week from | pairs | b | t | null 5% t | p | half-life h | s sd bps |
|---|---|---|---|---|---|---|---|
| 11-23 | 103 | -0.0569 | -1.64 | -2.92 | 0.46 | 11.8 | 278 |
| 11-30 | 107 | -0.0311 | -1.14 | -2.89 | 0.69 | 21.9 | 273 |
| 12-07 | 107 | +0.0070 | +0.63 | -2.89 | 0.99 | none | 611 |
| 12-14 | 107 | +0.0048 | +0.40 | -2.89 | 0.98 | none | 604 |
| 12-21 (Mon only) | 22 | -0.5389 | -2.75 | -3.00 | 0.08 | 0.9 | 61 |

The first two weeks lean toward reversion (not significant), the next two trend (the within-week sd of s doubles to about 600 bps), and Monday 12-21 alone shows fast reversion (22 pairs, p 0.08). The sign of the effect changes with the regime; with 5 looks there is a 23% chance that one block is below its own 5% line by luck.

### 1.3 Variance ratios and coarser sampling (stitched open-book series, k bars = k trading hours; null band from the same bootstrapped random walks)

| k h | VR | null 5% | null 50% | null 95% | |
|---|---|---|---|---|---|
| 2 | 0.883 | 0.875 | 0.945 | 1.014 | inside |
| 4 | 0.882 | 0.819 | 0.939 | 1.067 | inside |
| 8 | 0.950 | 0.724 | 0.925 | 1.138 | inside |
| 24 | 1.328 | 0.546 | 0.868 | 1.294 | **above** (momentum side) |
| 48 | 1.435 | 0.416 | 0.778 | 1.424 | **above** (marginal) |
| 72 | 1.416 | 0.307 | 0.707 | 1.532 | inside |
| 120 | 1.149 | 0.186 | 0.535 | 1.620 | inside |

The one place the ratio leaves the random-walk band is on the **trending** side at one and two days. The k-hour AR(1) slope of the k-hour change on the level is less negative than the random-walk mean at 2 to 8 hours and not distinguishable at 24 and 48 hours (observed vs null mean: 2 h -0.016 vs -0.022, 4 h -0.031 vs -0.044, 8 h -0.069 vs -0.086, 24 h -0.286 vs -0.244, 48 h -0.595 vs -0.450; null p 0.59, 0.59, 0.53, 0.35, 0.30), i.e. no reversion beyond what a random walk's bias produces. The plain t-statistics of those overlapping regressions are not meaningful and are not used.

### 1.4 Sub-hourly: the one lead, and why it is not an edge (yet)

- Engine 30-minute bars (n = 51 clean consecutive pairs, one session, Mon 12-21): b = -0.304, t = -3.14, half-life 1.0 h, bootstrap p = **0.030**, stationary sd **57 bps**, which equals the 57 bps hurdle. The hourly candles of the same two days give b = -0.539 (t -2.75, 22 pairs), so it is visible in both; it is not present in weeks 3-4 and not significant in weeks 1-2.
- The 2-minute tape (688 clean points, same single day): VR 0.866 / 0.795 / 0.734 / 0.609 at 10 / 30 / 60 / 120 minutes, against bootstrapped random-walk 5% bands 0.844 / 0.713 / 0.600 / 0.479: all inside.
- If it were real and stable, an entry at 2 stationary sd (114 bps) that exits at 0.3 sd would gross about 97 bps against 57 bps of cost. It is one session, among many looks in this note, against an hourly record that mostly does not show it. **Re-test** when the engine bars hold two clean weeks (about 2027-01-05): the same script reads the files as they are; the sections to watch are 1.1 (30-minute AR(1) with its null) and the tape variance ratios.

## 2. Cost hurdle and distance from the trailing 7-day mean

Spreads of each leg, bps of mid, open book only (flag 1, spread <= 50 bps):

| leg | engine bars n | median | p90 | tape n (2-min) | median | p90 |
|---|---|---|---|---|---|---|
| HH | 56 | 6.3 | 12.4 | 747 | 6.2 | 9.4 |
| WTI | 53 | 2.5 | 3.7 | 716 | 2.5 | 3.7 |
| Brent | 53 | 5.6 | 6.8 | 716 | 5.6 | 6.8 |

**Round-trip hurdle** (broker is taker-only at 12 bps per fill, four fills, plus each leg's full spread once), in bps of per-leg notional: **HH vs WTI 48 + 6.3 + 2.5 = 56.7** (64.1 at p90 spreads), HH vs Brent 59.9. It ignores depth: size is capped at 50% of the displayed level per fill (STRATEGY_GUIDE), and the spreads come from two days.

Deviation of s from its trailing 7 calendar days (window ending at t, at least 72 bars; 401 of 472 bars qualify): sd 619 bps, median |dev| 423, 90th percentile 1,140 bps. A random walk with 81 bps steps does this.

| threshold | hours | share |
|---|---|---|
| 1.0 x hurdle (57 bps) | 388 | 96.8% |
| 1.25 x (71) | 379 | 94.5% |
| 1.5 x (85) | 374 | 93.3% |
| 2 x (113) | 362 | 90.3% |
| 3 x (170) | 337 | 84.0% |
| 1.5 x p90 hurdle (96) | 367 | 91.5% |

The share is high because the ratio drifts; it says nothing about reversion. Does the deviation predict the forward change (slope -1 = full reversion; Newey-West lag h)?

| horizon h | n | slope | NW t | when dev > 1.5 x hurdle: mean reversion captured | share reverting |
|---|---|---|---|---|---|
| 1 h | 378 | +0.009 | 1.44 | -7.9 bps | 44% |
| 4 h | 358 | +0.028 | 1.66 | -20.8 | 44% |
| 24 h | 282 | +0.188 | 1.34 | -93.6 | 41% |
| 72 h | 222 | -0.228 | -1.81 | +153.6 (median +342) | 59% |

Negative "captured" = the ratio kept going. The 72-hour row is the only one in the reverting direction (t -1.8, overlapping, about 4 independent 3-day windows), consistent with a drifting 7-day mean lagging the series rather than a stable anchor.

## 3. Walk-forward replay (fit on the trailing window only, taker costs charged)

### 3.1 Rules (declared in the script before running)

Fit at every bar t on the last W bars including t (consecutive-hour pairs inside the window): OLS `ds = a + b s`, phi = 1 + b, mu = -a/b, sd = sqrt(rv/(1 - phi^2)), z = (s - mu)/sd, half-life ln 2 / -ln phi. Usable fit = the P2 bot's own tests: b < 0, 0 < phi < 1, t <= -1.5, 2 <= hl <= 120 h, |mu - window mean| <= 2 window sd. Entry: flat, usable, Z_IN <= |z| < 4, not the first bar after a closed period, not from Fri 16:00Z, 8 h cool-down after a non-profit exit; fill at the same bar's close (optimistic). Exit: take profit when the signed z is back within Z_OUT of the mean or through it; z stop at adverse |z| = 4 (or 5 in V3); time stop at 3 entry half-lives; flat from Fri 20:00Z. Cost 56.7 bps per trade (64.1 at p90 spreads). P&L in bps of per-leg notional from exact simple returns, no funding.

### 3.2 The three variants (all reported)

| variant | usable fits | trades | episodes | gross / net per trade |
|---|---|---|---|---|
| V1 W = 168, in 2.0, out 0.3, stop 4 | 94 of 422 bars (22.3%) | **0** | 0 | n/a |
| V2 W = 336, in 2.0, out 0.3, stop 4 | 119 of 422 (28.2%) | **0** | 0 | n/a |
| V3 W = 168, in 3.0, out 0.3, stop 5 | 94 of 422 (22.3%) | **0** | 0 | n/a |
| V1 on HH vs Brent (cost 59.9) | 69 of 422 | **0** | 0 | n/a |

**Independent episodes: zero.** There is no gross or net P&L to quote, and I do not turn zero into a statement about the future.

### 3.3 Why zero (diagnostic, not a fourth variant)

| W | b < 0 | usable (t <= -1.5 etc.) | bars with |z_fit| >= 2 | of those, removed by the t gate | max |z| on usable bars |
|---|---|---|---|---|---|
| 168 | 338 | 94 | 36 | 36 (all) | 1.93 |
| 336 | 419 | 119 | 2 | 2 (all) | 1.93 |

Usable fits have half-lives of 7 to 33 h, but they occur when the ratio has just come back to its mean (median |z| 0.63 at W = 168). Every bar with |z_fit| >= 2 had a statistically meaningless slope (z reaches 23.7 on some of them, because mu = -a/b explodes when b is near zero), so the bot's own gate correctly refuses them.

An **ungated** event study (trailing 168-bar static z, no OU fit, no trading rule): 50 of 400 hours have |z| >= 2, forming **4 episodes** (11-30 00:00 z -2.09, 12-10 13:00 z +2.07, 12-17 17:00 z -2.05, 12-21 00:00 z -2.24; the first and last are reopen bars). Reversion in the signalled direction, per episode: at 4 h mean -44.8 bps (1 of 4 positive), at 24 h mean -236 bps / median +3.9 (2 of 4), at 72 h one landing, -285. Four episodes, no support.

### 3.4 Controls

- **Self-test (3d):** the same replay on synthetic spreads that revert: true half-life 12 h gives 5.0 trades per path, gross +234.6, net +177.8 bps per trade (80% of trades net positive); half-life 48 h gives 2.6 trades, net +60.1 bps (58%). The replay code works.
- **Random-walk control (3b):** 250 bootstrapped (HH, WTI) paths per variant, keeping correlation and fat tails and removing any serial structure. V1: 1.3 trades per path (5-95%: 0-3), 63 of 250 paths with no trade, mean gross -25 bps, 5-95% of path means [-595, +464] bps, 36% of paths with positive net per trade. V2: 1.0 trades, 103 of 250 empty. V3: 0.1 trades, 227 of 250 empty. Zero observed trades is inside what a random walk produces.

## 4. Lead/lag and which leg drives the ratio

Cross-correlation of hourly log returns, corr(r_HH[t], r_WTI[t+k]); k > 0 means HH leads WTI. Band +/-1.96/sqrt(n) = about +/-0.10 (n 386-446). Spearman and a 6-MAD-clipped Pearson are in the output and agree.

| k | -3 | -2 | -1 | 0 | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|
| HH vs WTI (Pearson) | 0.005 | -0.051 | -0.007 | **0.148** | -0.075 | -0.041 | **0.107** |
| HH vs Brent | -0.006 | -0.028 | -0.002 | **0.135** | -0.073 | 0.005 | 0.058 |
| WTI vs Brent (reference) | 0.048 | -0.046 | 0.012 | 0.561 (Spearman 0.865) | 0.031 | 0.008 | -0.015 |

Only lag 0 is solid. The +3 h bar (HH leading WTI) is 0.107 against a 0.100 band; with six off-zero lags the chance of at least one false hit is about 26%, and the Brent version at +3 is 0.058. I treat it as noise.

**Variance decomposition** of the hourly ratio return d = r_HH - r_WTI (n 446): Var r_HH 5,468, Var r_WTI 2,059, Cov 496 (bps^2), Var d 6,535. HH leg **83.7%**, WTI leg **31.5%**, covariance **-15.2%**. r_HH on r_WTI: beta 0.241, **R^2 0.022**, so 97.8% of HH's variance is idiosyncratic (81.8% of Var d). At 4 trading hours: HH 75.0%, WTI 32.8%, covariance -7.7%. At 24 trading hours: HH 54.7%, WTI 30.2%, covariance +15.1% (the 24-hour return correlation is **-0.185**: gas and crude moved in opposite directions over the sample). Deviations from the 7-day mean: HH 42.2%, WTI 22.4%, covariance +35.4%. Jumps: the top 5 hourly |ds| steps carry 18.9% of the sum of squared steps, the top 10 carry 28.7%, the top 22 (5%) carry 41.7%; HH moved more than WTI in 8 of the top 10 and 18 of the top 22. Excess kurtosis 2.9 (ds), 3.65 (HH), 3.39 (WTI). The five largest ratio hours are 11-25 14:00 (-381 bps, HH -351 with WTI +30), 11-25 04:00 (+363, HH +363, WTI 0), 11-25 09:00 (-318), 11-24 16:00 (+306, WTI -223 and HH +83: the one top move that is a crude move) and 12-02 19:00 (+279, HH).

Reading: the ratio is "HH plus noise". A mean-reversion model on it is a bet on gas weather/storage mean reversion, which crude cannot hedge (correlation 0.15) and which P3 already owns.

## 5. HH by hour of day and the Thursday EIA storage release

HH mean |hourly return| by candle end-hour (UTC), bps, with the WTI value and the ratio, n about 21 per hour (full table in the output; end-hours 0 and 23 never have a consecutive step):

| end hour | 1-5 | 6-8 | 9-11 | 12 | 13 | 14 | 15 | 16 | 17 | 18-20 | 21-22 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| HH mean abs ret | 23-41 | 47-50 | 39-56 | 67.9 | 85.8 | **98.5** | 93.1 | 57.7 | 60.1 | 48-55 | 27-31 |
| HH / WTI ratio | 0.7-2.0 | 1.6-2.0 | 1.1-1.2 | 2.35 | 2.49 | 2.32 | 1.63 | 0.88 | 1.24 | 1.3-1.8 | 1.5-1.8 |

HH volatility is concentrated in 12:00-16:00Z (US morning): two to four times the overnight level. Overall mean |r| is 50.8 bps and mean range 97 bps. This matters for any z-score: a constant sd overstates the signal overnight and understates it at the open, and the fixed 57 bps hurdle is a larger share of overnight moves.

**The Thursday 15:30Z release is not visible in the hourly candles.** The candle ending 16:00 contains 15:30Z.

| Thursday | |r_HH| bps | rank that day | range bps | volume vs median same hour | next 1 / 4 h move of s |
|---|---|---|---|---|---|
| 11-26 (Thanksgiving) | 35.6 | 5 of 17 | 49 | 0.23 | -27 / -33 |
| 12-03 | 5.8 | 17 of 19 | 60 | 0.52 | +111 / +425 |
| 12-10 | 38.1 | 11 of 19 | 141 | 2.30 | -71 / +168 |
| 12-17 | 24.2 | 13 of 19 | 109 | 2.67 | -86 / +49 |

Mean |r| at the Thursday 16:00 candle 25.9 bps (n 4) vs 65.2 on other days' 16:00 candles (n 17) and 50.8 over all hours; Mann-Whitney one-sided p = 0.95. The 17:00 candle is 88.4 vs 53.5 and the 15:00 candle 104.5 vs 90.4 (n 4 each). Two of the four Thursdays have 2.3 to 2.7 times the usual volume in that candle with a small move, so a trade through the release would have been a coin flip on direction with no measured edge. Four Thursdays, one a holiday (I believe EIA moved that release to Wednesday 11-25; **unverified**, I did not look it up): the data say nothing about the release's effect, not that it has none. Wed 11-25 around 15:30Z does show HH hours of -351, +265 and -89 bps with 1.6M contracts in the 15:00 candle, but that is also the day of the biggest HH moves (section 6).

## 6. Caveats and what I could not verify

- **Sample.** 29 calendar days, 472 joint bars, about 4 independent weeks, and a visible regime break between weeks 2 and 3 (s sd 278 to 611 bps). Replay: 0 trades. Event study: 4 episodes. Everything here is "what happened", not "what to expect".
- **Power.** The unit-root test has no power above a 24 to 48 hour half-life (section 1.1). A "no edge" at the hourly horizon is not a statement about 3 to 7 day reversion, which this window cannot test (about 4 independent 3-day windows; the 72-hour forward row is mildly reverting, t -1.8).
- **Possible roll contamination (UNVERIFIED).** PERPS_SPEC says the energy perps reference a front-month index. From CME calendars I recall (not from any file in the repo) the December NG contract last traded Wednesday 11-25, the day of the biggest HH hours in this data, and the February WTI roll is described in the commodity-universe note as occurring two business days before last trade. Dropping 11-24 and 11-25 leaves the AR(1) unchanged (b -0.0037, t -0.61). How Kalshi's HH and WTI perp indexes roll is not documented in the files I read.
- **Candles are last-trade closes**, not mids, so hourly returns carry bid-ask bounce of up to half a spread (3 bps HH, 1 bp WTI), small against 81 bps.
- **Costs.** Spreads come from 2 days (53-56 clean bars, about 700 tape ticks); the replay charges them as a flat 56.7 bps (64.1 at p90), not hour by hour, and ignores depth (50% of displayed size per fill), funding (12 AM, 8 AM, 4 PM ET on both legs, longs pay shorts when rich to the index) and latency (signal and fill share a close).
- **Dollar-neutral at entry, not rebalanced.** P&L uses exact returns, so the HH/WTI notional ratio drifts during a hold; with trades never opened this is moot.
- **Closed-period moves.** The 25 closed-period steps (sd 100 bps vs 81 for a normal hour) are excluded from the statistics of sections 1 and 4 but are real P&L for a position held through a break or a weekend; the replay keeps them in P&L and force-flattens before the weekend.
- **Multiple looks.** About 40 numbers in this note were examined; the few that pass a 5% line (30-minute AR(1) p 0.03, VR(24) just above its band, lag +3) do so in different directions, on single sessions, and are not corrected for that.
- The ledger has no HH/WTI fills to compare with; no bot trades this pair.

## 7. Recommendation to the PM

Do not seat an HH/WTI ratio bot. A bot that bought HH and sold WTI when |z| >= 2 would not have traded in 29 days under the P2 gate and would have been exposed to an uncorrelated gas jump process (HH leg 84% of the ratio's variance) with no crude hedge worth the name. If the PM wants gas exposure, it belongs on P3 with weather and storage as the model. Re-run this script after the engine bars hold two clean weeks (about 2027-01-05) to retest the sub-hourly reversion with a real sample, and after about 60 days of candles for the slow end of the half-life range.

## Files read

CLAUDE.md; FUND.md section 1 (and §5, §6, the desks table); roles/_COMMON.md; LESSONS.md (Fees and spreads, Model fair vs market price, Engine and data pitfalls, Measuring edge, Process); STRATEGY_GUIDE.md (perps tables, section 4 stress sizing, perps cookbook); pods/P2/NOTES.md; research/notes/p2-spread-replay-2026-12-20.md; research/notes/p2-mean-anchor-2026-12-21.md (head); research/notes/commodity-universe-2026-12-19.md; research/IDEA_TEMPLATE.md; docs/PERPS_SPEC.md (contract economics, reference price); engine/perptape.py (bar/tape/candle formats); engine/adapters/perps.py (fetch_candles, contract size); config/fund.json (perps block: tickers, fees 12 bps taker, funding hours); data/cache/perp_candles.json, data/meta/perp_bars.json, data/meta/perp_tape.json (read only). The broker file engine/broker.py was not opened: the 12 bps taker fee and taker-only execution are taken from config/fund.json and STRATEGY_GUIDE.md.
