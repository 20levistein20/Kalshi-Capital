# Jobless claims in the holiday weeks: does the KXJOBLESSCLAIMS ladder price them? (P5-05 exposure)

P5 researcher (Opus), for PM Celeste Navarro, 2026-12-11 ~08:50-09:10Z. Paper research only. No orders. `data/` was read, not written.
Script: `pods/P5/research/claims_holiday.py` (read-only; `python3 pods/P5/research/claims_holiday.py` reproduces every
computed number below). Inferred items are labelled **(inferred)**.

## 0. Bottom line

- **History sees one strong pattern in the holiday weeks.** W+2 is the second full week after Thanksgiving; in 2026 that is the
  week ending Dec 12, released Dec 17. In all 9 usable years, SA claims *fell* from W+1 to W+2: mean -15.7k, sd 6.9k, range -4
  to -27k.
- The live 26DEC17 ladder is centred at about 190k (median 190.2k; probit fit 189.2k, sd 10.7k). A last-print + historical-change
  fair is centred at 177.3k (sd 7.3k). **The ladder sits about 12-13k above that fair, and is wider.**
- **P5-05 is exposed for Dec 17.** It holds 28 YES ≥180k @87c. Fair P(≥180k) is 0.38 (Fair A), 0.55 (level-scaled A%) or 0.44
  (the 9 historical outcomes). Only the weak pre-holiday-anchor fair B gives 0.70. The ladder mid is 0.83. The lower tail that
  P5-05 sells (≤179k) is *under*priced relative to holiday history, the opposite of the bot's thesis. P5-05 is frozen on this
  release, so the issue is the 28 lots it holds and its quoting on the later holiday ladders once they list.
- The later weeks show no consistent sign at W+3 (Dec 24) or W+4 (Dec 31): sd 11-12k, close to the non-holiday sd of 9.5-11.7k.
  W+5 (Jan 7) leans down: mean -7.7k, 6 of 9 years negative, sd 13.2k.
- This is a hypothesis for a shadow log, not an edge. n = 9 (2010-2014 could not be fetched). The fair ignores consensus,
  state-level detail and the 2026 seasonal factors. One release a year is a W+2.

## 1. Live ladder: KXJOBLESSCLAIMS-26DEC17 (week ending Dec 12, 2026)

Read with `get_event_odds KXJOBLESSCLAIMS-26DEC17`, fetched_at **2026-12-11T08:51:45Z**. It is the only open KXJOBLESSCLAIMS
event: get_event_odds on -26DEC23 and -26DEC24 returned HTTP 404, and search_markets lists only -26DEC17. Kalshi lists each week
after the previous print (26DEC17 opened 12-10 15:30Z), so the Dec 24, Dec 31 and Jan 7 ladders do not exist yet. All strikes
close 2026-12-17T13:29Z; expected expiration is 14:59Z.

| strike (≥K) | YES bid | YES ask | bid size | ask size | volume | OI | last |
|---|---|---|---|---|---|---|---|
| 170,000 | 0.89 | 0.99 | 59 | 101 | 0 | 0 | — |
| 175,000 | 0.89 | 0.99 | 62 | 101 | 1 | 1 | 0.99 |
| 180,000 | 0.79 | 0.87 | 5 | 102 | 234.37 | 205.60 | 0.87 |
| 185,000 | 0.69 | 0.73 | 76 | 17 | 322.17 | 293.98 | 0.67 |
| 190,000 | 0.49 | 0.56 | 97 | 459 | 141.93 | 138.90 | 0.59 |
| 195,000 | 0.34 | 0.35 | 105 | 50 | 0 | 0 | — |
| 200,000 | 0.14 | 0.18 | 15 | 25 | 106.05 | 106.05 | 0.20 |
| 205,000 | 0.01 | 0.08 | 100 | 322.05 | 1 | 1 | 0.10 |
| 210,000 | 0.01 | 0.06 | 100 | 442 | 1 | 1 | 0.09 |
| 215,000 | 0.01 | 0.04 | 100 | 338 | 1 | 1 | 0.10 |
| 220,000 | 0.01 | 0.04 | 100 | 153 | 1 | 1 | 0.10 |

The book is thin: total volume is about 810 lots, almost all on 180-200. Re-check at 09:04:15Z with `get_market
KXJOBLESSCLAIMS-26DEC17-185000`: YES 0.69/0.73, sizes 76/17 (unchanged). An orderbook read of the 180k strike at about 09:02Z
showed a 125-lot NO bid at 0.14, so the YES ask had moved to 0.86 (truncated book, 10 levels per side). get_event_odds then hit
HTTP 429 and was not re-run.

**The ladder has drifted lower since P5-05's fill.** From `data/snaps`:

| frame | 180k | 185k | 190k |
|---|---|---|---|
| 12-10 19:23Z (fill time) | 85/87 | 75/84 | 56/65 |
| 12-11 08:51Z | 79/87 | 69/73 | 49/56 |

**Rules (verbatim, rules_primary):** "If there are at least 180,000 seasonally adjusted initial jobless claims for the week
ending Dec 12, 2026, then the market resolves to Yes." rules_secondary is empty. Settlement source: "Department of Labor,
https://www.dol.gov/ui/data.pdf".
- **First print or revised:** not stated in the API text. **(inferred)** The advance figure settles it. Expected expiration is
  90 minutes after the 08:30 ET print, and 26DEC10-195000 settled NO and -190000 YES on the 193,000 advance figure. The prior
  week is not revised until the following Thursday.
- **Delay:** not in the API text. The Kalshi event page for -26JUN11 (fetched; stored copy 2026-11-28) shows a "latest
  expiration" one week after the scheduled one. **(inferred)** A delayed DOL release pushes expiry by up to a week. I could not
  fetch the full contract-terms PDF (no URL surfaced).
- **Fees:** config/fund.json `maker_series` does not include KXJOBLESSCLAIMS. The engine's series cache says
  `"KXJOBLESSCLAIMS": {"f": "quadratic", "m": 1.0}`, and the snapshot `fee` field is `['k', 1.0, 0]`. So the maker fee is 0 and
  the taker fee is 0.07·p·(1-p).

**Market-implied distribution.** Method: take the mid of each strike as S(K) = P(X ≥ K). The published number is rounded to the
thousand, so K maps to K-0.5k.
- Quantiles come from linear interpolation of S between adjacent strikes.
- The normal fit is a least-squares fit of probit(1-S) against K-0.5k, using strikes with 0.03 < mid < 0.97 (9 strikes).

| | value |
|---|---|
| median | **190.2k** |
| p10 / p90 | 176.3k / 202.1k |
| implied sd ((p90-p10)/2.563) | 10.1k |
| probit fit | mu 189.2k, sd 10.7k |

## 2. History: sources, vintages and revisions

FRED (`fredgraph.csv?id=ICSA`), oui.doleta.gov (`claims_arch.asp`, `/press/2026/012926.pdf`) and the plain
`https://www.dol.gov/ui/data.pdf` were **all blocked** in this session. Each was a permission prompt that timed out or a proxy
403. ALFRED was not tried. The shell has no internet.

I used one DOL weekly release per season, published in late January or early February, before the spring revision of the
seasonal factors. I read its Section 6 table ("Seasonally Adjusted US Weekly UI Claims"). Values are the first print plus at most
one weekly revision. All URLs were fetched with WebFetch on 2026-12-11 between 08:53 and 09:03Z; the tool served stored copies.
Rows were read through the fetch summariser, so re-check by hand before relying on any single row.

| season | release | URL |
|---|---|---|
| 2015 | Thu 2016-02-04 | https://www.dol.gov/newsroom/releases/eta/20160204 |
| 2016 | Thu 2017-02-02 | https://dol.gov/newsroom/releases/eta/eta20170202?lang=ja |
| 2017 | Thu 2018-02-01 | https://dol.gov/newsroom/releases/eta/eta20180201 |
| 2018 | Thu 2019-01-31 | https://dol.gov/newsroom/releases/eta/eta20190131 |
| 2019 | Thu 2020-01-30 | https://dol.gov/newsroom/releases/eta/eta20200130?lang=ja |
| 2022 | Thu 2023-02-02 | https://dol.gov/newsroom/releases/eta/eta20230202 |
| 2023 | Thu 2024-02-01 | https://dol.gov/newsroom/releases/eta/eta20240201?lang=id |
| 2024 | Thu 2025-02-06 | https://dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20250170.pdf |
| 2025 | Thu 2026-02-05 | https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20260179.pdf |
| 2026 | Thu **2026-12-10** | https://www.dol.gov/ui/data.pdf?release=20261203 (this URL served the Dec 10 release; stored copy 2026-12-10 21:38Z) |

**Gaps.** 2010-2014 are missing: the 2013 and 2014 DOL newsroom pages (eta20130207-0, eta20140130-0) carry no Section 6 table,
eta20120209 failed, and no 2011 or 2015 early-year release surfaced. 2020 and 2021 are excluded by design (pandemic). **n = 9
seasons.**

**The latest print (Dec 10, 2026 release).** The advance SA figure for the week ending Dec 5 was **193,000**, "an increase of
12,000 from the previous week's unrevised level of 181,000". NSA claims were 264,267. "The seasonal factors had expected an
increase of 65,524 (or 36.0 percent)". The 4-week average is 191,750; a year earlier the figure was 235,000.

Thanksgiving week (W0, ending Nov 28) printed 181k on Dec 3 against a Reuters-poll consensus of 195k
(https://stockanalysis.com/news/jobless-claims-december-3-2026/). That article says NSA fell about 32k to 182,427 and the factors
had allowed for a drop of about 23k.

**Revisions, quantified.**

| check | first print | later value | gap | source |
|---|---|---|---|---|
| 2015 Dec 12 | 271 | 272 | +1 | eta20151224, "revised up by 1,000 from 271,000 to 272,000"; released Thu Dec 24, 2015 |
| 2015 Dec 19 | 267 | 267 | 0 | eta20151224; eta20151231 ("unrevised level of 267,000") |
| 2015 Dec 26 | 287 | 287 | 0 | eta20151231; released Thu Dec 31, 2015 |
| 2025 Nov 29 | 191 | 192 | +1 | https://seekingalpha.com/news/4530473 ("192K revised from 191K") |
| 2025 Dec 6 | 236 | 237 | +1 | same |
| 2020 Jan 18 | 211 | 223 | **+12** | eta20200130 |
| 2025 Nov 29, after the spring-2026 factor revision | Feb-2026 vintage 192 | **216** | **+24** | Dec 10, 2026 release |
| 2025 Dec 6 / 13 / 20 / 27, after the factor revision | | | -2 / 0 / 0 / +3 | Dec 10, 2026 release |

Conclusions:
- The pre-annual vintage is within about 1k of the first print in 5 of 6 checks. One-week revisions can reach 12k in January.
- The annual factor revision can move a Thanksgiving week by 24k. Revised (FRED-style) data would misstate the first-print
  history badly at W0. At W+1 to W+4 the 2025 check moved at most 3k.

**2026 release dates.**
- The DOL archive page (https://oui.doleta.gov/unemploy/archive.asp, stored copy 2026-12-10) lists Wednesday releases only for
  Nov 25, 2026 and two weeks in Nov 2027. It shows no December or January exceptions.
- financecalendar.com (https://www.financecalendar.com/event/us-initial-jobless-claims-december-24-2026/, stored copy
  2026-12-10) lists Thu Dec 24, 2026, Thu Dec 31, 2026 and Thu Jan 7, 2027 at 08:30 ET.
- 2015 had the same calendar (Christmas on a Friday), and DOL released on Thu Dec 24 and Thu Dec 31, 2015.
- **(inferred)** All four 2026 releases are on Thursday. Check each new ladder's close_time when it lists.

## 3. Holiday-week changes (Thanksgiving-aligned; SA, thousands)

W0 is the week ending the Saturday after Thanksgiving.

| season (TG) | W-1 | W0 | W+1 | W+2 | W+3 | W+4 | W+5 | Δ W0..W+5 |
|---|---|---|---|---|---|---|---|---|
| 2015 (Nov 26) | 260 | 269 | 282 | 272 | 267 | 287 | 277 | +9 +13 **-10** -5 +20 -10 |
| 2016 (Nov 24) | 251 | 268 | 258 | 254 | 275 | 267 | 237 | +17 -10 **-4** +21 -8 -30 |
| 2017 (Nov 23) | 240 | 238 | 236 | 225 | 245 | 247 | 250 | -2 -2 **-11** +20 +2 +3 |
| 2018 (Nov 22) | 225 | 235 | 233 | 206 | 217 | 221 | 233 | +10 -2 **-27** +11 +4 +12 |
| 2019 (Nov 28) | 213 | 203 | 252 | 235 | 224 | 223 | 214 | -10 +49 **-17** -11 -1 -9 |
| 2022 (Nov 24) | 241 | 226 | 231 | 212 | 216 | 223 | 206 | -15 +5 **-19** +4 +7 -17 |
| 2023 (Nov 23) | 211 | 219 | 221 | 203 | 206 | 220 | 203 | +8 +2 **-18** +3 +14 -17 |
| 2024 (Nov 28) | 215 | 225 | 242 | 220 | 220 | 211 | 203 | +10 +17 **-22** 0 -9 -8 |
| 2025 (Nov 27) | 217 | 192 | 237 | 224 | 215 | 200 | 207 | -25 +45 **-13** -9 -15 +7 |
| **2026 (Nov 26)** | 191 | 181 | 193 | Dec 17 | Dec 24 | Dec 31 | Jan 7 | -10 +12 |

| week | n | mean Δ | sd | share < 0 | share \|Δ\| ≥ 15k | share \|Δ\| ≥ 25k | min / max |
|---|---|---|---|---|---|---|---|
| W0 | 9 | +0.2 | 14.1 | 44% | 33% | 11% | -25 / +17 |
| W+1 | 9 | +13.0 | 20.9 | 33% | 33% | 22% | -10 / +49 |
| **W+2** | 9 | **-15.7** | **6.9** | **100%** | 56% | 11% | -27 / -4 |
| W+3 | 9 | +3.8 | 11.6 | 33% | 22% | 0% | -11 / +21 |
| W+4 | 9 | +1.6 | 11.3 | 44% | 22% | 0% | -15 / +20 |
| W+5 | 9 | -7.7 | 13.2 | 67% | 33% | 11% | -30 / +12 |
| Non-holiday (weeks ending Sep 7 - Oct 31), all | 71 | -1.4 | 11.7 | | 15% | 4% | |
| Non-holiday, excluding hurricane, strike and fraud weeks* | 61 | 0.0 | 9.5 | | 8% | 2% | |

\* Excluded: 2017 Sep 9 - Oct 14 (Harvey and Irma), 2024 Oct 5-19 (Helene, Milton, Boeing), 2025 Sep 13 (the spike after Sep 6).
This is a judgement call; both rows are shown.

**Calendar-aligned check** (week ending Dec 9-15): -10, -4, -11, **+11** (2018 Dec 15), -17, -19, -18, -22, -13. Mean -11.4k,
sd 10.0k, 8 of 9 negative. The W+2 effect survives a switch from Thanksgiving to calendar alignment.

**Mapping 2026.** Thanksgiving was Nov 26, 2026, so W0 is the week ending Nov 28.

| week | reference week ending | release | status |
|---|---|---|---|
| W0 | Nov 28 | Dec 3 | out, 181k |
| W+1 | Dec 5 | Dec 10 | out, 193k |
| **W+2** | **Dec 12** | **Thu Dec 17** | |
| W+3 | Dec 19 | Thu Dec 24 | |
| W+4 | Dec 26 | Thu Dec 31 | |
| W+5 | Jan 2, 2027 | Thu Jan 7, 2027 | |

**Holiday vs non-holiday dispersion.** Only W+1 is clearly more dispersed than Sep-Oct (sd 20.9k vs 9.5-11.7k); it is already
out. W+2 is the *least* dispersed week but has a large, one-signed mean. W+3 and W+4 look like ordinary weeks. W+5 is slightly
wider, with a downward lean. The "15-30k holiday swings" in the brief are real at W0 and W+1, and in a third of W+5s.

## 4. Pre-registered fair for Dec 17 (W+2) and strike-by-strike comparison

Leave-one-out test of W+2 predictors over the 9 seasons (RMSE, thousands):

| predictor | LOO RMSE | mean error |
|---|---|---|
| **A: last print + mean ΔW+2** | **7.3** | |
| A%: last print × (1 + mean %ΔW+2) | 8.1 | |
| C: avg(W0, W+1) + mean | 12.7 | |
| N: naive (last print) | 17.0 | -15.7 |
| B: pre-holiday W-1 + mean(W+2 - W-1) | 17.4 | |

**Pre-registered Fair A: N(193 - 15.7 = 177.3k, sd 6.9·√(1+1/9) = 7.3k), on the unrounded value.** Sensitivity fairs:
- A%: mu 180.3k, sd 6.3k.
- B: mu 188.6k, sd 17.3k.
- Empirical outcomes (193 + each season's ΔW+2): 166, 171, 174, 175, 176, 180, 182, 183, 189k.

Live quotes are from 08:51:45Z. Edges are per contract.
- YES-taker edge = fair - ask - 0.07·ask·(1-ask).
- NO-taker edge = (1 - fair) - (1 - bid) - 0.07·(1-bid)·bid.
- Maker edges have no fee.

| K | bid/ask | mid | Fair A | A% | B | emp (9) | YES taker | NO taker | maker YES@bid | maker NO@(1-ask) |
|---|---|---|---|---|---|---|---|---|---|---|
| 170 | 89/99 | .940 | .858 | .958 | .865 | .89 | -13.2c | +2.5c | -3.2c | +13.2c |
| 175 | 89/99 | .940 | .651 | .824 | .792 | .67 | -34.0c | **+23.2c** | -23.9c | +33.9c |
| 180 | 79/87 | .830 | .383 | .553 | .700 | .44 | -49.5c | **+39.5c** | -40.7c | +48.7c |
| 185 | 69/73 | .710 | .163 | .253 | .593 | .11 | -58.1c | **+51.2c** | -52.7c | +56.7c |
| 190 | 49/56 | .525 | .048 | .072 | .478 | .00 | -52.9c | **+42.5c** | -44.2c | +51.2c |
| 195 | 34/35 | .345 | .009 | .012 | .365 | .00 | -35.7c | +31.5c | -33.1c | +34.1c |
| 200 | 14/18 | .160 | .001 | .001 | .263 | .00 | -18.9c | +13.0c | -13.9c | +17.9c |
| 205 | 1/8 | .045 | .000 | .000 | .178 | .00 | -8.5c | +0.9c | -1.0c | +8.0c |

Strikes 210-220 (1/4-6) show the same pattern as 205.

**Reading.**
- Against Fair A the ladder is **too high in the centre**: it is shifted up about 12-13k, every YES is rich and the gaps run to
  +40-50c. It is also **wider** (sd 10-11k vs 7.3k).
- Against B (the weakest predictor) the ladder is roughly fair through 175-195k, and only the upper tail (200k and up) is rich.
- So the sign of the gap is robust: the ladder is rich on YES at 180-195k under A, A% and the empirical outcomes. The size
  depends entirely on whether the W+2 drop repeats.

**What this cannot show.**
- The market knows things this fair ignores: the consensus (not published yet for the week ending Dec 12), state-level
  comments, and the 2026 seasonal factor for the week ending Dec 12. BLS publishes the factors for the year in advance, but I
  could not reach them. The NSA route (forecast NSA from history, divide by the published factor) is the better fair and is
  not done.
- The spring-2026 factor revision could have removed this residual. It did *not* remove it from the revised 2025 data (Dec 6
  235 → Dec 13 224, -11k), but that is one season.
- n = 9, with 2010-2014 missing. Strike 195 has no volume, and 205-220 have 1-lot volumes. P5's Nov CPI ladder work found
  ladders more peaked than a normal; this fit assumes normality too.
- **A 40c "edge" on a thin weekly ladder is far more likely a model gap than a gift. Treat it as a hypothesis to log.**

## 5. Ledger coverage (`data/snaps`, read-only)

- 109 snapshot files, from 2026-12-09 01:36Z to 2026-12-11 08:34Z. Each file is `{ts, ok, markets[]}`; each market carries
  `id, event, series, strike{type, floor}, yb, ya, ybs, yas, nb, na, vol, oi, close, fee`.
- They cover **one KXJOBLESSCLAIMS release, Dec 10 (26DEC10)**: 71 frames from 12-09 01:36Z to 12-10 13:16Z. The 26DEC17
  ladder has 34 frames since 12-10 15:49Z.
- **Dec 3 is not covered.**
- The engine filter (≥25 lots/24h, spread ≤25c) drops some strikes in some frames (for example 26DEC17-195000, and 180/185 on
  12-09).

26DEC10 (W+1) pre-release ladder vs the actual 193k:

| frame | strikes present | median (interp.) | probit mu / sd |
|---|---|---|---|
| T-24h (12-09 13:21Z) | 175, 190-210, 220 | 195.5k | 194.9 / 9.6 |
| T-6h (12-10 07:10Z) | 170-220 | 195.2k | 193.6 / 10.7 |
| T-1h (12-10 12:15Z) | 170-220 | 194.9k | 194.3 / 11.4 |
| last (12-10 13:16Z) | 170-210 | 194.9k | 193.3 / 12.2 |

Actual 193k: the ladder median was 2k high, well inside 1 sd. For comparison, the Fair-A analogue for W+1 was 181 + 13.0 =
194k with sd 21k. One release: no conclusion.

## 6. Verdict for P5-05 and the shadow-log plan

**Verdict.** On the holiday history, the lower tail P5-05 sells is **underpriced at W+2 (Dec 17), not overpriced.** Its 28 YES
≥180k @87c have a history-based fair of about 0.38-0.55 (B: 0.70) against a mid of 0.83.
- **(inferred)** Expected value is about 28 × (0.44 - 0.87) ≈ **-$12** using the empirical 4/9. The maximum loss is $24.36.
- The bot is frozen on this release (adverse rule; cost 87 vs bid 79), so it cannot add. Its exposure is limited to these 28
  lots, far inside caps.
- At W+3 and W+4 the history shows no direction and ordinary dispersion, so the bot's generic "tail is 20% rich" prior is
  untested but not contradicted.
- At **W+5 (Jan 7)** history leans down (-7.7k, 6/9). The lower tail there is again the risky side.
- The bot's fair is price-derived (1 - 0.8 × tail ask). It cannot see a calendar effect, so any holiday-week lean shows up as
  adverse fills.
- **(inferred)** Suggestion, for a later mutant, not now: skip KXJOBLESSCLAIMS for the W+2 and W+5 weeks. Retiring now would
  only sell into a bid 8c under cost on a thin book.

**Pre-registered shadow log** (no orders; one entry per release; add as a section in this file or an idea file before each
release):

| release | ref. week | history prior for Δ (mean, sd) | prior fair |
|---|---|---|---|
| Thu Dec 17 | Dec 12 (W+2) | -15.7, 6.9 | N(177.3, 7.3) |
| Thu Dec 24 | Dec 19 (W+3) | +3.8, 11.6 | last print + 3.8, sd 12.2 |
| Thu Dec 31 | Dec 26 (W+4) | +1.6, 11.3 | last print + 1.6, sd 11.9 |
| Thu Jan 7 | Jan 2 (W+5) | -7.7, 13.2 | last print - 7.7, sd 13.9 |

"Last print" is the advance figure published the week before, as revised in the release itself if DOL revises it. The sds
include the √(1+1/9) inflation.

- **At T-24h (Wed 13:30Z) and T-1h (Thu 12:30Z), record:**
  - get_event_odds of the event: each strike's yb/ya and sizes, volume, OI, and fetched_at.
  - The ladder median, p10/p90 and probit mu/sd (the method of §1).
  - Fair A and A%, the per-strike fair minus mid, and the taker-net edges.
  - The consensus, if a source publishes one (as a control; record its URL).
  - The 2026 seasonal factor for the reference week, if reachable.
- **After the print, record:**
  - The advance SA figure and its PIT under the ladder (T-1h) and under Fair A.
  - Per-strike Brier for the ladder mids vs Fair A vs A%.
  - Whether the print fell below the T-1h ladder median.
- **Kill conditions:**
  - **W+2 directional hypothesis:** killed if the Dec 17 print is ≥ the T-1h ladder median. One release, because the
    hypothesis claims a 12k shift with 9/9 history; a print at or above the market median contradicts it outright.
  - **Calendar fair in general:** killed if, over the four releases, Fair A's summed Brier is worse than the ladder's mid
    Brier.
- **Build gate:**
  - No build from this season alone; a W+2 happens once a year.
  - Before any build, all of the following must hold:
    1. 2010-2014 are added from first-print-era sources.
    2. The NSA-factor fair is built.
    3. The method is extended to the other holiday weeks with the same structure (July 4, Labor Day, the January weeks) and
       scored on ≥ 8 shadow-logged releases. Fair A must beat the ladder mid on Brier, with positive simulated taker P&L after
       0.07·p·(1-p).
  - Any build must also respect the snapshot filter: watch the thin strikes explicitly.

## 7. Sources (all accessed 2026-12-11, about 08:51-09:05Z)

**Kalshi public connector:**
- get_event_odds KXJOBLESSCLAIMS-26DEC17 (08:51:45Z), -26DEC10 (08:51:49Z), -26DEC23 / -26DEC24 (404).
- get_market -26DEC10-195000 (result no), -26DEC10-190000 (result yes; 09:02:05Z), -26DEC17-180000 (08:51:53Z),
  -26DEC17-185000 (09:04:15Z).
- get_market_orderbook -26DEC17-180000 (about 09:02Z).
- search_markets "initial jobless claims" (08:51:45Z).

**DOL releases:** the URLs in §2, plus https://dol.gov/newsroom/releases/eta/eta20151224?lang=ja and
https://dol.gov/newsroom/releases/eta/eta20151231. https://dol.gov/newsroom/releases/eta/eta20151203 returned the Oct 22, 2015
release text and was not used.

**News:**
- https://stockanalysis.com/news/jobless-claims-december-3-2026/ (stored copy 2026-12-06)
- https://seekingalpha.com/news/4530473-initial-jobless-claims-jump-past-consensus-in-first-week-of-december (Dec 11, 2025)

**Kalshi pages:** https://kalshi.com/markets/kxjoblessclaims/weekly-initial-jobless-claims/kxjoblessclaims-26jun11 and
https://kalshi.com/markets/KXJOBLESSCLAIMS/KXJOBLESSCLAIMS-26AUG27-205000. Neither had rules text.

**Schedule:** https://oui.doleta.gov/unemploy/archive.asp and
https://www.financecalendar.com/event/us-initial-jobless-claims-december-24-2026/.

**Blocked (not used):**
- https://fred.stlouisfed.org/graph/fredgraph.csv?id=ICSA
- https://www.dol.gov/ui/data.pdf
- https://oui.doleta.gov/press/2026/012926.pdf
- https://oui.doleta.gov/unemploy/claims_arch.asp

**Repo:** `data/snaps/2026-12-09..11` (read-only), `data/meta/rules.json`, `data/cache/kalshi_series.json`,
`config/fund.json` (maker_series).
