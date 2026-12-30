# P4: is the AAA daily ladder's centre biased by weekday or after a price regime? (measurement, 2026-12-30)

Desk P4 (retail fuel), quant researcher. **Measurement only**: paper fund, no bot, no seat. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` touched; no Kalshi tool called; `scripts/calibration.py` not run.
Pre-registration (written before any e, centre, t or P&L was computed, unchanged since): `research/notes/p4-weekday-bias-2026-12-30.prereg.txt`, md5 `10cc08c12c14467966bfa2367984404c`.
Script: `research/notes/p4-weekday-bias-2026-12-30.py` (read-only, deterministic, selftest first; two runs byte-identical). Output: `research/notes/p4-weekday-bias-2026-12-30.out.txt`. **Every number below is copied from that output**; the tables are extracted by program.

## Verdict (against the pre-registered kill rule, quoted whole)

> "no cell clears t >= 3.0 with >= 8 clusters and a positive executable net -> measured null."

**Measured null.** Of the 40 confirmatory cells, 27 have fewer than 8 clusters ("n too small": all 20 cells at the 18 h lead, which has no data at all, and 7 of the 20 at 6 h) and 13 are scored; none reaches |t| 3.0
(largest: Monday diesel at 6 h, mean e -0.345c, t -2.91, 11 clusters; the next is Tuesday gasoline, t -1.96). The executable test was therefore never triggered (no cell cleared the bar). Nothing among the exploratory cells (12 h lead, size split, unconditional; 77 tests in all, bar 3.41) clears either. No bot, no seat.
Not shown by this measurement: that no weekday or regime bias exists. The standard error of a scored 6 h weekday cell is 0.12 to 0.46c (table below), so a bias has to be about 0.35c to 1.4c to reach |t| 3 at 8 to 11 clusters; a smaller one is not excluded. This is a null at this power, on 3 to 11 events per weekday cell.

## Question

The desk had measured that the daily print is smooth (lag-1 autocorrelation of the daily change 0.73 gasoline, 0.81 diesel on 130 prints), that the weekly ladder's centre beats an AR momentum forecast at 2 to 7 days, and that exact repeats are rare (1 of 129 days).
Not measured until now: the signed error of the DAILY ladder's centre against the print, by weekday and by the sign / size of the previous day's change, at the lead where the next day's ladder trades. Is there a bias a taker could trade after fee?

## Definitions (all fixed in the pre-registration)

- **Unit** one daily event (KXAAAGASD or KXDIESELD, one date D). **Cluster** the UTC date of the close (always D; the close is 03:59Z, 04:59Z or, for diesel in summer, 05:59Z of D). Per-series cells have one event per cluster; the pooled rows combine gas and diesel of a date into one cluster.
- **Samples, different quote types, never pooled.** HISTORY: Kalshi's filed history, hourly frames (`panel.history_frames`): the CLOSING best bid and ask of the hour, one quote an hour, sizes 0 (depth unknown), 120 events a series, 2026-08-22 to 12-19. RECORDED: `panel.frames(DATA, fine=True)`, the book at the frame instant (30-minute full frames at these leads), 10 events a series, 12-20 to 12-29. The 40 cells are on the history sample only.
- **Decision frame** the last frame with ts <= close - H (H = 18 h and 6 h confirmatory; 12 h exploratory) that holds a market of the event, at most 90 min older than the target; >= 4 two-sided interior rungs (two-sided: both quotes present, ya >= yb; interior: mid in [0.02, 0.98]); else dropped.
- **Centre** the lowest-strike adjacent pair with mid_i >= 0.5 > mid_(i+1), linear interpolation of the strike (YES = print above the strike); dropped if the pair's strike gap exceeds 1 c. **e = print - centre, in cents.**
- **Weekday** the US Eastern weekday of (close + 60 s) = the weekday of the event date D (the close is 23:59 ET on D-1; the literal Eastern weekday of the close timestamp is the day BEFORE the label used here). Checked against the ticker date on all 260 events (0 mismatches); selftest on 2026-12-29 (Tuesday) and 2026-08-22 (Saturday, a summer close).
- **Previous-day regime** the change between the two latest prints already SETTLED at the decision frame (settle time <= frame time; D-1 minus D-2 in every usable event where a change was known: 3 events had none): up >= +0.1c, down <= -0.1c, flat between; big / small = |change| >= / < the series' median (gasoline 1.050c, diesel 1.800c over the 129 consecutive-date changes: a whole-sample median, a mild look-ahead for a trader, used only for a descriptive split). Never print(D) - print(D-1).
- **Cells** 40 confirmatory (28 weekday = 7 x 2 series x 2 leads; 12 sign regime = 3 x 2 x 2); bar |t| >= 3.0 on the cluster-robust mean (mean over clusters of cluster means / (sd across clusters / sqrt(n))); a cell needs >= 8 clusters. Exploratory, outside the verdict: lead 12 h (14 weekday + 6 regime), size split (8), unconditional rows (6 per series and lead, 3 pooled): 77 tested in all, bar 3.41.
- **Executable test** (only for |mean e| > 0.5c and |t| >= 3.0 and >= 8 clusters): buy the side the bias points to, at the ask, on rungs with strike in (centre, centre + mean e] (YES) or [centre + mean e, centre) (NO), net of the taker fee (`engine.fees`), per contract, cluster t. In-sample, so optimistic. It was never triggered.

### Erratum to the pre-registration (stated here, the text file is unchanged)
1. The prereg says the Bonferroni bar for 40 two-sided tests at 5% is z = 3.02. That is wrong: the script prints 3.227 (0.05 / 80 in a tail). The bar actually applied is the fixed **3.0** the task set, which is LOOSER than the Bonferroni 3.227. This does not change the verdict (the largest scored |t| is 2.91, below both).
2. The prereg describes the close as 03:59Z or 04:59Z. The KXDIESELD close is 05:59Z in summer (57 events; the output's close-time counts: 03:59Z 86, 04:59Z 117, 05:59Z 57). The cluster date, the weekday rule and the lead rule (close - H) are unaffected.

## What the data allowed

```
=== 1. EVENT COUNTS: events with a usable decision frame, and drops by reason (history = hourly CLOSING quotes; recorded = book at the frame instant) ===
  history  KXAAAGASD lead 18 h: events 120  usable   0  dropped 120  [no frame holding the event (not yet listed): 120]
  history  KXAAAGASD lead 12 h: events 120  usable  77  dropped  43  [<4 interior rungs: 42; no frame holding the event (not yet listed): 1]
  history  KXAAAGASD lead  6 h: events 120  usable  47  dropped  73  [<4 interior rungs: 73]
  history  KXDIESELD lead 18 h: events 120  usable   0  dropped 120  [no frame holding the event (not yet listed): 120]
  history  KXDIESELD lead 12 h: events 120  usable  82  dropped  38  [<4 interior rungs: 24; crossing gap > 1 c: 4; last frame older than 90 min: 1; no 0.5 crossing: 7; no frame holding the event (not yet listed): 2]
  history  KXDIESELD lead  6 h: events 120  usable  66  dropped  54  [<4 interior rungs: 44; crossing gap > 1 c: 3; last frame older than 90 min: 2; no 0.5 crossing: 4; no frame holding the event (not yet listed): 1]
  recorded KXAAAGASD lead 18 h: events  10  usable   0  dropped  10  [no frame holding the event (not yet listed): 10]
  recorded KXAAAGASD lead 12 h: events  10  usable   3  dropped   7  [<4 interior rungs: 6; no frame holding the event (not yet listed): 1]
  recorded KXAAAGASD lead  6 h: events  10  usable   0  dropped  10  [<4 interior rungs: 9; no frame holding the event (not yet listed): 1]
  recorded KXDIESELD lead 18 h: events  10  usable   0  dropped  10  [no frame holding the event (not yet listed): 10]
  recorded KXDIESELD lead 12 h: events  10  usable   7  dropped   3  [<4 interior rungs: 2; no frame holding the event (not yet listed): 1]
  recorded KXDIESELD lead  6 h: events  10  usable   3  dropped   7  [<4 interior rungs: 6; no frame holding the event (not yet listed): 1]
  previous-change source among usable history events: KXAAAGASD lead 6: D-1 pair 47; KXAAAGASD lead 12: D-1 pair 76; KXAAAGASD lead 12: none 1; KXDIESELD lead 6: D-1 pair 64; KXDIESELD lead 6: none 2; KXDIESELD lead 12: D-1 pair 82

```

- The D event's rungs open at 12:00Z (summer) or 13:00Z (winter) on D-1, not 11Z, so the longest lead any frame can show is about 16 h: **the 18 h lead has no event with a frame in either series or sample** (all 120 + 120 + 10 + 10 dropped "not yet listed"). The 20 cells at 18 h are 'n too small' by construction, and the test is a test at 6 h.
- At 6 h only 47 gasoline and 66 diesel history events have >= 4 interior rungs (a rung with no candle in the hour is absent from the frame, so the ladder is often too thin; 73 of 120 gasoline events and 44 of 120 diesel events had fewer than 4 interior rungs), which gives 3 to 11 events per weekday cell.

## Unconditional error (descriptive)

```
=== 2. UNCONDITIONAL e = print - centre (cents), by sample, series and lead (descriptive; the typical miss next to the 0.005 strike step and the 1c quote tick) ===
  history  KXAAAGASD lead 18 h: no usable event
  history  KXAAAGASD lead 12 h: n  77  mean e  +0.015c  rmse  1.004c  mean|e|  0.581c  median e  -0.014c  t   0.13 SE 0.115  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 32.5% (25/77), below 30, above 22 | spread of the two crossing rungs (ya-yb): mean 3.34c median 2.50c
  history  KXAAAGASD lead  6 h: n  47  mean e  +0.026c  rmse  0.633c  mean|e|  0.338c  median e  +0.041c  t   0.28 SE 0.093  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 55.3% (26/47), below 9, above 12 | spread of the two crossing rungs (ya-yb): mean 2.67c median 2.00c
  history  KXDIESELD lead 18 h: no usable event
  history  KXDIESELD lead 12 h: n  82  mean e  +0.209c  rmse  1.109c  mean|e|  0.686c  median e  +0.051c  t   1.72 SE 0.121  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 31.7% (26/82), below 25, above 31 | spread of the two crossing rungs (ya-yb): mean 15.49c median 4.00c
  history  KXDIESELD lead  6 h: n  66  mean e  -0.065c  rmse  0.806c  mean|e|  0.531c  median e  -0.043c  t  -0.66 SE 0.100  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 37.9% (25/66), below 22, above 19 | spread of the two crossing rungs (ya-yb): mean 13.97c median 4.00c
  recorded KXAAAGASD lead 18 h: no usable event
  recorded KXAAAGASD lead 12 h: n   3  mean e  +0.147c  rmse  0.522c  mean|e|  0.403c  median e  -0.011c  n too small for t  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 33.3% (1/3), below 1, above 1 | spread of the two crossing rungs (ya-yb): mean 1.67c median 1.50c
  recorded KXAAAGASD lead  6 h: no usable event
  recorded KXDIESELD lead 18 h: no usable event
  recorded KXDIESELD lead 12 h: n   7  mean e  +0.233c  rmse  0.669c  mean|e|  0.634c  median e  +0.466c  n too small for t  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 14.3% (1/7), below 2, above 4 | spread of the two crossing rungs (ya-yb): mean 7.57c median 8.50c
  recorded KXDIESELD lead  6 h: n   3  mean e  +0.147c  rmse  0.515c  mean|e|  0.513c  median e  +0.458c  n too small for t  | strike step median 0.50c, crossing gap median 0.50c | print inside centre bracket 0.0% (0/3), below 1, above 2 | spread of the two crossing rungs (ya-yb): mean 11.67c median 7.00c
  pooled gas+diesel per lead, history (cluster = UTC close date, cluster value = mean e of the date's events):
    lead 18 h: no usable event
    lead 12 h: n_ev 159  n_cl  99  mean e  +0.073c  t   0.83 SE 0.088
    lead  6 h: n_ev 113  n_cl  74  mean e  -0.054c  t  -0.81 SE 0.067

```

Reading it (gasoline / diesel, history, 6 h): the typical miss is rmse 0.63c / 0.81c, mean abs 0.34c / 0.53c, against a 0.5c strike step (the ladder's rung spacing, median in the data) and a 1c quote tick; the mean e is +0.026c (t 0.28) and -0.065c (t -0.66): no unconditional bias. The print falls inside the centre bracket (the 0.5c step around the crossing) in 55% of gasoline and 38% of diesel events at 6 h. At 12 h the miss is larger (rmse 1.00c / 1.11c) and the diesel mean is +0.209c (t 1.72), not significant. **Diesel quotes are wide**: the two rungs at the crossing have a mean spread of 14 to 15c (median 4c), so a mid there is a weak estimate of the market's belief; gasoline's median is 2 to 2.5c.

## Confirmatory cells, 6 h (history sample); the 18 h cells are all 'n too small' (0 events)

| cell | n events | n clusters | mean e (c) | SE (c) | t | mean abs e (c) | executable net |
|---|---|---|---|---|---|---|---|
| Mon AAA 6h | 4 | 4 | n too small | | | | – |
| Tue AAA 6h | 9 | 9 | -0.254 | 0.130 | -1.96 | 0.40 | not run (below bar) |
| Wed AAA 6h | 10 | 10 | 0.406 | 0.327 | 1.24 | 0.49 | not run (below bar) |
| Thu AAA 6h | 8 | 8 | -0.079 | 0.189 | -0.42 | 0.29 | not run (below bar) |
| Fri AAA 6h | 7 | 7 | n too small | | | | – |
| Sat AAA 6h | 6 | 6 | n too small | | | | – |
| Sun AAA 6h | 3 | 3 | n too small | | | | – |
| Mon DIE 6h | 11 | 11 | -0.345 | 0.119 | -2.91 | 0.40 | not run (below bar) |
| Tue DIE 6h | 11 | 11 | -0.117 | 0.348 | -0.33 | 0.84 | not run (below bar) |
| Wed DIE 6h | 10 | 10 | 0.212 | 0.188 | 1.13 | 0.47 | not run (below bar) |
| Thu DIE 6h | 9 | 9 | 0.118 | 0.460 | 0.26 | 0.78 | not run (below bar) |
| Fri DIE 6h | 10 | 10 | -0.073 | 0.118 | -0.62 | 0.24 | not run (below bar) |
| Sat DIE 6h | 9 | 9 | -0.016 | 0.148 | -0.11 | 0.35 | not run (below bar) |
| Sun DIE 6h | 6 | 6 | n too small | | | | – |
| prev up AAA 6h | 23 | 23 | -0.117 | 0.108 | -1.09 | 0.33 | not run (below bar) |
| prev flat AAA 6h | 4 | 4 | n too small | | | | – |
| prev down AAA 6h | 20 | 20 | 0.053 | 0.059 | 0.90 | 0.20 | not run (below bar) |
| prev up DIE 6h | 25 | 25 | -0.257 | 0.221 | -1.16 | 0.80 | not run (below bar) |
| prev flat DIE 6h | 1 | 1 | n too small | | | | – |
| prev down DIE 6h | 38 | 38 | 0.076 | 0.082 | 0.93 | 0.34 | not run (below bar) |

The executable column is "not run": the test is defined only for a cell that clears |t| >= 3.0 (none does). (The nearest, Monday diesel, has |mean e| 0.345c < 0.5c as well.)

## Exploratory cells (outside the verdict; bar 3.41 for the 77 tested)

| cell | n events | n clusters | mean e (c) | SE (c) | t | mean abs e (c) | executable net |
|---|---|---|---|---|---|---|---|
| Mon AAA 12h | 7 | 7 | n too small | | | | – |
| Tue AAA 12h | 14 | 14 | -0.089 | 0.187 | -0.48 | 0.57 | not run (below bar) |
| Wed AAA 12h | 12 | 12 | 0.786 | 0.515 | 1.53 | 0.97 | not run (below bar) |
| Thu AAA 12h | 13 | 13 | 0.261 | 0.226 | 1.15 | 0.54 | not run (below bar) |
| Fri AAA 12h | 12 | 12 | -0.467 | 0.309 | -1.51 | 0.84 | not run (below bar) |
| Sat AAA 12h | 12 | 12 | -0.301 | 0.125 | -2.41 | 0.42 | not run (below bar) |
| Sun AAA 12h | 7 | 7 | n too small | | | | – |
| prev up AAA 12h | 30 | 30 | -0.229 | 0.176 | -1.30 | 0.69 | not run (below bar) |
| prev flat AAA 12h | 6 | 6 | n too small | | | | – |
| prev down AAA 12h | 40 | 40 | 0.068 | 0.084 | 0.82 | 0.39 | not run (below bar) |
| Mon DIE 12h | 12 | 12 | -0.127 | 0.166 | -0.76 | 0.43 | not run (below bar) |
| Tue DIE 12h | 14 | 14 | 0.238 | 0.278 | 0.85 | 0.65 | not run (below bar) |
| Wed DIE 12h | 15 | 15 | 0.309 | 0.230 | 1.34 | 0.65 | not run (below bar) |
| Thu DIE 12h | 11 | 11 | -0.177 | 0.318 | -0.56 | 0.75 | not run (below bar) |
| Fri DIE 12h | 13 | 13 | 0.997 | 0.473 | 2.11 | 1.15 | not run (below bar) |
| Sat DIE 12h | 10 | 10 | 0.097 | 0.141 | 0.69 | 0.35 | not run (below bar) |
| Sun DIE 12h | 7 | 7 | n too small | | | | – |
| prev up DIE 12h | 24 | 24 | 0.192 | 0.327 | 0.59 | 1.14 | not run (below bar) |
| prev flat DIE 12h | 2 | 2 | n too small | | | | – |
| prev down DIE 12h | 56 | 56 | 0.173 | 0.104 | 1.66 | 0.47 | not run (below bar) |
| prev big AAA 12h | 33 | 33 | -0.049 | 0.166 | -0.30 | 0.63 | not run (below bar) |
| prev small AAA 12h | 43 | 43 | 0.075 | 0.163 | 0.46 | 0.54 | not run (below bar) |
| prev big DIE 12h | 39 | 39 | 0.302 | 0.211 | 1.43 | 0.79 | not run (below bar) |
| prev small DIE 12h | 43 | 43 | 0.124 | 0.131 | 0.95 | 0.59 | not run (below bar) |


Size split at 6 h and 12 h, and unconditional rows: see the output (`=== 5c`, `=== 2`); the largest |t| there is 1.72 (diesel 12 h unconditional) and the largest |t| among the 12 h weekday cells is Saturday gasoline (mean e -0.301c, t -2.41, 12 clusters), then Friday diesel (mean e +0.997c, t 2.11, 13 clusters), both below the 3.41 bar.

## Recorded sample (two-minute / 30-minute books; descriptive)

10 events a series, 12-20 to 12-29; at 12 h only 3 (gasoline) and 7 (diesel) events have >= 4 interior rungs, at 6 h 0 and 3, so no cell reaches 8 clusters and no weekday or regime test exists on it. The per-event lines are in the output (`=== 7`); their |e| run from 0.01c to 1.05c, and the 13 usable decisions say nothing on bias.
Quote types differ: history = the closing bid/ask of the hour; recorded = the book at an instant with displayed sizes. They were not pooled.

## Limits

- Hourly CLOSING quotes, one quote an hour, depth unknown (sizes 0): a taker fill at the touch is assumed, and a quote from an hour with no candle is missing, not carried forward.
- 4 months (2026-08-22 to 12-19 in the history sample), 120 events a series, and at 6 h 47 (gasoline) and 66 (diesel) usable: weekday cells of 3 to 11 events; 27 of 40 confirmatory cells were not scoreable. A null here is a null at this power, not proof of no weekday effect: the SE of a cell is 0.12 to 0.46c.
- The longest lead is about 16 h (the listing time); the 18 h lead of the brief does not exist in this data. The decision frame at 6 h is the hour ending 22:00Z (winter) or 21:00Z (summer) of D-1; the measurement says nothing on the ladder at the minute of the open or in the last three hours (the two-minute books exist only from 2026-12-26 on, and the recorded sample has 10 events a series).
- The centre is the 0.5 crossing of mids: with 2 to 4c spreads (14c mean in diesel) the mid is noisy. Decisions with several 0.5 crossings use the first pair (2 of them, counted in the output).
- Executable test not triggered, so no net-of-fee number exists in this note for any weekday or regime. The in-sample mean-bias used there would have been optimistic.
- The size median is a whole-sample statistic; the regime cells use the previous settled change, which for 12 h and 6 h is D-1 minus D-2 in every case where it is known.
- The tested family is 40 (verdict) + 37 exploratory; any other look (another lead, a bracket, a different regime split) needs its own pre-registration.

## Reproduce

```
cd /home/claude/kalshi-capital
python3 -I research/notes/p4-weekday-bias-2026-12-30.py > research/notes/p4-weekday-bias-2026-12-30.out.txt   # selftest first, ~10 s
python3 -I research/notes/p4-weekday-bias-2026-12-30.py | diff - research/notes/p4-weekday-bias-2026-12-30.out.txt   # byte-identical
md5sum research/notes/p4-weekday-bias-2026-12-30.prereg.txt   # 10cc08c12c14467966bfa2367984404c
```
Data: `data/` as synced at 2026-12-30 13:48Z (tick in `data/health.json`); a later `bash scripts/sync_data.sh` adds recorded events and can change the counts.
