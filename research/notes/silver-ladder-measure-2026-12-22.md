# Silver daily ladder (KXSILVERD) measurement: implied vol vs realised, Brier, taker replay (desk P6 quant, 2026-12-22)

Read-only measurement. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched; no orders; no Kalshi account tools; nothing committed. Every number below is pasted from the output of one script, `research/notes/code/p6_silver_ladder_measure.py`.

**Rerun:** `cd /home/claude/kalshi-capital && python3 research/notes/code/p6_silver_ladder_measure.py` (numpy and scipy; about 2 s; deterministic, no random numbers; two consecutive runs were byte-identical). It reads `data/cache/perp_candles.json`, `data/meta/settled.json` and `data/snaps/*/*.json.gz` and imports the helpers `Series`, `closed_hours_between`, `prob_above`, `closed_start` from `research/notes/code/gold_vol_calibration.py`. The data are the recorded 98 frames, 2026-12-19 23:36Z to 2026-12-22 01:23Z; the last candle is the one ending 12-22 00:00Z.

## Sample, honestly

- Only **two** KXSILVERD closes were ever listed in a frame: Mon 12-21 22:00Z and Tue 12-22 22:00Z. The Dec 19 and Dec 20 closes fall on Sat/Sun and never appear (first frame 12-19 23:36Z).
- Only the 12-21 close has happened. **`data/meta/settled.json` holds 17 markets and none is silver**, so there are **zero official KXSILVERD outcomes**. The Brier and P&L parts therefore cannot be done on settled results. As a sensitivity I use a *proxy* outcome (close of the perp hourly candle ending 22:00Z = 42.088 $/oz, rungs within 15 bps dropped as ambiguous, limit fixed before looking). The proxy is the perp's price, not Kalshi's Pyth 1-minute close, and it is one price path: **n = 1 independent day**.
- 98 frames give 118 (frame, close) observations; 69 are index-live (not weekend closure, not the 22:00-23:00Z break). The recorded perp `ref` is frozen over the weekend (2 distinct values in 47 closure frames) and over the break frames I could check (1 identical consecutive pair of 2 frames), so the primary sample drops them; an all-frames version is shown beside it. Consecutive frames are 30 minutes apart and heavily overlapping, so frame counts are not independent samples.
- Conventions: silver level = `ref`/0.1; time to close = perp trading hours (weekend closure Fri 22:00-Sun 23:00Z removed; the 22-23Z daily break is not removed, as in the gold script); candle `ts` is the END time (re-checked in S0: the frame ref is nearer the candle with ts=h, 13.9 bps, than ts=h-1h, 29.5 bps); realised vol uses only candles ending at or before the frame (asserted in code), annualised on the trading clock, 7d and 14d trailing calendar windows; fair is the zero-drift lognormal digital N((ln(S/K) - sd^2/2)/sd).

## Answers

**Q1. Ladder-implied vol by hours to close** (primary = index-live frames; IV = least-squares fit to rung mids within +-1.5 sd of the perp, sd from the frame's 7d realised vol; at least 3 two-sided rungs):

#### PRIMARY: index-live frames, min rungs 3
(obs = (frame, close) pairs; IV needs >= 3 two-sided rungs within +-1.5 sd (sd from 7d realised); IV and RV annualised on the trading clock)

| hours to close (trading clock) | obs | obs with IV | IV median | IV p10 | IV p90 | RV 7d median | RV 14d median | median IV/RV7 | median IV/RV14 | median rungs used | median fit rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | 45 | 45 | 0.437 | 0.423 | 0.456 | 0.444 | 0.552 | 1.001 | 0.796 | 9.0 | 1.0 |
| 6-12h | 12 | 12 | 0.459 | 0.428 | 0.482 | 0.446 | 0.552 | 1.049 | 0.833 | 7.5 | 0.8 |
| 3-6h | 6 | 6 | 0.358 | 0.344 | 0.388 | 0.423 | 0.546 | 0.846 | 0.655 | 5.0 | 1.3 |
| 1-3h | 4 | 4 | 0.288 | 0.271 | 0.316 | 0.422 | 0.545 | 0.682 | 0.528 | 3.5 | 1.9 |
| <1h | 2 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| all | 69 | 67 | 0.436 | 0.360 | 0.462 | 0.443 |  | 0.996 |  |  |  |

- Spearman(hours to close, IV/RV7) = +0.35, Spearman(hours to close, IV) = +0.19 on 67 overlapping obs from 2 close(s) / 3 frame dates (frames are 30 minutes apart and overlap; no p-value is quoted because it would be invalid).
  - close 12-21 22:00Z: 42 obs with IV, IV median 0.438 (min 0.269, max 0.484), RV7 median 0.446, hours-to-close span 1.3-22.5
  - close 12-22 22:00Z: 25 obs with IV, IV median 0.432 (min 0.414, max 0.476), RV7 median 0.423, hours-to-close span 20.6-33.9

- IV is flat and equal to trailing 7d realised vol (IV/RV7 about 1.00-1.05) for more than 6 trading hours to close, then falls: 0.358 at 3-6h, 0.288 at 1-3h (IV/RV7 0.85 and 0.68); nothing is fitted below 1 hour because at most 2 rungs are two-sided there. Against 14d realised (0.55) the ladder is cheap at every horizon (IV/RV14 0.53-0.83).
- A swing like gold's exists in direction (IV falls into the close) but **the 3-6h and 1-3h buckets (6 and 4 observations) all come from one close, 12-21**; the 12-22 close contributes only 20.6-33.9 hours and sits at 0.43. Fit rmse grows from 1.0c to 1.9c in the short buckets with 3-5 rungs on a 1c tick, so those IVs are noisy. I cannot call it systematic from one day.
- Context from the 30 days of candles (descriptive, not used above): realised vol of the three hours covering 19-22Z is 0.424 (63 hourly returns), about the 7d level, not 0.27-0.29. So the late-day ladder IV is below the late-day realised vol of the whole history, but on the one day recorded the last three hours realised only 0.167 (n = 3 hours, see S2), so the ladder was right that day.

#### 1b. Realised vol of the silver perp by covered UTC hour, trading hours only, all 30 days of candles (descriptive; not a forecast, not used above)

| covered UTC hours | hourly returns | annualised vol |
|---|---|---|
| 00-05 | 126 | 0.781 |
| 06-11 | 118 | 0.453 |
| 12-18 | 147 | 0.756 |
| 19-21 (the 3 h before the 22:00Z close) | 63 | 0.424 |
| 22 (daily-break hour) | 17 | 0.101 |
| 23 | 22 | 0.681 |
| all trading hours | 493 | 0.648 |

This is the descriptive realised-vol shape across the day; compare with the ladder IV falling with time to close in S1. (Weekday data only differs from this by the Fri-before-22:00 hours; closure hours are excluded.)

Variants tried for Q1 (all of them; none chosen after looking): A min rungs 2; B all frames including closure/break; C spot = perp bid/ask mid instead of ref. A and C agree with the primary table to within 0.003 on every bucket median; B moves the >12h median from 0.437 to 0.432 (closure frames, stale ref); A adds one fit below 1h (IV 0.201 from 2 rungs, one observation). Full tables in the appendix.

**Q2. Brier at the last frame at least 30 minutes before the close** (proxy outcome, close 12-21 only):

#### S2. Settled outcomes and Brier

- official KXSILVERD results in `data/meta/settled.json`: **0** (the file holds 17 markets, none silver). So the official-outcome Brier has n = 0 rungs, 0 days: **untestable on settled results**.
- KXSILVERD closes recorded in frames: 12-21 22:00Z, 12-22 22:00Z. The Dec 19 and Dec 20 closes were never listed in a frame (Sat/Sun; the first frame is 12-19 23:36 Z).
- close 12-21 22:00Z: proxy closing price (close of the perp hourly candle ending at the close) = 42.088 $/oz
- close 12-22 22:00Z: proxy closing price (close of the perp hourly candle ending at the close) = not yet recorded (the close is after the last candle)

Everything below uses that **perp-candle PROXY, not Kalshi's Pyth 1-minute result**; rungs within 15 bps of the proxy are dropped as ambiguous (limit fixed before looking). It is a sensitivity check only.

- ex-post (uses candles after the frames; context only): realised vol of the final 3 hourly returns before the 12-21 22:00Z close = 0.167 annualised (n = 3 hours, so very noisy), |ln(close candle / candle 3 h earlier)| = 2.9 bps

Close 12-21 22:00Z (proxy 42.088 $/oz; 1 independent day):

| frame rule | frame | rung set | n rungs | Brier (a) ladder mid | Brier (b) perp ref + RV7 | Brier (c) previous-frame ladder IV | IV used in (c) | RV7 used in (b) |
|---|---|---|---|---|---|---|---|---|
| last frame >= 30 min before close (the asked rule) | 12-21 21:16Z (0.73 trading h to close; 21 of 23 rungs one-sided, skipped) | all rungs | 2 | 0.025 | 0.072 | 0.042 | 0.269 (frame 12-21 20:44Z, 3 rungs) | 0.422 |
|  |  | within 1.5 sd | 2 | 0.025 | 0.072 | 0.042 |  |  |
| >= 3 h before (robustness) | 12-21 18:42Z (3.30 trading h to close; 16 of 23 rungs one-sided, skipped) | all rungs | 7 | 0.032 | 0.043 | 0.034 | 0.345 (frame 12-21 18:11Z, 5 rungs) | 0.423 |
|  |  | within 1.5 sd | 4 | 0.055 | 0.075 | 0.059 |  |  |
| >= 6 h before (robustness) | 12-21 15:37Z (6.37 trading h to close; 12 of 23 rungs one-sided, skipped) | all rungs | 11 | 0.041 | 0.044 | 0.046 | 0.454 (frame 12-21 15:07Z, 6 rungs) | 0.431 |
|  |  | within 1.5 sd | 6 | 0.074 | 0.080 | 0.083 |  |  |

Independent days with a proxy outcome: 1 (the later close had not happened at the last frame). Rungs within a day share one price path, so n rungs overstates the evidence; this is not significant and cannot be.

- (a) ladder mid, (b) perp ref with 7d realised vol, (c) ladder IV from the previous frame with an IV. At the asked 30-minute rule only **2 rungs** are two-sided (21 of 23 are one-sided late in the day) and the Brier scores are 0.025 (a), 0.072 (b), 0.042 (c). At 3h (7 rungs) 0.032 / 0.043 / 0.034; at 6h (11 rungs) 0.041 / 0.044 / 0.046. The ladder mid has the lowest Brier at all three leads, by amounts that rest on 2-11 correlated rungs from one price path: **not significant, and one day cannot be**. Official-outcome Brier: n = 0, untestable.

**Q3. Taker replay** (edge = conservative fair - ask - fee, fee = ceil-to-cent(0.07 x 20 x P(1-P)) / 20 per contract, vol x0.85/x1.15, base vol 7d realised):

#### S3. Taker replay

Fee per contract = ceil_to_cent(0.07 x 20 x P x (1-P)) / 20. Edge = (conservative fair) - ask - fee, conservative fair = the worse of vol x0.85 and x1.15 for the side (YES: min of the two fairs; NO: 1 - max). Base vol = 7d trading-hour realised at the frame (the perp-only model, not the ladder). NO ask = 1 - best YES bid.

Fee per contract at P=0.50: 0.0175; at 0.80: 0.0115; at 0.95: 0.0035.

| sample | frames | frame-rung-sides | n>=3c | unique rung-sides | closes | frame dates | ask size>=20 | n>=5c | unique | closes | frame dates | ask size>=20 | max edge $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY: index-live frames, 7d RV, x0.85/x1.15 | 49 | 2207 | 8 | 3 | 1 | 1 | 7 | 5 | 3 | 1 | 1 | 4 | 0.095 |
| all frames (incl. weekend closure and 22-23Z break; ref stale there), 7d RV | 98 | 3018 | 8 | 3 | 1 | 1 | 7 | 5 | 3 | 1 | 1 | 4 | 0.095 |
| variant: index-live frames, 14d RV | 49 | 2207 | 36 | 12 | 2 | 2 | 33 | 17 | 4 | 1 | 1 | 15 | 0.145 |

Primary >= 3c: YES 4, NO 4; by hours-to-close bucket: >12h 0, 6-12h 0, 3-6h 1, 1-3h 4, <1h 3; by close: 12-21 22:00Z 8, 12-22 22:00Z 0
Primary >= 5c: YES 2, NO 3; by hours-to-close bucket: >12h 0, 6-12h 0, 3-6h 1, 1-3h 1, <1h 3; by close: 12-21 22:00Z 5, 12-22 22:00Z 0

**Returns on the perp-candle PROXY outcome** (no official silver result exists; rungs within 15 bps of the proxy dropped; fee included; cents per contract; $ at 20 contracts each):

| sample | threshold | set | opportunities | unresolved (close not yet happened) | ambiguous proxy | scored | mean P&L c/contract | winners/scored | total $ at 20 contracts each |
|---|---|---|---|---|---|---|---|---|---|
| primary | 3c | all frame-rungs (overlapping) | 8 | 0 | 0 | 8 | -11.3 | 0/8 | -18.02 |
| primary | 3c | unique rung-side, first frame | 3 | 0 | 0 | 3 | -19.7 | 0/3 | -11.82 |
| primary | 5c | all frame-rungs (overlapping) | 5 | 0 | 0 | 5 | -14.8 | 0/5 | -14.80 |
| primary | 5c | unique rung-side, first frame | 3 | 0 | 0 | 3 | -19.7 | 0/3 | -11.82 |
| all frames | 3c | all frame-rungs (overlapping) | 8 | 0 | 0 | 8 | -11.3 | 0/8 | -18.02 |
| all frames | 3c | unique rung-side, first frame | 3 | 0 | 0 | 3 | -19.7 | 0/3 | -11.82 |
| all frames | 5c | all frame-rungs (overlapping) | 5 | 0 | 0 | 5 | -14.8 | 0/5 | -14.80 |
| all frames | 5c | unique rung-side, first frame | 3 | 0 | 0 | 3 | -19.7 | 0/3 | -11.82 |
| 14d RV | 3c | all frame-rungs (overlapping) | 36 | 2 | 0 | 34 | -14.2 | 1/34 | -96.83 |
| 14d RV | 3c | unique rung-side, first frame | 12 | 2 | 0 | 10 | -13.6 | 1/10 | -27.19 |
| 14d RV | 5c | all frame-rungs (overlapping) | 17 | 0 | 0 | 17 | -14.4 | 0/17 | -49.07 |
| 14d RV | 5c | unique rung-side, first frame | 4 | 0 | 0 | 4 | -18.5 | 0/4 | -14.79 |

Independent closes scored in the primary sample: 1. The same rung recurs across frames, so the overlapping rows are one bet counted many times.

Primary edge distribution over 2207 frame-rung-sides (cents): p50 -3.4, p90 -1.1, p99 0.9, max 9.5; share >= 0c: 2.8%, >= 1c: 1.0%, >= 2c: 0.5%.

**Spread of rungs within 1 sd of the perp (index-live frames, two-sided quotes)**: n = 324 rung-frames; spread in cents: mean 1.81, median 1.0, p25 1.0, p75 3.0, max 4.0; share with spread <= 2c: 58%. Taker fee at P=0.5 is 1.75c per contract. Median |model fair(7d RV) - ladder mid| on the same rungs: 1.1c (p90 3.8c).

| hours to close | rung-frames within 1 sd | median spread c | mean spread c |
|---|---|---|---|
| >12h | 238 | 1.0 | 1.84 |
| 6-12h | 57 | 1.0 | 1.75 |
| 3-6h | 20 | 1.5 | 1.85 |
| 1-3h | 7 | 2.0 | 1.71 |
| <1h | 2 | 1.0 | 1.00 |

- Primary: of 2207 frame-rung-sides, 8 reach 3c and 5 reach 5c, which are 3 distinct rung-sides (YES on the nearest out-of-the-money rung above the perp, NO on a rung one step (0.25) below it, NO on the at-the-money rung), on **one** close and one frame date, all inside the final 3.3 trading hours of the 12-21 close, none on the 12-22 close. All three types are "ladder prices lower vol than the 7d number" trades, which is the same feature as the IV decline in Q1.
- On the proxy outcome all 8 / 5 overlapping opportunities lost (0/8, 0/5; mean -11.3c and -14.8c per contract after fee; 3 unique rung-sides -19.7c). With the 14d vol variant (higher vol, so more tail buying) 36 opportunities at 3c (2 on the unresolved 12-22 close, 34 scored, 1 winner, mean -14.2c) and 17 at 5c (0 winners, mean -14.4c); 12 and 4 unique rung-sides respectively. These are one day, one price path, and the overlapping rows count the same bet many times; they say the edge did not show up on the one day available, not that it does not exist.
- Typical rung spread within 1 sd: median 1.0c, mean 1.81c, p75 3c (n = 324 rung-frames); the taker fee is 1.75c per contract at P=0.5, so a taker who holds to settlement pays about half the spread plus the fee: 2.3c at the median spread and 3.3c at the p75 spread (my arithmetic on the two numbers above) before any edge. Median gap between the 7d-vol model and the ladder mid on those rungs is 1.1c (p90 3.8c), i.e. the same size as the cost; the model clears cost on only 2.8% of frame-rung-sides at all (p99 +0.9c).

**Q4. Verdict.** Untestable on settled results (`settled.json` holds no KXSILVERD result and only one of the two listed closes has happened), and in this sample there is no evidence of an exploitable silver ladder mispricing: the ladder's implied vol equals the 7d realised vol until about 6 hours to close, and the only model-versus-ladder gaps above the 3c bar are 8 frame-rungs on three rung-sides in the last 3 hours of one close, which all lost on the proxy outcome. With n = 1 independent day this neither confirms nor rules out the late-day vol decline, which needs many more completed closes with official results and two-sided rungs near the close.

## What I could not verify

- Official KXSILVERD results (not in `settled.json`); the Pyth 1-minute close at 22:00Z (proxy is the perp hourly candle close); whether the perp `ref` equals the Pyth silver feed (basis unmeasured here).
- Whether the 22:00-23:00Z break freezes the index every day (2 frames only); the 22:00-23:00Z hour is counted as trading time in the horizon, as in the gold script, which matters only for the 2 frames taken inside the break.
- The ladder's `fee` field (`['k', 1.0, 0]`) was not decoded; the task's fee formula was used. Quote sizes (`ybs`/`yas`) are used only to count opportunities with at least 20 contracts on the ask; I did not walk the book.
- Late-day rungs are mostly one-sided (21 of 23 at 21:16Z), which is why the 30-minute Brier has n = 2; I did not impute mids for one-sided rungs.

## Appendix: variant tables for Q1

Variants tried (all printed; none selected):

#### variant A: index-live frames, min rungs 2
(obs = (frame, close) pairs; IV needs >= 2 two-sided rungs within +-1.5 sd (sd from 7d realised); IV and RV annualised on the trading clock)

| hours to close (trading clock) | obs | obs with IV | IV median | IV p10 | IV p90 | RV 7d median | RV 14d median | median IV/RV7 | median IV/RV14 | median rungs used | median fit rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | 45 | 45 | 0.437 | 0.423 | 0.456 | 0.444 | 0.552 | 1.001 | 0.796 | 9.0 | 1.0 |
| 6-12h | 12 | 12 | 0.459 | 0.428 | 0.482 | 0.446 | 0.552 | 1.049 | 0.833 | 7.5 | 0.8 |
| 3-6h | 6 | 6 | 0.358 | 0.344 | 0.388 | 0.423 | 0.546 | 0.846 | 0.655 | 5.0 | 1.3 |
| 1-3h | 4 | 4 | 0.288 | 0.271 | 0.316 | 0.422 | 0.545 | 0.682 | 0.528 | 3.5 | 1.9 |
| <1h | 2 | 1 | 0.201 | 0.201 | 0.201 | 0.422 | 0.543 | 0.477 | 0.370 | 2.0 | 0.6 |
| all | 69 | 68 | 0.436 | 0.347 | 0.462 | 0.443 |  | 0.996 |  |  |  |

#### variant B: ALL frames incl. weekend closure and 22-23Z break (stale ref), min rungs 3
(obs = (frame, close) pairs; IV needs >= 3 two-sided rungs within +-1.5 sd (sd from 7d realised); IV and RV annualised on the trading clock)

| hours to close (trading clock) | obs | obs with IV | IV median | IV p10 | IV p90 | RV 7d median | RV 14d median | median IV/RV7 | median IV/RV14 | median rungs used | median fit rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | 94 | 94 | 0.432 | 0.414 | 0.456 | 0.445 | 0.557 | 0.973 | 0.776 | 8.0 | 1.5 |
| 6-12h | 12 | 12 | 0.459 | 0.428 | 0.482 | 0.446 | 0.552 | 1.049 | 0.833 | 7.5 | 0.8 |
| 3-6h | 6 | 6 | 0.358 | 0.344 | 0.388 | 0.423 | 0.546 | 0.846 | 0.655 | 5.0 | 1.3 |
| 1-3h | 4 | 4 | 0.288 | 0.271 | 0.316 | 0.422 | 0.545 | 0.682 | 0.528 | 3.5 | 1.9 |
| <1h | 2 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| all | 118 | 116 | 0.431 | 0.401 | 0.462 | 0.445 |  | 0.972 |  |  |  |

#### variant C: index-live frames, spot = perp bid/ask mid instead of ref, min rungs 3
(obs = (frame, close) pairs; IV needs >= 3 two-sided rungs within +-1.5 sd (sd from 7d realised); IV and RV annualised on the trading clock)

| hours to close (trading clock) | obs | obs with IV | IV median | IV p10 | IV p90 | RV 7d median | RV 14d median | median IV/RV7 | median IV/RV14 | median rungs used | median fit rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | 45 | 45 | 0.439 | 0.422 | 0.456 | 0.444 | 0.552 | 1.003 | 0.797 | 9.0 | 0.9 |
| 6-12h | 12 | 12 | 0.459 | 0.428 | 0.482 | 0.446 | 0.552 | 1.047 | 0.831 | 7.5 | 0.9 |
| 3-6h | 6 | 6 | 0.360 | 0.344 | 0.388 | 0.423 | 0.546 | 0.850 | 0.659 | 5.0 | 1.4 |
| 1-3h | 4 | 4 | 0.286 | 0.272 | 0.316 | 0.422 | 0.545 | 0.677 | 0.524 | 3.5 | 1.5 |
| <1h | 2 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| all | 69 | 67 | 0.436 | 0.361 | 0.463 | 0.443 |  | 0.996 |  |  |  |

