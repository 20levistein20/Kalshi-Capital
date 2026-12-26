# P6-04 gold/silver ratio: 7-day-window stability of mu and half-life (desk request 2, 2026-12-26, quant P6)

Script: `research/notes/code/p6_ratio_stability.py` (stdlib, read-only on `data/`; `python3 research/notes/code/p6_ratio_stability.py`). Output: `research/notes/code/p6_ratio_stability.out.txt`. Every number in sections 1 to 6 is printed there.
Bot: `strategies/p6_metals/p6_gold_silver_ratio_m1.py` (P6-04, seated 2026-12-21 03:37 UTC, no roster param overrides).
Status of this file: section "Pre-registration" was written BEFORE the script was first run. Sections after it were written after.

## Pre-registration (written before any result was seen)

Known before writing (read from the files, not from any result of this study): the bot's PARAMS are `n_bars` 480, `z_in` 2.0, `z_out` 0.4, `z_stop` 4.0, `hl_min` 3, `hl_max` 300 (bars = hours, `BAR_S` 3600), `hl_stop_mult` 3, `adf_t` -1.0, `hurdle_mult` 1.5, `flat_hours` 2, `no_entry_hours` 6, `min_bars` 96, `max_hold_bars` 336. Its gate is "AR(1) slope b < 0, half-life in [3, 300] h, t(b) <= -1.0". The two earlier notes (funnel and m1 replay, 2026-12-21) used candles from 2026-11-21; the cache has since rolled to 2026-11-26 02:00 to 2026-12-26 01:00, so about 25 of these 30 days were seen by those notes' authors in some form. This is not a fresh sample and is said so in the verdict.

**Data.** `data/cache/perp_candles.json` gold and silver hourly closes (ts = period end, as `engine/perptape.py` documents), `data/meta/perp_bars.json` for the engine's 30-min bars (only from 2026-12-19; used for nothing but a coverage line). Longer perp history: `data/meta/panel/history/candles` holds event-contract candles only and `engine.panel.history_frames` has no perps (FUND/_COMMON say so); the script scans the history ids for perp tickers and prints the count. The ratio is log(gold close / silver close) (contract sizes cancel in z, half-life and t).

**(a) Rolling windows.** Windows of 168 hourly candles, stepped 24 h, anchored so the last window ends at the last candle. In each, AR(1) by OLS of dx on x with x = log ratio, using only steps of exactly 3600 s (a gap breaks the pair). Two step definitions: **A (primary)** every 1-hour step, which is what the bot does; **B (sensitivity)** drop any step whose start or end lies in the bot's closed window (Fri 22:00 to Sun 23:00 UTC). Per window: mu = -a/b, half-life = ln2 / -ln(1+b), t = b/se. Report percentiles of mu (as a ratio), half-life and t, and counts of windows with b < 0, t <= -1.0, half-life in [3, 300] h, and the bot's whole gate (all three).

**(b) Does mu predict?** For each window ending at e, forecast x at e+24 h and e+72 h (the candle at exactly that time; windows without one are dropped). Models: **RW** = x(e). **OU (primary)** = mu + phi^h (x(e) - mu) with phi = 1 + b clipped to [0, 1] (so a window with b >= 0 forecasts as RW). **Constant mu (secondary)** = mu. Statistic: MSE(model) / MSE(RW), below 1 means mu helps. Uncertainty: circular moving-block bootstrap of the per-window squared-error pairs, block length 7 windows (168 h / 24 h step, the overlap), 5,000 resamples, seed 1, 90% interval. Also the count of windows where the model error is smaller. Effective sample: 714 h is about 4.25 weeks, so about 4 independent 168 h windows and about 22 overlapping ones; a result from this is reported as a result from about 4 weeks. Descriptive: mean |mu(k+1) - mu(k)| as a multiple of that window's stationary sd, and max/min of the half-life across windows that pass the gate.

**(c) Out-of-sample replay of the bot's own rule.** The bot's class is imported and its own `fit()` and `on_tick()` run through the real `engine.sdk.Context`. Only the pair cost (flat 12 bps per fill per leg, round trip 51.4 bps of leg notional, hurdle 77.1 bps), free cash (5,000) and a look-ahead assert are replaced. At each hour the history holds candles with ts <= that hour, and the replay asserts it; mu and sd are frozen at entry as the bot does; weekend no-entry window and weekend flat are the bot's own. Entries and exits fill at the decision hour's close, the bot's convention (live it ticks on the book mid). Gross is the exact two-leg P&L in bps of one leg's notional. No funding, no slippage beyond the flat cost, full fills. **Episodes:** round trips are sequential by construction (one position at a time); round trips of the same side whose entry is within 24 h of the previous exit are one episode, net summed (each round trip still pays 51.4). t-stat on episodes = mean / (sd / sqrt(n)), reported only for n >= 3.

**Variants (at most 3, all reported, no others, no tuning):** V1 = bot as is (n_bars 480, z_in 2.0). V2 = z_in 1.5 (the lower edge of the bot's own BANDS), n_bars 480. V3 = n_bars 168, z_in 2.0 (the window of (a); min_bars stays 96). Everything else the bot's PARAMS. For each variant one execution check is also printed: the same replay with every entry and exit one hour later (fill lag). Variant count to be stated: replay runs = 3 variants x 2 fill lags = 6; (a) has 2 step definitions; (b) has 2 models x 2 horizons.

**Verdict rule, fixed now.** The one-line verdict is about the stability of mu and half-life and uses (a) and (b) only:
- **stable** only if all hold: (i) at least 75% of the A windows pass the bot's gate; (ii) among passing windows max half-life / min half-life <= 3; (iii) OU MSE ratio < 1 at both 24 h and 72 h with the bootstrap 90% upper bound < 1.
- **unstable** if (i') fewer than 50% of A windows pass the gate, or (iii') the OU MSE ratio point estimate is >= 1 at both horizons.
- **unproven** otherwise, and also whenever the samples are too small to say, which is stated in numbers.
The replay does not enter the verdict; it enters the Wrong-if assessment. Wrong-if rules and my pre-set reading: (W1) no entry within 5 days of seating (2026-12-21 03:37 to 2026-12-26 03:37 UTC): fires if V1 made no entry in that interval of the replay (and the ledger shows 0 fills, read only); (W2) after 3 round trips cumulative net <= 0, or one trip below -250 bps; (W3) after 6 round trips mean net < +25 bps: if V1 makes fewer round trips than the rule needs in the sample, I say "cannot be evaluated on this data" and give only the rate, no probability.

## 1. Data and coverage (script section 0)

- `data/cache/perp_candles.json`: gold 714 and silver 714 hourly rows, 713 aligned, 2026-11-26 02:00 to 2026-12-26 01:00 UTC (29.96 days = 4.28 weeks). Steps: 707 of 3,600 s, 3 of 7,200 s, 2 of 10,800 s. 200 of the 713 candles are stamped inside the bot's closed window (Fri 22:00 to Sun 23:00), so the perps print through the weekend.
- `data/meta/perp_bars.json`: 326 gold 30-min bars, 2026-12-19 23:30 to 2026-12-26 18:00. Not used.
- Longer perp history: **none.** `data/meta/panel/history/candles` has 120 files (2026-08-22 to 2026-12-19) and 19,686 market ids, 0 of them perps (event contracts only). `engine.panel.history_frames` has no perps. The only perp history is these 30 days, about 4 independent weeks.
- Deviations from the pre-registration, none result-driven: (1) fill-lag changes only the prices, not the decisions, so there are 3 state-machine runs and 6 P&L evaluations (variant x lag), not 6 replay runs. (2) Added after the fact and labelled so in the output: the largest one-step move of mu, the window length at each entry, and the Wrong-if calendar (section 3b). (3) The constant-mu model falls back to the random walk in a window with b >= 0, like the OU model (0 such windows occurred).

## 2. (a) Rolling 168-hour windows (24 windows, ends 2026-12-03 01:00 to 12-26 01:00)

| | A: every 1 h step (bot's convention) | B: closed-window steps dropped |
|---|---|---|
| windows with b < 0 | 24 of 24 | 24 of 24 |
| windows with t <= -1.0 | 23 | 23 |
| half-life in [3, 300] h | 24 | 24 |
| **whole bot gate** | **23 of 24 (96%)** | 23 of 24 (96%) |
| mu as ratio: min / p10 / p50 / p90 / max | 0.8222 / 0.8235 / 0.8513 / 0.8592 / 0.8692 | 0.8217 / 0.8237 / 0.8506 / 0.8631 / 0.8996 |
| half-life h: min / p10 / p50 / p90 / max | 9.7 / 11.3 / 17.8 / 32.2 / 55.4 | 7.9 / 10.6 / 14.3 / 18.1 / 87.8 |
| t: min / p50 / max | -2.99 / -1.77 / -0.81 | -2.72 / -1.72 / -0.41 |
| stationary sd (bps of log ratio), p50 | 106 | 120 |
| half-life max / min among passing windows | 3.37 (32.7 h / 9.7 h) | 4.29 (34.1 h / 7.9 h) |
| range of mu across windows | 556 bps | 905 bps |
| mean \|mu(k+1) - mu(k)\| / sd(k); p90; max | 0.36; 0.89; 2.30 | 0.51; 1.02; 5.25 |
| one-step moves of mu above 1 sd | 2 of 23 | 3 of 23 |

- The one failing window ends 12-15 01:00 (t -0.81 under A, half-life 55.4 h). It is the window that contains the step in mu: the windows ending 12-14 and 12-15 have mu 0.8462 and 0.8692 (A), a move of 2.30 sd of the earlier window. Windows ending 12-03 to 12-10 have mu 0.822 to 0.833; windows ending 12-17 to 12-26 have 0.856 to 0.861.
- So within a week the ratio mean-reverts on a 10 to 33 hour half-life in 23 of 24 windows, but the weekly mean is a level that moved from 0.8249 (window ending 12-10) to 0.8605 (12-17) in one week, and the half-life moved by a factor of 3.4 (A) or 4.3 (B) between windows.
- The two earlier notes' 30-day fit gave a 47 to 60 hour half-life. Seven-day windows give a median of 17.8 h (A). Those are different windows on overlapping data and were not reconciled here.

## 3. (b) Does mu from window k predict the next 24 h / 72 h better than a random walk?

Definition A windows. 23 windows have a 24 h target and 21 have a 72 h target. MSE ratio below 1 means the model beats the last value. 90% interval from the circular block bootstrap (7-window blocks, 5,000 resamples, seed 1).

| Model | h | RMSE model | RMSE random walk | MSE ratio | 90% bootstrap | P(ratio < 1) | closer in |
|---|---|---|---|---|---|---|---|
| **OU (primary)** | 24 | 133.1 bps | 140.3 bps | **0.901** | [0.769, 1.171] | 0.73 | 12 of 23 |
| **OU (primary)** | 72 | 186.9 bps | 168.9 bps | **1.223** | [0.569, 1.518] | 0.23 | 12 of 21 |
| constant mu | 24 | 141.8 bps | 140.3 bps | 1.021 | [0.803, 1.459] | 0.42 | 9 of 23 |
| constant mu | 72 | 189.8 bps | 168.9 bps | 1.262 | [0.552, 1.583] | 0.22 | 12 of 21 |

- At 24 h the OU forecast is 10% lower in MSE than the last value, and the interval contains 1 (upper bound 1.17). At 72 h it is 22% higher (upper bound 1.52). Using mu alone as the forecast is no better than the last value at either horizon.
- The sample is 4.28 weeks. The 24 windows share 6/7 of their data with a neighbour, and the 72 h targets overlap by 2/3. The bootstrap with 7-window blocks has about 3 independent blocks, so its interval is itself rough. Read the table as "no evidence that mu forecasts", not as "mu does not forecast".

## 4. Verdict inputs under the pre-registered rule (script section 4)

| Criterion | Value | Needed for 'stable' |
|---|---|---|
| (i) windows passing the gate (A) | 23 of 24 = 96% | >= 75%: met |
| (ii) half-life max / min among passing windows | 3.37 | <= 3: **not met** |
| (iii) OU MSE ratio, 90% upper bound, h = 24 | 0.901, 1.171 | < 1: **not met** |
| (iii) OU MSE ratio, 90% upper bound, h = 72 | 1.223, 1.518 | < 1: **not met** |
| 'unstable' triggers | gate-pass < 50%: no; MSE ratio >= 1 at both horizons: no (0.901 at 24 h) | |

**Verdict: unproven.** The OU screen holds in 23 of 24 weekly windows (half-life 9.7 to 32.7 h among them), but the half-life varies 3.4-fold, mu stepped 2.3 sd in one day on 12-14 to 12-15, and mu does not forecast the next 24 h or 72 h better than the last value in a sample of about 4 independent weeks.

## 5. (c) Out-of-sample replay of the bot's rule (3 variants, all shown; 6 P&L evaluations)

Cost 51.4 bps per round trip, hurdle 77.1 bps, fills at the decision hour's close. Consistency check: on 580 / 579 / 632 flat hours (V1 / V2 / V3) `on_tick` entered exactly when the stateless gates said so (0 mismatches each). Look-ahead asserts passed on every `perp_hist` call.

| Variant | Entry-signal hours (clusters) | Round trips | Episodes | Net per episode (bps) | Mean net | t-stat on episodes | Lag-1 h mean net (t) |
|---|---|---|---|---|---|---|---|
| **V1 bot as is** (480 h, z_in 2.0) | 36 (7) | 3 | 3 | +191.7, -43.0, +65.2 | +71.3 | 1.05 (2 df) | +90.7 (1.10) |
| V2 z_in 1.5 | 93 (9) | 4 | 3 | -42.7, -108.6, -57.1 | -69.5 | -3.47 (2 df) | -42.5 (-6.95) |
| V3 window 168 h, z_in 2.0 | 7 (3) | 3 | 3 | +191.7, -108.6, +99.2 | +60.8 | 0.68 (2 df) | +112.7 (1.40) |

V2's first two round trips (-291.4 stop-z, +248.8 mean reached, same side, 1 h apart) merge into one episode of -42.7. Round-trip detail, gross, hold and exit reason for each trip is in the output file.

- **V1's three round trips all ran on a shorter window than the bot has live.** The cache starts 2026-11-26 02:00, so the 480-bar window is full only from 2026-12-16 05:00. The V1 entries used 167, 353 and 436 bars. In the part of the sample with the full 480-bar window V1 had 171 eligible hours (7.1 days), all 171 pass the OU gate, and **0 entry signals**. So the 3 trips come from a configuration the bot does not run now, and the configuration it does run (full window) has produced no signal in 7.1 eligible days.
- Exit reasons in V1: 'mean reached' (+191.7), 'weekend flat' (-43.0, z 2.24 to 2.17: held 23 h, the ratio z barely moved), 'time stop' (+65.2, after 87 h, z 2.16 to 1.41). Only 1 of 3 reached z_out.
- With n = 3 episodes (2 degrees of freedom) no t-stat in the table says anything. V1 and V2 differ only in z_in and have opposite signs (+71.3 vs -69.5 per episode): the sign of the replay depends on a choice the sample cannot make.
- Not modelled: funding, spread beyond the flat cost, partial fills, 30-minute ticks, the weekend gap between the last Friday candle and the first Sunday candle beyond what the candles print. The three trips are in-sample for the pass/fail gates (the PARAMS were not tuned by me, but the earlier notes looked at 25 of these 30 days).

## 6. Wrong-if for P6-04 (section 3b of the output)

- **W1, no entry in 5 days: will fire.** Ledger (`data/accounts/P6-04.json`, read only): status active, 0 fills, no position, born 2026-12-21 03:37. V1 replay has 0 entry signals from seating to +5 days (2026-12-26 03:37). The bot's weekend rule blocks entries from Fri 12-25 17:00 (hours_to_weekend 6.0 at 16:00 is the last allowed hour) to Sun 12-27 22:00 inclusive; the first allowed tick is Sun 12-27 23:00. The Referee's idle check (`fund/referee.py` daily_exits, run once per UTC day by `engine/runner.py`) first sees age >= 5 d on the first tick after Sun 12-27 00:00 (age 5.85 d) and retires a bot with no fill, position or resting order. P6-04 cannot fill before then. The Saturday 12-26 00:00 check found age 4.85 d, below 5.
- **W2, after 3 round trips cumulative net <= 0 or one trip below -250 bps:** not firing in the V1 replay (cum +213.9 bps, worst -43.0), but n = 3 and V2 (z_in 1.5) gives -208.4 over 4 trips including one -291.4 stop. W2 will most likely never be tested: W1 retires the bot first.
- **W3, after 6 round trips mean net < +25 bps:** cannot be evaluated; no variant made more than 4 round trips in 29.7 days and V1 made 0 in the last 7.1 eligible days.

## 7. Count of what was looked at

(a) 2 step definitions; (b) 2 models x 2 horizons = 4 cells; (c) 3 variants x 2 fill lags = 6 P&L evaluations (3 state-machine runs). About 14 cells in total, no multiple-testing correction, none dropped. No parameter was tuned; V2 and V3 were fixed in the pre-registration before the first run.

## 8. Limits

- 30 days, one regime with one step in mu, about 4 independent weeks; no longer perp history exists.
- Windows and forecast origins overlap; the bootstrap uses 7-window blocks on 23 windows.
- Fits in (a) and (b) are on the log ratio; the bot's own `fit()` (used in (c)) regresses the ratio level. For a ratio moving 10% the two differ little but were not compared.
- The replay uses candle closes as mid, a flat 51.4 bps, no funding.
