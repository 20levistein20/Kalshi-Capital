---
id: MACRO-005
title: CPI MoM vs YoY ladder identity for one release month - "one subject = one number" (finding - the identity is loose; edge not observed)
family: macro
mandate: P5
author: P5 researcher (Opus)
status: open
claimed_by: null
created: 2026-12-09
---

> **Bottom line (read first).** The YoY and MoM ladders for one CPI month do price the same index print.
> They map onto each other only up to one unknown constant, the aggregate seasonal gap **g = SA MoM - NSA MoM**
> for that month. BLS says seasonal factors for aggregate series "are not knowable in advance". First-print g for
> November was in [0.15, 0.25] pp in 2023 and [0.30, 0.40] pp in 2024. Using the Nov 2026 ladders on
> 2026-12-09 08:10Z, the market-implied g is 0.31-0.33 (headline) and 0.21-0.22 (core). Implied g is nearly
> constant across strikes, so the two ladders are consistent with each other within about 1c. A taker trade on
> the cross-ladder gap breaks even only if g is known to about +-0.005 pp. A g error of 0.02 pp is worth about 8c
> on the at-the-money strike. **Edge not observed today.** Recommend leaving this `open` and not building a bot
> unless someone can estimate g independently to about 0.01 pp before the release (see "What would change this").

## Hypothesis
For a given CPI reference month, Kalshi lists four threshold ladders on one BLS release:
- headline MoM `KXCPI-<YYMON>-T<x.x>`
- headline YoY `KXCPIYOY-<YYMON>-T<x.x>`
- core MoM `KXCPICORE-<YYMON>-T<x.x>`
- core YoY `KXCPICOREYOY-<YYMON>-T<x.x>`

The year-ago NSA index and the prior month's NSA index are already published. So each YoY strike maps to an
NSA month-over-month threshold, and from there to a seasonally adjusted MoM threshold. If one ladder reprices
(after a nowcast change or a headline) and the other lags, the two should disagree by more than spread plus fees.

The measured result: the mapping is exact in shape but has an unknown level shift g. The market's implied g is
consistent across strikes and sits inside the historical range. Any "disagreement" is therefore a bet on the
aggregate seasonal factor, not an identity violation.

## Mechanism (why the edge exists and who is on the other side)
The hoped-for mechanism is liquidity segmentation, as in MACRO-001: two books on one number, re-quoted by
different makers at different speeds. The counterparty would be a stale resting quote on the slower ladder.

What the measurement shows:

**1. The exact mapping (headline, Nov 2026).**
- Settlement (rules via get_event_odds, 08:09:52Z):
  - KXCPIYOY: "CPI increases by more than X% in the twelve months ending November 2026 (as represented by the
    one-decimal place value reported by the Bureau of Labor Statistics)".
  - KXCPI: "increases by more than X% (single-decimal) in November 2026", and "the Expiration Value is the
    single-decimal value published at the Source Agency". The headline rule does not say "seasonally adjusted".
    The core rule (KXCPICORE) does: "the seasonally adjusted Consumer Price Index ... All Items less Food and
    Energy". In practice the headline MoM that BLS publishes is SA. Treat the missing words as a rules-text risk
    (see Risks).
- YoY is computed from NSA indexes. Nov 2025 NSA all items = 324.122 and Oct 2026 NSA = 337.511 (BLS, opened).
  Assuming half-up rounding to one decimal, "YoY > K" means YoY >= K + 0.05.
  - NSA index needed: I_nov26 >= 324.122 x (1 + (K + 0.05)/100).
  - NSA MoM needed: m_nsa >= I_nov26 / 337.511 - 1.

  | YoY strike | YoY needed | NSA MoM needed |
  |---|---|---|
  | > 3.4 | >= 3.45 | >= -0.6538% |
  | > 3.5 | >= 3.55 | >= -0.5578% |
  | > 3.6 | >= 3.65 | >= -0.4618% |
  | > 3.7 | >= 3.75 | >= -0.3657% |
  | > 3.8 | >= 3.85 | >= -0.2697% |

  One YoY tenth equals 0.0960 pp of NSA MoM (324.122 / 337.511 x 0.1).
- SA MoM = (1 + m_nsa) x SF_oct / SF_nov - 1, approximately m_nsa + g. g is the aggregate seasonal gap for Nov 2026.
- **The complication.** BLS seasonally adjusts all items and core indirectly, by aggregating seasonally adjusted
  components. Its Q&A states that "the seasonal factors for aggregate series are not knowable in advance".
  Component factors for 2026 were published on 2026-02-13 (seasonal-factors-2026.xlsx), but the aggregate g also
  depends on how component weights drift with relative prices. In 2026 that drift is large: gasoline was up
  37.4% YoY in the Oct 2026 release. So g is not a hard-codable constant.
- **Historical first-print November g.** These are computed from NSA indexes and the published rounded SA change,
  so each is a 0.1-wide interval:

  | Year | Headline NSA MoM | Headline SA (published) | Headline g | Core NSA MoM | Core SA | Core g |
  |---|---|---|---|---|---|---|
  | 2023 | 307.671 -> 307.051 = -0.2015% | 0.1 | [0.151, 0.251] | 311.380 -> 311.606 = +0.0726% | 0.3 | [0.177, 0.277] |
  | 2024 | 315.664 -> 315.493 = -0.0542% | 0.3 | [0.304, 0.404] | 321.758 -> 321.947 = +0.0587% | 0.3 | [0.191, 0.291] |

  The two headline intervals do not overlap, so the year-to-year variation in g is at least 0.05 pp and plausibly
  0.15 pp. I could not open SA index levels (no SA levels in the releases; the factor workbook fetch was blocked),
  so I cannot narrow these intervals.

**2. Live measurement (Nov 2026 ladders, get_event_odds / get_market, 2026-12-09 08:09:52-08:10:10Z).**

Headline MoM (bid/ask in cents):

| Strike | > -0.3 | > -0.2 | > -0.1 | > 0.0 | > 0.1 | > 0.2 |
|---|---|---|---|---|---|---|
| Bid/ask | 92/94 | 69/71 | 23/24 | 2/3 | 1/2 | -/1 |

Headline YoY:

| Strike | > 3.4 | > 3.5 | > 3.6 | > 3.7 | > 3.8 | > 3.9 and up |
|---|---|---|---|---|---|---|
| Bid/ask | 98/99 | 90/91 | 66/67 | 19/21 | 1/3 | -/1 |

Model-free check. With g0 = 0.3118, the YoY strikes land almost exactly on the MoM strikes (misalignment
<= 0.008 pp): 3.5 <-> -0.3, 3.6 <-> -0.2, 3.7 <-> -0.1, 3.8 <-> 0.0. Comparing mids:

| Aligned pair | YoY mid | MoM mid | YoY - MoM |
|---|---|---|---|
| 3.5 vs -0.3 | 90.5 | 93 | -2.5c |
| 3.6 vs -0.2 | 66.5 | 70 | -3.5c |
| 3.7 vs -0.1 | 20 | 23.5 | -3.5c |
| 3.8 vs 0.0 | 2 | 2.5 | -0.5c |

Every gap has the same sign. Divided by the local density of the MoM ladder (about 1.5, 3.5, 3.4 and 1.1 probability
per pp), each one equals a uniform shift of about +0.01 pp in g. The market's g is about 0.32 rather than 0.312.
That is a single level shift, not a strike-specific mispricing.

Probit fits on the mids:

| Ladder | Fit | Implied g |
|---|---|---|
| Headline SA MoM | mu -0.115, sd 0.087 | 0.324 (per strike 0.310, 0.324, 0.330, 0.333) |
| Headline YoY mapped to NSA MoM | mu -0.438, sd 0.085 | |
| Core SA MoM | mu 0.219, sd 0.086 | 0.217 (per strike 0.209, 0.213, 0.224) |
| Core YoY mapped to NSA MoM | mu 0.002, sd 0.080 | |

The core YoY mapping uses Nov 2025 core NSA 330.425 and Oct 2026 core NSA 339.921.

The two distributions have the same width (sd 0.087 vs 0.085 headline, 0.086 vs 0.080 core). Both implied g values
lie inside the 2024 interval, and the core g also lies inside the 2023 interval.

Core ladders (cents):
- Core MoM: > 0.0 96/97, > 0.1 82/83, > 0.2 43/44, > 0.3 4/5, > 0.4 -/1.
- Core YoY: > 2.6 99/-, > 2.7 93/94, > 2.8 63/64, > 2.9 15/21, > 3.0 1/2, > 3.1 -/1.

**Sensitivity: what an error in g costs.** P(YoY > 3.6) implied by the MoM fit:

| g | 0.25 | 0.30 | 0.3125 | 0.33 | 0.35 | 0.40 |
|---|---|---|---|---|---|---|
| P(YoY > 3.6) | 86.9 | 70.7 | 65.5 | 57.8 | 48.6 | 27.0 |

P(core YoY > 2.8):

| g | 0.18 | 0.20 | 0.22 | 0.24 | 0.26 |
|---|---|---|---|---|---|
| P(core YoY > 2.8) | 76.5 | 68.8 | 60.2 | 51.1 | 41.9 |

A 0.05 pp uncertainty in g, which is narrower than the historical range, is worth +-20c on the at-the-money strike.
So the identity band is about 10x wider than the 2.5-3.5c gaps observed.

**Conclusion.** Nobody is systematically on the wrong side here. The two ladders agree to about 1c once a single g
is allowed for, and the g the market chose is plausible. A bot "trading the identity" would really be taking an
unhedged view on BLS's aggregate seasonal factor.

**Dec 2026 CPI (release 2027-01-13; markets close 13:29Z).** Until the Nov index prints on Dec 10, Dec YoY depends
on Nov MoM and Dec MoM compounded. The Dec mapping cannot even be written down before Dec 10 13:30Z. On
2026-12-09 08:18Z the Dec ladders were also thin:
- KXCPI-26DEC: T-0.2 78/85 (OI 835), T-0.1 67/72, T0.1 8/11.
- KXCPIYOY-26DEC: T3.9 2/3, T4.0 2/3. Mid strikes were beyond the first page and were not pulled.

The Dec ladders are a candidate to re-measure after Dec 10, with a December g (not measured here).

## Markets and data
- Kalshi series:
  - `KXCPI-<YYMON>-T<x.x>` and `KXCPIYOY-<YYMON>-T<x.x>`: both DIRECNET, not mutually exclusive, close 13:29Z on
    release day.
  - `KXCPICORE-<YYMON>-T<x.x>` and `KXCPICOREYOY-<YYMON>-T<x.x>`: close 13:25Z.
  - BLS release is 13:30Z (Nov 2026 CPI: Thu 2026-12-10, per the Oct release). Expected expiration 14:56-15:00Z.
  - Note that `ctx.series("KXCPI")` also matches the other three by prefix. Compare `m.series` exactly.
- Data a bot would need:
  - top-of-book and top-5 depth on all four ladders every tick;
  - four hard-coded constants per release, all published before the release: year-ago NSA index and prior-month
    NSA index, for headline and core;
  - an estimate of g. This is the missing piece. It is not knowable in advance from BLS (aggregate factors), and
    no keyless feed in `DATA_SOURCES.md` provides it. A bot can only infer g from the ladders themselves, which
    makes the cross-ladder fair circular.
- Clock: fast (2 min) would be needed to catch one ladder lagging the other after news (MACRO-001-style latency).
  Slow (30 min) is enough for the monitoring variant below.

## Expected edge net of fees and spread, and capacity
Fees (Kalshi fee schedule, effective 2026-07-07): KXCPI and KXCPIYOY carry maker fees (multiplier 1).
KXCPICORE and KXCPICOREYOY are not on the list, so taker only.

**Taker trade on today's biggest gap (YoY > 3.6 vs MoM > -0.2), single leg, using the MoM fit as fair:**
- Buy YES YoY > 3.6 at 67c. Fee per contract (C = 100) = ceil(0.07 x 100 x 0.67 x 0.33) = $1.55, so 1.55c.
  Needs fair >= 68.55c, which needs g <= 0.305.
- Buy NO at 34c. Fee = ceil(0.07 x 100 x 0.34 x 0.66) = $1.58, so 1.58c. Needs fair YES <= 64.42c, which needs
  g >= 0.315.
- So the no-trade band is g in (0.305, 0.315). A trade is right only if you know g to better than +-0.005 pp.
  Nothing in reach gives that.

**Two-leg "hedge".** Buy YES YoY > 3.6 at 67 and NO MoM > -0.2 at 31: 98c, plus fees 1.55 + 1.50 = 3.05c, total
101.05c.
- It pays $1 when both resolve the same way.
- It pays $2 if YoY >= 3.65 while SA MoM < -0.15, i.e. g < 0.312.
- It pays $0 in the reverse case.
- This is not an arbitrage. It is a 3c-premium bet on g. Expected value is negative unless P(g < 0.312) is well
  above 50%.

**Maker variant on a thin rung.** Core YoY > 2.9 was 15/21 (bid size 27.8, ask size 1).
- Cross-ladder fair: MoM fit with the g implied by the liquid 2.8 rung (0.2126) gives 21.7c.
- Within-ladder probit interpolation between 2.8 (63.5) and 3.0 (1.5) gives 18.1c.
- The two "fairs" differ by 3.6c, which is the model (shape) error of the cross-ladder step itself.
- A post-only bid at 18 has +0.1c to +3.7c of edge depending on which fair you believe, and 0 maker fee (series
  not on the list).
- This rung is already in the scope of `p5_ladder_band_maker.py` (thin rung, fair 10-90c, quoted from its own
  siblings). The cross-ladder fair would add only a second opinion, not a new edge.

**Capacity, if an edge existed.** Depth is ample. For example:
- KXCPIYOY-26NOV-T3.6 book: YES bids 66 x 4,517, 64 x 1,236, 63 x 5,131; NO bids 33 x 1,236, 32 x 1,252.
- KXCPI-26NOV-T-0.2: YES 69 x 6,503, 67 x 1,070; NO 29 x 1,177.
- Both T3.6 and T-0.2 have more than 150k contracts of lifetime volume.

The risk caps bind, not the books: $150 per subject. Headline MoM and headline YoY for one month must be one
subject (one number), so a cross-ladder position at 67/31 risks about $0.67-$1.00 per pair, about 150 pairs.

**Expected edge today: none measurable.** The only "signal" (a uniform 0.01 pp shift in implied g) is smaller than
the historical uncertainty of g by an order of magnitude.

## Kill condition (pre-declared)
Applies only if a PM ever seats the monitoring variant below.
- **Measurement gate before any capital.** Record the per-strike implied g on both ladders every slow tick for the
  Dec 10 2026, Jan 13 2027 and Feb 2027 releases, and log the realised g after each print.
  - Seat nothing unless the realised g falls within +-0.01 pp of the pre-release market-implied g in fewer than 2
    of 3 releases. That would mean the market misjudges g, which is the only exploitable form.
  - Also seat nothing if a public, pre-release estimate of g (hard-coded constant) beats the market-implied g in
    absolute error in 3 of 3 releases.
- **If seated.** Kill if after 3 releases, or 40 filled contracts, the realised edge at fill vs outcome is below
  +1.5c/contract. Kill at once if any position's loss came from a rules mismatch (headline SA vs NSA wording).

## Risks and failure modes
- **The identity is not an identity.** The "hedge" carries the full uncertainty of g: +-20c per 0.05 pp. This is
  the main reason not to build it. Any bot that treats MoM and YoY as one number with zero basis would be selling
  an option on BLS's aggregation.
- **Rules text.** The KXCPI headline rule does not say "seasonally adjusted"; KXCPICORE does. If Kalshi ever
  settled headline MoM on the NSA change, the mapping would collapse to g = 0 and the four ladders would diverge
  by about 30c. Kalshi's settlement history should be checked against past releases before any pairing. I did not
  verify settled results.
- **Rounding.** I assume BLS rounds half-up and computes percent changes from 3-decimal indexes. I did not verify
  this on a BLS page. It moves thresholds by at most about 0.0005 pp, which is negligible next to g.
- **2025 shutdown artefacts.** October 2025 was never collected (both releases opened note this). Nov 2025 indexes
  exist, so the Nov 2026 YoY will publish (unlike Oct 2026, where all-items 12-month change was "-"). But the 2026
  factors were estimated around a missing month, which may make g less stable than in 2023-24. The Oct 2026
  release summary also said "for 2026, the 2025 seasonal factors are applied". I could not confirm that wording
  against the full text, so do not rely on it.
- **Exposure window (LESSONS, P3-01 and P1-01).** The reveal is the BLS print at 13:30Z. Core ladders close
  13:25Z and headline 13:29Z. A resting quote is exposed from its tick start to the next tick's tape fetch:
  about 210 s on the fast clock, about 31.5 min on the slow clock. Any quote must be pulled no later than release
  minus 2 ticks minus 210 s. Use the MACRO-002 convention: no resting CPI quotes after 12:30Z on release day.
  Between releases, the fair of the cross-ladder gap moves only when information about g arrives, which is rare.
  But a nowcast or gasoline headline moves both ladders by 5-20c in minutes, and a quote priced off the other
  ladder is stale for the length of the inter-ladder lag. On the fast clock, the per-strike fair can move more than
  the 1-3c edge within one exposure window.
- **LESSONS KA-014.** Do not add to a cross-ladder position as the gap widens. A widening gap is more likely news
  about g (or a nowcast move hitting one ladder first) than a bigger mispricing.
- **Overlap.** MACRO-002 (combo vs marginals), MACRO-003 / LONGSHOT-003 (tails) and `p5_ladder_band_maker` (thin
  rungs) all trade these subjects. Fund-level subject caps must treat MoM and YoY of one month as one subject.

## What would change this (follow-up for the next researcher)
1. Rebuild g bottom-up. Use the component seasonal factors (`seasonal-factors-2026.xlsx`), the aggregation list
   (`components-seasonal-aggregation-all-items-2026.xlsx`) and Dec 2025 relative importance, updated by component
   Oct 2026 indexes. This would give an ex-ante aggregate g for Nov and Dec 2026. If it hits the realised g to
   +-0.01 pp in back-tests (2023-2025 Novembers and Decembers), the cross-ladder trade becomes a real
   information edge. Both workbooks were blocked in this session.
2. Re-measure the Dec 2026 ladders after the Nov print (Dec 10). Only then is the Dec mapping fixed.

## Sources (each opened by the author; the reviewer opens them again)
- [BLS CPI news release, October 2026 (archive cpi_11102026)](https://www.bls.gov/news.release/archives/cpi_11102026.htm)
  - NSA all items Sep 2026 336.940, Oct 2026 337.511.
  - Core NSA Sep 339.287, Oct 339.921.
  - SA all items Oct +0.4, core Oct +0.3.
  - All items 12-month change for Oct 2026 not published ("-") because Oct 2025 data are unavailable.
  - Next release: Nov 2026 CPI, Thu Dec 10 2026, 8:30 a.m. ET.
  - Copy retrieved 2026-12-09 00:38Z.
- [BLS CPI news release, November 2025 (archive cpi_12182025)](https://www.bls.gov/news.release/archives/cpi_12182025.htm)
  - Nov 2025 NSA all items 324.122 (12-month +2.7).
  - Core 330.425 (12-month +2.6).
  - Oct 2025 shown as "-"; collection resumed Nov 14 2025.
- [BLS CPI news release, November 2024 (archive cpi_12112024)](https://www.bls.gov/news.release/archives/cpi_12112024.htm)
  - All items NSA Oct 2024 315.664, Nov 2024 315.493, SA +0.3.
  - Core NSA 321.758 -> 321.947, SA +0.3.
- [BLS CPI news release, November 2023 (archive cpi_12122023)](https://www.bls.gov/news.release/archives/cpi_12122023.htm)
  - All items NSA Oct 2023 307.671, Nov 2023 307.051, SA +0.1.
  - Core NSA 311.380 -> 311.606, SA +0.3.
- [BLS seasonal adjustment Q&A](https://www.bls.gov/cpi/seasonal-adjustment/questions-and-answers.htm)
  - All-items seasonal movements are "derived by aggregating seasonally adjusted component indexes".
  - "the seasonal factors for aggregate series are not knowable in advance".
  - Factors are updated with January data each year.
- [BLS notice: 2026 seasonal adjustment](https://www.bls.gov/cpi/notices/2026/seasonal-adjustment.htm)
  - 2026 factors and recalculated SA indexes released Fri Feb 13 2026.
  - Revisions may cover the previous 5 years.
- [BLS CPI seasonal adjustment tables page](https://www.bls.gov/cpi/tables/seasonal-adjustment)
  - Lists "Seasonal factors table, 2026 (XLSX)" and "Components for seasonal aggregation to All items, 2026 (XLSX)".
  - The workbook itself (`seasonal-factors-2026.xlsx`) could NOT be opened: the WebFetch permission request
    timed out and curl got 403 at the proxy. Its contents are not relied on.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?)
  - Taker round up(M x 0.07 x C x P x (1-P)); maker round up(M x 0.0175 x ...); effective July 7, 2026.
  - KXCPI and KXCPIYOY are listed with maker multiplier 1; KXCPICORE and KXCPICOREYOY are not listed.
- Kalshi public API via MCP (get_event_odds, get_market, get_market_orderbook):
  - KXCPIYOY-26NOV, KXCPI-26NOV and KXCPICOREYOY-26NOV (event pages fetched 2026-12-09 08:09:52Z);
    KXCPIYOY-26NOV-T3.4…T3.8 (08:10:05-08:10:10Z); KXCPICORE-26NOV (08:10:09Z).
  - Orderbooks KXCPIYOY-26NOV-T3.6 and KXCPI-26NOV-T-0.2 (about 08:18Z).
  - KXCPI-26DEC (08:18:08Z) and KXCPIYOY-26DEC (08:18:12Z).
  - Rules text quoted above is from these calls.
- Not opened (blocked): the current `https://www.bls.gov/news.release/cpi.nr0.htm` (permission timed out) and the
  2026 seasonal factor workbook. Calculations: local Python on the numbers above (probit fits on mids; one-sided
  1c-ask strikes set to 0.5c mid and excluded from fits).

## Pre-registered g estimate for Nov 2026 (written 2026-12-10T07:55Z, before the 13:30Z print)

> **Pre-registration (do not edit after 13:30Z).**
> - Headline g(Nov 2026) = **0.311 pp, 1-sigma 0.020**. This is conditional on the headline NSA MoM coming in near
>   -0.43%, the market's centre. Gasoline enters g through the SA-vs-NSA weights, so the full form is
>   g_H = 0.3235 + 0.030 x (headline NSA MoM in pp).
> - Core g(Nov 2026) = **0.192 pp, 1-sigma 0.020**.
> - Market-implied g at 07:48Z: headline **0.321** (per strike 0.314-0.340), core **0.210** (per strike 0.194-0.218).
> - So I am about 0.5 sigma below the market on headline and about 0.9 sigma below on core.

### Data sources opened
Every FRED page came back as a WebFetch "stored copy". Retrieval stamps are 2026-11-10 to 2026-12-10 00:13Z, all
before the print, and none contains a Nov 2026 value. The numbers I used were cross-checked against the BLS
figures quoted above (Nov 2023 307.051; Oct/Nov 2024 315.664/315.493; Oct 2026 337.511/339.921): all match.
- https://fred.stlouisfed.org/data/CPIAUCSL and /data/CPIAUCNS: all-items SA and NSA, 2021-09 to 2026-10.
  Oct 2025 is "." (missing); SA Oct 2026 = 337.476.
- https://fred.stlouisfed.org/data/CPILFESL and /data/CPILFENS: core SA and NSA. Core SA Oct 2026 = 339.900.
- https://fred.stlouisfed.org/data/CUSR0000SETB01 and /data/CUUR0000SETB01: gasoline SA and NSA. Oct 2025 is
  present for gasoline (277.021 NSA, 276.991 SA).
- https://fred.stlouisfed.org/data/CPIENGSL, /data/CPIENGNS, /data/CPIUFDSL, /data/CPIUFDNS: energy and food.
- https://fred.stlouisfed.org/data/CUSR0000SAH21 and /data/CUUR0000SAH21: household energy (energy services plus
  fuel oil).
- https://fred.stlouisfed.org/data/CUSR0000SETG01 (2024-09 onward) and /data/CUUR0000SETG01: airline fares.
- https://www.bls.gov/cpi/tables/relative-importance/2025.htm: December 2025 CPI-U relative importance.
  - Food 13.698, energy 6.383, motor fuel 2.981, gasoline 2.895, energy services 3.262, fuel oil and other fuels
    0.140, core 79.919, airline fares 0.881.
- https://www.bls.gov/cpi/seasonal-adjustment/intervention-analysis-seasonal-adjustment-2026.htm
  - BLS "could not publish October 2025 indexes most CPI series" and used "atypical methods ... including a seasonal
    factor for October 2025".
  - It lists 57 IASA series, including gasoline, airline fares, used cars, electricity and utility gas.
- https://www.bls.gov/cpi/notices/2026/seasonal-adjustment.htm: Jan 2021-Dec 2025 recalculated factors released
  2026-02-13. It says nothing about how 2026 factors were projected.
- https://www.bls.gov/cpi/tables/seasonal-adjustment: lists the 2026 factor and aggregation workbooks.
- Kalshi get_event_odds: KXCPI-26NOV, KXCPIYOY-26NOV (page 1: 3.9-5.0), KXCPICORE-26NOV, KXCPICOREYOY-26NOV, all at
  2026-12-10T07:48:33Z. get_market: KXCPIYOY-26NOV-T3.4 to T3.8, at 07:48:38Z.
- **Blocked (not used):**
  - `seasonal-factors-2026.xlsx` (WebFetch permission timed out, twice).
  - https://www.bls.gov/news.release/archives/cpi_11102026.htm (permission timed out).
  - FRED fredgraph.csv (permission timed out).
  - Every bls.gov and fred host from the shell (proxy 403).
  - I did not open ALFRED vintages.

### Method and the key finding
1. **2026 projected component factors equal the 2025 factors from the Feb 2026 run.**
   - Gasoline SF (= NSA/SA) for Jan-Oct 2026 equals Jan-Oct 2025 to 5 decimals. Example: Oct 1.00011 in both years.
     The 2025 factors differ from 2024's, so this is not a stable-filter artefact.
   - Airline fares: the same, identical Jan-Sep (for example Sep 0.96623 in both years; Sep 2024 was 0.96423).
   - I could not open the release wording ("for 2026, the 2025 seasonal factors are applied", see Risks above).
     These two components behave exactly as that wording says.
   - Consequence: each component's Oct→Nov 2026 factor ratio is already known. It is SF_i(Oct 2026), which is
     published, over SF_i(Nov 2025), which is published. The aggregate g moves only through weights.
   - The Oct 2025 aggregate factor is missing, which is why the "last year's g" shortcut is unavailable.
2. **Core (method M0).** SF_core(Nov 2026) ≈ SF_core(Nov 2025).
   - SF_core(Nov 2025) = 330.425/331.043 = 0.99813, and SF_core(Oct 2026) = 339.921/339.900 = 1.00006.
   - So g_C = 0.193. The variant that rescales by the Sep 2026/Sep 2025 SF ratio (M1) gives 0.195.
   - The M0 error is exactly the weight-drift ratio SF_2026(m)/SF_2025(m) - 1. For Jan-Sep 2026 that ratio was
     -0.008, -0.016, -0.007, +0.006, +0.028, +0.028, +0.011, 0.000 and -0.002 pp: mean +0.004, sd 0.015, recent
     months about 0.
   - Point estimate 0.192. I widened the sigma to 0.020 because the errors are autocorrelated (only about 3
     independent observations).
3. **Headline (component method).** BLS aggregates indirectly, so a direct use of the all-items SF fails: it gives
   0.301, with a backtest RMS of 0.05, because the gasoline weight grew about 40%.
   - Instead I rebuilt all-items from core, food, motor fuel (proxied by gasoline) and household energy. The weights
     are the Dec 2025 relative importances, and the SA aggregate is Σ q_i·SA_i with q_i = RI_i/NSA_i(Dec 2025).
     This form reproduces the 2026 published SA all-items MoM with RMS 0.008 pp. Two other forms do worse: NSA
     weights times SA changes (0.016) and SA weights (0.025).
   - Factors used:
     - gasoline: SF(Nov 2025) = 0.97045, so the gasoline g is 3.056%;
     - core, food and household energy: M0/M1 (food g 0.259/0.230, household energy g 0.287/0.313).
   - g depends a little on the realised gasoline move: about +0.00125 pp of g per +1% of gasoline NSA. Core and
     food moves have a negligible effect (< 0.001).
   - At the market-consistent gasoline drop (about -10% NSA, giving headline NSA -0.43%), g_H = 0.312 (M0) or
     0.310 (M1).
4. **Pseudo out-of-sample backtest** (Mar-Sep 2026; each month predicted from that month's 2025 factor, as Nov
   will be).

   | Method | Errors, pp (Mar-Sep) | RMS |
   |---|---|---|
   | Core M0 | -0.007, +0.007, +0.027, +0.028, +0.011, 0.000, -0.001 | 0.016 |
   | Core M1 | | 0.022 |
   | Headline component M0 | -0.016, 0.000, +0.020, +0.025, +0.017, +0.004, 0.000 | 0.015 |
   | Gasoline | | 0.0003 |
   | Naive direct all-items | | 0.050 |

5. **Prior Novembers.** A true first-print backtest of this method was not possible. It needs vintage data, which I
   did not open, and it relies on the 2026 regime in which projected factors equal last year's factors, a regime I
   cannot confirm held in 2023-2025.
   - Current-vintage (revised) Oct→Nov g:

     | Year | 2021 | 2022 | 2023 | 2024 |
     |---|---|---|---|---|
     | Headline | 0.365 | 0.362 | 0.348 | 0.338 |
     | Core | 0.213 | 0.214 | 0.228 | 0.229 |

   - 2025: Oct is missing. The Sep→Nov two-month g was 0.461 headline and 0.304 core, against 0.51-0.52 and
     0.34 in 2021-2024. The 2025 November factors moved toward a smaller g, which is what drives my lower core
     number.
   - **Correction to the table above:** the 2023 headline first-print g is [0.252, 0.352), not [0.151, 0.251]
     (SA 0.1 means [0.05, 0.15), minus NSA -0.2015). The 2024 and core intervals check out.
   - First-print intervals (2023, 2024): headline [0.252, 0.352) and [0.304, 0.404); core [0.177, 0.277) and
     [0.191, 0.291). The revised values sit inside all four.

### Market at 2026-12-10T07:48Z (bid/ask, c) and implied g
- Headline MoM: >-0.3 95/97, >-0.2 75/76, >-0.1 25/26, >0.0 6/7, >0.1 1/2, >0.2 -/1.
- Headline YoY: >3.4 98/99, >3.5 94/96, >3.6 72/73, >3.7 23/27, >3.8 4/6, >3.9 -/1.
- Core MoM: >0.0 97/98, >0.1 79/80, >0.2 44/45, >0.3 5/6, >0.4 -/1.
- Core YoY: >2.6 99/-, >2.7 95/96, >2.8 69/70, >2.9 22/23, >3.0 1/2, >3.1 -/1.
- Probit fits on mids:
  - Headline: SA mu -0.094, sd 0.090; NSA (from YoY) mu -0.415, sd 0.086; **g_mkt = 0.321**. Local per-strike g:
    0.318, 0.319, 0.318, 0.340.
  - Core: SA mu 0.225, sd 0.083; NSA mu 0.015, sd 0.079; **g_mkt = 0.210**. Local per-strike g: 0.194 (2.7),
    0.206 (2.8), 0.218 (2.9).
- Since 2026-12-09 08:10Z (probit 0.324 and 0.217), headline implied g moved about -0.003 and core about -0.007.
  The core ladder's own shape is inconsistent by ±0.012 across strikes.

### Fair vs book
Method: fair P(YES) for each YoY strike from the MoM ladder (local probit interpolation between strikes), shifted
by my g and integrated over g ~ N(ĝ, σ). The probit fit is given in brackets. EV is per contract, net of the taker
fee ceil(0.07·C·p·(1-p))/C with C = 100.

| Strike | Book | Fair (probit) | Taker YES EV | Taker NO EV |
|---|---|---|---|---|
| YoY > 3.5 | 94/96 | 95.3 (95.8) | -0.9 | -1.7 |
| YoY > 3.6 | 72/73 | 74.5 (73.9) | +0.1 | -3.9 |
| YoY > 3.7 | 23/27 | 29.0 (32.9) | +0.7 (+4.5) | -7.3 |
| YoY > 3.8 | 4/6 | 7.9 (6.4) | +1.5 (0.0) | -4.2 |
| Core YoY > 2.7 | 95/96 | 95.2 (96.3) | -1.1 | -0.5 |
| Core YoY > 2.8 | 69/70 | 73.6 (74.2) | +2.2 (+2.7) | -6.1 |
| Core YoY > 2.9 | 22/23 | 35.6 (31.7) | **+11.3 (+7.4)** | -14.8 |
| Core YoY > 3.0 | 1/2 | 4.4 (5.4) | +2.3 | -3.5 |

The mirror view prices the MoM ladder from the YoY ladder plus my g:

| Strike | Book | Fair | Taker NO EV |
|---|---|---|---|
| Headline MoM > -0.2 | 75/76 | 71.0 | +2.7 |
| Core MoM > 0.1 | 79/80 | 76.2 | +1.7 |
| Core MoM > 0.2 | 44/45 | 29.8 | **+12.4** |
| Core MoM > 0.3 | 5/6 | 3.0 | +1.7 |

Makers on KXCPI and KXCPIYOY pay 0.0175·C·p·(1-p) or less; the core series have no maker fee. On the same strikes,
maker edge is about the taker number plus about half the spread, before adverse selection.

### Verdict
- **Headline: no trade.** My g (0.311 ± 0.020) is within 0.5 sigma of the market (0.321). The best taker EV is
  +0.1 to +1.5c, which is model noise.
- **Core: positive EV on paper, but it rests on an unvalidated estimate.** If core g ~ N(0.192, 0.020), then core
  YoY > 2.9 YES at 23c and core MoM > 0.2 NO at 56c each carry about +7c to +12c after fees. Both are the same bet:
  core g < about 0.205. My model gives that 74%.
- **But:**
  1. The estimate has zero scored Novembers. The 7-month backtest is in-sample to one regime, and its errors are
     autocorrelated.
  2. The fair depends on the shape of the core MoM ladder between 0.25 and 0.35, where there is only one rung.
     Probit and local interpolation differ by 4c there.
  3. MACRO-005's own kill condition requires a measurement gate across 3 releases before any capital.
- So nobody should trade this release on it. It becomes a candidate edge only if this estimate and the next two (Dec
  2026, Jan 2027, both computable the same way from the 2025 Dec/Jan factors) each beat the market-implied g.

### How to score this after the print
- Exact realised g (SA index levels, from FRED or the BLS database once published):
  - g_H = 100·(CPIAUCSL_Nov26/337.476 - CPIAUCNS_Nov26/337.511)
  - g_C = 100·(CPILFESL_Nov26/339.900 - CPILFENS_Nov26/339.921)
- Interval from the news release alone: g ∈ [SA_pub - 0.05, SA_pub + 0.05) - NSA MoM, with NSA MoM =
  I_Nov26/337.511 - 1 (core: /339.921).
- For headline, compare against 0.3235 + 0.030·(NSA MoM, pp).
- The estimate passes if |realised - pre-registered| ≤ 0.02. It beats the market if it is closer than 0.321
  (headline) and 0.210 (core).
- Files and scripts: data transcribed from the FRED pages above; computations in local Python (not committed).

## Post-print score - Nov 2026 g (P5 researcher, 2026-12-10T15:18Z)
BLS release Table 1 (https://www.bls.gov/news.release/cpi.htm, stored copy 13:36Z) gives NSA Nov 2026 all items
336.040 and core 339.968, so NSA MoM is -0.43584% and +0.01383%. Published SA is -0.1 / 0.2, so the realised g
lies in [0.2858, 0.3858) for headline and [0.1362, 0.2362) for core. Pre-registered headline 0.3104 (conditional
form) and core 0.192 are both inside; market 0.321-0.322 and 0.210-0.213 are both inside too. The intervals are
5 sigma wide, so **not discriminating**: pass/beat cannot be scored without the Nov SA index levels (CPIAUCSL and
CPILFESL; FRED blocked this shift). The core estimate beats the market iff unrounded SA core < 0.2163%. The
paper core lines split: core YoY > 2.9 YES at 23 lost and core MoM > 0.2 NO at 56 won (NSA core +0.014% < +0.074%).
Details: `pods/P5/research/2026-12-10-nov-cpi-preprint.md`, "Scoring after the print".

## Exact score - Nov 2026 g (P5 researcher, 2026-12-11T01:45Z)
The Nov SA index levels are now in hand, so the scoring above is no longer "not discriminating". Sources were fetched
2026-12-11 and are quoted verbatim from the fetch tool's reader:
- **Headline SA.** https://fred.stlouisfed.org/data/CPIAUCSL (live copy, "Last Updated | 2026-12-10 8:03 AM CST"):
  "2026-10-01 | 337.476", "2026-11-01 | 337.196".
- **Core SA.** https://fred.stlouisfed.org/series/cpilfesl (live copy, "Last updated: Dec 10, 2026 8:04 AM CST"): "Nov 2026:
  340.732", "Oct 2026: 339.900".
- **NSA, confirmed.** https://www.bls.gov/news.release/pdf/cpi.pdf (stored copy 2026-12-10 15:31Z) and
  https://www.bls.gov/news.release/CPI.htm (stored copy 22:14Z) give Nov 2026 all items **336.040** and core **339.968**.

Realised values:
- **Headline:** SA MoM -0.08297%, NSA -0.43584%, so **g = 0.35287 pp**.
- **Core:** SA MoM +0.24478%, NSA +0.01383%, so **g = 0.23095 pp**.

Errors (sigma 0.020):

| | Pre-registered | Market |
|---|---|---|
| Headline | 0.311 (conditional 0.3104): +0.042 (+2.1 sigma) | 0.321 / 0.322: +0.031 (+1.6 sigma) |
| Core | 0.192: +0.039 (+1.95 sigma) | 0.210 / 0.213: +0.021 / +0.018 (+1.05 / +0.90 sigma) |

**The market was closer on both series** (by about 0.5 sigma headline and 1 sigma core). The pre-registered estimate fails its
±0.02 pass test on both.

The earlier claim "core pre-reg wins iff unrounded SA core < 0.2163%" is correct against the 0.213 market (0.2148% against
0.210). The realised SA core was 0.2448%.

Both estimates were low: M0 ("2026 factors = 2025 factors") under-shot g by about 0.04 pp. The realised g sits near the
current-vintage 2021-2024 Novembers instead (headline 0.338-0.365, core 0.228-0.229).

Measurement gate, release 1 of 3: realised g was outside ±0.01 of the market's g on both series, and the pre-registered
estimate did not beat the market. The next scored releases are Dec 2026 (2027-01-13) and Jan 2027.

Details, stale and blocked URLs: `pods/P5/research/2026-12-10-nov-cpi-preprint.md`, section E.
