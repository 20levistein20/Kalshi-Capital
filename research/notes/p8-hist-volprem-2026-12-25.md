# P8 (flow and market making): do the commodity ladders price a variance premium? Kalshi history, 2026-12-25

Desk P8, quant. Research only: new files are this note and `p8-hist-volprem-2026-12-25.py` (read-only; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched; no Kalshi account tool and no network call). Rerun: `python3 research/notes/p8-hist-volprem-2026-12-25.py` (about 40 s, deterministic: bootstrap seed 20261225, two runs byte-identical). **Every number below is printed by that script; the raw output is appended unedited as the last section.**

## Pre-registration (fixed before any data was read)
- **H1** the ladders' implied distribution is wider than the realised one (rungs far from the money overpriced): sd of z = (print - c)/s is below 1, and buying NO on far-OTM rungs (selling tails) earns a positive amount after the taker fee.
- **H2** the ladder centre c is biased against the print by a stable amount per underlying: mean z differs from 0 with the same sign in train and test.
- Measure, horizons 1/2/4/8/24 h, fit, bootstrap over events, train (close before 2026-12-01) / test (on or after), the gate (train sd z < 1) and the three thresholds 1.0 / 1.5 / 2.0 are exactly as in the brief. Verdicts use the test split only.
- **Choices I had to make where the brief was silent (declared here, made before looking at results unless marked):** primary fit uses only two-sided rungs with 0.03 < mid < 0.97 (the ">= 4 interior rungs" rule), the ALT fit uses all two-sided rungs; "the last frame at or before close - h" is read literally on the global hourly frame list (a :30 close such as WTI's therefore uses a frame 0.5 h older than nominal, frame lag max 0.75 h); the strike is the market's `strike.floor` (rung = print > floor); one NO ask = 1 - yb, YES ask = ya; an event with no qualifying rung is left out of the trade average. **Added after the first run, as descriptive diagnostics, not verdict-bearing:** a minimum of 5 events before any interval is printed (the first run printed intervals from n = 3, which are meaningless), the trade gate also needs train n >= 5, the pooled cell `ALL` counts as a gate cell, a day-clustered bootstrap for pooled `ALL`, a WTI sensitivity, the natgas event table and the tail-risk arithmetic.
- Tests run: 77 calibration cells with bootstrap CIs (154 intervals, 76 of them verdict-bearing on the test split; about 4 would exclude the null by chance at 5%), 195 bootstrap intervals in all, and 66 trade cells (33 test-split) after the gate let 11 of 60 series x horizon cells through. Nothing was dropped and no variant was chosen.

## Data, and every limitation
1. **Hourly closing quotes, one per hour.** `yb`/`ya` are the best bid and ask at the END of the hour (candles are end-stamped: the candle at `ts = close` carries the last hour's volume and no ask, checked in the script), only for rungs that traded that hour, sizes unknown (0). A rung with no trade in the hour is absent from the frame, so the ladder I fit is the set of rungs that traded. 23% of candle rows are one-sided or empty and are unusable. Far rungs trade rarely, so the far tails are under-sampled exactly where H1 lives.
2. **Depth unknown.** Every trade P&L below assumes a taker fill at the recorded closing quote in any size. No fill model can be applied to candles (the repo says so too). The wing bids (YES bid 1-4c) are the thinnest part of a ladder.
3. **Effective history is 7 weeks, not 4 months, and tiny per series.** Candle files start with closes on 2026-10-29. Of 495 events (series x close) in the 11 series, 212 have any quote; 261 events (Aug 24 to Oct 23) have a print and results but no quote at all. Fitted event-horizons: 57 / 154 / 180 / 200 / 201 at 1 / 2 / 4 / 8 / 24 h. **Test-split n per daily series is 5 to 14 (2h to 24h), per weekly series 0 to 3**; weeklies are not testable (17 each, 8 with quotes, 3 in test). At 1h only 16 test events fit (rungs are mostly one-sided that close to the end).
4. **Events are not independent.** Five or six ladders close at one clock (gold, silver, copper move together; a prior note, `ladderfair-closeclock-2026-12-25.md`, measured about 2.2 independent bets per close-day across five ladders). Event-resampling CIs for pooled `ALL` are therefore too narrow; the day-clustered version is in the appendix (pooled sd z at 2/4/8/24 h: 0.96 [0.72, 1.11], 0.98 [0.73, 1.17], 0.93 [0.70, 1.11], 1.23 [0.96, 1.43]).
5. **Rungs on one close are nested bets.** The trade rule can put 10 to 29 rungs on one event; all win or lose together. The event is the unit and the t-statistics below are clustered by event, but with 7 events and no losing event they are not Gaussian t-values (see section on trades).
6. **The clock of the underlying vs the market close.** Horizons are measured from the market's `close`, not from the observation time in the rule text. Some benchmark futures are struck before the 17:00 ET close (my assumption from general knowledge, not checked against the rule texts); the rule text for the daily WTI names no time (a prior note, `wti-settle-holiday-2026-12-24.md`). I did not and cannot check which moment the Kalshi print uses. If the print is struck before the close, the 1 h and 2 h frames of those series may already contain the answer; the fitted ladders are not pinned (median 10 interior rungs over all horizons, rmse of mids 0.012) so this is not visible as a leak, but it is not excluded.
7. Discrete prints (2 decimals) and a normal CDF; no skew or kurtosis; centre and scale both free (the fit absorbs a common drift, so a "bias" is a bias in c given s).

## Data defects found
- **Duplicate event (WTI 2026-11-03).** `K:KXWTI-26NOV03` (75 markets) and `K:KXWTI-26NOV0314` (40 markets) are the same close (19:30Z) listed under two event ids with ids prefixed `26NOV03-` and `26NOV0314-`; 115 markets, **20 duplicated strikes**. `panel.prints()` therefore lists two events for one close and any per-event count overstates by one. I merge by (series, close) and keep the first sorted id per strike (20 dropped). Train-split event, effect on results negligible.
- **WTI close clock.** All KXWTI events close at the 14:30 ET settle (18:30Z/19:30Z) except **2026-12-18, which closes 23:30Z (18:30 ET)** and is a test event. Removing it moves WTI test sd z at 4h from 0.88 to 0.88 and mean z from -0.27 to -0.20; 24h sd z 1.54 to 1.60 (appendix).
- **No quote before 2026-10-29 closes** although the history holds 4 months of results (261 of 495 events have no candle); the brief and `_COMMON.md` say "about 2 months"; for these 11 series the usable period is 2026-10-29 to 2026-12-18.
- **One-sided/empty rows** 75,971 of 329,151 rows. **No** crossed, locked or out-of-[0,1] quotes among rows with two sides, none after the close (units are dollars, 0-1: confirmed).
- **Non-monotone ladders:** 33 of 792 fitted event-horizons have a mid that rises with strike by more than 2c somewhere (stale closing quotes of rungs that last traded earlier in the hour).
- **Prints:** none missing (0 of 495 events); the result of every one of 21,490 rungs equals (print > strike); no event carries two prints; no print of these 11 series is stamped before its close (the strongly negative `ts - close` values in `prints()` that I saw while exploring belong to the AAA gasoline state events, outside this study).
- Weekly series have 17 events each (8 with quotes): not usable for any per-series verdict.

## Results

### H2, the centre (test split, mean z, 95% bootstrap CI over events)
| series | 2h | 4h |
|---|---|---|
| KXGOLDD | -0.42 [-1.03, +0.20] n=11 | +0.05 [-0.60, +0.73] n=11 |
| KXSILVERD | -0.60 [-1.30, +0.19] n=9 | +0.02 [-0.67, +0.73] n=11 |
| KXCOPPERD | -0.17 [-0.64, +0.37] n=9 | +0.33 [-0.17, +0.86] n=11 |
| KXWTI | -0.05 [-0.59, +0.42] n=13 | -0.27 [-0.71, +0.18] n=14 |
| KXBRENTD | +0.04 [-0.37, +0.39] n=7 | -0.10 [-0.61, +0.34] n=11 |
| KXNATGASD | **+0.44 [+0.04, +0.78]** n=7 | **+0.57 [+0.29, +0.83]** n=7 |
| weeklies | n = 0 | n <= 2: point estimates only (GOLDW +1.07, COPPERW +1.22), no CI |
| pooled | -0.16 [-0.41, +0.08] n=56 | +0.12 [-0.10, +0.34] n=69 |

**H2 verdict: not established.** Pooled mean z is indistinguishable from 0 at every horizon on test (1h 0.00, 2h -0.16, 4h +0.12, 8h +0.03, 24h 0.00) and in basis points of the centre the pooled bias is -1.5 / +11 bp at 2 / 4 h with intervals spanning 0. Two of the 38 verdict-bearing mean-z intervals exclude 0 (natgas daily at 2h and 4h; about 1.9 expected by chance), and natgas's TRAIN mean z at the same horizons is -0.10 and +0.02 (not stable: no same-sign persistence). In the train split the pooled mean z is -0.28 [-0.48, -0.09] at 8h and -0.34 [-0.57, -0.11] at 24h (centre too high), which vanishes in test (+0.03, 0.00): not stable either. The per-series signs flip between train and test for gold, silver, copper, WTI at several horizons. The fund's LESSONS note said the gold ladder-centre offset was not stable in sign (+$6 one day, -$1.7 the next); the history agrees.

### H1, the width (test split, sd z, 95% bootstrap CI over events; calibrated = 1)
| series | 2h | 4h |
|---|---|---|
| KXGOLDD | 1.11 [0.72, 1.33] n=11 | 1.18 [0.68, 1.48] n=11 |
| KXSILVERD | 1.24 [0.62, 1.54] n=9 | 1.25 [0.74, 1.58] n=11 |
| KXCOPPERD | 0.81 [0.38, 1.07] n=9 | 0.93 [0.45, 1.21] n=11 |
| KXWTI | 0.97 [0.37, 1.34] n=13 | 0.88 [0.63, 1.02] n=14 |
| KXBRENTD | **0.57 [0.22, 0.75]** n=7 | 0.82 [0.41, 1.01] n=11 |
| KXNATGASD | **0.54 [0.19, 0.73]** n=7 | **0.40 [0.19, 0.52]** n=7 |
| weeklies | n = 0 | GOLDW 0.68 (n=2), COPPERW 0.08 (n=2): no CI |
| pooled | 0.96 [0.78, 1.10] n=56 | 0.98 [0.83, 1.11] n=69 |

Pooled test sd z by horizon: 1h 0.75 [0.43, 0.99] (n=16: 7 natgas, 6 WTI; a WTI "1h" frame is really 1.5 h before the :30 close), 2h 0.96, 4h 0.98 [0.83, 1.11], 8h 0.93 [0.77, 1.08], **24h 1.23 [1.02, 1.42] (the ladders are too NARROW the day before, the opposite sign)**. Train pooled sd z: 0.89, 1.17, 1.15, 1.10, 1.30. The ALT fit on all two-sided rungs changes the pooled mean z and sd z by at most 0.01 (largest single-series difference 0.14 in mean z, train 24h), so it is not reported separately.

**H1 verdict, pooled: not supported.** No variance risk premium is visible across the commodity ladders: at 2-8 h the pooled sd z is about 0.93-0.98 with intervals spanning 1 in test and above 1 in train; at 24 h it is above 1 in both splits. Only the 1h pooled interval excludes 1 (n=16, 13 of them natgas or WTI, a cell I would not trust). Per series, the metals and WTI daily ladders are not wide (sd z 0.8-1.25, intervals include 1). **Natgas daily is the one series that looks wide**, in both splits and at 1, 2, 4 h (test 0.44 / 0.54 / 0.40, train 0.59 / 0.56 / 0.50; sd z at 8h and 24h is about 1 in test: 1.01, 1.54). Brent daily is wide at 2h in test (0.57, train 0.70) but not at 4h (0.82 test, 0.94 train, interval includes 1) or 24h (1.40). This agrees with the earlier note `ladderfair-closeclock-2026-12-25.md` (natgas implied vol well above the 4h realised). It is a lead on 19 events (12 train + 7 test) of a single series, not an established premium.

### The trade test (taker, hold to settlement, net of the 100-lot fee)
Gate: train sd z < 1 with train n >= 5. 11 of 60 series x horizon cells pass: NATGASD at 1/2/4/8/24 h, BRENTD 2/4h, COPPERW 4/8h, NATGASW 24h, pooled ALL 1h. Full table, all three thresholds, train and test, is in the appendix. Test split, net $ per contract per event (sum over the event's rungs), clustered t, events traded:

| cell | thr 1.0 | thr 1.5 | thr 2.0 |
|---|---|---|---|
| NATGASD 1h | +0.356, t 9.70, 7 ev | +0.153, t 9.07, 7 ev | +0.065, t 8.90, 7 ev |
| NATGASD 2h | +0.520, t 8.65, 7 ev | +0.222, t 6.91, 7 ev | +0.094, t 5.98, 7 ev |
| NATGASD 4h | +0.868, t 10.72, 7 ev | +0.271, t 7.56, 7 ev | +0.101, t 10.51, 7 ev |
| NATGASD 8h | **-1.995**, t -0.69, 7 ev | **-1.314**, t -0.83, 7 ev | -0.080, t -0.45, 6 ev |
| NATGASD 24h | +0.456, t 2.18, 5 ev | +0.108, t 3.49, 5 ev | +0.053, t 1.21, 3 ev |
| BRENTD 2h | +0.139, t 4.42, 7 ev | +0.055, t 22.35, 7 ev | +0.025, t 4.48, 7 ev |
| BRENTD 4h | +0.028, t 0.22, 11 ev (2 losing) | +0.102, t 9.64, 11 ev | +0.047, t 7.00, 11 ev |
| ALL 1h | +0.169, t 2.19 (day-clustered 2.88), 16 ev (1 losing) | +0.050, t 0.75, 16 ev (1 losing) | +0.045, t 6.56, 14 ev |
| COPPERW 4h / 8h | 2 ev (no t) / +0.293, t 9.83, 3 ev | 2 ev / +0.099, t 5.25, 3 ev | 2 ev / +0.037, t 3.46, 3 ev |
| NATGASW 24h | +0.159, t 4.19, 3 ev | +0.040, t 4.91, 3 ev | +0.031, t 10.00, 3 ev |

Per rung the edge is small: at thr 1.5 the mean entry price is 0.97-0.99 (a NO bought at 1 - yb), the fee 0.1-0.2c, and the net +1.5 to +2.3c per rung in the winning cells (-10c per rung at natgas 8h).

**H1 trade verdict: not established; a natgas lead, not an edge.** Reasons, all from the appendix:
1. The positive natgas cells are the same 7 test events seen at five horizons, not 35 observations. All 7 won at 1, 2 and 4 h at every threshold (19 of 19 over train + test at 1-4 h), and the clustered t of 6-11 is an artefact: with no losing event the cross-event variance is tiny and a Gaussian t is meaningless at n = 7. The one-sided 95% upper bound on the per-event loss frequency with 0 losses in 19 events is 17.6%; the stylised loss of a losing event (all rungs lose, mean entry + fee) is -7.8 to -12.4 per event against a win of +0.13 to +0.23, so the break-even loss frequency is only **1.7-1.8%**. Nineteen clean events cannot rule out a loss frequency ten times higher.
2. Losing events exist in the same data. The 8 h cell, from the same gate, lost -10.83 at thr 1.5 (-19.38 at thr 1.0) on one test event (2026-12-03, print 3.682 against centre 3.478, z +2.06) and -1.93 on one train event (2026-11-02, z -1.68): net -1.995 and -1.314 per event on test at thr 1.0 and 1.5. At 4 h the same 2026-12-03 event was a +0.21 winner (z +1.12), so the sign is a matter of which hour you stood in front of the move.
3. Selection: 11 of 60 cells passed a point-estimate gate on tiny train samples; the natgas cells are one gate hit.
4. Fills: depth is unknown; the NO asks at 0.96-0.99 are the YES wing bids at 1-4c, the thinnest quotes on a ladder, and the print clock for natgas is unverified (limitation 6).
5. BRENTD: 4h thr 1.0 is +0.028 (t 0.22, 2 of 11 events lose, worst -0.82); the +0.10 at thr 1.5 depends on the 0 losers in 11 events. ALL 1h thr 1.0 has the t of 2.19 on 16 events with one -0.87 loser, and thr 1.5 gives 0.75.

### What is not established
- Any pooled variance risk premium (H1) or any stable centre bias (H2) in the commodity ladders: pooled sd z about 1 (below 1 only at 1h, above 1 at 24h), pooled mean z about 0.
- Any weekly-ladder statement (n <= 3 events per series in test).
- A natgas edge: 7 test events, 19 in all, no loser at 1-4 h but a loser at 8 h; no depth, no fills, unverified print clock. If someone wants to test it forward: sell far-wing natgas YES rungs 2-4 h before the 17:00 ET close on recorded frames (they carry sizes) and count events, not rungs; the break-even loss frequency is under 2%.
- Anything about the 1h horizon: 16 events pooled.
- That the fit's s is the market's true implied scale: the fit uses only rungs that traded in the hour, and normal-CDF misfit would move sd z.

## Appendix: raw output of `p8-hist-volprem-2026-12-25.py` (unedited)

# P8 history vol-premium study: raw output of p8-hist-volprem-2026-12-25.py

split: train = close < 2026-12-01T00:00Z (1796083200.0), test = on/after. Series: KXGOLDD, KXSILVERD, KXCOPPERD, KXWTI, KXBRENTD, KXNATGASD, KXGOLDW, KXSILVERW, KXCOPPERW, KXBRENTW, KXNATGASW

## Data checks
- hourly frames in history: 1351, first 2026-10-23 22:00:00Z, last 2026-12-19 04:00:00Z
- events (series, close) in the 11 series: 495; with at least one hourly quote row: 212
- duplicate (series, close, strike) markets dropped (first id sorted wins): 20; e.g. [('K:KXWTI-26NOV0314-T100.99', 'K:KXWTI-26NOV03-T100.99'), ('K:KXWTI-26NOV0314-T101.99', 'K:KXWTI-26NOV03-T101.99')]
- events whose rungs carry more than one distinct print: 0
- events built from more than one `event` id: [['K:KXWTI-26NOV03', 'K:KXWTI-26NOV0314']]
- candle rows of the 11 series: {'rows': 329151, 'one_sided_or_empty': 75971}
- events and events-with-candles per series: KXGOLDD 67/29, KXSILVERD 67/28, KXCOPPERD 67/29, KXWTI 81/34, KXBRENTD 64/27, KXNATGASD 64/25, KXGOLDW 17/8, KXSILVERW 17/8, KXCOPPERW 17/8, KXBRENTW 17/8, KXNATGASW 17/8
- rungs whose result disagrees with (print > strike): 0 of 21490
- event ids without a print: 0; prints of the 11 series stamped before the event's close: 0 []
- close clock (UTC) per series: KXGOLDD {'21:00Z': 39, '22:00Z': 27, '19:30Z': 1}; KXSILVERD {'21:00Z': 39, '22:00Z': 27, '19:30Z': 1}; KXCOPPERD {'21:00Z': 39, '22:00Z': 27, '19:30Z': 1}; KXWTI {'18:30Z': 48, '19:30Z': 32, '23:30Z': 1}; KXBRENTD {'21:00Z': 38, '22:00Z': 26}; KXNATGASD {'21:00Z': 38, '22:00Z': 26}; KXGOLDW {'21:00Z': 10, '22:00Z': 6, '19:45Z': 1}; KXSILVERW {'21:00Z': 10, '22:00Z': 6, '19:45Z': 1}; KXCOPPERW {'21:00Z': 10, '22:00Z': 6, '19:45Z': 1}; KXBRENTW {'21:00Z': 10, '22:00Z': 7}; KXNATGASW {'21:00Z': 10, '22:00Z': 7}
- KXWTI events closing 23:30Z (18:30 ET), all others 14:30 ET: ['2026-12-18 23:30Z']
- candle stamp check (ts - close in hours: rows, two-sided rows, Brier of mid vs result, mean hourly volume); a candle stamped at its END has its last hour's volume at ts = close and no ask:
    -3h: 1521 rows, 653 two-sided, Brier 0.0820, mean volume 148.7
    -2h: 1504 rows, 462 two-sided, Brier 0.0901, mean volume 274.7
    -1h: 1542 rows, 294 two-sided, Brier 0.0607, mean volume 352.2
    +0h: 1600 rows, 0 two-sided, Brier 0.0000, mean volume 615.2
- earliest event close with any quote: 2026-10-29; events before that have a print and a result but no quotes

## Skips (event-horizon pairs not fitted)
- 1h: fitted 57; skipped <4 interior rungs: 149, no frame: 261, no quotes in frame: 28
- 2h: fitted 154; skipped <4 interior rungs: 52, no frame: 261, no quotes in frame: 28
- 4h: fitted 180; skipped <4 interior rungs: 27, no frame: 261, no quotes in frame: 27
- 8h: fitted 200; skipped <4 interior rungs: 6, no frame: 261, no quotes in frame: 28
- 24h: fitted 201; skipped <4 interior rungs: 5, no frame: 261, no quotes in frame: 28
- frame lag (target time minus the frame's ts, hours): min 0.00, median 0.00, max 0.75 (0.5 = :30 closes)
- fits: median interior rungs 10, median two-sided rungs 13, median rmse of mids 0.012

## TEST split: mean z (H2, centre bias) and sd z (H1, width), bootstrap 95% CI over events

| series | 1h n | 2h n | 4h n | 8h n | 24h n |
|---|---|---|---|---|---|
| KXGOLDD | 1 | 11 | 11 | 11 | 11 |
| KXSILVERD | 1 | 9 | 11 | 11 | 11 |
| KXCOPPERD | 1 | 9 | 11 | 11 | 11 |
| KXWTI | 6 | 13 | 14 | 14 | 14 |
| KXBRENTD | 0 | 7 | 11 | 11 | 11 |
| KXNATGASD | 7 | 7 | 7 | 7 | 5 |
| KXGOLDW | 0 | 0 | 2 | 3 | 3 |
| KXSILVERW | 0 | 0 | 0 | 2 | 3 |
| KXCOPPERW | 0 | 0 | 2 | 3 | 3 |
| KXBRENTW | 0 | 0 | 0 | 2 | 2 |
| KXNATGASW | 0 | 0 | 0 | 3 | 3 |
| ALL | 16 | 56 | 69 | 78 | 77 |

test mean z:

| series | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| KXGOLDD | -0.76 [n/a, n/a] | -0.42 [-1.03, +0.20] | +0.05 [-0.60, +0.73] | -0.20 [-0.79, +0.33] | +0.02 [-0.64, +0.63] |
| KXSILVERD | -0.37 [n/a, n/a] | -0.60 [-1.30, +0.19] | +0.02 [-0.67, +0.73] | -0.26 [-0.84, +0.25] | +0.04 [-0.63, +0.67] |
| KXCOPPERD | +0.68 [n/a, n/a] | -0.17 [-0.64, +0.37] | +0.33 [-0.17, +0.86] | +0.12 [-0.45, +0.59] | +0.05 [-0.68, +0.72] |
| KXWTI | -0.01 [-0.88, +0.72] | -0.05 [-0.59, +0.42] | -0.27 [-0.71, +0.18] | +0.02 [-0.45, +0.54] | -0.11 [-0.89, +0.63] |
| KXBRENTD | n/a [n/a, n/a] | +0.04 [-0.37, +0.39] | -0.10 [-0.61, +0.34] | -0.27 [-0.74, +0.19] | +0.25 [-0.52, +1.04] |
| KXNATGASD | +0.08 [-0.21, +0.38] | +0.44 [+0.04, +0.78] | +0.57 [+0.29, +0.83] | +0.51 [-0.14, +1.20] | +0.29 [-0.67, +1.62] |
| KXGOLDW | n/a [n/a, n/a] | n/a [n/a, n/a] | +1.07 [n/a, n/a] | +0.93 [n/a, n/a] | +0.31 [n/a, n/a] |
| KXSILVERW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | +0.78 [n/a, n/a] | +0.12 [n/a, n/a] |
| KXCOPPERW | n/a [n/a, n/a] | n/a [n/a, n/a] | +1.22 [n/a, n/a] | +0.63 [n/a, n/a] | -0.09 [n/a, n/a] |
| KXBRENTW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | -0.21 [n/a, n/a] | -1.88 [n/a, n/a] |
| KXNATGASW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | -0.27 [n/a, n/a] | -0.38 [n/a, n/a] |
| ALL | +0.00 [-0.36, +0.33] | -0.16 [-0.41, +0.08] | +0.12 [-0.10, +0.34] | +0.03 [-0.18, +0.22] | -0.00 [-0.27, +0.27] |

test sd z:

| series | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| KXGOLDD | n/a [n/a, n/a] | 1.11 [0.72, 1.33] | 1.18 [0.68, 1.48] | 1.00 [0.50, 1.26] | 1.10 [0.70, 1.34] |
| KXSILVERD | n/a [n/a, n/a] | 1.24 [0.62, 1.54] | 1.25 [0.74, 1.58] | 0.96 [0.34, 1.26] | 1.18 [0.65, 1.46] |
| KXCOPPERD | n/a [n/a, n/a] | 0.81 [0.38, 1.07] | 0.93 [0.45, 1.21] | 0.91 [0.40, 1.13] | 1.25 [0.67, 1.55] |
| KXWTI | 1.09 [0.39, 1.46] | 0.97 [0.37, 1.34] | 0.88 [0.63, 1.02] | 0.99 [0.51, 1.28] | 1.54 [0.92, 2.01] |
| KXBRENTD | n/a [n/a, n/a] | 0.57 [0.22, 0.75] | 0.82 [0.41, 1.01] | 0.84 [0.47, 1.10] | 1.40 [0.87, 1.72] |
| KXNATGASD | 0.44 [0.14, 0.60] | 0.54 [0.19, 0.73] | 0.40 [0.19, 0.52] | 1.01 [0.36, 1.27] | 1.54 [0.26, 2.07] |
| KXGOLDW | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.68 [n/a, n/a] | 0.88 [n/a, n/a] | 0.81 [n/a, n/a] |
| KXSILVERW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.64 [n/a, n/a] | 0.47 [n/a, n/a] |
| KXCOPPERW | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.08 [n/a, n/a] | 0.74 [n/a, n/a] | 0.09 [n/a, n/a] |
| KXBRENTW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.81 [n/a, n/a] | 1.51 [n/a, n/a] |
| KXNATGASW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.49 [n/a, n/a] | 0.53 [n/a, n/a] |
| ALL | 0.75 [0.43, 0.99] | 0.96 [0.78, 1.10] | 0.98 [0.83, 1.11] | 0.93 [0.77, 1.08] | 1.23 [1.02, 1.42] |

## TRAIN split: mean z (H2, centre bias) and sd z (H1, width), bootstrap 95% CI over events

| series | 1h n | 2h n | 4h n | 8h n | 24h n |
|---|---|---|---|---|---|
| KXGOLDD | 2 | 18 | 18 | 17 | 17 |
| KXSILVERD | 1 | 14 | 17 | 17 | 17 |
| KXCOPPERD | 2 | 16 | 18 | 18 | 18 |
| KXWTI | 17 | 20 | 20 | 20 | 20 |
| KXBRENTD | 5 | 15 | 16 | 16 | 16 |
| KXNATGASD | 12 | 12 | 12 | 13 | 12 |
| KXGOLDW | 1 | 2 | 4 | 5 | 5 |
| KXSILVERW | 0 | 0 | 0 | 4 | 5 |
| KXCOPPERW | 1 | 1 | 5 | 5 | 5 |
| KXBRENTW | 0 | 0 | 1 | 4 | 4 |
| KXNATGASW | 0 | 0 | 0 | 3 | 5 |
| ALL | 41 | 98 | 111 | 122 | 124 |

train mean z:

| series | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| KXGOLDD | -0.17 [n/a, n/a] | -0.17 [-0.77, +0.41] | -0.20 [-0.80, +0.41] | -0.44 [-0.94, +0.07] | -0.32 [-1.00, +0.33] |
| KXSILVERD | -0.13 [n/a, n/a] | -0.22 [-1.23, +0.54] | -0.18 [-0.87, +0.54] | -0.42 [-0.96, +0.06] | -0.29 [-0.88, +0.30] |
| KXCOPPERD | -0.17 [n/a, n/a] | +0.10 [-0.54, +0.66] | -0.01 [-0.58, +0.52] | -0.17 [-0.80, +0.31] | -0.67 [-1.33, -0.09] |
| KXWTI | +0.08 [-0.43, +0.58] | +0.09 [-0.42, +0.59] | -0.43 [-0.96, +0.06] | -0.32 [-0.88, +0.23] | -0.42 [-0.96, +0.08] |
| KXBRENTD | -0.15 [-1.01, +0.73] | +0.15 [-0.21, +0.48] | +0.13 [-0.33, +0.56] | -0.10 [-0.68, +0.45] | -0.42 [-1.16, +0.25] |
| KXNATGASD | +0.03 [-0.29, +0.34] | -0.10 [-0.40, +0.20] | +0.02 [-0.26, +0.28] | +0.14 [-0.28, +0.52] | +0.45 [-0.00, +0.98] |
| KXGOLDW | +0.41 [n/a, n/a] | +0.91 [n/a, n/a] | +0.09 [n/a, n/a] | -0.59 [-1.53, +0.16] | -0.75 [-2.27, +0.55] |
| KXSILVERW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | -0.56 [n/a, n/a] | -0.61 [-1.84, +0.82] |
| KXCOPPERW | +0.57 [n/a, n/a] | +0.44 [n/a, n/a] | +0.17 [-0.62, +0.82] | -1.04 [-1.83, -0.29] | -0.41 [-1.54, +0.88] |
| KXBRENTW | n/a [n/a, n/a] | n/a [n/a, n/a] | +0.18 [n/a, n/a] | -0.16 [n/a, n/a] | -0.08 [n/a, n/a] |
| KXNATGASW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | +0.13 [n/a, n/a] | -0.06 [-0.71, +0.59] |
| ALL | +0.03 [-0.24, +0.29] | +0.00 [-0.24, +0.22] | -0.11 [-0.32, +0.11] | -0.28 [-0.47, -0.09] | -0.34 [-0.56, -0.11] |

train sd z:

| series | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| KXGOLDD | 1.90 [n/a, n/a] | 1.31 [0.55, 1.83] | 1.34 [0.53, 1.82] | 1.10 [0.63, 1.48] | 1.43 [1.04, 1.73] |
| KXSILVERD | n/a [n/a, n/a] | 1.71 [0.60, 2.40] | 1.53 [0.54, 2.13] | 1.10 [0.56, 1.51] | 1.24 [0.91, 1.47] |
| KXCOPPERD | 0.04 [n/a, n/a] | 1.29 [0.64, 1.77] | 1.24 [0.81, 1.57] | 1.21 [0.54, 1.80] | 1.38 [0.77, 1.88] |
| KXWTI | 1.06 [0.72, 1.27] | 1.16 [0.78, 1.44] | 1.20 [0.72, 1.60] | 1.33 [0.96, 1.64] | 1.21 [0.86, 1.44] |
| KXBRENTD | 1.14 [0.36, 1.38] | 0.70 [0.45, 0.85] | 0.94 [0.60, 1.15] | 1.19 [0.82, 1.50] | 1.50 [0.93, 1.81] |
| KXNATGASD | 0.59 [0.34, 0.74] | 0.56 [0.34, 0.68] | 0.50 [0.26, 0.63] | 0.77 [0.38, 1.05] | 0.89 [0.41, 1.26] |
| KXGOLDW | n/a [n/a, n/a] | 0.37 [n/a, n/a] | 0.81 [n/a, n/a] | 1.13 [0.30, 1.51] | 1.80 [0.66, 2.39] |
| KXSILVERW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.54 [n/a, n/a] | 1.73 [0.56, 2.34] |
| KXCOPPERW | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.92 [0.13, 1.14] | 0.96 [0.32, 1.29] | 1.53 [0.22, 1.84] |
| KXBRENTW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.47 [n/a, n/a] | 0.28 [n/a, n/a] |
| KXNATGASW | n/a [n/a, n/a] | n/a [n/a, n/a] | n/a [n/a, n/a] | 0.78 [n/a, n/a] | 0.82 [0.29, 0.92] |
| ALL | 0.89 [0.71, 1.03] | 1.17 [0.88, 1.44] | 1.15 [0.93, 1.36] | 1.10 [0.92, 1.26] | 1.30 [1.13, 1.46] |

## Centre bias in basis points of the centre, (print - c)/c * 1e4, mean [bootstrap 95% CI over events], TEST split

| series | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| KXGOLDD | n/a | -5.1 [-30.3, +24.3] | +8.4 [-30.7, +48.9] | -18.6 [-85.7, +40.8] | -11.7 [-117.5, +85.5] |
| KXSILVERD | n/a | -21.9 [-77.9, +48.6] | +9.1 [-67.8, +86.8] | -44.7 [-170.9, +63.4] | -8.6 [-235.4, +181.5] |
| KXCOPPERD | n/a | +1.7 [-20.0, +31.1] | +17.2 [-8.6, +43.2] | +10.1 [-50.0, +60.7] | +6.5 [-114.2, +117.9] |
| KXWTI | -1.2 [-50.2, +39.4] | -5.8 [-45.6, +27.6] | -25.2 [-70.9, +23.7] | +2.2 [-71.0, +85.8] | -18.5 [-153.4, +115.4] |
| KXBRENTD | n/a | +2.9 [-15.5, +20.1] | -7.0 [-43.5, +25.4] | -36.3 [-110.2, +31.5] | +43.0 [-97.0, +183.6] |
| KXNATGASD | +3.3 [-9.8, +17.1] | +30.0 [+2.5, +51.9] | +85.9 [+42.4, +130.2] | +141.6 [-50.6, +347.4] | +63.6 [-260.0, +486.3] |
| KXGOLDW | n/a | n/a | n/a | n/a | n/a |
| KXSILVERW | n/a | n/a | n/a | n/a | n/a |
| KXCOPPERW | n/a | n/a | n/a | n/a | n/a |
| KXBRENTW | n/a | n/a | n/a | n/a | n/a |
| KXNATGASW | n/a | n/a | n/a | n/a | n/a |
| ALL | -0.7 [-21.1, +18.0] | -1.5 [-18.1, +13.7] | +11.3 [-9.1, +31.3] | +7.6 [-28.3, +43.9] | -5.9 [-62.9, +52.3] |

## Robustness: ALT fit on ALL two-sided rungs (same event-horizons), pooled ALL

| split | h | n | primary mean z | primary sd z | alt mean z | alt sd z | max abs diff in a series cell (mean / sd) |
|---|---|---|---|---|---|---|---|
| test | 1h | 16 | +0.00 | 0.75 | +0.00 | 0.75 | 0.00 / 0.00 |
| test | 2h | 56 | -0.16 | 0.96 | -0.16 | 0.95 | 0.00 / 0.01 |
| test | 4h | 69 | +0.12 | 0.98 | +0.12 | 0.97 | 0.00 / 0.01 |
| test | 8h | 78 | +0.03 | 0.93 | +0.03 | 0.93 | 0.01 / 0.01 |
| test | 24h | 77 | -0.00 | 1.23 | -0.00 | 1.22 | 0.01 / 0.03 |
| train | 1h | 41 | +0.03 | 0.89 | +0.03 | 0.88 | 0.00 / 0.01 |
| train | 2h | 98 | +0.00 | 1.17 | +0.01 | 1.16 | 0.00 / 0.01 |
| train | 4h | 111 | -0.11 | 1.15 | -0.10 | 1.15 | 0.00 / 0.01 |
| train | 8h | 122 | -0.28 | 1.10 | -0.28 | 1.09 | 0.01 / 0.01 |
| train | 24h | 124 | -0.34 | 1.30 | -0.35 | 1.30 | 0.14 / 0.08 |

ALT differs from PRIMARY by more than 0.1 in pooled mean z or sd z somewhere: False

## Pooled daily vs weekly (test split), sd z [CI]

| group | 1h | 2h | 4h | 8h | 24h |
|---|---|---|---|---|---|
| daily | 16: 0.75 [0.43, 1.00] | 56: 0.96 [0.79, 1.10] | 65: 0.97 [0.81, 1.11] | 65: 0.94 [0.76, 1.10] | 63: 1.28 [1.07, 1.48] |
| weekly | 0: n/a [n/a, n/a] | 0: n/a [n/a, n/a] | 4: 0.40 [n/a, n/a] | 13: 0.79 [0.46, 1.02] | 14: 0.94 [0.41, 1.37] |

## Pooled ALL, TEST split, day-clustered bootstrap (resamples close DAYS; events of one day share the market's move)

| h | events | days | mean z [95% CI] | sd z [95% CI] |
|---|---|---|---|---|
| 1h | 16 | 12 | +0.00 [-0.29, +0.40] | 0.75 [0.44, 0.98] |
| 2h | 56 | 13 | -0.16 [-0.44, +0.19] | 0.96 [0.72, 1.11] |
| 4h | 69 | 14 | +0.12 [-0.19, +0.47] | 0.98 [0.73, 1.17] |
| 8h | 78 | 14 | +0.03 [-0.24, +0.27] | 0.93 [0.70, 1.11] |
| 24h | 77 | 14 | -0.00 [-0.35, +0.37] | 1.23 [0.96, 1.43] |

## KXWTI sensitivity: the 2026-12-18 event closes 23:30Z (18:30 ET) while every earlier KXWTI event closed at the 14:30 ET settle (19:30Z/18:30Z)

| h | split | with 12-18: n, mean z, sd z | without 12-18: n, mean z, sd z |
|---|---|---|---|
| 1h | test | 6, -0.01, 1.09 | 6, -0.01, 1.09 |
| 2h | test | 13, -0.05, 0.97 | 13, -0.05, 0.97 |
| 4h | test | 14, -0.27, 0.88 | 13, -0.20, 0.88 |
| 8h | test | 14, +0.02, 0.99 | 13, +0.05, 1.02 |
| 24h | test | 14, -0.11, 1.54 | 13, -0.12, 1.60 |

## Ladder sanity: fitted event-horizons whose two-sided mids rise with strike by more than 2c somewhere: 33 of 792

## KXNATGASD event table (the one series whose train and test sd z are both well below 1), horizon 4h and 8h, thr 1.5

| close | split | h | c | s | print | z | interior/two-sided rungs | NO/YES tail rungs | net (sum over rungs) |
|---|---|---|---|---|---|---|---|---|---|
| 2026-11-02 | train | 4h | 2.861 | 0.031 | 2.864 | +0.10 | 22/24 | 12 | +0.242 |
| 2026-11-03 | train | 4h | 2.885 | 0.032 | 2.905 | +0.63 | 28/28 | 11 | +0.196 |
| 2026-11-04 | train | 4h | 2.987 | 0.036 | 2.951 | -0.98 | 28/36 | 14 | +0.298 |
| 2026-11-05 | train | 4h | 2.976 | 0.036 | 2.959 | -0.48 | 32/32 | 10 | +0.242 |
| 2026-11-09 | train | 4h | 3.280 | 0.044 | 3.306 | +0.58 | 26/41 | 24 | +0.400 |
| 2026-11-10 | train | 4h | 3.438 | 0.044 | 3.449 | +0.24 | 29/36 | 11 | +0.168 |
| 2026-11-12 | train | 4h | 3.662 | 0.059 | 3.684 | +0.37 | 40/42 | 6 | +0.112 |
| 2026-11-16 | train | 4h | 3.501 | 0.043 | 3.499 | -0.06 | 36/36 | 12 | +0.251 |
| 2026-11-18 | train | 4h | 3.754 | 0.063 | 3.777 | +0.36 | 47/50 | 12 | +0.158 |
| 2026-11-19 | train | 4h | 3.712 | 0.073 | 3.665 | -0.64 | 39/39 | 4 | +0.121 |
| 2026-11-23 | train | 4h | 3.518 | 0.087 | 3.536 | +0.21 | 59/59 | 16 | +0.205 |
| 2026-11-25 | train | 4h | 3.682 | 0.071 | 3.675 | -0.10 | 43/43 | 5 | +0.093 |
| 2026-12-03 | test | 4h | 3.625 | 0.051 | 3.682 | +1.12 | 38/40 | 10 | +0.214 |
| 2026-12-07 | test | 4h | 3.462 | 0.044 | 3.483 | +0.47 | 24/27 | 11 | +0.261 |
| 2026-12-10 | test | 4h | 3.577 | 0.066 | 3.638 | +0.93 | 26/40 | 16 | +0.177 |
| 2026-12-14 | test | 4h | 3.327 | 0.052 | 3.339 | +0.22 | 37/49 | 17 | +0.298 |
| 2026-12-15 | test | 4h | 3.329 | 0.047 | 3.355 | +0.55 | 33/40 | 12 | +0.167 |
| 2026-12-16 | test | 4h | 3.328 | 0.057 | 3.326 | -0.04 | 45/51 | 18 | +0.419 |
| 2026-12-17 | test | 4h | 3.123 | 0.047 | 3.157 | +0.71 | 37/47 | 20 | +0.363 |
| 2026-10-29 | train | 8h | 2.940 | 0.158 | 2.905 | -0.22 | 4/4 | 0 | +0.000 |
| 2026-11-02 | train | 8h | 2.942 | 0.047 | 2.864 | -1.68 | 29/32 | 5 | -1.926 |
| 2026-11-03 | train | 8h | 2.902 | 0.056 | 2.905 | +0.06 | 28/28 | 0 | +0.000 |
| 2026-11-04 | train | 8h | 2.908 | 0.068 | 2.951 | +0.63 | 37/38 | 1 | +0.009 |
| 2026-11-05 | train | 8h | 2.945 | 0.077 | 2.959 | +0.18 | 39/39 | 2 | +0.019 |
| 2026-11-09 | train | 8h | 3.214 | 0.067 | 3.306 | +1.37 | 23/34 | 17 | +0.438 |
| 2026-11-10 | train | 8h | 3.396 | 0.087 | 3.449 | +0.60 | 35/37 | 6 | +0.065 |
| 2026-11-12 | train | 8h | 3.628 | 0.098 | 3.684 | +0.57 | 56/60 | 18 | +0.652 |
| 2026-11-16 | train | 8h | 3.523 | 0.078 | 3.499 | -0.31 | 46/46 | 7 | +0.177 |
| 2026-11-18 | train | 8h | 3.662 | 0.137 | 3.777 | +0.83 | 70/70 | 1 | +0.009 |
| 2026-11-19 | train | 8h | 3.778 | 0.147 | 3.665 | -0.77 | 38/38 | 0 | +0.000 |
| 2026-11-23 | train | 8h | 3.504 | 0.136 | 3.536 | +0.24 | 56/56 | 18 | +0.326 |
| 2026-11-25 | train | 8h | 3.622 | 0.162 | 3.675 | +0.33 | 60/62 | 16 | +0.260 |
| 2026-12-03 | test | 8h | 3.478 | 0.099 | 3.682 | +2.06 | 52/52 | 16 | -10.833 |
| 2026-12-07 | test | 8h | 3.479 | 0.077 | 3.483 | +0.05 | 34/34 | 5 | +0.102 |
| 2026-12-10 | test | 8h | 3.474 | 0.099 | 3.638 | +1.66 | 32/38 | 15 | +0.279 |
| 2026-12-14 | test | 8h | 3.289 | 0.109 | 3.339 | +0.46 | 53/70 | 29 | +0.596 |
| 2026-12-15 | test | 8h | 3.332 | 0.087 | 3.355 | +0.27 | 42/42 | 14 | +0.354 |
| 2026-12-16 | test | 8h | 3.407 | 0.110 | 3.326 | -0.74 | 49/51 | 11 | +0.270 |
| 2026-12-17 | test | 8h | 3.177 | 0.107 | 3.157 | -0.18 | 56/56 | 1 | +0.037 |

## Tail-risk arithmetic, KXNATGASD thr 1.5, train+test pooled (stylised: a losing event loses ALL its rungs at the mean entry price + fee)

| h | events traded | losing events | 95% upper bound on the per-event loss frequency, 1-0.025^(1/n) (0 losses) | mean net per winning event | mean rungs per event | loss if all rungs lose | break-even loss frequency |
|---|---|---|---|---|---|---|---|
| 1h | 19 | 0 | 17.6% | +0.134 | 7.9 | -7.76 | 1.7% |
| 2h | 19 | 0 | 17.6% | +0.193 | 10.7 | -10.54 | 1.8% |
| 4h | 19 | 0 | 17.6% | +0.231 | 12.7 | -12.44 | 1.8% |
| 8h | 17 | 2 | n/a (has losers) | +0.240 | 10.7 | -10.50 | 2.2% |
| 24h | 11 | 0 | 28.5% | +0.169 | 7.3 | -7.08 | 2.3% |

## Trade test (gate: TRAIN sd z < 1 and train n >= 5; cells: series x horizon plus pooled ALL)

gated cells (11 of 60): KXNATGASD@1h, ALL@1h, KXBRENTD@2h, KXNATGASD@2h, KXBRENTD@4h, KXNATGASD@4h, KXCOPPERW@4h, KXNATGASD@8h, KXCOPPERW@8h, KXNATGASD@24h, KXNATGASW@24h

net = $ per contract after the 100-lot taker fee, one bet = one event (sum over the event's rungs, mean over events with >= 1 trade); t clustered by event (t_day: pooled ALL only, clustered by close day); rung = mean net per rung; hit = share of rungs that paid out the bought side; px = mean entry price; fee = mean fee per contract.

| series | h | thr | split | events traded | rungs | net/event | t | t_day | min..max event | hit | px | fee | rung net | events < 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNATGASD | 1h | 1.0 | test | 7 | 80 | +0.3562 | +9.70 | n/a | +0.205..+0.477 | 1.000 | 0.967 | 0.0022 | +0.0312 | 0 |
| KXNATGASD | 1h | 1.0 | train | 12 | 120 | +0.3378 | +12.85 | n/a | +0.224..+0.486 | 1.000 | 0.964 | 0.0024 | +0.0338 | 0 |
| KXNATGASD | 1h | 1.5 | test | 7 | 62 | +0.1529 | +9.07 | n/a | +0.084..+0.205 | 1.000 | 0.981 | 0.0013 | +0.0173 | 0 |
| KXNATGASD | 1h | 1.5 | train | 12 | 88 | +0.1233 | +11.03 | n/a | +0.056..+0.177 | 1.000 | 0.982 | 0.0012 | +0.0168 | 0 |
| KXNATGASD | 1h | 2.0 | test | 7 | 42 | +0.0651 | +8.90 | n/a | +0.037..+0.093 | 1.000 | 0.988 | 0.0008 | +0.0109 | 0 |
| KXNATGASD | 1h | 2.0 | train | 12 | 57 | +0.0465 | +7.68 | n/a | +0.019..+0.084 | 1.000 | 0.989 | 0.0007 | +0.0098 | 0 |
| ALL | 1h | 1.0 | test | 16 | 114 | +0.1692 | +2.19 | +2.88 | -0.869..+0.477 | 0.991 | 0.965 | 0.0023 | +0.0237 | 1 |
| ALL | 1h | 1.0 | train | 41 | 269 | +0.1229 | +2.46 | +2.47 | -0.860..+0.486 | 0.985 | 0.964 | 0.0024 | +0.0187 | 4 |
| ALL | 1h | 1.5 | test | 16 | 89 | +0.0498 | +0.75 | +0.87 | -0.925..+0.205 | 0.989 | 0.978 | 0.0015 | +0.0090 | 1 |
| ALL | 1h | 1.5 | train | 41 | 208 | +0.0756 | +3.00 | +2.71 | -0.897..+0.215 | 0.995 | 0.979 | 0.0015 | +0.0149 | 1 |
| ALL | 1h | 2.0 | test | 14 | 55 | +0.0452 | +6.56 | +7.18 | +0.019..+0.093 | 1.000 | 0.988 | 0.0009 | +0.0115 | 0 |
| ALL | 1h | 2.0 | train | 41 | 146 | +0.0474 | +11.95 | +9.02 | +0.009..+0.112 | 1.000 | 0.986 | 0.0010 | +0.0133 | 0 |
| KXBRENTD | 2h | 1.0 | test | 7 | 26 | +0.1389 | +4.42 | n/a | +0.047..+0.290 | 1.000 | 0.960 | 0.0026 | +0.0374 | 0 |
| KXBRENTD | 2h | 1.0 | train | 15 | 81 | +0.1038 | +1.46 | n/a | -0.850..+0.327 | 0.988 | 0.966 | 0.0023 | +0.0192 | 1 |
| KXBRENTD | 2h | 1.5 | test | 7 | 20 | +0.0545 | +22.35 | n/a | +0.047..+0.065 | 1.000 | 0.979 | 0.0014 | +0.0191 | 0 |
| KXBRENTD | 2h | 1.5 | train | 15 | 68 | +0.1018 | +6.66 | n/a | +0.028..+0.242 | 1.000 | 0.976 | 0.0017 | +0.0225 | 0 |
| KXBRENTD | 2h | 2.0 | test | 7 | 14 | +0.0252 | +4.48 | n/a | +0.009..+0.056 | 1.000 | 0.986 | 0.0009 | +0.0126 | 0 |
| KXBRENTD | 2h | 2.0 | train | 14 | 50 | +0.0565 | +5.93 | n/a | +0.019..+0.149 | 1.000 | 0.983 | 0.0012 | +0.0158 | 0 |
| KXNATGASD | 2h | 1.0 | test | 7 | 109 | +0.5204 | +8.65 | n/a | +0.308..+0.691 | 1.000 | 0.964 | 0.0024 | +0.0334 | 0 |
| KXNATGASD | 2h | 1.0 | train | 12 | 169 | +0.4967 | +11.15 | n/a | +0.262..+0.842 | 1.000 | 0.962 | 0.0025 | +0.0353 | 0 |
| KXNATGASD | 2h | 1.5 | test | 7 | 83 | +0.2222 | +6.91 | n/a | +0.112..+0.354 | 1.000 | 0.980 | 0.0014 | +0.0187 | 0 |
| KXNATGASD | 2h | 1.5 | train | 12 | 121 | +0.1753 | +12.61 | n/a | +0.084..+0.270 | 1.000 | 0.981 | 0.0013 | +0.0174 | 0 |
| KXNATGASD | 2h | 2.0 | test | 7 | 58 | +0.0943 | +5.98 | n/a | +0.047..+0.177 | 1.000 | 0.988 | 0.0009 | +0.0114 | 0 |
| KXNATGASD | 2h | 2.0 | train | 12 | 74 | +0.0636 | +9.03 | n/a | +0.019..+0.121 | 1.000 | 0.989 | 0.0008 | +0.0103 | 0 |
| KXBRENTD | 4h | 1.0 | test | 11 | 61 | +0.0279 | +0.22 | n/a | -0.823..+0.262 | 0.967 | 0.960 | 0.0027 | +0.0050 | 2 |
| KXBRENTD | 4h | 1.0 | train | 16 | 119 | +0.0349 | +0.31 | n/a | -0.804..+0.449 | 0.966 | 0.959 | 0.0027 | +0.0047 | 4 |
| KXBRENTD | 4h | 1.5 | test | 11 | 48 | +0.1016 | +9.64 | n/a | +0.047..+0.149 | 1.000 | 0.975 | 0.0017 | +0.0233 | 0 |
| KXBRENTD | 4h | 1.5 | train | 16 | 90 | +0.1274 | +11.67 | n/a | +0.056..+0.214 | 1.000 | 0.976 | 0.0017 | +0.0227 | 0 |
| KXBRENTD | 4h | 2.0 | test | 11 | 31 | +0.0465 | +7.00 | n/a | +0.019..+0.084 | 1.000 | 0.982 | 0.0012 | +0.0165 | 0 |
| KXBRENTD | 4h | 2.0 | train | 16 | 63 | +0.0686 | +8.57 | n/a | +0.019..+0.167 | 1.000 | 0.981 | 0.0013 | +0.0174 | 0 |
| KXNATGASD | 4h | 1.0 | test | 7 | 157 | +0.8676 | +10.72 | n/a | +0.597..+1.140 | 1.000 | 0.959 | 0.0027 | +0.0387 | 0 |
| KXNATGASD | 4h | 1.0 | train | 12 | 219 | +0.6850 | +16.97 | n/a | +0.484..+0.926 | 1.000 | 0.960 | 0.0026 | +0.0375 | 0 |
| KXNATGASD | 4h | 1.5 | test | 7 | 104 | +0.2713 | +7.56 | n/a | +0.167..+0.419 | 1.000 | 0.980 | 0.0014 | +0.0183 | 0 |
| KXNATGASD | 4h | 1.5 | train | 12 | 137 | +0.2071 | +8.23 | n/a | +0.093..+0.400 | 1.000 | 0.981 | 0.0013 | +0.0181 | 0 |
| KXNATGASD | 4h | 2.0 | test | 7 | 61 | +0.1010 | +10.51 | n/a | +0.074..+0.149 | 1.000 | 0.988 | 0.0009 | +0.0116 | 0 |
| KXNATGASD | 4h | 2.0 | train | 10 | 82 | +0.0977 | +4.16 | n/a | +0.028..+0.279 | 1.000 | 0.987 | 0.0009 | +0.0119 | 0 |
| KXCOPPERW | 4h | 1.0 | test | 2 | 9 | +0.1729 | n/a | n/a | +0.121..+0.224 | 1.000 | 0.959 | 0.0027 | +0.0384 | 0 |
| KXCOPPERW | 4h | 1.0 | train | 5 | 26 | +0.1755 | +3.71 | n/a | +0.084..+0.327 | 1.000 | 0.964 | 0.0024 | +0.0337 | 0 |
| KXCOPPERW | 4h | 1.5 | test | 2 | 6 | +0.0466 | n/a | n/a | +0.047..+0.047 | 1.000 | 0.983 | 0.0012 | +0.0155 | 0 |
| KXCOPPERW | 4h | 1.5 | train | 5 | 23 | +0.1136 | +4.41 | n/a | +0.056..+0.205 | 1.000 | 0.973 | 0.0018 | +0.0247 | 0 |
| KXCOPPERW | 4h | 2.0 | test | 2 | 5 | +0.0279 | n/a | n/a | +0.009..+0.047 | 1.000 | 0.988 | 0.0008 | +0.0112 | 0 |
| KXCOPPERW | 4h | 2.0 | train | 5 | 17 | +0.0614 | +5.88 | n/a | +0.047..+0.102 | 1.000 | 0.981 | 0.0013 | +0.0181 | 0 |
| KXNATGASD | 8h | 1.0 | test | 7 | 149 | -1.9950 | -0.69 | n/a | -19.375..+1.514 | 0.866 | 0.957 | 0.0029 | -0.0937 | 1 |
| KXNATGASD | 8h | 1.0 | train | 11 | 142 | -0.1149 | -0.18 | n/a | -6.373..+1.205 | 0.951 | 0.957 | 0.0028 | -0.0089 | 1 |
| KXNATGASD | 8h | 1.5 | test | 7 | 91 | -1.3135 | -0.83 | n/a | -10.833..+0.596 | 0.879 | 0.979 | 0.0015 | -0.1010 | 1 |
| KXNATGASD | 8h | 1.5 | train | 10 | 91 | +0.0030 | +0.01 | n/a | -1.926..+0.652 | 0.978 | 0.976 | 0.0017 | +0.0003 | 1 |
| KXNATGASD | 8h | 2.0 | test | 6 | 41 | -0.0799 | -0.45 | n/a | -0.944..+0.233 | 0.976 | 0.986 | 0.0010 | -0.0117 | 1 |
| KXNATGASD | 8h | 2.0 | train | 7 | 34 | +0.0824 | +2.25 | n/a | +0.009..+0.279 | 1.000 | 0.982 | 0.0013 | +0.0170 | 0 |
| KXCOPPERW | 8h | 1.0 | test | 3 | 17 | +0.2930 | +9.83 | n/a | +0.234..+0.327 | 1.000 | 0.945 | 0.0036 | +0.0517 | 0 |
| KXCOPPERW | 8h | 1.0 | train | 5 | 40 | -0.2711 | -0.69 | n/a | -1.607..+0.402 | 0.925 | 0.956 | 0.0029 | -0.0339 | 2 |
| KXCOPPERW | 8h | 1.5 | test | 3 | 11 | +0.0993 | +5.25 | n/a | +0.065..+0.130 | 1.000 | 0.971 | 0.0020 | +0.0271 | 0 |
| KXCOPPERW | 8h | 1.5 | train | 5 | 33 | -0.0155 | -0.07 | n/a | -0.851..+0.299 | 0.970 | 0.970 | 0.0020 | -0.0023 | 1 |
| KXCOPPERW | 8h | 2.0 | test | 3 | 6 | +0.0372 | +3.46 | n/a | +0.019..+0.056 | 1.000 | 0.980 | 0.0014 | +0.0186 | 0 |
| KXCOPPERW | 8h | 2.0 | train | 5 | 22 | +0.0838 | +5.57 | n/a | +0.037..+0.130 | 1.000 | 0.980 | 0.0014 | +0.0190 | 0 |
| KXNATGASD | 24h | 1.0 | test | 5 | 72 | +0.4563 | +2.18 | n/a | -0.056..+1.103 | 0.986 | 0.951 | 0.0032 | +0.0317 | 1 |
| KXNATGASD | 24h | 1.0 | train | 9 | 100 | -0.0673 | -0.11 | n/a | -4.945..+1.534 | 0.940 | 0.942 | 0.0038 | -0.0061 | 1 |
| KXNATGASD | 24h | 1.5 | test | 5 | 36 | +0.1079 | +3.49 | n/a | +0.056..+0.223 | 1.000 | 0.984 | 0.0011 | +0.0150 | 0 |
| KXNATGASD | 24h | 1.5 | train | 6 | 44 | +0.2191 | +3.38 | n/a | +0.009..+0.419 | 1.000 | 0.968 | 0.0022 | +0.0299 | 0 |
| KXNATGASD | 24h | 2.0 | test | 3 | 15 | +0.0527 | +1.21 | n/a | +0.009..+0.140 | 1.000 | 0.989 | 0.0008 | +0.0105 | 0 |
| KXNATGASD | 24h | 2.0 | train | 3 | 9 | +0.0310 | +1.80 | n/a | +0.009..+0.065 | 1.000 | 0.989 | 0.0008 | +0.0103 | 0 |
| KXNATGASW | 24h | 1.0 | test | 3 | 14 | +0.1588 | +4.19 | n/a | +0.093..+0.224 | 1.000 | 0.964 | 0.0024 | +0.0340 | 0 |
| KXNATGASW | 24h | 1.0 | train | 5 | 21 | +0.1494 | +5.36 | n/a | +0.093..+0.253 | 1.000 | 0.962 | 0.0025 | +0.0356 | 0 |
| KXNATGASW | 24h | 1.5 | test | 3 | 9 | +0.0403 | +4.91 | n/a | +0.028..+0.056 | 1.000 | 0.986 | 0.0010 | +0.0134 | 0 |
| KXNATGASW | 24h | 1.5 | train | 5 | 17 | +0.0857 | +5.03 | n/a | +0.037..+0.121 | 1.000 | 0.973 | 0.0018 | +0.0252 | 0 |
| KXNATGASW | 24h | 2.0 | test | 3 | 7 | +0.0310 | +10.00 | n/a | +0.028..+0.037 | 1.000 | 0.986 | 0.0010 | +0.0133 | 0 |
| KXNATGASW | 24h | 2.0 | train | 5 | 11 | +0.0298 | +3.30 | n/a | +0.009..+0.056 | 1.000 | 0.985 | 0.0010 | +0.0135 | 0 |

## Count of statistical tests run

- calibration cells with bootstrap CIs (mean z and sd z each): 77 (= 154 intervals; both splits, 11 series + ALL, 5 horizons); verdict-bearing (test split): 38 cells = 76 intervals; at 5% about 3.8 intervals are expected to exclude the null by chance
- ALL bootstrap intervals computed anywhere in this script (calibration tables, bp table, daily/weekly, day-clustered): 195
- trade cells (gated cell x 3 thresholds x 2 splits): 66; test-split trade cells 33
- TEST cells whose mean-z CI excludes 0: 2: KXNATGASD@2h +0.44 [+0.04, +0.78] n=7; KXNATGASD@4h +0.57 [+0.29, +0.83] n=7
- TEST cells whose sd-z CI excludes 1: 6: KXNATGASD@1h 0.44 [0.14, 0.60] n=7; ALL@1h 0.75 [0.43, 0.99] n=16; KXBRENTD@2h 0.57 [0.22, 0.75] n=7; KXNATGASD@2h 0.54 [0.19, 0.73] n=7; KXNATGASD@4h 0.40 [0.19, 0.52] n=7; ALL@24h 1.23 [1.02, 1.42] n=77

## Example fits (first 3 fitted events at 4h, test split)

- KXBRENTD close 2026-12-01 22:00Z: c=94.3563 s=0.8452 print=94.65 z=+0.35 interior rungs 6, two-sided 13, frame ts 2026-12-01 18:00Z
- KXBRENTD close 2026-12-02 22:00Z: c=95.1923 s=0.7326 print=95.78 z=+0.80 interior rungs 6, two-sided 9, frame ts 2026-12-02 18:00Z
- KXBRENTD close 2026-12-03 22:00Z: c=93.8071 s=0.7076 print=92.85 z=-1.35 interior rungs 6, two-sided 8, frame ts 2026-12-03 18:00Z
