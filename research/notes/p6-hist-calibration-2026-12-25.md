# P6: historical calibration of the gold and silver ladders: the +14c bias is gone on the longer sample (2026-12-25, Quant P6)

**Pre-registered** in `research/notes/p6-hist-calibration-2026-12-25.prereg.txt` (written before any outcome statistic was computed; unchanged, sha256 4b337773ee5e03563447f26b1f234d5bf7218b268ea94cca5b46b6d5cf5c2e78).
Script `research/notes/code/p6_hist_calibration.py` (read-only, deterministic, numpy only, besides the repo's `engine.panel`/`engine.fees`), exact output `research/notes/p6_hist_calibration.out.txt`.
Every number below is copied from that output. Paper money; no Kalshi account tool and no connector was called; `data/` was only read.

## Summary

1. **The +14c bias does not replicate; it flips sign on the longer sample.** The earlier 9 recorded events (4 days) gave +14c at 2h. On Kalshi's own history (29 closing days of quotes per metal, 58 daily events, source `hist`) the pooled daily
   (gold + silver) mean (outcome - mid) at 2h is **-4.44c, sd 22.9, t -1.04, 29 clusters**. On the 4 recorded days it is **+14.27c (4 clusters, t +1.85)**. All 33 days together: **-2.17c, t -0.55** (DAILY, h = 2).
   The sign split is the same at every horizon: `hist` is negative at 1, 2, 4, 8, 24 h (-3.38, -4.44, -0.86, -6.49, -4.01c) and `rec` is positive at all five (+15.57, +14.27, +11.85, +8.52, +0.82c). The bias lived only in the last four days.
2. **Ladder-centre gap at 2h (the cleaner statement): zero on the daily series.** KXGOLDD +0.66 USD (33 days, t +0.23), KXSILVERD +0.03 USD (t +0.38), pooled daily +0.04% of the print (t +0.33). A +14c bias would show up as a centre BELOW the print (negative gap); it does not.
   The one exception is the gold weekly: -8.11 USD, 9 weeks, t -3.47 (8 of the 9 weekly gaps are negative in the per-event table). That is a descriptive lead on 9 clusters with ~3 eligible rungs per ladder; it is one of several descriptive cells and cannot pass the rule (n < 30).
3. **Verdict on the 120 confirmatory taker cells (5 horizons x 4 series x 3 price cells x 2 sides): 0 `candidate`, 11 `no edge`, 109 `unproven`.** 52 cells have >= 30 clusters; in those 19 have a positive net mean, 3 of them with both halves positive, and the largest t is +1.12
   (KXGOLDD, 8 h, middle cell, always-NO, +6.16c, 32 clusters). 15 cells reach t >= 3.34, **all of them with <= 22 clusters and all of them zero-variance artefacts** (output section 6a: longshots that never paid, favourites that always paid); none is a `candidate`.
4. **Nothing here is an edge, a seat or a bot.** The Kalshi taker fee and a sample of 29 to 33 quote-days per daily series cannot support more. 80% power for +2c needs 631 to 3262 clusters in the 36 favourite/middle cells that have >= 30 clusters (152 to 1406 in the 16 longshot cells, where the sd is degenerate; n80 column and section 3b of the output).

**Three caveats that apply to every table below.** (1) History `yb`/`ya` are the CLOSING best bid and ask of that hour, one quote an hour, not a tape. (2) Sizes are 0, so the depth is unknown and a taker fill at the touch is an assumption.
(3) There are no perps in the history frames. Also: recorded frames (source `rec`, the 12-21..12-24 events) are point-in-time snapshots about every 30 minutes, a different quote than the hourly close, and they carry only 4 to 28 of a ladder's 40 rungs.

## Sample (what was actually usable)

| series | events in history_markets | of which with any history frame | recorded events with frames | of which settled (eligible) | eligible total | clusters (distinct closes) |
|---|---|---|---|---|---|---|
| KXGOLDD | 67 | 29 | 5 | 4 | 33 | 33 |
| KXSILVERD | 67 | 29 | 5 | 4 | 33 | 33 |
| KXGOLDW | 17 | 8 | 1 | 1 | 9 | 9 |
| KXSILVERW | 17 | 8 | 1 | 1 | 9 | 9 |

- Only 29 daily and 8 weekly events per metal have ANY quote (Kalshi's hourly candle files start with the 2026-10-29 close). **94 events (38 + 38 daily, 9 + 9 weekly) have results and prints but no quote**, so the "about 67 daily events" shrink to 29 quote-days (+4 recorded = 33).
- Quotes are sparse: at 2h an event keeps on average 6.4 eligible rungs (KXGOLDD), 5.1 (KXSILVERD), 3.4 (KXGOLDW), 1.7 (KXSILVERW) of 40. A rung with no candle in the hour is absent (not carried). Over all rungs dropped by the rung filter, the dominant reason is a missing side (1751 of the rungs at 2h); none was crossed and none failed the spread <= 0.10 test.
- Unsettled recorded events (12-28 daily) are excluded; no event was dropped for an outcome-related reason.
- Prereg reading of "two-sided (yb and na present)": in every record `na = 1 - yb`, so (yb, na) carries one side only and its spread is identically 0; I required the YES bid (yb) and the YES ask (1 - nb) and used the spread of that pair.

## 1. Calibration: mean over rungs of (outcome - mid), cents, then mean over clusters

Cluster = the close epoch (gold and silver daily share one; the weeklies share one; on 12-24 the weekly and the daily closed at the same instant because Friday 12-25 is a holiday). Columns: events, clusters, mean, sd across clusters, t, first/second-half mean by date (n clusters), same sign.
The 20 series rows are the confirmatory-family inputs; DAILY and ALL4 are extra looks (labels are descriptive). The same tables for the favourite, longshot and middle price cells are in sections 1.2-1.4 of the output.

| group | h | events | clusters | mean c | sd | t | half 1 (n) | half 2 (n) | same sign | label |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | 1 | 33 | 33 | -1.22 | 18.3 | -0.38 | +1.06 (16) | -3.36 (17) | no | unproven |
| KXGOLDD | 2 | 33 | 33 | -1.52 | 21.9 | -0.40 | -1.58 (16) | -1.46 (17) | yes | unproven |
| KXGOLDD | 4 | 33 | 33 | +0.29 | 21.3 | +0.08 | -1.51 (16) | +1.98 (17) | no | unproven |
| KXGOLDD | 8 | 32 | 32 | -4.90 | 21.9 | -1.26 | -8.83 (16) | -0.96 (16) | yes | unproven |
| KXGOLDD | 24 | 32 | 32 | -1.94 | 26.4 | -0.41 | -6.13 (16) | +2.26 (16) | no | unproven |
| KXSILVERD | 1 | 33 | 33 | -0.94 | 22.2 | -0.24 | +0.45 (16) | -2.26 (17) | no | unproven |
| KXSILVERD | 2 | 33 | 33 | -2.83 | 25.7 | -0.63 | -1.44 (16) | -4.13 (17) | yes | unproven |
| KXSILVERD | 4 | 33 | 33 | +1.07 | 23.8 | +0.26 | -0.63 (16) | +2.67 (17) | no | unproven |
| KXSILVERD | 8 | 33 | 33 | -4.36 | 20.7 | -1.21 | -8.20 (16) | -0.75 (17) | yes | unproven |
| KXSILVERD | 24 | 33 | 33 | -4.52 | 26.9 | -0.97 | -9.82 (16) | +0.47 (17) | no | unproven |
| KXGOLDW | 1 | 9 | 9 | +14.85 | 28.9 | +1.54 | +8.64 (4) | +19.82 (5) | yes | unproven |
| KXGOLDW | 2 | 9 | 9 | +11.06 | 12.0 | +2.75 | +7.33 (4) | +14.05 (5) | yes | unproven |
| KXGOLDW | 4 | 9 | 9 | +5.90 | 15.2 | +1.17 | -1.34 (4) | +11.70 (5) | no | unproven |
| KXGOLDW | 8 | 9 | 9 | -2.03 | 25.7 | -0.24 | -14.73 (4) | +8.12 (5) | no | unproven |
| KXGOLDW | 24 | 9 | 9 | -1.87 | 25.5 | -0.22 | -21.13 (4) | +13.54 (5) | no | unproven |
| KXSILVERW | 1 | 8 | 8 | +3.84 | 23.3 | +0.47 | +8.00 (4) | -0.31 (4) | no | unproven |
| KXSILVERW | 2 | 9 | 9 | -7.23 | 21.1 | -1.03 | -8.90 (4) | -5.90 (5) | yes | unproven |
| KXSILVERW | 4 | 9 | 9 | -4.49 | 16.0 | -0.84 | -6.60 (4) | -2.80 (5) | yes | unproven |
| KXSILVERW | 8 | 9 | 9 | -5.63 | 15.1 | -1.12 | -15.02 (4) | +1.88 (5) | no | unproven |
| KXSILVERW | 24 | 9 | 9 | -4.60 | 23.7 | -0.58 | -23.20 (4) | +10.28 (5) | no | unproven |
| DAILY (extra) | 1 | 66 | 33 | -1.08 | 17.8 | -0.35 | +0.75 (16) | -2.81 (17) | no | unproven |
| DAILY (extra) | 2 | 66 | 33 | -2.17 | 22.8 | -0.55 | -1.51 (16) | -2.80 (17) | yes | unproven |
| DAILY (extra) | 4 | 66 | 33 | +0.68 | 22.1 | +0.18 | -1.07 (16) | +2.33 (17) | no | unproven |
| DAILY (extra) | 8 | 65 | 33 | -4.67 | 20.7 | -1.30 | -8.51 (16) | -1.05 (17) | yes | unproven |
| DAILY (extra) | 24 | 65 | 33 | -3.42 | 25.8 | -0.76 | -7.97 (16) | +0.86 (17) | no | unproven |
| ALL4 (extra) | 1 | 83 | 41 | +1.48 | 18.4 | +0.52 | +2.27 (20) | +0.74 (21) | yes | unproven |
| ALL4 (extra) | 2 | 84 | 41 | -1.35 | 20.8 | -0.41 | -1.36 (20) | -1.33 (21) | yes | unproven |
| ALL4 (extra) | 4 | 84 | 41 | +0.62 | 20.5 | +0.19 | -1.65 (20) | +2.79 (21) | no | unproven |
| ALL4 (extra) | 8 | 83 | 41 | -4.53 | 20.2 | -1.43 | -9.79 (20) | +0.48 (21) | no | unproven |
| ALL4 (extra) | 24 | 83 | 41 | -3.97 | 25.1 | -1.02 | -10.81 (20) | +2.54 (21) | no | unproven |

Reading: in the ALL cell every one of the 30 rows is `unproven`; the largest |t| is +2.75 (KXGOLDW, 2 h, 9 clusters, sd 12.0) and no row with >= 30 clusters has |t| above 1.43. The only `bias confirmed` label anywhere in section 1 is the extra DAILY 1 h LONG-cell row (-4.38c, t -13.45, 30 clusters), which is the zero-variance artefact of section 3 (no longshot paid), not a calibration finding.

### 1b. Source split: the +14c is the recorded days only

| group | h | source | events | clusters | mean c | sd | t | half 1 (n) | half 2 (n) | same sign |
|---|---|---|---|---|---|---|---|---|---|---|
| DAILY | 1 | hist | 58 | 29 | -3.38 | 17.8 | -1.02 | -1.63 (14) | -5.01 (15) | yes |
| DAILY | 1 | rec | 8 | 4 | +15.57 | 4.2 | +7.37 | +17.17 (2) | +13.98 (2) | yes |
| DAILY | 2 | hist | 58 | 29 | -4.44 | 22.9 | -1.04 | -5.30 (14) | -3.64 (15) | yes |
| DAILY | 2 | rec | 8 | 4 | +14.27 | 15.4 | +1.85 | +7.95 (2) | +20.58 (2) | yes |
| DAILY | 4 | hist | 58 | 29 | -0.86 | 22.9 | -0.20 | -4.68 (14) | +2.71 (15) | no |
| DAILY | 4 | rec | 8 | 4 | +11.85 | 11.1 | +2.14 | +10.48 (2) | +13.22 (2) | yes |
| DAILY | 8 | hist | 57 | 29 | -6.49 | 20.6 | -1.70 | -11.20 (14) | -2.09 (15) | yes |
| DAILY | 8 | rec | 8 | 4 | +8.52 | 18.5 | +0.92 | +1.56 (2) | +15.47 (2) | yes |
| DAILY | 24 | hist | 57 | 29 | -4.01 | 26.6 | -0.81 | -7.20 (14) | -1.03 (15) | yes |
| DAILY | 24 | rec | 8 | 4 | +0.82 | 21.6 | +0.08 | -14.98 (2) | +16.62 (2) | no |
| ALL4 | 1 | hist | 73 | 37 | +0.13 | 18.8 | +0.04 | +0.58 (18) | -0.30 (19) | no |
| ALL4 | 1 | rec | 10 | 4 | +14.03 | 7.1 | +3.93 | +17.17 (2) | +10.90 (2) | yes |
| ALL4 | 2 | hist | 74 | 37 | -2.95 | 20.8 | -0.86 | -4.30 (18) | -1.67 (19) | yes |
| ALL4 | 2 | rec | 10 | 4 | +13.46 | 16.2 | +1.66 | +7.95 (2) | +18.97 (2) | yes |
| ALL4 | 4 | hist | 74 | 37 | -0.52 | 21.0 | -0.15 | -4.52 (18) | +3.28 (19) | no |
| ALL4 | 4 | rec | 10 | 4 | +11.16 | 11.6 | +1.92 | +10.48 (2) | +11.83 (2) | yes |
| ALL4 | 8 | hist | 73 | 37 | -5.83 | 20.1 | -1.76 | -12.02 (18) | +0.03 (19) | no |
| ALL4 | 8 | rec | 10 | 4 | +7.54 | 19.1 | +0.79 | +1.56 (2) | +13.52 (2) | yes |
| ALL4 | 24 | hist | 73 | 37 | -4.41 | 25.7 | -1.04 | -10.53 (18) | +1.39 (19) | no |
| ALL4 | 24 | rec | 10 | 4 | +0.04 | 20.6 | +0.00 | -14.98 (2) | +15.07 (2) | no |
| KXGOLDD | 2 | hist | 29 | 29 | -3.25 | 22.3 | -0.78 | -5.69 (14) | -0.97 (15) | yes |
| KXGOLDD | 2 | rec | 4 | 4 | +11.04 | 14.7 | +1.50 | +2.65 (2) | +19.42 (2) | yes |
| KXSILVERD | 2 | hist | 29 | 29 | -5.63 | 25.4 | -1.19 | -4.91 (14) | -6.30 (15) | yes |
| KXSILVERD | 2 | rec | 4 | 4 | +17.50 | 19.3 | +1.81 | +13.25 (2) | +21.74 (2) | yes |
| KXGOLDW | 2 | hist | 8 | 8 | +12.62 | 11.9 | +3.01 | +7.33 (4) | +17.91 (4) | yes |
| KXGOLDW | 2 | rec | 1 | 1 | -1.38 | - | - | - (0) | -1.38 (1) | no |
| KXSILVERW | 2 | hist | 8 | 8 | -7.70 | 22.5 | -0.97 | -8.90 (4) | -6.50 (4) | yes |
| KXSILVERW | 2 | rec | 1 | 1 | -3.50 | - | - | - (0) | -3.50 (1) | no |

(`hist` = Kalshi candles, `rec` = recorded frames. The `rec` row for ALL4 at 2h is the scorer's 9 events plus the KXSILVERW weekly, under this study's frame rule and filters: +13.46c, t +1.66 on 4 clusters, which reproduces the earlier +14.4c.)

## 2. Ladder-centre gap at 2h

Strike where the interpolated mid crosses 0.50 (first adjacent eligible pair, bracket <= 4 median strike spacings; 5 of 84 events had no bracket) minus the settlement print. Sign fixed in advance: bias > 0 (outcomes above mids) means a negative gap.
Per-event rows are in section 4 of the output.

| group | unit | events | clusters | mean gap | sd across clusters | t | half 1 (n) | half 2 (n) | same sign | median bracket width $ |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDD | $ | 33 | 33 | +0.66 | 16.6 | +0.23 | +0.85 (16) | +0.49 (17) | yes | 10.00 |
| KXGOLDD | % | 33 | 33 | +0.02 | 0.4 | +0.23 | +0.02 (16) | +0.02 (17) | yes | 10.00 |
| KXSILVERD | $ | 33 | 33 | +0.03 | 0.4 | +0.38 | +0.04 (16) | +0.02 (17) | yes | 0.25 |
| KXSILVERD | % | 33 | 33 | +0.06 | 0.9 | +0.37 | +0.07 (16) | +0.04 (17) | yes | 0.25 |
| KXGOLDW | $ | 9 | 9 | -8.11 | 7.0 | -3.47 | -6.62 (4) | -9.29 (5) | yes | 20.00 |
| KXGOLDW | % | 9 | 9 | -0.22 | 0.2 | -3.42 | -0.18 (4) | -0.25 (5) | yes | 20.00 |
| KXSILVERW | $ | 4 | 4 | -0.06 | 0.1 | -0.88 | -0.13 (2) | -0.00 (2) | yes | 1.00 |
| KXSILVERW | % | 4 | 4 | -0.15 | 0.3 | -0.92 | -0.29 (2) | -0.02 (2) | yes | 1.00 |
| DAILY (extra) | % | 66 | 33 | +0.04 | 0.7 | +0.33 | +0.05 (16) | +0.03 (17) | yes | 5.12 |
| ALL4 (extra) | % | 79 | 41 | -0.01 | 0.6 | -0.08 | +0.01 (20) | -0.03 (21) | no | 10.00 |

The daily gap is statistically zero on 33 days with the same sign in both halves, but only because the typical gap is a few dollars against a $10 gold rung spacing; single days are large (KXGOLDD 11-25: -45.11 USD, 12-09: -41.34 USD, 11-19: +42.18 USD, 11-05: +26.73 USD). On the recorded days 12-21..12-24 the print was at or above the 2h centre in 7 of 8 events (gold +0.17, -3.28, -17.90, -3.12; silver -0.01, -0.18, -0.42, -0.02 USD), which on ladders with 4-7 eligible rungs is what produced the +14c; against the history's day-to-day scatter (sd of the daily gold gap 16.6 USD) these are ordinary days.

## 3. Taker economics net of the Kalshi fee, held to settlement

YES = buy at 1 - nb, NO = buy at na, fee = ceil(7p(1-p)100 - 1e-9)/10000 per contract at the price paid (identical to `engine.fees.kalshi_fee(p, 100)/100` on all 99 prices). FAV cell: NO is the longshot side; LONG cell: YES is the longshot side.
Full table with n, clusters, mean, sd, t, half means, gross and n80 for all 120 (+60 extra) cells: section 3 of the output. Verdict grid (U = unproven, N = no edge, C = candidate; clusters in brackets):

| series | h | FAV NO | FAV YES | LONG NO | LONG YES | MID NO | MID YES |
|---|---|---|---|---|---|---|---|
| KXGOLDD | 1 | U (23) | U (23) | U (22) | N (22) | U (33) | U (33) |
| KXGOLDD | 2 | U (32) | U (32) | U (33) | U (33) | U (33) | U (33) |
| KXGOLDD | 4 | U (33) | U (33) | U (33) | U (33) | U (33) | U (33) |
| KXGOLDD | 8 | U (30) | U (30) | U (32) | N (32) | U (32) | N (32) |
| KXGOLDD | 24 | U (32) | N (32) | U (31) | U (31) | U (32) | U (32) |
| KXSILVERD | 1 | U (24) | U (24) | U (22) | N (22) | U (33) | U (33) |
| KXSILVERD | 2 | U (33) | N (33) | U (32) | U (32) | U (33) | U (33) |
| KXSILVERD | 4 | U (32) | U (32) | U (33) | U (33) | U (33) | U (33) |
| KXSILVERD | 8 | U (33) | N (33) | U (33) | N (33) | U (33) | N (33) |
| KXSILVERD | 24 | U (31) | N (31) | U (30) | N (30) | U (33) | U (33) |
| KXGOLDW | 1 | U (6) | U (6) | U (7) | U (7) | U (6) | U (6) |
| KXGOLDW | 2 | U (8) | U (8) | U (9) | U (9) | U (9) | U (9) |
| KXGOLDW | 4 | U (8) | U (8) | U (9) | U (9) | U (9) | U (9) |
| KXGOLDW | 8 | U (9) | U (9) | U (9) | U (9) | U (9) | U (9) |
| KXGOLDW | 24 | U (9) | U (9) | U (9) | U (9) | U (9) | U (9) |
| KXSILVERW | 1 | U (3) | U (3) | U (4) | U (4) | U (4) | U (4) |
| KXSILVERW | 2 | U (3) | U (3) | U (6) | U (6) | U (6) | U (6) |
| KXSILVERW | 4 | U (6) | U (6) | U (6) | U (6) | U (8) | U (8) |
| KXSILVERW | 8 | U (9) | U (9) | U (8) | U (8) | U (9) | U (9) |
| KXSILVERW | 24 | U (9) | U (9) | U (9) | U (9) | U (9) | U (9) |

- looked at: 120 cells; verdicts: no edge 11, unproven 109
- cells with >= 30 clusters: 52; with >= 10 clusters: 60; with 0 events: 0
- among the 52 cells with >= 30 clusters: positive net mean in 19; positive mean AND both halves > 0: 3; largest t = +1.12 (KXGOLDD h=8 MID NO, mean +6.16c, 32 clusters); the primary cells with >= 30 clusters and t >= 3.34: 0
- cells with t >= 3.34 (any cluster count): 15; with a positive mean and t >= 2: 17

Cells with t >= 3.34 (any cluster count), none is a candidate:

| group | h | cell | side | clusters | mean net c | sd | t | half 1 (n) | half 2 (n) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| KXGOLDW | 24 | LONG | NO | 9 | +3.53 | 1.0 | +10.99 | +3.36 (4) | +3.67 (5) | unproven |
| KXGOLDD | 1 | LONG | NO | 22 | +3.99 | 2.1 | +8.97 | +4.03 (11) | +3.96 (11) | unproven |
| KXSILVERW | 8 | LONG | NO | 8 | +2.79 | 0.9 | +8.78 | +2.91 (4) | +2.68 (4) | unproven |
| KXSILVERD | 1 | LONG | NO | 22 | +2.80 | 1.8 | +7.35 | +3.13 (11) | +2.46 (11) | unproven |
| KXGOLDW | 4 | LONG | NO | 9 | +3.73 | 1.6 | +7.14 | +5.02 (4) | +2.70 (5) | unproven |
| KXSILVERW | 1 | LONG | NO | 4 | +1.63 | 0.5 | +7.00 | +1.86 (2) | +1.40 (2) | unproven |
| KXGOLDW | 4 | FAV | YES | 8 | +3.26 | 1.4 | +6.43 | +3.61 (4) | +2.91 (4) | unproven |
| KXSILVERW | 8 | FAV | YES | 9 | +2.86 | 1.4 | +6.30 | +2.02 (4) | +3.54 (5) | unproven |
| KXGOLDW | 2 | LONG | NO | 9 | +4.25 | 2.1 | +6.07 | +4.90 (4) | +3.73 (5) | unproven |
| KXSILVERW | 24 | LONG | NO | 9 | +3.26 | 1.7 | +5.93 | +3.73 (4) | +2.89 (5) | unproven |
| KXGOLDW | 2 | FAV | YES | 8 | +5.02 | 2.7 | +5.18 | +5.13 (4) | +4.90 (4) | unproven |
| KXSILVERW | 1 | FAV | YES | 3 | +5.60 | 1.9 | +5.18 | +3.73 (1) | +6.54 (2) | unproven |
| KXSILVERW | 4 | LONG | NO | 6 | +4.35 | 2.2 | +4.87 | +4.04 (3) | +4.67 (3) | unproven |
| KXGOLDW | 1 | FAV | YES | 6 | +3.11 | 1.8 | +4.14 | +3.11 (3) | +3.11 (3) | unproven |
| KXSILVERW | 2 | LONG | NO | 6 | +4.51 | 2.7 | +4.04 | +3.73 (3) | +5.29 (3) | unproven |

**Reading.** (i) All 15 have 3-22 clusters, so the rule's n >= 30 gate holds them at `unproven`. (ii) They are the degenerate corner of a t statistic: when no longshot ever pays, per-cluster P&L is just 1 - price - fee, whose sd across clusters is the sd of the PRICES (0.5-2.7c), so t is huge and says nothing about sampling risk. Output section 6a (post-hoc) shows it: KXGOLDD at 1h, longshot rungs: 28 rungs, 0 wins, 1.32 expected; pooled daily at 1h: 53 rungs, 0 wins, 2.27 expected (P(0 wins) = 0.097 even with rungs treated as independent). "+3.4c on 30 clusters" is the price of two or three missing longshot hits, not a measured edge; the same pooled row shows 15 wins vs 7.94 expected at 4h (P(X >= 15) = 0.013), the opposite sign, so the longshot "edge" does not persist across horizons.
(iii) The 19 positive cells among the 52 with >= 30 clusters all have t <= +1.12 and most have halves of opposite sign. The three with both halves positive are all favourite-cell NO (buying the cheap NO on a >= 0.90 rung): KXGOLDD 2 h (+2.41c), KXSILVERD 2 h (+6.25c), KXSILVERD 8 h (+2.74c), with t +0.53, +1.11, +0.64. They are the mirror of the one repeated negative pattern, **buying the favourite loses at the long horizons**: always-YES in the FAV cell nets -6.33c (2h), -4.09c (8h), -6.26c (24h) pooled daily, labelled `no edge` on the primary series cells KXSILVERD at 2, 8, 24 h and KXGOLDD at 24 h; rung-level, favourites at 24 h won 283 of 324 against 307.19 expected (a rung-level tail that overstates the evidence because nested rungs move together; the cluster-level calibration is -4.29c, t -1.17). That is a fat-tail lead (not tested further) and is far from the bar.

## 4. Multiple testing and what was looked at

Confirmatory family 120 taker cells (counted whether or not populated), bar t >= 3.34 (the fund's, one-sided Bonferroni 0.05/120). Extra looks: 60 pooled taker cells, 120 calibration cells (80 series + 40 pooled; 300 stat cells in all, as printed in the output), the source split, the centre-gap table (10 rows) and the section 6 post-hoc tables. The pooled rows cannot produce a `candidate`; none would have (the only pooled row that met n >= 30, t >= 3.34 and positive halves is the degenerate DAILY h = 1 longshot-NO cell, marked "would be candidate" in the output and explained above).
After the first run I added to the script (all labelled in the output, none changes a statistic or verdict): the list of every cell with t >= 3.34, the `among the 52 cells` and n80-range lines, the two event lists (rung count not 40, close off the hour) and section 6 (observed-vs-expected wins, gold/silver correlation, unfiltered near-close check). The prereg file was not touched (hash above).

## 5. Data inconsistencies and oddities found

- **Coverage:** 94 settled events with prints but no quote (candle files begin with the 2026-10-29 close); the "67 daily events" are 29 usable + 38 without quotes.
- **Overlap cross-check impossible:** history frames end 2026-12-19 04:00Z, recorded frames start 2026-12-19 23:36Z, so there are 0 overlapping hours; the history's quote fields could not be checked against recorded ones.
- **Rung sets:** history events have 40 rungs (KXGOLDD 11-09 and 08-31: 50; KXSILVERD 08-31: 48); recorded events have only the rungs the recorder kept: KXGOLDD 28 / 26 / 21 / 24 (12-21..12-24) and 7 (12-28), KXSILVERD 27 / 24 / 19 / 20 and 4 (12-28), KXGOLDW 16, KXSILVERW 7 (the 12-24 weeklies). The results are therefore on a different rung set in `rec` than in `hist`.
- **One-sided and stale quotes:** of 128094 history records, 19424 have an ask but no bid and 15207 a bid but no ask (recorded: 1806 and 1729 of 13431); 28576 of 99003 consecutive-hour two-sided pairs have an unchanged (yb, ya). The dropped one-sided rungs are why a 40-rung ladder gives only 1.4 to 6.4 usable rungs per event at 1-2 h (section 0b of the output), and an hourly record exists only for an hour with a candle, so rung presence may itself correlate with activity (unmeasured).
- **Clean checks (all zero):** no crossed quotes, no duplicate frames or (ts, id) records (history and recorded), no record stamped after its market's close, no event whose rung results are not monotone in strike, no event whose rungs carry different prints, no result that disagrees with `res = 1 iff print > strike` (3 prints sit exactly on a strike and the result is NO, consistent with strict "greater"); `na = 1 - yb` and `nb = 1 - ya` hold in every record. Only 25 of 406 (event, horizon) frames with >= 2 eligible rungs have mids that rise with strike somewhere.
- **Event id vs close time:** 8 events (the 11-26 daily and 11-27 weekly half sessions, and the 12-24 daily and weekly) close off the hour: 19:30Z, 19:45Z, 18:45Z, while the id carries only an hour (e.g. KXGOLDD-26NOV2614, KXGOLDD-26DEC2413). I used `close` (it equals `exp` in the records I looked at); the id's hour is not the minute-accurate close, which matters for any code that parses ids.
- **Clock-convention check is inconclusive:** only 5 / 5 / 2 / 1 events (KXGOLDD, KXSILVERD, KXGOLDW, KXSILVERW) have a two-sided rung in the last hour before the close, because rungs near the close have usually collapsed to one side; there, 2 of 8 KXGOLDD rungs sat on the wrong side of 0.5. The frame `ts` = end of the candle hour is the engine's documented contract and I did not find evidence against it, but I also could not verify it independently.

## 6. What would change the conclusion

- A **positive, same-sign-in-both-halves daily bias with >= 30 clusters and t >= 3.34** on the recorded series. The recorded days add about 4 clusters a week per metal; the history cannot grow (no quotes before 10-29), so 30 recorded clusters is about seven more weeks; and a pooled hist + rec test would have to overcome 29 hist days that currently point the other way (DAILY 2 h: -2.17c over 33 days, t -0.55).
- **Intraday or depth data** (sizes, not hourly closes): taker economics here assume a fill at the touch; a fill assumed at the touch with unknown depth can only flatter the cells.
- A mechanism for the 2h weekly-gold gap (-8.11 USD, 9 weeks): more weekly closes (about one a week) or a reason (Friday afternoon move, settlement-print convention). It is a lead, not a result.
- A cluster-robust test for the zero-variance cells (permutation or beta-binomial per rung) would be the right replacement for the t in the FAV/LONG cells; the pre-registered t is kept here and flagged as degenerate.

Not a seat candidate, no bot built, nothing proposed to trade. Re-run `python3 research/notes/code/p6_hist_calibration.py` as recorded days accrue (the output file is overwritten; keep this note's numbers tied to the committed output).

