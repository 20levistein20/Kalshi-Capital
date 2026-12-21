# Gold vol calibration for the P6 ladder bot: which vol, what weekend variance, is there an edge? (measurement note, 2026-12-20)

Desk P6 (Precious metals), quant research. Read-only measurement: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched, no orders, no Kalshi account tools, nothing committed. Every number below was printed by `research/notes/code/gold_vol_calibration.py` (re-run: `python3 research/notes/code/gold_vol_calibration.py`; needs numpy and scipy; runs in about 10 s; deterministic, seeded bootstraps). The tables in this note are pasted from its output, not retyped. It reads only `data/cache/perp_candles.json`, `data/meta/perp_bars.json` and `data/snaps/*/*.json.gz`.

Why: the live `p6_gold_ladder_fair` priced with 12% vol (its 30-min bars were weekend-flat after the relaunch) while the perp's hourly-candle vol is about 35% on trading hours. The repaired mutant needs a vol rule chosen on evidence.

## 0. Summary (all numbers from sections 1-4)

- **Realised vol of the gold perp, hourly candles, 30 days (Nov 20 - Dec 19).** All hours 0.295; trading hours (outside Fri 22:00 - Sun 23:00 UTC) 0.349; Mon-Thu 0.334; Fri before 22:00 0.379; weekend closure 0.101. Silver 0.560 / 0.663 / 0.626 / 0.746 / 0.182. Platinum 0.505 and palladium 0.604 (their candles stop during the closure). By week (gold, trading hours) 0.404, 0.350, 0.355, **0.251**: falling; the last 7 days are the quietest.
- **Intraday seasonality is real.** Gold's 13:00-17:00 UTC (US data and COMEX open) hours carry 2.37x the variance of other trading hours (within-day permutation p < 0.001) and 33% of all trading variance in 17% of the hours; 22:00-23:00 UTC (CME break) vol is 0.08; the hour before the 22:00 UTC settle is 0.21.
- **Weekend.** The perp trades through the closure but its `ref` is nearly frozen. The Fri-22:00-close to Sun-23:00-reopen gap in gold: +0.338%, +0.096%, +0.045%, -0.016% (four candle weekends), +0.24% (fifth, from ledger bars). RMS 0.18% (4) / 0.19% (5), 95% CI up to about 0.5%: **0.2-0.3 weekday trading hours of variance** (CI 0.1-1.9 h), vs 4.5 hours (sum of the squared closure hourly returns, 2D) if you integrated the closure's 10% hourly vol (the 49 closure hourly returns are mean-reverting noise around a frozen ref: gap^2 / sum r^2 = 0.05). The zero the bot adds is almost right; what was wrong was the 12%.
- **Calibration, 22 trading hours (the KXGOLDD horizon), 436 overlapping samples = only about 17 independent.** Mean NLL (7 strikes): live 0.12 constant **0.688**; trailing-7d hourly vol 0.554; the live rule's form fed with hourly candles (d) **0.544**. Coverage of the 68% / 90% intervals: (e) 0.12: 37% / 56% (std of z 2.02); (a) raw trailing-7d: 82% / 97% (std z 0.69); (d): **68% / 94%** (std z 0.96). 0.12 vs (d): NLL difference -0.144, 95% block-bootstrap [-0.278, -0.029]: the only significant ranking. Raw hourly vol over-predicts 22 h dispersion (std of z 0.69; best multiplier 0.75, range [0.50, 1.05]); hourly vol does not scale with sqrt(time) beyond about 12 h (realised vol 0.36 at 12 h, 0.32 at 22 h, 0.27 at 46 h, 0.23 at 94 h; CIs wide).
- **Ladder implied vs realised (KXGOLDD of Dec 21, 48 snapshots).** Implied on calendar hours median 0.210 (rising 0.177 -> 0.258 as the weekend passes); on the trading-time clock median **0.256** (range 0.247-0.277, flat through the weekend). So the market prices on a trading-time clock, as the bot assumes. Realised trading-hour vol at that moment: 7d 0.250, 14d 0.308, 30d 0.349. Implied / realised = 1.02, 0.83, 0.73. KXGOLDW (closes Dec 24): trading-clock implied 0.222. One event, one day.
- **Verdict: no evidence of a tradable mispricing in the gold ladder.** At the last snapshot the bot's rule (entry after a vol bump, fee, edge 5c) takes **0 of 18 rungs** with vol 0.200 (rule (d) now), 0.250 (realised 7d) or 0.258 (implied), at both +/-15% and +/-30% bump. The 12% vol took 12 of 18 with edges of up to +11.7c: phantom edges from a wrong vol. The sample is too small to detect a few cents of edge (section 5.5).

## 1. Realised vol

Conventions: close-to-close log returns of consecutive hourly candles; a pair with a missing candle is skipped. Annualised = sqrt(mean(r^2) x 8760) (zero-mean, per trading-time year of 365 d, the bot's `YEAR_S` units). "Trading hours" = every hour outside Fri 22:00 - Sun 23:00 UTC. n = number of hourly returns.

**Timestamp convention (assumption stated, tested).** In `perp_candles.json` the ts is the candle's **end** time (the candle covers [ts-1h, ts)). Evidence is in 1.0 below: platinum and palladium candles stop at ts Fri 22:00 and restart at ts Mon 00:00, i.e. the halt is exactly Fri 22:00 - Sun 23:00 if ts is the end; the lowest-volatility covered hour is 22:00-23:00 (the CME 5-6 pm ET break); the widest-range and highest-volume covered hours cluster at 13:00-16:00 (13:30 UTC US data, COMEX open and the US equity open). `ctx.perp_hist(..., res='hourly')` returns (ts, close) pairs, which reads the same way (the close is the price at ts). The sensitivity run with ts as the START (`--label open`) changes the trading-hour vol to 0.348 and the closure vol to 0.108, but moves the weekend gaps (section 2) and nothing else of substance.

### 1.0 Candle-timestamp convention (evidence)

Gold, all trading hours (closure hours excluded), by the UTC hour the candle COVERS if `ts` is the END time (that is the assumption used below). mean range = mean ln(high/low).

| covered hour (start, UTC) | n | mean volume (contracts) | mean hi-lo range (bps) |
|---|---|---|---|
| 0 | 21 | 1707164 | 61.4 |
| 1 | 21 | 2438349 | 93.4 |
| 2 | 21 | 2038911 | 75.4 |
| 3 | 21 | 1275465 | 49.0 |
| 4 | 21 | 808513 | 41.6 |
| 5 | 21 | 1275885 | 58.7 |
| 6 | 21 | 869108 | 47.4 |
| 7 | 21 | 755504 | 47.1 |
| 8 | 20 | 672096 | 43.0 |
| 9 | 17 | 621080 | 37.1 |
| 10 | 17 | 420563 | 39.1 |
| 11 | 21 | 507258 | 42.3 |
| 12 | 21 | 795424 | 49.0 |
| 13 | 21 | 1945311 | 92.9 |
| 14 | 21 | 2525328 | 82.3 |
| 15 | 21 | 2359493 | 87.0 |
| 16 | 21 | 1363098 | 54.5 |
| 17 | 21 | 1273409 | 52.3 |
| 18 | 21 | 1378903 | 45.8 |
| 19 | 21 | 1677327 | 52.6 |
| 20 | 21 | 1338132 | 51.4 |
| 21 | 21 | 942850 | 34.9 |
| 22 | 16 | 508280 | 35.9 |
| 23 | 20 | 1582071 | 61.8 |

- Platinum candle gaps > 4 h (ts as given, `ts` end-labelled=True): last Fri 11-20 22:00 -> first Mon 11-23 00:00; last Fri 11-27 22:00 -> first Mon 11-30 00:00 ...
- Palladium candle gaps > 4 h (ts as given, `ts` end-labelled=True): last Fri 11-20 22:00 -> first Mon 11-23 00:00; last Fri 11-27 22:00 -> first Mon 11-30 00:00 ...

### 1A. Realised vol by regime (annualised, sqrt(mean r^2 x 8760); n = hourly returns)

| Regime | Gold | Silver | Platinum | Palladium |
|---|---|---|---|---|
| All hours (all returns) | 0.295 (n=710) | 0.560 (n=711) | 0.505 (n=482) | 0.604 (n=482) |
| Trading hours (excl. closure) | 0.349 (n=489) | 0.663 (n=490) | 0.505 (n=482) | 0.604 (n=482) |
| Mon-Thu (all 24 h) | 0.334 (n=375) | 0.626 (n=376) | 0.491 (n=372) | 0.583 (n=372) |
| Fri before 22:00 UTC | 0.379 (n=110) | 0.746 (n=110) | 0.549 (n=110) | 0.670 (n=110) |
| Weekend closure Fri 22:00-Sun 23:00 | 0.101 (n=221) | 0.182 (n=221) | no candles | no candles |
| Sun 23:00-24:00 (reopen hour) | 0.698 (n=4) | 1.288 (n=4) | no candles | no candles |

Platinum and palladium have no candles during the closure (they stop at the Friday 22:00 close and restart at the Sun 23:00 reopen), so their closure variance is only the reopen gap measured in S2.

### 1B. Realised vol by UTC hour of day (trading hours only; the hour the return COVERS, start hour). Annualised.

| covered hour UTC | Gold vol (n) | Silver vol (n) | Platinum vol (n) | Palladium vol (n) |
|---|---|---|---|---|
| 00:00-01:00 | 0.32 (21) | 0.50 (21) | 0.36 (21) | 0.49 (21) |
| 01:00-02:00 | 0.56 (21) | 1.29 (21) | 1.01 (21) | 1.04 (21) |
| 02:00-03:00 | 0.42 (21) | 0.92 (21) | 0.61 (21) | 0.77 (21) |
| 03:00-04:00 | 0.27 (21) | 0.54 (21) | 0.35 (21) | 0.45 (21) |
| 04:00-05:00 | 0.26 (21) | 0.38 (21) | 0.32 (21) | 0.34 (21) |
| 05:00-06:00 | 0.32 (21) | 0.77 (21) | 0.47 (21) | 0.46 (21) |
| 06:00-07:00 | 0.27 (21) | 0.50 (21) | 0.51 (21) | 0.46 (21) |
| 07:00-08:00 | 0.30 (21) | 0.45 (21) | 0.43 (21) | 0.49 (21) |
| 08:00-09:00 | 0.26 (20) | 0.40 (21) | 0.53 (17) | 0.60 (17) |
| 09:00-10:00 | 0.20 (17) | 0.36 (17) | 0.45 (17) | 0.40 (17) |
| 10:00-11:00 | 0.20 (17) | 0.35 (17) | 0.28 (17) | 0.62 (17) |
| 11:00-12:00 | 0.31 (21) | 0.66 (21) | 0.49 (21) | 0.50 (21) |
| 12:00-13:00 | 0.29 (21) | 0.58 (21) | 0.51 (21) | 0.80 (21) |
| 13:00-14:00 | 0.60 (21) | 1.12 (21) | 0.70 (21) | 1.18 (21) |
| 14:00-15:00 | 0.39 (21) | 0.74 (21) | 0.49 (21) | 0.66 (21) |
| 15:00-16:00 | 0.56 (21) | 0.99 (21) | 0.87 (21) | 0.89 (21) |
| 16:00-17:00 | 0.32 (21) | 0.57 (21) | 0.40 (21) | 0.35 (21) |
| 17:00-18:00 | 0.41 (21) | 0.70 (21) | 0.46 (21) | 0.54 (21) |
| 18:00-19:00 | 0.22 (21) | 0.52 (21) | 0.30 (21) | 0.43 (21) |
| 19:00-20:00 | 0.21 (21) | 0.33 (21) | 0.34 (21) | 0.28 (21) |
| 20:00-21:00 | 0.39 (21) | 0.60 (21) | 0.44 (21) | 0.50 (21) |
| 21:00-22:00 | 0.21 (21) | 0.34 (21) | 0.32 (21) | 0.27 (21) |
| 22:00-23:00 | 0.08 (16) | 0.10 (16) | 0.11 (16) | 0.16 (16) |
| 23:00-00:00 | 0.38 (20) | 0.67 (20) | 0.39 (16) | 0.55 (16) |

Seasonality tests (trading-hour returns, test statistic = ratio of mean r^2 in a block of hours to the mean r^2 of all other trading hours; p = share of 2000 within-day label shuffles with a ratio at least as large; Kruskal-Wallis on |r| by hour of day for reference):

| metal | US 13-17 vs rest | 00-04 vs rest | 21-24 vs rest | Kruskal-Wallis |r| by hour |
|---|---|---|---|---|
| Gold | 2.37x (p=0.000) | 1.47x (p=0.045) | 0.54x (p=1.000) | H=68.6 p=0.000 |
| Silver | 2.10x (p=0.003) | 2.04x (p=0.002) | 0.43x (p=1.000) | H=81.8 p=0.000 |
| Platinum | 1.85x (p=0.010) | 1.86x (p=0.009) | 0.33x (p=1.000) | H=66.9 p=0.000 |
| Palladium | 2.31x (p=0.001) | 1.59x (p=0.072) | 0.33x (p=1.000) | H=77.4 p=0.000 |

Share of the trading-hour variance by UTC block of the covered hour (all trading hours; a uniform clock would give the share of hours):

| metal | 00-04 UTC | 04-13 UTC | 13-17 UTC | 17-22 UTC | 22-24 UTC |
|---|---|---|---|---|---|
| Gold | 23% of var vs 17% of hours | 23% of var vs 37% of hours | 33% of var vs 17% of hours | 16% of var vs 21% of hours | 5% of var vs 7% of hours |
| Silver | 30% of var vs 17% of hours | 23% of var vs 37% of hours | 30% of var vs 17% of hours | 13% of var vs 21% of hours | 4% of var vs 7% of hours |
| Platinum | 28% of var vs 17% of hours | 29% of var vs 37% of hours | 28% of var vs 17% of hours | 12% of var vs 22% of hours | 2% of var vs 7% of hours |
| Palladium | 25% of var vs 17% of hours | 29% of var vs 37% of hours | 33% of var vs 17% of hours | 11% of var vs 22% of hours | 3% of var vs 7% of hours |

### 1C. Realised vol by week (annualised; weeks start Monday 00:00 UTC; trading hours only; n = returns)

| week of | Gold (n) | Silver (n) | Platinum (n) | Palladium (n) |
|---|---|---|---|---|
| Mon 11-16 | 0.423 (23) | 0.849 (23) | 0.620 (22) | 0.669 (22) |
| Mon 11-23 | 0.404 (116) | 0.788 (117) | 0.582 (115) | 0.644 (115) |
| Mon 11-30 | 0.350 (117) | 0.684 (117) | 0.504 (115) | 0.709 (115) |
| Mon 12-07 | 0.355 (117) | 0.642 (117) | 0.507 (115) | 0.561 (115) |
| Mon 12-14 | 0.251 (116) | 0.446 (116) | 0.381 (115) | 0.460 (115) |

First week (Mon Nov 16) holds only the Fri Nov 20 data (Nov 20 00:00-22:00); last week (Mon Dec 14) ends Fri Dec 18 22:00.

Gold and silver closure-hour vol per weekend (annualised on the closure hours alone; n hourly returns):

| weekend starting | Gold closure vol (n) | Silver closure vol (n) |
|---|---|---|
| Fri 11-20 | 0.166 (49) | 0.294 (49) |
| Fri 11-27 | 0.079 (49) | 0.151 (49) |
| Fri 12-04 | 0.102 (49) | 0.179 (49) |
| Fri 12-11 | 0.031 (49) | 0.072 (49) |
| Fri 12-18 | 0.035 (25) | 0.071 (25) |


**Reading.** (i) Trading-hour gold vol is 35%, weekend-closure hours 10%: the lead's 30% / 35% / 11% are reproduced (0.295 / 0.349 / 0.101). (ii) Friday before 22:00 is the hottest regime (0.379), not a quiet one; Mon-Thu 0.334. (iii) Vol is falling: gold 0.404 -> 0.350 -> 0.355 -> 0.251 over the four full weeks; silver 0.788 -> 0.446; so any trailing window shorter than 30 days sees a lower number than the 30-day mean (7d 0.250, 14d 0.308, 30d 0.349 at Dec 19 23:00). (iv) The intraday pattern is strong in all four metals (13-17 UTC block 1.85x-2.37x, p <= 0.010; Kruskal-Wallis on |r| by hour p < 0.001 in every metal); the end of the day is quiet (21-24 UTC block 0.33x-0.54x). With the KXGOLDD settle at 22:00 UTC, the 17:00-22:00 stretch holds 16% of daily gold variance in 21% of the hours, the 13:00-17:00 block 33% in 17%: a uniform-hours clock under-states the variance of the US session and over-states the late-day stretch (matters only when few hours are left). (v) There are only 16-21 observations per covered hour: read the block tests, not single hours. (vi) Weekend closure vol is not stable (0.166 for Nov 20, 0.031 for Dec 11).

## 2. The weekend

### 2A. The reopen gap, every weekend in the candles

Gap A = ln( open of the first candle after the reopen / close of the Friday 22:00 candle ): the log return from the last price before the closure to the price at the Sun 23:00 UTC reopen. Gap B = ln(close at Sun 23:00 / close at Fri 22:00) (candles through the closure exist for gold and silver only). sum r^2 = sum of the 49 hourly closure returns squared.

**Gold**

| weekend (closure start -> reopen) | Fri 22:00 close | reopen open | Gap A | Gap B (close-close) | sqrt(sum r^2) of 49 h | sum r of 49 h |
|---|---|---|---|---|---|---|
| Fri 11-20 22:00 -> Sun 11-22 23:00 | 3.5404 | 3.5524 | +0.338% | +0.276% | 1.24% | +0.276% |
| Fri 11-27 22:00 -> Sun 11-29 23:00 | 3.6570 | 3.6605 | +0.096% | +0.112% | 0.59% | +0.112% |
| Fri 12-04 22:00 -> Sun 12-06 23:00 | 3.7968 | 3.7985 | +0.045% | +0.034% | 0.76% | +0.034% |
| Fri 12-11 22:00 -> Sun 12-13 23:00 | 3.7303 | 3.7297 | -0.016% | +0.005% | 0.23% | +0.005% |

**Silver**

| weekend (closure start -> reopen) | Fri 22:00 close | reopen open | Gap A | Gap B (close-close) | sqrt(sum r^2) of 49 h | sum r of 49 h |
|---|---|---|---|---|---|---|
| Fri 11-20 22:00 -> Sun 11-22 23:00 | 4.1261 | 4.1498 | +0.573% | +0.426% | 2.20% | +0.426% |
| Fri 11-27 22:00 -> Sun 11-29 23:00 | 4.3749 | 4.3892 | +0.326% | +0.269% | 1.13% | +0.269% |
| Fri 12-04 22:00 -> Sun 12-06 23:00 | 4.6374 | 4.6390 | +0.034% | -0.117% | 1.34% | -0.117% |
| Fri 12-11 22:00 -> Sun 12-13 23:00 | 4.3813 | 4.3852 | +0.089% | +0.082% | 0.54% | +0.082% |

**Platinum** (no candles in the closure; open of the Mon 00:00-labelled candle = first price after the Sun 23:00 reopen)

| weekend | Fri 22:00 close | reopen open | Gap A |
|---|---|---|---|
| Fri 11-20 22:00 -> Sun 11-22 23:00 | 1.3029 | 1.3056 | +0.207% |
| Fri 11-27 22:00 -> Sun 11-29 23:00 | 1.3363 | 1.3350 | -0.097% |
| Fri 12-04 22:00 -> Sun 12-06 23:00 | 1.3779 | 1.3751 | -0.203% |
| Fri 12-11 22:00 -> Sun 12-13 23:00 | 1.3090 | 1.3143 | +0.404% |

**Palladium** (no candles in the closure; open of the Mon 00:00-labelled candle = first price after the Sun 23:00 reopen)

| weekend | Fri 22:00 close | reopen open | Gap A |
|---|---|---|---|
| Fri 11-20 22:00 -> Sun 11-22 23:00 | 0.8970 | 0.9018 | +0.534% |
| Fri 11-27 22:00 -> Sun 11-29 23:00 | 0.9047 | 0.9033 | -0.155% |
| Fri 12-04 22:00 -> Sun 12-06 23:00 | 0.9696 | 0.9711 | +0.155% |
| Fri 12-11 22:00 -> Sun 12-13 23:00 | 0.9159 | 0.9192 | +0.360% |

**Gold, literal reading (if `ts` were the candle START): ln(open of the Sun 23:00 ts candle / close of the Fri 21:00 ts candle)**

| pair | gap |
|---|---|
| Fri 11-20 21:00 close -> Sun 11-22 23:00 open | +0.760% |
| Fri 11-27 21:00 close -> Sun 11-29 23:00 open | +0.046% |
| Fri 12-04 21:00 close -> Sun 12-06 23:00 open | +0.314% |
| Fri 12-11 21:00 close -> Sun 12-13 23:00 open | +0.271% |

### 2B. Weekend 5 (Fri Dec 18 22:00 -> Sun Dec 20 23:00): candles end at Dec 19 23:00, so the reopen comes from the 30-min ledger bars

| metal | Fri Dec 18 22:00 candle close | bar mid Sun 22:30 slot | bar mid Sun 23:00 slot (<=30 min after reopen) | Gap vs Fri close | mid jump 22:30->23:00 slot | ref jump 22:30->23:00 slot | open flag post/pre |
|---|---|---|---|---|---|---|---|
| Gold | 3.6602 | 3.6580 | 3.6689 | +0.237% | +0.298% | +0.287% | 1/1 |
| Silver | 4.2915 | 4.2908 | 4.3281 | +0.850% | +0.867% | +0.796% | 1/1 |
| Platinum | 1.3261 | 1.3319 | 1.3389 | +0.957% | +0.517% | +0.569% | 1/1 |
| Palladium | 0.9268 | 0.9329 | 0.9403 | +1.441% | +0.785% | +0.394% | 1/1 |

### 2C. Does the perp `ref` (index) stay flat during the closure? 30-min ledger bars, Sat Dec 19 23:30 -> Sun Dec 20 22:30 slot

| metal | bars | 30-min ref changes exactly 0 | ref vol (ann., 30-min) | mid vol (ann., 30-min) | ref / mid net move over the window |
|---|---|---|---|---|---|
| Gold | 47 | 9 of 46 | 2.96% | 2.84% | -0.027% / -0.056% |
| Silver | 47 | 45 of 46 | 2.14% | 6.36% | +0.110% / +0.035% |
| Platinum | 47 | 45 of 46 | 6.61% | 21.21% | +0.339% / +1.087% |
| Palladium | 47 | 45 of 46 | 19.48% | 115.81% | +0.998% / +5.934% |

### 2D. What variance does a trading-time model owe the weekend?

Four candle weekends (Gap A):

| metal | weekends | RMS reopen gap (Gap A) | 95% CI of RMS (chi2, dof=n, zero mean) | = weekday trading hours of variance | CI low (h) | CI high (h) | RMS sqrt(sum r^2 of 49 closure h) | variance ratio gap^2 / sum r^2 | trading-hour sd per hour | trading vol ann. |
|---|---|---|---|---|---|---|---|---|---|---|
| Gold | 4 | 0.177% | [0.106%, 0.510%] | 0.2 h | 0.1 h | 1.9 h | 0.793% (= 4.5 weekday h) | 0.05 | 0.373% | 34.9% |
| Silver | 4 | 0.333% | [0.200%, 0.957%] | 0.2 h | 0.1 h | 1.8 h | 1.430% (= 4.1 weekday h) | 0.05 | 0.708% | 66.3% |
| Platinum | 4 | 0.253% | [0.152%, 0.728%] | 0.2 h | 0.1 h | 1.8 h | n/a | n/a | 0.539% | 50.5% |
| Palladium | 4 | 0.340% | [0.204%, 0.977%] | 0.3 h | 0.1 h | 2.3 h | n/a | n/a | 0.645% | 60.4% |

Five weekends (the four above plus weekend 5 = bar mid 23:00 slot / Fri Dec 18 22:00 candle close from 2B; the bar mid is up to 30 min after the reopen and a mid, not a trade, so it is a looser measurement):

| metal | weekends | gaps | RMS gap | 95% CI of RMS (chi2) | = weekday trading hours of variance | CI range | sd of a 22 h move (hourly vol x sqrt(22)) | same with the weekend gap added |
|---|---|---|---|---|---|---|---|---|
| Gold | 5 | +0.34%, +0.10%, +0.04%, -0.02%, +0.24% | 0.191% | [0.119%, 0.468%] | 0.26 h | 0.10 h - 1.58 h | 1.75% | 1.76% |
| Silver | 5 | +0.57%, +0.33%, +0.03%, +0.09%, +0.85% | 0.483% | [0.302%, 1.185%] | 0.47 h | 0.18 h - 2.80 h | 3.32% | 3.36% |
| Platinum | 5 | +0.21%, -0.10%, -0.20%, +0.40%, +0.96% | 0.484% | [0.302%, 1.188%] | 0.81 h | 0.31 h - 4.85 h | 2.53% | 2.58% |
| Palladium | 5 | +0.53%, -0.15%, +0.15%, +0.36%, +1.44% | 0.712% | [0.445%, 1.747%] | 1.22 h | 0.47 h - 7.33 h | 3.03% | 3.11% |


**Answers.**
1. **Does the perp ref stay flat in the closure?** For silver, platinum and palladium: yes, 45 of 46 30-min `ref` changes are exactly zero, then one step (net silver +0.110%, platinum +0.339%, palladium +0.998% over Sat 23:30 - Sun 22:30). For gold the ref is almost flat: 37 of 46 changes are non-zero but tiny, net -0.027% over the window, annualised 30-min vol 2.96% (the hourly candles of the same weekend give closure vol 0.035; the four earlier weekends 0.031-0.166; trading hours 0.349). The traded price wanders around the ref (gold closure hourly vol 0.101 over all weekends) but returns to it: the sum of the 49 closure hourly returns is small against the root of the sum of squares (variance ratio 0.05). At the reopen the ref jumps: gold +0.287%, silver +0.796%, platinum +0.569%, palladium +0.394% (weekend 5, 22:30 to 23:00 slot).
2. **Reopen gap, gold, all four candle weekends** (Gap A): +0.338%, +0.096%, +0.045%, -0.016%; fifth weekend +0.237% (ledger bar mid, up to 30 min after the reopen, a looser measurement). Gap B (close to close) gives the same picture (+0.276%, +0.112%, +0.034%, +0.005%). Under the alternative reading of the timestamp (ts = candle start) the four gold gaps would be +0.760%, +0.046%, +0.314%, +0.271%: RMS 0.43% (1.4 weekday hours, CI 0.5-11 h). The convention evidence favours the first reading, but this is the one place where the choice matters, so the recommendation uses a value between the two.
3. **Variance to add per weekend.** Gold: RMS 0.177% with 4 weekends and 0.191% with 5 (95% CI of the RMS, chi-square with 4 and 5 degrees of freedom, up to 0.51% and 0.47%). In weekday-trading-hour equivalents: 0.2 h (4) and 0.26 h (5), CI up to 1.6-1.9 h. Silver 0.47 h, platinum 0.81 h, palladium 1.22 h with five weekends (weekend 5 was big in all three: +0.85%, +0.96%, +1.44%). Added to a 22-hour gold move (sd 1.75%) the weekend gap changes sd to 1.76%; section 3H prices the effect on fair. Four of five gold gaps are positive; five observations are not evidence of a drift.
4. **The first trading hour after the reopen is busy.** The covered hour Sun 23:00-24:00 has vol 0.698 for gold and 1.288 for silver (n = 4 each, 1A), against 0.38 and 0.67 for the same clock hour (23:00-00:00) over all 20 trading days (1B). It is inside trading hours, so the model already counts it at one hour's weight; four observations cannot say more than that the reopen carries a little extra variance, in line with the add-on recommended below.
5. **Do not integrate the closure's hourly vol.** The root of the summed squared hourly closure returns is 0.79% (4.5 weekday hours of variance, 2D) against a net gap of 0.18%: about 20x too much variance, because closure returns mean-revert (ratio 0.05).

## 3. Calibration of the lognormal fair with a trading-time clock

Setup (leak-free). Price at t = close of the candle ending at t. T = the end of the h-th trading hour after t (closure hours are skipped in the clock); the realised price at T = the close of that candle. h in {22, 46, 94} trading hours. For every hourly t from Fri Nov 27 00:00 (7 days of history) to Sat Dec 19 23:00, each vol estimator uses only returns whose candle ended at or before t. Fair = the bot's `prob_above`, P(S_T > K) = N((ln(S/K) - sd^2/2)/sd), sd = vol x sqrt(h/8760). z = (ln(S_T/S_t) + sd^2/2)/sd (std 1 and coverage 68% / 90% = calibrated; std z < 1 means vol too high). K = S_t(1+k), k in -1.5%, -1%, -0.5%, 0, +0.5%, +1%, +1.5%; Brier and NLL are means over the 7 events {S_T > K}. "Strict" skips every pair that has a missing candle between t and T (the exchange has a one-hour hole most Thursdays around 09:00-11:00 UTC, which removes 13% of the 22 h pairs, 26% of the 46 h pairs and 86% of the 94 h pairs relative to lenient); "lenient" only needs the two endpoint candles. The samples include starts inside the closure (Saturday and Sunday), which is where the Monday ladder is priced.

Rules: (a) trailing 7 days of trading-hour vol; (b) trailing 14 days; (c) trailing 30 days, expanding, so **every test time is burn-in for (c)** (history is 7 to 29.9 days) and for (b) before Dec 4; (d) the live rule's form, max(0.12, 0.5 x (a) + 0.5 x 0.15) but fed by hourly candles; (e) the live bot's actual constant 0.12; (f) (a) plus a weekend variance add-on equal to the mean squared gap of the weekends already completed at t, scaled by closure hours inside (t, T] / 49; (g) (a) plus the closure hours' trailing hourly variance x closure hours inside (t, T]; (h) and (i) EXPLORATORY, added after seeing the horizon-scaling result: 14-day vol of overlapping 6-hour returns, and its blend with 0.15 (not recommended: chosen with hindsight, results are no better than (d)); (o) the constant vol that minimises NLL on these very samples: **in-sample, not leak-free, shown only to say what vol the sample itself supports**.

### 3A. MAIN: pairs with no missing candle between t and T (strict), t >= 7 days of history

| h (trading hours) | vol rule | N samples | mean forecast vol (ann.) | mean Brier (7 strikes) | mean NLL (7 strikes) | cover 68% | cover 90% | std of z | std z 95% CI (chi2, independent blocks = 17/8/4) | mean of z |
|---|---|---|---|---|---|---|---|---|---|---|
| 22 | (a) trailing 7 d | 436 | 0.365 | 0.1848 | 0.5541 | 82% | 97% | 0.69 | [0.52, 1.03] | -0.17 |
|  | (b) trailing 14 d | 436 | 0.374 | 0.1855 | 0.5559 | 82% | 98% | 0.66 | [0.49, 0.99] | -0.17 |
|  | (c) trailing 30 d (expanding) | 436 | 0.381 | 0.1855 | 0.5559 | 89% | 98% | 0.64 | [0.48, 0.96] | -0.16 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 436 | 0.257 | 0.1809 | 0.5439 | 68% | 94% | 0.96 | [0.72, 1.44] | -0.25 |
|  | (e) constant 0.12 (live bot) | 436 | 0.120 | 0.1983 | 0.6878 | 37% | 56% | 2.02 | [1.52, 3.03] | -0.54 |
|  | (f) (a) + weekend add-on from past gaps | 436 | 0.366 | 0.1849 | 0.5542 | 82% | 97% | 0.69 | [0.51, 1.03] | -0.17 |
|  | (g) (a) + weekend add-on from past closure-hour var | 436 | 0.381 | 0.1855 | 0.5557 | 86% | 98% | 0.65 | [0.49, 0.98] | -0.17 |
|  | (h) EXPLORATORY trailing 14 d vol of overlapping 6-h returns | 436 | 0.403 | 0.1883 | 0.5629 | 90% | 99% | 0.62 | [0.47, 0.94] | -0.16 |
|  | (i) EXPLORATORY 0.5*(h)+0.5*0.15, floor 0.12 | 436 | 0.277 | 0.1822 | 0.5475 | 69% | 95% | 0.90 | [0.68, 1.35] | -0.23 |
|  | (o) in-sample best constant vol (NOT leak-free) | 436 | 0.263 | 0.1805 | 0.5420 | 68% | 95% | 0.92 | [0.69, 1.38] | -0.24 |
| 46 | (a) trailing 7 d | 350 | 0.369 | 0.1826 | 0.5523 | 97% | 99% | 0.42 | [0.28, 0.80] | -0.13 |
|  | (b) trailing 14 d | 350 | 0.377 | 0.1837 | 0.5549 | 97% | 100% | 0.40 | [0.27, 0.76] | -0.14 |
|  | (c) trailing 30 d (expanding) | 350 | 0.384 | 0.1846 | 0.5569 | 97% | 100% | 0.39 | [0.26, 0.75] | -0.13 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 350 | 0.260 | 0.1695 | 0.5192 | 93% | 97% | 0.59 | [0.40, 1.13] | -0.20 |
|  | (e) constant 0.12 (live bot) | 350 | 0.120 | 0.1628 | 0.4935 | 61% | 83% | 1.25 | [0.85, 2.40] | -0.47 |
|  | (f) (a) + weekend add-on from past gaps | 350 | 0.370 | 0.1827 | 0.5525 | 97% | 100% | 0.42 | [0.28, 0.80] | -0.13 |
|  | (g) (a) + weekend add-on from past closure-hour var | 350 | 0.381 | 0.1837 | 0.5550 | 97% | 100% | 0.40 | [0.27, 0.77] | -0.13 |
|  | (h) EXPLORATORY trailing 14 d vol of overlapping 6-h returns | 350 | 0.407 | 0.1867 | 0.5619 | 97% | 100% | 0.37 | [0.25, 0.72] | -0.12 |
|  | (i) EXPLORATORY 0.5*(h)+0.5*0.15, floor 0.12 | 350 | 0.278 | 0.1721 | 0.5262 | 94% | 97% | 0.54 | [0.37, 1.04] | -0.19 |
|  | (o) in-sample best constant vol (NOT leak-free) | 350 | 0.145 | 0.1605 | 0.4866 | 67% | 92% | 1.04 | [0.70, 1.98] | -0.39 |
| 94 | (a) trailing 7 d | 59 | 0.361 | 0.2231 | 0.6382 | 92% | 100% | 0.54 | [0.33, 1.56] | +0.17 |
|  | (b) trailing 14 d | 59 | 0.371 | 0.2234 | 0.6389 | 97% | 100% | 0.53 | [0.32, 1.52] | +0.13 |
|  | (c) trailing 30 d (expanding) | 59 | 0.381 | 0.2238 | 0.6397 | 97% | 100% | 0.51 | [0.31, 1.46] | +0.14 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 59 | 0.255 | 0.2174 | 0.6258 | 73% | 97% | 0.76 | [0.46, 2.19] | +0.21 |
|  | (e) constant 0.12 (live bot) | 59 | 0.120 | 0.2202 | 0.6383 | 49% | 61% | 1.59 | [0.95, 4.58] | +0.37 |
|  | (f) (a) + weekend add-on from past gaps | 59 | 0.362 | 0.2231 | 0.6383 | 92% | 100% | 0.54 | [0.33, 1.56] | +0.17 |
|  | (g) (a) + weekend add-on from past closure-hour var | 59 | 0.373 | 0.2237 | 0.6396 | 92% | 100% | 0.53 | [0.32, 1.51] | +0.16 |
|  | (h) EXPLORATORY trailing 14 d vol of overlapping 6-h returns | 59 | 0.386 | 0.2245 | 0.6413 | 97% | 100% | 0.51 | [0.31, 1.47] | +0.12 |
|  | (i) EXPLORATORY 0.5*(h)+0.5*0.15, floor 0.12 | 59 | 0.268 | 0.2181 | 0.6272 | 76% | 100% | 0.73 | [0.44, 2.10] | +0.17 |
|  | (o) in-sample best constant vol (NOT leak-free) | 59 | 0.185 | 0.2140 | 0.6178 | 61% | 83% | 1.03 | [0.62, 2.97] | +0.25 |


(o): the vol that minimises mean NLL on these very samples: strict h=22: 0.263; h=46: 0.145; h=94: 0.185; lenient h=22: 0.280; h=46: 0.175; h=94: 0.323. z = (ln(S_T/S_t) + sd^2/2)/sd, so std of z = 1 and 68%/90% coverage mean calibrated; std(z) > 1 means vol too low.

**How many independent samples.** The window holds 379 trading hours between the first and last start time, so there are about **17 non-overlapping 22 h blocks, 8 of 46 h and 4 of 94 h** (3E). The 436 / 350 / 59 "samples" are overlapping and strongly dependent; every interval below uses that count (chi-square on the independent blocks, or a moving-block bootstrap with the block set to the horizon).

### 3A'. SENSITIVITY: only the two endpoint candles must exist (lenient), t >= 7 days of history

| h (trading hours) | vol rule | N samples | mean forecast vol (ann.) | mean Brier (7 strikes) | mean NLL (7 strikes) | cover 68% | cover 90% | std of z | std z 95% CI (chi2, independent blocks = 17/8/4) | mean of z |
|---|---|---|---|---|---|---|---|---|---|---|
| 22 | (a) trailing 7 d | 499 | 0.361 | 0.1899 | 0.5653 | 78% | 95% | 0.78 | [0.58, 1.17] | -0.13 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 499 | 0.255 | 0.1879 | 0.5608 | 64% | 90% | 1.09 | [0.82, 1.63] | -0.20 |
|  | (e) constant 0.12 (live bot) | 499 | 0.120 | 0.2086 | 0.7285 | 35% | 53% | 2.27 | [1.71, 3.41] | -0.45 |
|  | (o) in-sample best constant vol (NOT leak-free) | 499 | 0.280 | 0.1873 | 0.5579 | 68% | 91% | 0.97 | [0.73, 1.46] | -0.19 |
| 46 | (a) trailing 7 d | 476 | 0.364 | 0.1922 | 0.5726 | 90% | 99% | 0.58 | [0.39, 1.11] | -0.07 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 476 | 0.257 | 0.1824 | 0.5481 | 82% | 92% | 0.81 | [0.55, 1.56] | -0.11 |
|  | (e) constant 0.12 (live bot) | 476 | 0.120 | 0.1834 | 0.5594 | 55% | 73% | 1.72 | [1.16, 3.29] | -0.27 |
|  | (o) in-sample best constant vol (NOT leak-free) | 476 | 0.175 | 0.1779 | 0.5341 | 64% | 84% | 1.18 | [0.80, 2.26] | -0.18 |
| 94 | (a) trailing 7 d | 428 | 0.366 | 0.2362 | 0.6651 | 91% | 100% | 0.62 | [0.37, 1.79] | +0.03 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 428 | 0.258 | 0.2367 | 0.6662 | 71% | 96% | 0.88 | [0.53, 2.54] | +0.04 |
|  | (e) constant 0.12 (live bot) | 428 | 0.120 | 0.2600 | 0.7375 | 31% | 44% | 1.91 | [1.14, 5.48] | +0.09 |
|  | (o) in-sample best constant vol (NOT leak-free) | 428 | 0.323 | 0.2360 | 0.6646 | 88% | 100% | 0.71 | [0.42, 2.04] | +0.05 |

### 3B. Same, strict, restricted to t >= 14 days of history (rule (b) has its full window; (c) still expanding 14-29 d)

| h | vol rule | N | Brier | NLL | cover 68% | cover 90% | std z |
|---|---|---|---|---|---|---|---|
| 22 | (a) trailing 7 d | 291 | 0.1841 | 0.5528 | 77% | 97% | 0.72 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 291 | 0.1808 | 0.5455 | 63% | 94% | 1.00 |
|  | (e) constant 0.12 (live bot) | 291 | 0.1957 | 0.6958 | 45% | 58% | 2.06 |
|  | (o) in-sample best constant vol (NOT leak-free) | 291 | 0.1804 | 0.5438 | 63% | 95% | 0.94 |
| 46 | (a) trailing 7 d | 229 | 0.1739 | 0.5342 | 95% | 99% | 0.44 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 229 | 0.1580 | 0.4944 | 93% | 96% | 0.61 |
|  | (e) constant 0.12 (live bot) | 229 | 0.1424 | 0.4380 | 77% | 90% | 1.24 |
|  | (o) in-sample best constant vol (NOT leak-free) | 229 | 0.1425 | 0.4418 | 83% | 92% | 1.03 |
| 94 | (a) trailing 7 d | 35 | 0.2320 | 0.6567 | 86% | 100% | 0.66 |
|  | (d) 0.5*(a)+0.5*0.15, floor 0.12 | 35 | 0.2306 | 0.6540 | 60% | 94% | 0.92 |
|  | (e) constant 0.12 (live bot) | 35 | 0.2459 | 0.7031 | 37% | 46% | 1.92 |
|  | (o) in-sample best constant vol (NOT leak-free) | 35 | 0.2320 | 0.6576 | 46% | 71% | 1.25 |

### 3C. Weekend effect: samples whose (t, T] contains closure hours vs samples that do not (strict, t >= 7 d)

| h | subset | rule | N | Brier | NLL | cover 68% | cover 90% | std z | mean z |
|---|---|---|---|---|---|---|---|---|---|
| 22 | spans closure | (a) | 210 | 0.1956 | 0.5789 | 75% | 96% | 0.74 | -0.24 |
| 22 | spans closure | (d) | 210 | 0.1943 | 0.5777 | 62% | 94% | 1.03 | -0.36 |
| 22 | spans closure | (e) | 210 | 0.2172 | 0.7656 | 33% | 50% | 2.16 | -0.82 |
| 22 | spans closure | (f) | 210 | 0.1957 | 0.5792 | 75% | 96% | 0.73 | -0.24 |
| 22 | spans closure | (g) | 210 | 0.1970 | 0.5822 | 84% | 97% | 0.66 | -0.24 |
| 22 | no closure | (a) | 226 | 0.1748 | 0.5310 | 88% | 99% | 0.63 | -0.10 |
| 22 | no closure | (d) | 226 | 0.1685 | 0.5125 | 73% | 94% | 0.88 | -0.14 |
| 22 | no closure | (e) | 226 | 0.1808 | 0.6155 | 41% | 62% | 1.85 | -0.29 |
| 22 | no closure | (f) | 226 | 0.1748 | 0.5310 | 88% | 99% | 0.63 | -0.10 |
| 22 | no closure | (g) | 226 | 0.1748 | 0.5310 | 88% | 99% | 0.63 | -0.10 |
| 46 | spans closure | (a) | 239 | 0.1861 | 0.5597 | 95% | 99% | 0.45 | -0.15 |
| 46 | spans closure | (d) | 239 | 0.1745 | 0.5300 | 94% | 96% | 0.63 | -0.23 |
| 46 | spans closure | (e) | 239 | 0.1725 | 0.5177 | 59% | 79% | 1.32 | -0.55 |
| 46 | spans closure | (f) | 239 | 0.1863 | 0.5600 | 95% | 100% | 0.45 | -0.15 |
| 46 | spans closure | (g) | 239 | 0.1878 | 0.5636 | 96% | 100% | 0.42 | -0.15 |
| 46 | no closure | (a) | 111 | 0.1750 | 0.5365 | 100% | 100% | 0.34 | -0.09 |
| 46 | no closure | (d) | 111 | 0.1586 | 0.4959 | 93% | 100% | 0.49 | -0.14 |
| 46 | no closure | (e) | 111 | 0.1420 | 0.4414 | 67% | 89% | 1.08 | -0.31 |
| 46 | no closure | (f) | 111 | 0.1750 | 0.5365 | 100% | 100% | 0.34 | -0.09 |
| 46 | no closure | (g) | 111 | 0.1750 | 0.5365 | 100% | 100% | 0.34 | -0.09 |
| 94 | spans closure | (a) | 59 | 0.2231 | 0.6382 | 92% | 100% | 0.54 | +0.17 |
| 94 | spans closure | (d) | 59 | 0.2174 | 0.6258 | 73% | 97% | 0.76 | +0.21 |
| 94 | spans closure | (e) | 59 | 0.2202 | 0.6383 | 49% | 61% | 1.59 | +0.37 |
| 94 | spans closure | (f) | 59 | 0.2231 | 0.6383 | 92% | 100% | 0.54 | +0.17 |
| 94 | spans closure | (g) | 59 | 0.2237 | 0.6396 | 92% | 100% | 0.53 | +0.16 |

### 3D. Brier by strike offset k, h = 22 (strict, t >= 7 d); K = spot x (1+k)

| rule | k=-1.5% | k=-1.0% | k=-0.5% | k=+0.0% | k=+0.5% | k=+1.0% | k=+1.5% |
|---|---|---|---|---|---|---|---|
| (a) | 0.1474 | 0.2052 | 0.2508 | 0.2485 | 0.1994 | 0.1451 | 0.0972 |
| (d) | 0.1484 | 0.2095 | 0.2581 | 0.2490 | 0.1868 | 0.1295 | 0.0851 |
| (e) | 0.1722 | 0.2617 | 0.3123 | 0.2495 | 0.1693 | 0.1328 | 0.0906 |
| (f) | 0.1475 | 0.2053 | 0.2507 | 0.2485 | 0.1995 | 0.1452 | 0.0973 |
| (o) | 0.1462 | 0.2084 | 0.2586 | 0.2490 | 0.1871 | 0.1297 | 0.0846 |
| freq event true | 0.83 | 0.71 | 0.54 | 0.30 | 0.22 | 0.14 | 0.09 |

### 3E. How many independent samples, and paired block-bootstrap CIs on loss differences (t >= 7 d)

| sample | h | N overlapping | independent blocks = trading hours in window / h | bootstrap block (h) | brier a-e | brier d-e | brier a-d | brier f-a | brier b-a | brier c-a | brier i-d |
|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | 22 | 436 | 17 | 38 | -0.0135 [-0.0411, +0.0126] | -0.0174 [-0.0361, +0.0008] | +0.0039 [-0.0053, +0.0121] | +0.0001 [-0.0001, +0.0002] | +0.0008 [-0.0003, +0.0021] | +0.0007 [-0.0008, +0.0022] | +0.0013 [-0.0008, +0.0039] |
| strict | 46 | 350 | 8 | 70 | +0.0198 [-0.0036, +0.0370] | +0.0067 [-0.0109, +0.0195] | +0.0131 [+0.0073, +0.0175] | +0.0001 [+0.0000, +0.0001] | +0.0011 [+0.0001, +0.0024] | +0.0020 [+0.0010, +0.0029] | +0.0026 [+0.0010, +0.0046] |
| strict | 94 | 59 | 4 | 143 | +0.0028 [CI n/a: < 4 blocks] | -0.0028 [CI n/a: < 4 blocks] | +0.0057 [CI n/a: < 4 blocks] | +0.0000 [CI n/a: < 4 blocks] | +0.0004 [CI n/a: < 4 blocks] | +0.0007 [CI n/a: < 4 blocks] | +0.0007 [CI n/a: < 4 blocks] |
| lenient | 22 | 499 | 17 | 36 | -0.0187 [-0.0449, +0.0055] | -0.0207 [-0.0381, -0.0042] | +0.0020 [-0.0066, +0.0097] | +0.0001 [-0.0001, +0.0001] | +0.0008 [-0.0005, +0.0020] | +0.0007 [-0.0009, +0.0020] | +0.0010 [-0.0012, +0.0033] |
| lenient | 46 | 476 | 8 | 66 | +0.0087 [-0.0179, +0.0275] | -0.0011 [-0.0206, +0.0127] | +0.0098 [+0.0027, +0.0149] | +0.0001 [+0.0000, +0.0001] | +0.0006 [-0.0002, +0.0017] | +0.0014 [+0.0002, +0.0025] | +0.0017 [-0.0001, +0.0035] |
| lenient | 94 | 428 | 4 | 126 | -0.0238 [CI n/a: < 4 blocks] | -0.0233 [CI n/a: < 4 blocks] | -0.0005 [CI n/a: < 4 blocks] | -0.0000 [CI n/a: < 4 blocks] | -0.0003 [CI n/a: < 4 blocks] | +0.0000 [CI n/a: < 4 blocks] | -0.0012 [CI n/a: < 4 blocks] |

| sample | h | N overlapping | independent blocks = trading hours in window / h | bootstrap block (h) | nll a-e | nll d-e | nll a-d | nll f-a | nll b-a | nll c-a | nll i-d |
|---|---|---|---|---|---|---|---|---|---|---|---|
| strict | 22 | 436 | 17 | 38 | -0.1337 [-0.2973, +0.0059] | -0.1439 [-0.2778, -0.0294] | +0.0102 [-0.0188, +0.0357] | +0.0001 [-0.0002, +0.0004] | +0.0018 [-0.0011, +0.0054] | +0.0018 [-0.0021, +0.0058] | +0.0036 [-0.0032, +0.0116] |
| strict | 46 | 350 | 8 | 70 | +0.0588 [-0.0166, +0.1176] | +0.0257 [-0.0360, +0.0736] | +0.0332 [+0.0194, +0.0440] | +0.0002 [+0.0001, +0.0002] | +0.0025 [+0.0003, +0.0056] | +0.0046 [+0.0022, +0.0066] | +0.0071 [+0.0027, +0.0126] |
| strict | 94 | 59 | 4 | 143 | -0.0001 [CI n/a: < 4 blocks] | -0.0125 [CI n/a: < 4 blocks] | +0.0124 [CI n/a: < 4 blocks] | +0.0001 [CI n/a: < 4 blocks] | +0.0007 [CI n/a: < 4 blocks] | +0.0015 [CI n/a: < 4 blocks] | +0.0014 [CI n/a: < 4 blocks] |
| lenient | 22 | 499 | 17 | 36 | -0.1632 [-0.3098, -0.0374] | -0.1677 [-0.2879, -0.0650] | +0.0045 [-0.0214, +0.0275] | +0.0001 [-0.0002, +0.0004] | +0.0019 [-0.0017, +0.0051] | +0.0016 [-0.0027, +0.0052] | +0.0025 [-0.0048, +0.0099] |
| lenient | 46 | 476 | 8 | 66 | +0.0132 [-0.0851, +0.0842] | -0.0112 [-0.0910, +0.0462] | +0.0245 [+0.0060, +0.0376] | +0.0001 [+0.0000, +0.0002] | +0.0014 [-0.0006, +0.0039] | +0.0033 [+0.0004, +0.0058] | +0.0044 [-0.0004, +0.0092] |
| lenient | 94 | 428 | 4 | 126 | -0.0724 [CI n/a: < 4 blocks] | -0.0713 [CI n/a: < 4 blocks] | -0.0012 [CI n/a: < 4 blocks] | -0.0000 [CI n/a: < 4 blocks] | -0.0007 [CI n/a: < 4 blocks] | +0.0001 [CI n/a: < 4 blocks] | -0.0026 [CI n/a: < 4 blocks] |

Entries: mean paired difference in Brier and NLL (two tables) of the 7-strike events (first rule minus second; negative = first better) [95% moving-block bootstrap CI, block = calendar length of the horizon in hours, 2000 resamples]; no CI is given when the sample holds fewer than 4 blocks.

### 3F. Scale of the vol: best multiplier m on rule (a) (min mean NLL) with a block-bootstrap range

| sample | h | N | mean sigma of rule (a) | best m (min NLL) | 95% block-bootstrap range of best m | rms z (moment estimate of m) | NLL at m=1 | NLL at best m |
|---|---|---|---|---|---|---|---|---|
| strict | 22 | 436 | 0.36 | 0.75 | [0.50, 1.05] | 0.71 | 0.5541 | 0.5449 |
| strict | 46 | 350 | 0.37 | 0.40 | [0.30, 0.50] | 0.44 | 0.5523 | 0.4837 |
| strict | 94 | 59 | 0.36 | 0.55 | n/a: < 4 blocks | 0.57 | 0.6382 | 0.6226 |
| lenient | 22 | 499 | 0.36 | 0.80 | [0.60, 1.15] | 0.79 | 0.5653 | 0.5603 |
| lenient | 46 | 476 | 0.36 | 0.50 | [0.35, 0.70] | 0.58 | 0.5726 | 0.5345 |
| lenient | 94 | 428 | 0.37 | 0.90 | n/a: < 4 blocks | 0.63 | 0.6651 | 0.6647 |

Mean NLL of rule (a) x m (strict):

| h | m=0.40 | m=0.50 | m=0.60 | m=0.70 | m=0.80 | m=0.90 | m=1.00 | m=1.10 | m=1.20 | m=1.30 | m=1.50 | m=2.00 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 22 | 0.6212 | 0.5703 | 0.5509 | 0.5451 | 0.5457 | 0.5492 | 0.5541 | 0.5594 | 0.5649 | 0.5702 | 0.5800 | 0.5996 |
| 46 | 0.4837 | 0.4914 | 0.5045 | 0.5181 | 0.5308 | 0.5422 | 0.5523 | 0.5612 | 0.5691 | 0.5761 | 0.5878 | 0.6082 |
| 94 | 0.6308 | 0.6230 | 0.6233 | 0.6264 | 0.6303 | 0.6343 | 0.6382 | 0.6419 | 0.6452 | 0.6483 | 0.6537 | 0.6641 |

### 3G. Realised vol by horizon: does hourly vol scale with sqrt(time)?

RMS of ln(S_T/S_t) over h trading hours (windows whose endpoint candles exist, any start from the first candle that is not inside the closure, closure hours skipped in the clock but their price change included), annualised with sqrt(8760/h); VR = variance ratio vs h x 1-hour variance (1 = random walk); n independent = trading hours / h; 95% CI by chi-square with that many degrees of freedom (ignores fat tails, so too narrow).

| metal | h (trading hours) | N windows (overlapping) | n independent | realised vol (ann.) | 95% CI (chi2) | VR |
|---|---|---|---|---|---|---|
| Gold | 1 | 489 | 499 | 0.349 | [0.328, 0.372] | 1.00 |
| Gold | 2 | 487 | 249 | 0.354 | [0.325, 0.388] | 1.03 |
| Gold | 4 | 485 | 124 | 0.371 | [0.330, 0.424] | 1.13 |
| Gold | 6 | 483 | 83 | 0.373 | [0.324, 0.440] | 1.14 |
| Gold | 12 | 477 | 41 | 0.362 | [0.298, 0.462] | 1.08 |
| Gold | 22 | 467 | 22 | 0.323 | [0.250, 0.457] | 0.86 |
| Gold | 46 | 444 | 10 | 0.270 | [0.189, 0.475] | 0.60 |
| Gold | 94 | 396 | 5 | 0.227 | [0.142, 0.558] | 0.43 |
| Silver | 1 | 490 | 499 | 0.663 | [0.624, 0.707] | 1.00 |
| Silver | 2 | 489 | 249 | 0.664 | [0.610, 0.728] | 1.00 |
| Silver | 4 | 487 | 124 | 0.691 | [0.615, 0.789] | 1.09 |
| Silver | 6 | 485 | 83 | 0.695 | [0.603, 0.819] | 1.10 |
| Silver | 12 | 479 | 41 | 0.698 | [0.575, 0.890] | 1.11 |
| Silver | 22 | 469 | 22 | 0.626 | [0.484, 0.886] | 0.89 |
| Silver | 46 | 446 | 10 | 0.540 | [0.377, 0.947] | 0.66 |
| Silver | 94 | 398 | 5 | 0.458 | [0.286, 1.124] | 0.48 |

Lag-1 autocorrelation of consecutive hourly trading returns:

| metal | pairs | rho1 | approx 95% band under independence |
|---|---|---|---|
| Gold | 480 | -0.019 | +/-0.089 |
| Silver | 481 | -0.017 | +/-0.089 |
| Platinum | 473 | +0.006 | +/-0.090 |
| Palladium | 473 | -0.029 | +/-0.090 |

### 3H. How far does a relative vol error move the fair? (h = 22, sigma = 0.30, strikes k from spot; fair = bot's prob_above)

| strike k | P(above) at 30% | vol -30% | vol -15% | vol +15% | vol +30% |
|---|---|---|---|---|---|
| -1.5% | 0.841 | +8.3c | +3.9c | -3.4c | -6.3c |
| -1.0% | 0.746 | +8.3c | +3.7c | -2.9c | -5.3c |
| -0.5% | 0.628 | +5.3c | +2.2c | -1.7c | -3.0c |
| +0.0% | 0.497 | +0.1c | +0.0c | -0.0c | -0.1c |
| +0.5% | 0.367 | -5.1c | -2.1c | +1.6c | +2.8c |
| +1.0% | 0.252 | -8.1c | -3.5c | +2.8c | +5.0c |
| +1.5% | 0.159 | -8.1c | -3.8c | +3.3c | +6.1c |

(sd of the 22-trading-hour move at 30% vol = 1.50%)

Effect of adding one full weekend of variance (22 h horizon, max over the 7 strikes of |change in fair|):

| base | add (0.19%)^2 | add (0.30%)^2 | add (0.43%)^2 |
|---|---|---|---|
| sigma 0.20, sd 1.00% | sd 1.02%, max fair shift 0.43c | sd 1.05%, max fair shift 1.05c | sd 1.09%, max fair shift 2.06c |
| sigma 0.25, sd 1.25% | sd 1.27%, max fair shift 0.27c | sd 1.29%, max fair shift 0.66c | sd 1.32%, max fair shift 1.33c |
| sigma 0.30, sd 1.50% | sd 1.52%, max fair shift 0.19c | sd 1.53%, max fair shift 0.48c | sd 1.56%, max fair shift 0.97c |

### 3I. Synthetic-market check (NOT real prices): if the ladder were priced at one constant trading-clock vol, what would each rule's fair have earned?

The only ladder we observe is KXGOLDD of Dec 21 (S4: trading-clock implied vol median 0.256). Take that as the 'market' vol for every sample (p_mkt = lognormal fair at 0.256 on the same clock), buy the cheaper side with ask = p_mkt (no spread) plus the taker fee 0.07 p (1-p) when |rule fair - p_mkt| >= 5c (the bot's edge_min), strikes k in the same 7, h = 22 trading hours, strict samples, t >= 7 d. 'bumped' = the bot's rule: buy YES only if the fair at vol x 0.85 beats the ask by 5c, buy NO only if 1 - fair at vol x 1.15 does. This is a stress test of the rules against a market that is itself a lognormal, not evidence about real mispricing.

| h | rule | entry | trades (sample x strike, overlapping) | share of cells traded | mean P&L per contract incl. fee | 95% block-bootstrap range |
|---|---|---|---|---|---|---|
| 22 | (a) | plain | 1902 | 62.3% | -0.8c | [-6.8c, +6.5c] |
| 22 | (a) | bumped | 606 | 19.9% | -2.1c | [-7.6c, +7.4c] |
| 22 | (d) | plain | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 22 | (d) | bumped | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 22 | (e) | plain | 2616 | 85.7% | -1.1c | [-8.7c, +6.3c] |
| 22 | (e) | bumped | 2616 | 85.7% | -1.1c | [-8.8c, +6.0c] |
| 22 | (o) | plain | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 22 | (o) | bumped | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 46 | (a) | plain | 1278 | 52.2% | -15.4c | [-22.6c, -7.1c] |
| 46 | (a) | bumped | 328 | 13.4% | +1.4c | [-16.5c, +11.0c] |
| 46 | (d) | plain | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 46 | (d) | bumped | 0 | 0.0% | +0.0c | [+0.0c, +0.0c] |
| 46 | (e) | plain | 2100 | 85.7% | +8.0c | [+1.5c, +12.5c] |
| 46 | (e) | bumped | 2100 | 85.7% | +8.0c | [+1.9c, +12.6c] |
| 46 | (o) | plain | 2100 | 85.7% | +8.0c | [+1.6c, +12.5c] |
| 46 | (o) | bumped | 2100 | 85.7% | +8.0c | [+1.5c, +12.6c] |


**Reading (what the evidence supports).**
1. **0.12 is wrong at the 22 h horizon and the evidence is significant.** NLL 0.688 vs 0.544 for (d) (difference -0.144, bootstrap [-0.278, -0.029] strict; [-0.288, -0.065] lenient); coverage 37% / 56%; the realised 22 h move had std 2.0 times the model's. Even the in-sample best constant is 0.263 (strict) / 0.280 (lenient), 2.2-2.3 times 0.12.
2. **Raw hourly trailing vol (a, b, c: 0.365-0.381 on average) is too high at 22 h and above.** Std of z 0.69 / 0.66 / 0.64 at 22 h (95% CI of 0.69: [0.52, 1.03], which only just contains 1), 0.42 at 46 h and 0.54 at 94 h (CI [0.28, 0.80] at 46 h, excludes 1). (a), (b) and (c) are indistinguishable (Brier differences at most 0.002; 7 d vs 14 d vs 30 d). Section 3G shows why: hourly vol is flat out to 12 hours (0.35-0.37) then falls (0.32 at 22 h, 0.27 at 46 h, 0.23 at 94 h, with wide CIs; silver the same shape).
3. **(d) is the best-calibrated leak-free rule at 22 h:** coverage 68% / 94%, std z 0.96 [0.72, 1.44], NLL 0.5439, Brier 0.1809. Its lead over (a) is not significant (NLL difference (a)-(d) +0.010, [-0.019, +0.036]). At 46 h it still over-predicts (std z 0.59, 93% / 97%) but beats (a) significantly (Brier (a)-(d) +0.013 [+0.007, +0.018]). (d) works because its mean level (0.257) happens to match the sample's best constant (0.263) at 22 h, not because the 7-day input forecasts well: the weight on 0.15 is doing the work. At 46 h and 94 h the sample's best constants (0.145 and 0.185 strict; 0.175 and 0.323 lenient) are unstable and 0.12 scores as well as anything (46 h: (e) Brier 0.163 vs (d) 0.170, difference not significant); with 8 and 4 independent blocks nothing can be concluded there.
4. **Weekend add-on: no measurable effect.** (f) and (g) change nothing: Brier 0.1849 / 0.1855 vs 0.1848 for (a). Samples spanning the closure were slightly more dispersed than those that do not (std z 0.74 vs 0.63 for (a) at 22 h) but the gap variance is tiny against the 22 h variance, so the add-on cannot be seen in 17 blocks.
5. **Power.** The 95% bootstrap ranges of the 22 h Brier differences are 0.017 wide for (a) vs (d) and 0.054 wide for (a) vs (e). The sample can rank 0.12 (bad) against the rest, not (a) against (d), and cannot tell a model with a 1-2c edge from one with none. 3I (a synthetic market priced at the one observed implied vol) shows the same: mean P&L per contract between -0.8c and -2.1c at 22 h with 95% ranges about 13-15c wide. At 46 h the same exercise gives (a) -15.4c [-22.6c, -7.1c] and (e) +8.0c [+1.5c, +12.6c]: that is the sample's low 46 h realised vol (best constant 0.145) speaking, not a property of the rules; it flips sign with the horizon and is not evidence for 0.12.
6. **Regime caveat.** One 3-week test window in which gold made a high (about 3,800 on Dec 4-6) and fell back to 3,660, and weekly vol dropped from 0.40 to 0.25. The in-sample best constant moves from 0.263 (strict) to 0.280 (lenient) at 22 h and from 0.185 to 0.323 at 94 h: do not read any of these as stable parameters.

## 4. Ladder-implied vol vs realised (data/snaps)

Each snapshot: fit one vol to the rung mids (YES (bid + ask) / 2, spread <= 5c, mid 3c to 97c, "greater" rungs, 16-22 rungs on KXGOLDD, 5-10 on KXGOLDW) by least squares on probability, spot = perp ref / 0.001, lognormal fair as in the bot. Two clocks: calendar hours to close, and trading hours (calendar hours minus the Fri 22:00 - Sun 23:00 closure). The third column adds the weekend gap variance (RMS 0.177%, section 2) pro rata to the closure hours left. There is **one KXGOLDD event** in `data/snaps` (the Mon Dec 21 22:00 UTC close, 48 snapshots from Sat 23:36 to Sun 23:30) and one KXGOLDW event (Thu Dec 24 18:45 UTC). No ladder in the snapshots has settled.

### 4. KXGOLDD: ladder-implied vol per snapshot (48 snapshots Sat 12-19 23:36 to Sun 12-20 23:30 UTC; close Mon 12-21 22:00)

Fit: one vol minimising the squared error between rung mids (YES bid/ask mid, spread <= 5c, mid 3c-97c, 'greater' rungs) and the lognormal fair, spot = perp ref / 0.001. 'cal' = calendar hours to close; 'trading' = calendar hours minus the Fri 22:00-Sun 23:00 closure; 'trading + weekend add-on' = trading-clock vol after adding the RMS reopen gap variance (0.177%)^2 x closure hours/49.

| snapshot UTC | spot (ref/0.001) | perp mid/0.001 | rungs | cal h | trading h | implied vol cal | implied vol trading | implied vol trading + wknd add-on | fit rmse (c) | free-centre offset $ | vol with free centre |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Sat 12-19 23:36 | 3657.9 | 3660.1 | 16 | 46.4 | 23.0 | 0.177 | 0.252 | 0.251 | 1.77 | +0.8 | 0.252 |
| Sun 12-20 01:38 | 3658.6 | 3659.7 | 16 | 44.4 | 23.0 | 0.179 | 0.248 | 0.247 | 1.86 | +0.6 | 0.248 |
| Sun 12-20 03:39 | 3654.6 | 3656.2 | 18 | 42.3 | 23.0 | 0.204 | 0.277 | 0.276 | 2.18 | +0.1 | 0.277 |
| Sun 12-20 05:41 | 3654.4 | 3655.9 | 18 | 40.3 | 23.0 | 0.208 | 0.276 | 0.275 | 2.32 | +0.4 | 0.276 |
| Sun 12-20 07:45 | 3655.2 | 3656.0 | 18 | 38.2 | 23.0 | 0.212 | 0.273 | 0.273 | 2.17 | -0.4 | 0.273 |
| Sun 12-20 09:47 | 3655.0 | 3656.1 | 18 | 36.2 | 23.0 | 0.203 | 0.255 | 0.255 | 1.92 | +0.7 | 0.256 |
| Sun 12-20 11:48 | 3654.8 | 3656.0 | 18 | 34.2 | 23.0 | 0.208 | 0.254 | 0.253 | 1.87 | +0.8 | 0.254 |
| Sun 12-20 13:49 | 3655.4 | 3658.2 | 19 | 32.2 | 23.0 | 0.217 | 0.256 | 0.256 | 2.04 | +0.5 | 0.256 |
| Sun 12-20 15:52 | 3655.1 | 3657.5 | 19 | 30.1 | 23.0 | 0.226 | 0.258 | 0.258 | 2.01 | +1.0 | 0.259 |
| Sun 12-20 17:55 | 3656.0 | 3657.8 | 19 | 28.1 | 23.0 | 0.231 | 0.256 | 0.256 | 2.15 | +1.3 | 0.256 |
| Sun 12-20 19:56 | 3657.4 | 3658.6 | 19 | 26.1 | 23.0 | 0.236 | 0.251 | 0.251 | 1.94 | +0.3 | 0.251 |
| Sun 12-20 21:58 | 3656.5 | 3658.0 | 20 | 24.0 | 23.0 | 0.244 | 0.249 | 0.249 | 2.10 | +1.3 | 0.249 |
| Sun 12-20 23:30 | 3667.3 | 3668.9 | 18 | 22.5 | 22.5 | 0.258 | 0.258 | 0.258 | 1.83 | +0.6 | 0.258 |

Across the 48 snapshots: implied vol (calendar) median 0.210, min 0.177, max 0.258; trading-clock median 0.256 (min 0.247, max 0.277); trading clock + weekend add-on median 0.255 (min 0.247, max 0.276).

Fit rmse of the one-vol model over the snapshots (cents): median 1.94, max 2.32. Free-centre offset (ladder centre minus perp ref, $/oz): median +0.7, min -0.5, max +1.3; perp mid minus ref: median +1.5.

Trailing realised trading-hour vol at the moment of the snapshots (latest candle Sat 12-19 23:00; the whole day is closure so it is the same number all day): 7d = 0.250, 14d = 0.308, 30d (expanding, all 29.9 d available) = 0.349; live-bot rule (d) on these data = 0.200; live bot's number = 0.120.

| median implied | value | / realised 7d | / realised 14d | / realised 30d | / rule (d) | / 0.12 |
|---|---|---|---|---|---|---|
| implied calendar | 0.210 | 0.84 | 0.68 | 0.60 | 1.05 | 1.75 |
| implied trading clock | 0.256 | 1.02 | 0.83 | 0.73 | 1.28 | 2.13 |
| implied trading + wknd add-on | 0.255 | 1.02 | 0.83 | 0.73 | 1.28 | 2.13 |

Rung detail at the last snapshot (Sun 12-20 23:30): market mid vs lognormal fair on the trading clock (22.5 trading h, spot 3667.3) under several vols; positive = market above model.

| strike | bid/ask | mid | mid - fair (c) at realised 7d 0.250 | mid - fair (c) at rule (d) 0.200 | mid - fair (c) at 0.12 0.120 | mid - fair (c) at implied 0.258 |
|---|---|---|---|---|---|---|
| 3548 | 0.95/0.99 | 0.970 | -2.5 | -2.9 | -3.0 | -2.4 |
| 3568 | 0.96/0.97 | 0.965 | -2.0 | -3.2 | -3.5 | -1.7 |
| 3578 | 0.95/0.96 | 0.955 | -1.9 | -3.7 | -4.5 | -1.5 |
| 3588 | 0.94/0.95 | 0.945 | -1.2 | -3.9 | -5.5 | -0.7 |
| 3598 | 0.89/0.92 | 0.905 | -2.8 | -6.5 | -9.4 | -2.2 |
| 3608 | 0.86/0.87 | 0.865 | -3.5 | -8.1 | -13.1 | -2.7 |
| 3618 | 0.81/0.86 | 0.835 | -2.1 | -7.3 | -15.2 | -1.3 |
| 3628 | 0.78/0.81 | 0.795 | -0.6 | -6.0 | -16.7 | +0.2 |
| 3638 | 0.74/0.75 | 0.745 | +1.1 | -3.9 | -16.1 | +1.7 |
| 3648 | 0.67/0.68 | 0.675 | +1.6 | -2.2 | -13.1 | +2.1 |
| 3658 | 0.60/0.62 | 0.610 | +3.3 | +1.3 | -5.1 | +3.6 |
| 3668 | 0.51/0.53 | 0.520 | +2.9 | +3.0 | +3.4 | +2.8 |
| 3678 | 0.41/0.43 | 0.420 | +1.3 | +3.5 | +10.5 | +1.1 |
| 3688 | 0.32/0.33 | 0.325 | -0.1 | +3.7 | +14.8 | -0.6 |
| 3698 | 0.24/0.25 | 0.245 | -0.8 | +4.1 | +16.0 | -1.5 |
| 3708 | 0.18/0.19 | 0.185 | -0.5 | +4.8 | +15.0 | -1.3 |
| 3718 | 0.13/0.14 | 0.135 | -0.3 | +4.8 | +12.3 | -1.1 |
| 3738 | 0.06/0.07 | 0.065 | -0.0 | +3.6 | +6.4 | -0.6 |

What the bot's entry rule would take at the last snapshot: buy YES at the ask if fair(vol x (1-bump)) - ask - taker fee >= edge_min, buy NO at 1 - bid if (1 - fair(vol x (1+bump))) - cost - fee >= edge_min (these rungs only: spread <= 5c, mid 3c-97c; the bot also skips asks outside 4c-96c).

| vol rule | vol | bump | edge_min | rungs taken | of rungs | best edge after bump and fee |
|---|---|---|---|---|---|---|
| 0.12 (live) | 0.120 | +/-15% | 0.05 | 12 | 18 | +11.7c |
| 0.12 (live) | 0.120 | +/-30% | 0.05 | 10 | 18 | +10.2c |
| rule (d) now | 0.200 | +/-15% | 0.05 | 0 | 18 | +4.0c |
| rule (d) now | 0.200 | +/-30% | 0.05 | 0 | 18 | +1.3c |
| realised 7d | 0.250 | +/-15% | 0.05 | 0 | 18 | +0.1c |
| realised 7d | 0.250 | +/-30% | 0.05 | 0 | 18 | +0.0c |
| implied | 0.258 | +/-15% | 0.05 | 0 | 18 | +0.1c |
| implied | 0.258 | +/-30% | 0.05 | 0 | 18 | +0.0c |

### 4. KXGOLDW: ladder-implied vol per snapshot (47 snapshots Sat 12-19 23:36 to Sun 12-20 23:30 UTC; close Thu 12-24 18:45)

Fit: one vol minimising the squared error between rung mids (YES bid/ask mid, spread <= 5c, mid 3c-97c, 'greater' rungs) and the lognormal fair, spot = perp ref / 0.001. 'cal' = calendar hours to close; 'trading' = calendar hours minus the Fri 22:00-Sun 23:00 closure; 'trading + weekend add-on' = trading-clock vol after adding the RMS reopen gap variance (0.177%)^2 x closure hours/49.

| snapshot UTC | spot (ref/0.001) | perp mid/0.001 | rungs | cal h | trading h | implied vol cal | implied vol trading | implied vol trading + wknd add-on | fit rmse (c) | free-centre offset $ | vol with free centre |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Sat 12-19 23:36 | 3657.9 | 3660.1 | 5 | 115.1 | 91.8 | 0.196 | 0.219 | 0.219 | 1.22 | +2.5 | 0.223 |
| Sun 12-20 01:38 | 3658.6 | 3659.7 | 5 | 113.1 | 91.8 | 0.201 | 0.223 | 0.223 | 1.06 | +2.4 | 0.227 |
| Sun 12-20 03:39 | 3654.6 | 3656.2 | 5 | 111.1 | 91.8 | 0.200 | 0.220 | 0.220 | 1.62 | +2.9 | 0.224 |
| Sun 12-20 05:41 | 3654.4 | 3655.9 | 6 | 109.1 | 91.8 | 0.205 | 0.223 | 0.223 | 1.59 | +3.1 | 0.227 |
| Sun 12-20 07:45 | 3655.2 | 3656.0 | 7 | 107.0 | 91.8 | 0.207 | 0.223 | 0.223 | 0.79 | +0.7 | 0.224 |
| Sun 12-20 09:47 | 3655.0 | 3656.1 | 7 | 105.0 | 91.8 | 0.209 | 0.224 | 0.223 | 0.91 | +1.9 | 0.227 |
| Sun 12-20 11:48 | 3654.8 | 3656.0 | 7 | 102.9 | 91.8 | 0.212 | 0.224 | 0.224 | 1.22 | +2.8 | 0.229 |
| Sun 12-20 13:49 | 3655.4 | 3658.2 | 7 | 100.9 | 91.8 | 0.214 | 0.224 | 0.224 | 1.06 | +2.2 | 0.228 |
| Sun 12-20 15:52 | 3655.1 | 3657.5 | 7 | 98.9 | 91.8 | 0.212 | 0.220 | 0.220 | 1.16 | +2.6 | 0.224 |
| Sun 12-20 17:55 | 3656.0 | 3657.8 | 7 | 96.8 | 91.8 | 0.215 | 0.221 | 0.220 | 1.24 | +2.8 | 0.225 |
| Sun 12-20 19:56 | 3657.4 | 3658.6 | 7 | 94.8 | 91.8 | 0.220 | 0.223 | 0.223 | 0.85 | +1.1 | 0.225 |
| Sun 12-20 21:58 | 3656.5 | 3658.0 | 7 | 92.8 | 91.8 | 0.221 | 0.223 | 0.223 | 0.79 | +1.2 | 0.225 |
| Sun 12-20 23:30 | 3667.3 | 3668.9 | 10 | 91.2 | 91.2 | 0.227 | 0.227 | 0.227 | 1.19 | +1.6 | 0.227 |

Across the 47 snapshots: implied vol (calendar) median 0.211, min 0.196, max 0.227; trading-clock median 0.222 (min 0.219, max 0.227); trading clock + weekend add-on median 0.222 (min 0.219, max 0.227).

Fit rmse of the one-vol model over the snapshots (cents): median 1.11, max 1.94. Free-centre offset (ladder centre minus perp ref, $/oz): median +2.2, min +0.7, max +4.0; perp mid minus ref: median +1.5.

Trailing realised trading-hour vol at the moment of the snapshots (latest candle Sat 12-19 23:00; the whole day is closure so it is the same number all day): 7d = 0.250, 14d = 0.308, 30d (expanding, all 29.9 d available) = 0.349; live-bot rule (d) on these data = 0.200; live bot's number = 0.120.

| median implied | value | / realised 7d | / realised 14d | / realised 30d | / rule (d) | / 0.12 |
|---|---|---|---|---|---|---|
| implied calendar | 0.211 | 0.84 | 0.68 | 0.60 | 1.05 | 1.75 |
| implied trading clock | 0.222 | 0.89 | 0.72 | 0.64 | 1.11 | 1.85 |
| implied trading + wknd add-on | 0.222 | 0.89 | 0.72 | 0.64 | 1.11 | 1.85 |


**Reading.**
1. **The ladder prices on a trading-time clock.** Calendar-implied vol climbs from 0.177 to 0.258 over the weekend as closure hours elapse (46.4 calendar hours left at the first snapshot, 22.5 at the last); the trading-clock implied vol stays in 0.247-0.277 throughout (23.0 trading hours left until Sunday 23:00, then falling). The "17-25%" in the brief is the same number read on a calendar clock. The bot's trading-time clock is the right basis, and its weekend gap add-on makes no visible difference (0.256 vs 0.255).
2. **Cheap or rich?** On a trading-time basis the KXGOLDD ladder implies 0.256, against realised trading-hour vol of 0.250 (7 d), 0.308 (14 d), 0.349 (30 d): ratio 1.02, 0.83, 0.73. Against the 22-hour horizon realised vol (section 3G: 0.323 over all windows, 95% CI [0.25, 0.46]; in-sample best constant 0.263 / 0.280) the ladder is at 0.79-0.97 of realised. The weekly KXGOLDW implies 0.222 against 94 h realised vol of 0.227 (CI [0.14, 0.56]). Neither number says the ladder is cheap or rich: against the 7-day input it is fair; against the 30-day input it looks cheap by 27%, but that benchmark's 22 h forecasts were too wide in the calibration (std z 0.64-0.69, i.e. realised dispersion 31-36% below the forecast), so "cheap versus the 30-day number" is the bot's old error in a new place.
3. **Rung-level.** At the last snapshot (22.5 trading hours left, spot 3667.3) |mid - fair| is at most 3.6c on every rung at either the realised-7d vol (0.250) or the implied vol (0.258); the one-vol fit has rmse 1.83c (1.94c median over snapshots, max 2.32c). The pattern is systematic but small: at the realised-7d vol, mids sit 1.1-3.3c above fair from 3638 to 3678 and 1.2-3.5c below it from 3548 to 3618 (the market charges more for the downside than a symmetric lognormal). Vs 0.12 the same table shows differences of -16.7c to +16.0c: the old bot's edges.
4. **Centre.** The ladder is centred on the perp ref, not the perp mid: free-centre offset vs ref median +0.7 $/oz (range -0.5 to +1.3) on KXGOLDD, +2.2 on KXGOLDW (+0.7 to +4.0); perp mid minus ref median +1.5. Relative to a 22 h sd of about $46 (1.25% at vol 0.25) these offsets are immaterial; spot = ref / 0.001 is right.
5. **Limits.** One event, 48 snapshots from one 24-hour stretch, mostly during the closure when the perp is frozen at the Friday-evening level: the 48 fits are not independent (the ladder barely moved). Realised vol is as of the last candle (Sat Dec 19 23:00), up to 24 h stale for these snapshots (no trading hours happened in between until Sun 23:00, so the trailing numbers are exact for the trading clock). The ladder resolves at the Pyth 1-minute close of Mon Dec 21 22:00 UTC, which has not happened; perp ref vs the settlement source basis is not testable here. 18 to 22 rungs per fit, taken at mid, one fee schedule. The comparison with the "trailing realised" is a vol-level comparison, not a settled P&L.

## 5. Recommendation for the repaired model

**5.1 Vol estimator.** Use **rule (d) with its inputs fixed**: sigma = max(0.12, 0.5 x sigma_7 + 0.5 x 0.15), where sigma_7 is the trailing-7-day vol of **hourly candle close-to-close returns, trading hours only** (drop every return whose hour lies in Fri 22:00 - Sun 23:00 UTC, and any return spanning a missing candle), from `ctx.perp_hist(PERP, res='hourly', und=True)` (ts is the candle end time; gold and silver have candles through the weekend, so the exclusion has to be explicit; including them gives 0.295 instead of 0.349 on the 30-day window). Annualise as sqrt(mean r^2 x 8760) over trading-hour returns (the same units as the bot's `t_y = trade_s / YEAR_S`). `perp_hist(res='hourly')` also appends the engine's own 30-min mids at hour boundaries after the last candle; apply the same closure exclusion to them. Do not read the 30-minute bars for the estimate: since the relaunch they hold only closure hours (consistent with how 12% arose) and no test here covers them. Why (d): it is the best of the pre-specified leak-free rules at 22 h (coverage 68% / 94%, std z 0.96; the exploratory (i) is similar at 69% / 95%), it beats 0.12 significantly, and the 0.15 anchor corrects the part of the hourly vol that does not carry to a one-day horizon. Why not raw (a), (b), (c): same ranking among themselves but their 22 h forecasts are too wide (std z 0.64-0.69). Today's value: sigma_7 = 0.250, so sigma = 0.200 (the live number was 0.12). That is 22% below the ladder's 0.256 and is the reason a +/-30% band matters (5.3). Window 7 d versus 14 d versus 30 d: indistinguishable in this sample (Brier differences <= 0.002); keep 7 d for responsiveness. The 0.15 anchor and 0.5 weight were not tuned here and no test separates them from (i).

**5.2 Weekend variance add-on.** Add log-variance (0.30%)^2 per full closure (49 hours), pro rata to the closure hours remaining before the Sunday 23:00 UTC reopen, to the horizon variance: sd_total^2 = sigma^2 x trading_hours/8760 + (0.003)^2 x closure_hours_left/49. This sits between the 5-weekend RMS of 0.19% (CI to 0.47%) under the convention the data support and the 0.43% of the alternative reading. Its effect on fair is at most 0.7c at sigma 0.25 and 1.05c at sigma 0.20 (22 h, section 3H), so it is insurance, not an edge: the bot's zero was not the error. Do not add the closure's hourly vol (about 20x too much variance).

**5.3 Vol-bump band: +/-30%, not +/-15%.** The best multiplier on the raw rule at 22 h is 0.75 with a bootstrap range of 0.50 to 1.05 (lenient 0.80, [0.60, 1.15]); NLL is flat within 0.5451-0.5594 for m between 0.7 and 1.1; a +/-15% band is narrower than what 17 blocks can distinguish. A +/-30% error moves fair by 5-8c at the +/-1% strikes (section 3H: -30% gives +8.3c at k = -1.5% and -8.1c at +1.5%). Require the rung to clear the minimum edge at the **worst-case** vol in the band, buying YES only if fair(sigma x 0.7) beats the ask and NO only if 1 - fair(sigma x 1.3) beats its cost; equivalently, trade only when the ladder's implied vol is roughly more than 30% away from sigma on the trading clock, i.e. outside [0.14, 0.26] today for (d) at 0.200 (the ladder's 0.256 is just inside), and outside [0.18, 0.33] at the sample-average 0.257. At the last snapshot this takes 0 of 18 rungs with sigma 0.200, 0.250 or 0.258 (and up to 12 of 18 with 0.12, whose phantom edge survives even +/-30%: 10 of 18, +10.2c).

**5.4 Minimum edge.** Keep edge_min at 0.05 and maker_edge at 0.07, measured **after the +/-30% bump and the taker fee** (fee 0.07 p (1 - p) = 1.75c at 50c; KXGOLDD charges no maker fee). The one-vol fit of the KXGOLDD ladder has an in-sample rmse of 1.8-2.3c per rung, so a 5c edge is about 2.5 times the fit error; LESSONS ("treat an edge above about twice the held-out error as a bug") applies: **an edge above about 0.10 at the central vol is a vol-level disagreement, not a rung mispricing**, and should be skipped for review, not sized by Kelly (judgement, not a tested threshold). Keep the entry at KXGOLDD (22-23 trading hours). **Do not trade KXGOLDW** (91.8 trading hours) with this model until there are at least 60 days of candles: 4 independent blocks at 94 h, the sample's best constant moves between 0.185 and 0.323 depending on how pairs are filtered, and the model's own (d) over-predicts at 94 h (std z 0.76, 59 samples).

**5.5 Verdict on tradable mispricing: no evidence.** (i) The trading-time implied vol 0.256 equals realised 7-day vol 0.250 (ratio 1.02) and sits inside the 22 h horizon vol CI [0.25, 0.46]; (ii) the single-event ladder's rung deviations (|mid - fair| <= 3.6c at the realised or implied vol) are about twice the one-vol fit error (1.8-2.3c), the size LESSONS warns is model error; (iii) no ladder in `data/snaps` has settled, so there is no realised P&L; (iv) with 17 independent 22 h blocks the calibration test cannot separate a 5c model advantage from noise, and the synthetic-market check (3I) ranges are about 14c wide. What the data do show is that the **12% vol was a bug** (phantom edges of up to 16.7c raw, 11.7c after bump and fee, at 0.12 vs the ladder), and that a calibrated model finds no rung worth taking against this ladder. Expect the repaired bot to trade rarely; if it trades a lot, check the vol, not the market.

## 6. Limits and what was not done

- 30 days of one regime (a high then a pullback; 7-day vol 0.40 -> 0.25), a single ladder event, no settled rung outcomes. No reliable claim here about vol beyond 22 trading hours (46 h and 94 h results are shown but rest on 8 and 4 independent blocks).
- Settlement proxy = hourly candle close of the perp. The ladder settles on Pyth 1-minute closes; perp vs index basis not measured here (spot = ref is used in section 4 and the ladder centre agrees to $0.5-1.3 on KXGOLDD).
- Realised vol estimators use close-to-close hourly returns on the perp's trade prices; 30-minute bar vol (what the live bot reads) was not tested (bars cover one day) and may differ.
- The timestamp convention is inferred (section 1.0), not documented; the alternative reading changes the weekend gaps (0.18% -> 0.43% RMS) but not the trading-hour vol or the calibration conclusions (the `--label open` run reproduces 22 h std z 0.69 / 0.96 / 2.01 for (a) / (d) / (e)).
- 3I and the 'edge after bump' table use mids or asks at snapshot time with no queue or latency model; they are checks of the vol rule, not backtests of P&L.
- The pairs for 94 h under "strict" (59) are almost all in a few weeks; "lenient" (428) restores the count but not independence (4 blocks).
- Nothing in this note was committed or pushed.
