# Nov 2026 CPI - frozen pre-print record, 2026-12-10 11:36:55Z (P5 researcher, for scoring after 13:30Z)

Written before the 13:30Z print. Do not edit the data sections after 13:30Z; append the scoring below them.
All quotes are YES bid / YES ask in cents (size in contracts after "x"); "-" means no order on that side.

**Snapshot.** Kalshi public MCP `get_event_odds` (`limit=30`, every open outcome on one page) for KXCPI-26NOV,
KXCPICORE-26NOV, KXCPIYOY-26NOV, KXCPICOREYOY-26NOV, the four KXECONSTAT twins and KXCPICOMBO-26NOV, all fetched
**2026-12-10T11:36:55.18Z-11:36:55.26Z** (80 ms spread). This is pass 3 of the release-morning MACRO-007 shadow set.
Close times were re-read with `get_market` at 11:37:57.71-11:37:57.78Z (tickers below). The ladders stay open until
13:25Z / 13:29Z, so moves after 11:37Z are not in this record.

## 1. Threshold ladders (every listed strike)

**KXCPI-26NOV** (headline MoM, "more than X%"), close 13:29:00Z

| Strike | > -0.3 | > -0.2 | > -0.1 | > 0.0 | > 0.1 | > 0.2 | > 0.3 | > 0.4 | > 0.5 |
|---|---|---|---|---|---|---|---|---|---|
| Bid x size | 95 x1,111.02 | 74 x277.75 | 25 x1,202 | 6 x500 | 1 x1,010 | - | - | - | 1 x424.65 |
| Ask x size | 97 x1,740 | 77 x1,013.59 | 26 x205 | 7 x9,351.42 | 2 x7,549.06 | 1 x2,362.90 | 1 x373 | 1 x1,580 | 2 x1,979.49 |

**KXCPICORE-26NOV** (core MoM, "above X%"), close 13:25:00Z

| Strike | > 0.0 | > 0.1 | > 0.2 | > 0.3 | > 0.4 | > 0.5 | > 0.6 | > 0.7 | > 0.8 | > 0.9 | > 1.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Bid x size | 97 x1,033.18 | 81 x736.53 | 42 x50 | 7 x8,525.96 | - | - | - | - | - | - | - |
| Ask x size | 98 x50 | 82 x116 | 43 x966.15 | 8 x692 | 1 x3,143.98 | 1 x1,767.49 | 1 x8,425.10 | 1 x16,908.49 | 1 x10,947 | 1 x6,154 | 1 x1,810 |

**KXCPIYOY-26NOV** (headline YoY, "more than X%"), close 13:29:00Z

| Strike | > 3.0 | > 3.1 | > 3.2 | > 3.3 | > 3.4 | > 3.5 | > 3.6 | > 3.7 | > 3.8 |
|---|---|---|---|---|---|---|---|---|---|
| Bid x size | 99 x16,981 | 99 x4,873 | 99 x1,620.96 | 99 x9,705 | 98 x2,355 | 95 x499 | 70 x357.22 | 24 x472.89 | 4 x52 |
| Ask x size | - | - | - | - | 99 x642 | 96 x3,339.97 | 71 x4,358 | 25 x3,833.35 | 6 x1,316 |

Strikes > 3.9 through > 5.0 (12 rungs) are all - / 1 (ask sizes 1,738; 15,520.42; 27,396.45; 17,816; 19,215.27;
17,632; 44,155; 43,503; 52,438; 37,496; 37,533.20; 47,621 for 3.9 ... 5.0).

**KXCPICOREYOY-26NOV** (core YoY, "more than X%"), close 13:25:00Z

| Strike | > 2.0 ... > 2.6 | > 2.7 | > 2.8 | > 2.9 | > 3.0 | > 3.1 | > 3.2 | > 3.3 | > 3.4 | > 3.5 |
|---|---|---|---|---|---|---|---|---|---|---|
| Bid x size | 99 / - each | 95 x1,942.79 | 68 x263.17 | 23 x75.63 | 1 x2,609 | - | 1 x59.76 | - | - | - |
| Ask x size | (bids 2,780; 3,751; 6,723.01; 7,184.01; 5,285.01; 3,870; 2,046) | 96 x375 | 70 x660 | 24 x675 | 2 x5,464.02 | 1 x1,923 | 2 x1,583.24 | 1 x1,819.83 | 1 x1,601 | 1 x1,949 |

Monotonicity at the touch: no crosses. Two tail oddities: KXCPI > 0.5 is 1/2 while > 0.2 ... > 0.4 are - / 1, and
KXCPICOREYOY > 3.2 is 1/2 while > 3.1 is - / 1 (the higher strike's bid equals the lower strike's ask).

## 2. Ladder-implied probability of each 0.1pp outcome

**Convention.** P(outcome = k) = mid(> k-0.1) - mid(> k), in cents. mid = (bid+ask)/2 when two-sided; a rung with
only an ask a gets mid a/2 (so - / 1 counts as 0.5); a rung with only a bid b gets mid (b+100)/2 (99 / - counts as
99.5). Bottom tail = 100 - mid(lowest strike); top tail = mid(highest strike). The two tail oddities above make two
buckets slightly negative; they are left as computed, not smoothed. Each column sums to 100. The exact-series
(KXECONSTAT) touch is shown alongside; "gap" = exact mid - ladder probability, only where the exact bucket is
two-sided.

**Headline MoM** (KXCPI-26NOV vs KXECONSTATCPI-26NOV)

| Outcome | Ladder-implied | Exact bucket | Gap |
|---|---|---|---|
| <= -0.3 | 4 | not listed | |
| -0.2 | 20.5 | 24/26 | +4.5 |
| -0.1 | 50 | 47/49 | -2 |
| 0.0 | 19 | 20/21 | +1.5 |
| 0.1 | 5 | 3/5 | -1 |
| 0.2 | 1 | - / 2 | |
| 0.3 | 0 | - / 1 | |
| 0.4 | 0 | - / 1 | |
| 0.5 | -1 (tail oddity) | - / 1 | |
| >= 0.6 | 1.5 | 0.6 only: - / 2 | |

(The -0.2 and -0.1 rows use the 74/77 rung, which MACRO-007's 2c anchor rule rejects; they are given here as a
scoring baseline, not as a MACRO-007 fair.)

**Core MoM** (KXCPICORE-26NOV vs KXECONSTATCPICORE-26NOV)

| Outcome | Ladder-implied | Exact bucket | Gap |
|---|---|---|---|
| <= 0.0 | 2.5 | 0.0: 2/3; -0.1: - / 3; -0.2: - / 10 | |
| 0.1 | 16 | 15/24 | +3.5 |
| 0.2 | 39 | 39/45 | +3 |
| 0.3 | 35 | 32/37 | -0.5 |
| 0.4 | 7 | 4/7 | -1.5 |
| 0.5 | 0 | - / 5 | |
| 0.6 ... 1.0 | 0 each | not listed | |
| >= 1.1 | 0.5 | not listed | |

**Headline YoY** (KXCPIYOY-26NOV vs KXECONSTATCPIYOY-26NOV)

| Outcome | Ladder-implied | Exact bucket | Gap |
|---|---|---|---|
| <= 3.0 | 0.5 | 2.0 ... 3.0: - / 1 each | |
| 3.1, 3.2 | 0 each | - / 1 each | |
| 3.3 | 0 | - / 10 | |
| 3.4 | 1 | - / 2 | |
| 3.5 | 3 | 3/5 | +1 |
| 3.6 | 25 | 24/25 | -0.5 |
| 3.7 | 46 | 43/47 | -1 |
| 3.8 | 19.5 | 20/25 | +3 |
| 3.9 | 4.5 | 3/4 | -1 |
| 4.0 ... 5.0 | 0 each | 4.0 ... 4.5: - / 1 each; above 4.5 not listed | |
| >= 5.1 | 0.5 | not listed | |

**Core YoY** (KXCPICOREYOY-26NOV vs KXECONSTATCORECPIYOY-26NOV)

| Outcome | Ladder-implied | Exact bucket | Gap |
|---|---|---|---|
| <= 2.0 | 0.5 | not listed | |
| 2.1 ... 2.6 | 0 each | 2.2 - / 4; 2.3 - / 7; 2.4 - / 2; 2.5 - / 2; 2.6 - / 1 | |
| 2.7 | 4 | 4/7 | +1.5 |
| 2.8 | 26.5 | 23/26 | -2 |
| 2.9 | 45.5 | 47/50 | +3 |
| 3.0 | 22 | 18/19 | -3.5 |
| 3.1 | 1 | - / 10 | |
| 3.2 | -1 (tail oddity) | - / 10 | |
| 3.3 | 1 | - / 10 | |
| 3.4, 3.5 | 0 each | - / 4 each | |
| >= 3.6 | 0.5 | 3.6, 3.7: - / 4 each | |

## 3. KXCPICOMBO-26NOV (all 16 markets), 11:36:55.26Z

Headline and core are each bucketed "0.1% or below / exactly 0.2% / exactly 0.3% / 0.4% or above". Ticker code =
headline bucket + core bucket (01 = 0.1 or below, 04 = 0.4 or above; B / E / A = below / exact / above).

| Ticker | Headline | Core | Bid x size | Ask x size | Last | OI | Volume (24h) |
|---|---|---|---|---|---|---|---|
| 0101B | <= 0.1 | <= 0.1 | 10 x200 | 19 x248 | 14 | 1,117.61 | 1,164.61 (0.00) |
| 0102E | <= 0.1 | 0.2 | 33 x213 | 41 x200 | 44 | 5,242.83 | 6,058.84 (3.71) |
| 0103E | <= 0.1 | 0.3 | 34 x200 | 37 x1.00 | 31 | 609.12 | 610.30 (0.00) |
| 0104A | <= 0.1 | >= 0.4 | 4 x200 | 6 x2.10 | 1 | 137.12 | 245.12 (4.00) |
| 0201B | 0.2 | <= 0.1 | - | 1 x1,281 | 1 | 1,093.51 | 1,093.51 |
| 0202E | 0.2 | 0.2 | - | 1 x1,281 | 1 | 1,000 | 1,000 |
| 0203E | 0.2 | 0.3 | - | 1 x1,281 | 1 | 1,000 | 1,000 |
| 0204A | 0.2 | >= 0.4 | - | 1 x1,081 | 1 | 1,200 | 1,200 |
| 0301B | 0.3 | <= 0.1 | - | 1 x1,281 | 1 | 1,000 | 1,000 |
| 0302E | 0.3 | 0.2 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0303E | 0.3 | 0.3 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0304A | 0.3 | >= 0.4 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0401B | >= 0.4 | <= 0.1 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0402E | >= 0.4 | 0.2 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0403E | >= 0.4 | 0.3 | - | 1 x1,201 | 1 | 1,000 | 1,000 |
| 0404A | >= 0.4 | >= 0.4 | - | 1 x1,201 | 1 | 1,000 | 1,000 |

**Ladder comparison (from the section 1 mids).** P(headline <= 0.1) = 100 - 1.5 = 98.5, so the 01-row combos are
nearly the core marginals. With only the marginals known, P(H <= 0.1 and C = k) lies in [P(C = k) - 1.5, P(C = k)]
(Frechet bounds):

| Combo | Core marginal (ladder) | Bounds | Book mid | Book mid - bounds |
|---|---|---|---|---|
| 0101B | 18.5 | 17-18.5 | 14.5 | 2.5-4 cheap |
| 0102E | 39 | 37.5-39 | 37 | 0.5-2 cheap |
| 0103E | 35 | 33.5-35 | 35.5 | 0.5-2 rich (ask is a 1-lot) |
| 0104A | 7.5 | 6-7.5 | 5 | 1-2.5 cheap |

The headline 0.2 / 0.3 / >= 0.4 rows have ladder-implied headline marginals of 1, 0 and 0.5, consistent with
their - / 1 books. Note the combo metadata: `expected_expiration_time` is 13:25:00Z, equal to the close and five
minutes before the 13:30Z print; it cannot be the settlement time (metadata issue, flagged, not acted on).

## 4. Market-implied g, recomputed the MACRO-005 way, vs the pre-registered estimate

**Method (reconstructed; MACRO-005 states the inputs but not the fit details).** YoY strike K maps to an NSA MoM
threshold 100 x (Y0 x (1 + (K+0.05)/100) / P - 1), with headline Y0 = 324.122 (Nov 2025 NSA), P = 337.511 (Oct 2026
NSA) and core Y0 = 330.425, P = 339.921 (all from MACRO-005). A MoM strike "> K" has threshold K + 0.05. Global fit:
for each ladder, regress z = Phi^-1(1 - mid) on the threshold over two-sided rungs with mid strictly between 3 and
97; mu = -intercept/slope, sd = 1/slope; g = mu_SA - mu_NSA. Local per-strike g: for each YoY strike with mid
between 2 and 98, interpolate the SA threshold with the same z linearly between adjacent MoM strikes, minus the NSA
threshold. **Check:** fed MACRO-005's own 07:48Z quotes, this reproduces its numbers exactly (headline SA -0.094 /
0.090, NSA -0.415 / 0.086, g 0.321, local 0.318 / 0.319 / 0.318 / 0.340; core SA 0.225 / 0.083, NSA 0.015 / 0.079,
g 0.210, local 0.194 / 0.206 / 0.218). The mid-filter (3-97) is what makes core match; MACRO-005 does not state it.

NSA thresholds used: headline YoY > 3.5 / 3.6 / 3.7 / 3.8 -> -0.5578 / -0.4618 / -0.3657 / -0.2697 %; core YoY > 2.7
/ 2.8 / 2.9 -> -0.1204 / -0.0232 / +0.0740 %.

| | SA MoM fit (mu / sd) | NSA-from-YoY fit (mu / sd) | **g_mkt** | Local per-strike g | Pre-registered (07:55Z) | Market - pre-reg |
|---|---|---|---|---|---|---|
| Headline, 11:36:55Z | -0.094 / 0.090 | -0.416 / 0.085 | **0.322** | 0.313 (3.5), 0.323 (3.6), 0.319 (3.7), 0.340 (3.8) | **0.311 ± 0.020** | +0.011 (0.55 sigma) |
| Core, 11:36:55Z | 0.229 / 0.086 | 0.016 / 0.080 | **0.213** | 0.195 (2.7), 0.210 (2.8), 0.219 (2.9) | **0.192 ± 0.020** | +0.021 (1.05 sigma) |
| Headline, 07:48Z (MACRO-005) | -0.094 / 0.090 | -0.415 / 0.086 | 0.321 | 0.318, 0.319, 0.318, 0.340 | | |
| Core, 07:48Z (MACRO-005) | 0.225 / 0.083 | 0.015 / 0.079 | 0.210 | 0.194, 0.206, 0.218 | | |

The headline SA fit uses the 74/77 rung (mid 75.5). The pre-registered headline g is conditional:
g_H = 0.3235 + 0.030 x (headline NSA MoM, pp); at the market's NSA centre (-0.416) that is 0.311, unchanged.
Market implied g moved +0.001 (headline) and +0.003 (core) since 07:48Z, i.e. slightly further from the
pre-registered values. The scoring question is unchanged: the estimate beats the market if realised g is closer to
0.311 / 0.192 than to 0.322 / 0.213 (midpoints 0.3165 headline, 0.2025 core).

## 5. Close times (get_market, fetched 11:37:57.71-11:37:57.78Z)

| Market | close_time | expected_expiration_time |
|---|---|---|
| KXCPI-26NOV-T-0.2 | 2026-12-10T13:29:00Z | 2026-12-10T14:56:00Z |
| KXCPICORE-26NOV-T0.2 | 2026-12-10T13:25:00Z | 2026-12-10T15:00:00Z |
| KXCPIYOY-26NOV-T3.6 | 2026-12-10T13:29:00Z | 2026-12-10T15:00:00Z |
| KXCPICOREYOY-26NOV-T2.8 | 2026-12-10T13:25:00Z | 2026-12-10T15:00:00Z |
| KXCPICOMBO-26NOV-0101B / 0102E / 0103E | 2026-12-10T13:25:00Z | 2026-12-10T13:25:00Z |

Every other market in sections 1-3 shows the same close_time for its event in the 11:36:55Z `get_event_odds`
records: all KXCPI and KXCPIYOY rungs 13:29Z; all KXCPICORE and KXCPICOREYOY rungs 13:25Z; all KXECONSTATCPI,
KXECONSTATCPICORE, KXECONSTATCPIYOY and KXECONSTATCORECPIYOY buckets 13:29Z (expected expiration 15:00Z); all 16
KXCPICOMBO markets 13:25Z. I did not call `get_market` on each of the ~100 tickers individually.

## 6. How to score after 13:30Z

Settlement wording, quoted from the rules text returned by `get_market` / `get_event_odds` today:
- **KXCPI-26NOV** (source www.bls.gov/cpi): "If the Consumer Price Index (CPI) increases by more than X%
  (single-decimal) in November 2026" and "the Expiration Value is the single-decimal value published at the Source
  Agency". The text does not say seasonally adjusted (the rules-text risk MACRO-005 already flags); the published
  headline 1-month change is the number to use.
- **KXCPICORE-26NOV**: "the seasonally adjusted Consumer Price Index for All Urban Consumers: All Items less Food and
  Energy for November 2026 ... increases by above X%" and "the value of the Underlying is the single-decimal value
  reported by the BLS".
- **KXCPIYOY-26NOV / KXCPICOREYOY-26NOV**: "increases by more than X% in the twelve months ending November 2026 (as
  represented by the one-decimal place value reported by the Bureau of Labor Statistics)" (core: "for All Urban
  Consumers: All Items less Food and Energy"). The text does not say SA or NSA; the BLS 12-month change is computed
  from unadjusted indexes (MACRO-005's mapping assumes this).
- **KXECONSTAT\*-26NOV** (source www.bls.gov/news.release/cpi.nr0.htm): "If the CPI [core] month-over-month [or
  year-over-year] is exactly X% in Nov 2026"; rules_secondary is empty.
- **KXCPICOMBO-26NOV**: "Headline refers to the single-decimal month-over-month percent change in CPI-U: All Items,
  and Core refers to the single-decimal month-over-month percent change in CPI-U: All Items Less Food and Energy";
  "Headline CPI MoM and Core CPI MoM each use ECONSTAT"; "resolution uses the first officially released value".

So from the Nov 2026 CPI news release: the **all-items 1-month % change (one decimal)** settles every KXCPI rung, the
KXECONSTATCPI bucket and the headline leg of every combo; the **core 1-month % change** settles KXCPICORE,
KXECONSTATCPICORE and the core leg of every combo; the **all-items 12-month % change** settles KXCPIYOY and
KXECONSTATCPIYOY; the **core 12-month % change** settles KXCPICOREYOY and KXECONSTATCORECPIYOY. Then:
1. Mark each section-2 row 1 (the realised bucket) or 0, and score the ladder-implied probabilities and the exact
   mids (log and Brier); check the MACRO-007 hard kill (exact bucket and ladder rungs must settle consistently).
2. Score the MACRO-007 morning quotes (pass 3, in MACRO-007's release-morning section) to settlement:
   S on core 0.2 at 42, S on core YoY 2.9 at 49, B on core YoY 3.0 at 18, and the rest of that table.
3. Score g per MACRO-005's "How to score this after the print": g in [SA_pub - 0.05, SA_pub + 0.05) - NSA MoM, with
   NSA MoM = I_Nov26 / 337.511 - 1 (core / 339.921), or exactly from SA and NSA index levels once published; compare
   with 0.311 / 0.192 (pre-registered) and 0.322 / 0.213 (market, this record).
4. Combos: settle each row from the two 1-month changes; compare with the section-3 Frechet bounds.

## Scoring after the print (written 2026-12-10T15:18Z)

By the P5 researcher. Nothing above this heading was changed. Prices in cents; "hit" = the bucket settled YES.

### A. Official outcome

Kalshi `get_market`, every market `status: finalized`, fetched 2026-12-10T15:10:09-15:10:30Z.

| Series | Value | Markets relied on (`result`) |
|---|---|---|
| Headline MoM (1 dp) | **-0.1** | KXCPI-26NOV-T-0.3 yes, T-0.2 yes, T-0.1 no, T0.0 no; KXECONSTATCPI-26NOV-T-0.1 yes, T-0.2 no, T0.0 no |
| Core MoM (SA, 1 dp) | **0.2** | KXCPICORE-26NOV-T0.1 yes, T0.2 no; KXECONSTATCPICORE-26NOV-T0.2 yes, T0.1 no, T0.3 no |
| Headline YoY | **3.7** | KXCPIYOY-26NOV-T3.5 yes, T3.6 yes, T3.7 no; KXECONSTATCPIYOY-26NOV-T3.7 yes, T3.6 no, T3.8 no |
| Core YoY | **2.9** | KXCPICOREYOY-26NOV-T2.8 yes, T2.9 no; KXECONSTATCORECPIYOY-26NOV-T2.9 yes, T2.8 no, T3.0 no |
| Combos | 0102E yes | KXCPICOMBO-26NOV-0102E yes; 0101B, 0103E, 0104A no |

The PM's earlier reads (KXCPI T0.1/T0.2 no, KXCPICOREYOY T2.7 yes) were not re-fetched by me; they agree with the
above.

**BLS cross-check.** https://www.bls.gov/news.release/cpi.htm (WebFetch stored copy, retrieved 13:36Z, read
through the fetch tool's summariser in two calls that agreed): release of Thursday December 10, 2026 for November
2026. All items SA 1-month -0.1 (Aug-Sep 0.6, Sep-Oct 0.4); core SA +0.2 (0.3, 0.3); 12-month 3.7 and 2.9. Table 1
unadjusted indexes Nov 2025 / Oct 2026 / Nov 2026: all items 324.122 / 337.511 / **336.040** (NSA 1-month -0.4);
core 330.425 / 339.921 / **339.968** (NSA 1-month 0.0). The Nov 2025 and Oct 2026 levels match MACRO-005's
independently sourced values exactly, and the recomputed 12-month changes (3.677, 2.888) round to the settled 3.7
and 2.9. The release text gives no SA index levels.

**MACRO-007 hard kill (exact bucket vs ladder consistency): not triggered.** Each YES exact bucket sits between a
YES rung below and a NO rung above, and all 8 neighbouring exact buckets checked settled NO. The combos settle
consistently with both legs (headline -0.1 is "0.1 or below"; core 0.2).

**Combos vs the section-3 Frechet bounds.** 0102E (hit): book mid 37, bounds 37.5-39, so the ladder was closer.
0103E (no): book 35.5 vs 33.5-35, ladder closer. 0101B (no): book 14.5 vs 17-18.5, book closer. 0104A (no): book 5 vs
6-7.5, book closer.

### B. Section 2 table scored (11:36:55Z, the 17 rows with a two-sided exact bucket)

| Series | Realised | Ladder-implied | Exact mid | Closer on the hit bucket |
|---|---|---|---|---|
| Headline MoM | -0.1 | 50 | 48 | ladder |
| Core MoM | 0.2 | 39 | 42 | exact |
| Headline YoY | 3.7 | 46 | 45 | ladder |
| Core YoY | 2.9 | 45.5 | 48.5 | exact |

Summed per-bucket Brier and log loss (lower is better), each row scored as a binary on its own bucket:

| Rows | Brier ladder | Brier exact | Log ladder | Log exact |
|---|---|---|---|---|
| Headline MoM -0.2, -0.1, 0.0, 0.1 | 0.3306 | 0.3765 | 1.1846 | 1.2919 |
| Core MoM 0.1-0.4 | 0.5251 | 0.4965 | 1.6193 | 1.5641 |
| Headline YoY 3.5-3.9 | 0.3951 | 0.4160 | 1.3576 | 1.4109 |
| Core YoY 2.7-3.0 | 0.4172 | 0.3625 | 1.3846 | 1.2658 |
| **All 17** | **1.6680** | **1.6515** | **5.5461** | **5.5327** |

A near tie: the ladder scores better on both headline series, the exact book on both core series. The headline
-0.2/-0.1 ladder rows use the 3c 74/77 rung (no MACRO-007 fair).

### C. MACRO-007 per-episode scoring (every episode in the three shadow-log pass sets)

Fair, exact book and quotes are from MACRO-007's last pass in each set (all passes in a set were identical except
where noted there). "Touch" = a one-lot resting at the exact ask on a rich bucket (sell YES) or at the exact bid on
a cheap one (buy YES), filled, held to settlement, before fees. "Rule" = the logged S/B level, same convention.
Sell P&L = price - 100 x hit; buy P&L = 100 x hit - price.

| Set | Bucket | Fair | Exact (mid) | Gap, side | Hit | Brier L / E | Log L / E | Closer | Touch P&L | Rule P&L |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 9 12:58Z | MoM -0.2 | 23.5 | 26/28 (27) | +3.5 rich | 0 | 0.0552 / 0.0729 | 0.268 / 0.315 | ladder | S28 +28 | S27 +27 |
| Dec 9 12:58Z | Core MoM 0.2 | 39 | 42/44 (43) | +4 rich | 1 | 0.3721 / 0.3249 | 0.942 / 0.844 | exact | S44 -56 | S43 -57 |
| Dec 9 12:58Z | YoY 3.6 | 23.5 | 26/27 (26.5) | +3 rich | 0 | 0.0552 / 0.0702 | 0.268 / 0.308 | ladder | S27 +27 | S27 +27 |
| Eve 02:37Z | MoM -0.2 | 21 | 24/25 (24.5) | +3.5 rich | 0 | 0.0441 / 0.0600 | 0.236 / 0.281 | ladder | S25 +25 | S25 +25 |
| Eve 02:37Z | Core MoM 0.2 | 35 | 41/42 (41.5) | +6.5 rich | 1 | 0.4225 / 0.3422 | 1.050 / 0.879 | exact | S42 -58 | S42 -58 |
| Eve 02:37Z | Core MoM 0.3 | 40 | 35/37 (36) | -4 cheap | 0 | 0.1600 / 0.1296 | 0.511 / 0.446 | exact | B35 -35 | B36 -36 |
| Eve 02:37Z | YoY 3.7 | 38.5 | 41/42 (41.5) | +3 rich | 1 | 0.3782 / 0.3422 | 0.955 / 0.879 | exact | S42 -58 | S42 -58 |
| Eve 02:37Z | Core YoY 2.8 | 27 | 29/31 (30) | +3 rich | 0 | 0.0729 / 0.0900 | 0.315 / 0.357 | ladder | S31 +31 | S30 +30 |
| Morning 11:37Z | Core MoM 0.2 | 39 | 39/45 (42) | +3 rich | 1 | 0.3721 / 0.3364 | 0.942 / 0.868 | exact | S45 -55 | S42 -58 |
| Morning 11:37Z | Core YoY 2.9 | 45.5 | 47/50 (48.5) | +3 rich | 1 | 0.2970 / 0.2652 | 0.787 / 0.724 | exact | S50 -50 | S49 -51 |
| Morning 11:37Z | Core YoY 3.0 | 22 | 18/19 (18.5) | -3.5 cheap | 0 | 0.0484 / 0.0342 | 0.248 / 0.205 | exact | B18 -18 | B18 -18 |
| Morning p1 11:29Z (not an episode) | MoM -0.2 | 19.5 | 21/24 (22.5) | +3 rich | 0 | 0.0380 / 0.0506 | 0.217 / 0.255 | ladder | S24 +24 | S23 +23 |
| Morning p1 11:29Z (not an episode) | MoM -0.1 | 51 | 47/49 (48) | -3 cheap | 1 | 0.2401 / 0.2704 | 0.673 / 0.734 | ladder | B47 +53 | B48 +52 |

Totals over the 11 logged episodes:

| Set | Brier ladder / exact | Log ladder / exact | Touch P&L | Rule P&L |
|---|---|---|---|---|
| Dec 9 (3) | 0.4825 / 0.4680 | 1.477 / 1.467 | -1 | -3 |
| Eve (5) | 1.0777 / 0.9641 | 3.066 / 2.843 | -95 | -97 |
| Morning (3) | 0.7175 / 0.6359 | 1.978 / 1.796 | -123 | -127 |
| **All 11** | **2.2777 / 2.0680** | **6.520 / 6.105** | **-219** | **-227** |

Counted once per bucket (PM ruling; first logged episode of each of the 8 distinct buckets): the ladder was closer
on 3 (MoM -0.2, YoY 3.6, core YoY 2.8), the exact book on 5 (core 0.2, core 0.3, YoY 3.7, core YoY 2.9, core YoY
3.0). Touch P&L +28 -56 +27 -35 -58 +31 -50 -18 = **-131c on 8 one-lot positions** (3 wins, 5 losses).

**The two observed rich-side lifts this morning**, scored: about 494 contracts printed at 25 on MoM -0.2 exact
(settled NO, a seller at 25 made +25 each) and about 100 at 43 on core 0.2 exact (settled YES, a seller at 43 lost
57 each).

**Key questions.**
- Core MoM 0.2 vs 0.3: the **exact book** was right. It held more on 0.2 (mid 41.5-43 vs ladder 35-39) and less
  on 0.3 at eve (36 vs 40); 0.2 printed.
- Core YoY 2.9 vs 3.0: the **exact book** was right. It held 48.5 on 2.9 vs ladder 45.5, and 18.5 on 3.0 vs 22;
  2.9 printed.
- Headline MoM: the **ladder** was right. It had less on -0.2 (19.5-23.5 vs 22.5-27) and more on -0.1 (51 vs 48 in
  morning pass 1); -0.1 printed. Every MoM -0.2 sell would have won.
- Headline YoY 3.7: exact closer at eve (41.5 vs 38.5, the -58 loss above); by the morning the ladder had moved to
  46 and was marginally closer (46 vs 45).

**Verdict (MACRO-007).** This release **contradicts** "deep ladder right, thin exact book lags" more than it
supports it. The thin book was closer on 5 of 8 distinct buckets and on 7 of 11 logged episodes. Summed Brier was
2.068 exact vs 2.278 ladder, log 6.105 vs 6.520. The rich-side maker would have lost money at settlement in all
three sets, -219c over 11 one-lots, before fees. Its wins were all on headline MoM -0.2, YoY 3.6 and core YoY 2.8.
**This is one release and one data point.** The 8 buckets are not 8 independent outcomes: core 0.2/0.3 is one fact
and core YoY 2.9/3.0 is another, and both come from the same core NSA print. Effectively about four outcomes
(headline MoM, core MoM, headline YoY, core YoY) decide everything, so the split is 2 for the ladder (headline MoM,
late headline YoY) against 2 for the exact book (core MoM, core YoY). Settlement P&L on single binaries is
dominated by outcome variance: a 40c bucket has a per-contract SD near 49c. So -131c on 8 one-lots is about 1 sigma
below the +3c/contract the idea expects, even assuming independence. Not decisive alone, but the first post-print
evidence is negative, concentrated in the core series. Kill 1's episode count (8 distinct) is unchanged by
settlement. Kill 2 does not apply (no bot is seated). The hard kill was not triggered.

### D. MACRO-005 g scoring

NSA MoM, from the BLS Table 1 indexes above: headline 336.040 / 337.511 - 1 = **-0.43584%**; core
339.968 / 339.921 - 1 = **+0.01383%**. Published SA 1-month: -0.1 and 0.2, so the true SA change lies in
[-0.15, -0.05) and [0.15, 0.25).

| | Realised g interval | Estimate | Inside? | Interval in sigma (sigma = 0.020) around the estimate |
|---|---|---|---|---|
| Headline, pre-registered (conditional: 0.3235 + 0.030 x (-0.43584)) | [0.2858, 0.3858) | 0.3104 | yes | [-1.23, +3.77) |
| Headline, market 07:48Z / 11:37Z | same | 0.321 / 0.322 | yes | [-1.76, +3.24) / [-1.81, +3.19) |
| Core, pre-registered | [0.1362, 0.2362) | 0.192 | yes | [-2.79, +2.21) |
| Core, market 07:48Z / 11:37Z | same | 0.210 / 0.213 | yes | [-3.69, +1.31) / [-3.84, +1.16) |

**Verdict: not discriminating this shift.** All four estimates lie inside intervals that are 0.10 pp (5 sigma)
wide. The pass test (|realised - pre-registered| <= 0.02) and the beat-the-market test cannot be decided from a
1-dp release. The core estimate beats the market iff the unrounded SA core change is below 0.2163% (g < 0.2025).
The headline estimate beats it iff the unrounded SA headline change is below about -0.120% (g < 0.316). For
illustration only, P(published SA bucket | realised NSA, g ~ N(estimate, 0.020)): headline 0.890 pre-registered vs
0.964 market; core 0.984 pre-registered vs 0.877 market. Likelihood ratios are 0.92 and 1.12, split and
uninformative (and the market's sigma is assumed, not measured).

**Missing for an exact score:** the Nov 2026 SA index levels (FRED CPIAUCSL and CPILFESL, or BLS CUSR0000SA0 and
CUSR0000SA0L1E). FRED /data/CPIAUCSL and /data/CPILFESL were tried this shift and blocked (WebFetch permission
timeout). Then g_H = 100 x (CPIAUCSL_Nov26 / 337.476 - 336.040 / 337.511) and g_C = 100 x (CPILFESL_Nov26 / 339.900
- 339.968 / 339.921).

**Side notes.** The market's NSA centres from section 4 were close: headline -0.416 (sd 0.085) vs realised -0.436
(z = -0.23); core +0.016 (sd 0.080) vs +0.014 (z = -0.03). MACRO-005's paper "core" lines, which were not traded:
core YoY > 2.9 YES at 23 settled NO (-23c); core MoM > 0.2 NO at 56 settled NO (+44c). The two legs MACRO-005
called "the same bet" split, because core YoY > 2.9 needed NSA above +0.074% and NSA came in at +0.014% whatever g
was.

**Sources.** Kalshi `get_market` (finalized `result`), 15:10:09-15:10:30Z: KXCPI-26NOV-T-0.3, T-0.2, T-0.1, T0.0;
KXCPICORE-26NOV-T0.1, T0.2; KXCPIYOY-26NOV-T3.5, T3.6, T3.7; KXCPICOREYOY-26NOV-T2.8, T2.9;
KXECONSTATCPI-26NOV-T-0.2, T-0.1, T0.0; KXECONSTATCPICORE-26NOV-T0.1, T0.2, T0.3; KXECONSTATCPIYOY-26NOV-T3.6, T3.7,
T3.8; KXECONSTATCORECPIYOY-26NOV-T2.8, T2.9, T3.0; KXCPICOMBO-26NOV-0101B, 0102E, 0103E, 0104A. `get_event_odds`
on KXCPI-26NOV and KXECONSTATCPI-26NOV returned no open outcomes (15:10:05Z). BLS:
https://www.bls.gov/news.release/cpi.htm (stored copy retrieved 13:36Z). Pre-print books: sections 1-3 above and the
MACRO-007 shadow log. Calculations in local Python (not committed).

### E. MACRO-005 g scoring, exact (written 2026-12-11T01:45Z, P5 researcher, shift:P5:2026121101)

Section D was "not discriminating" because the Nov SA index levels were missing. They are now in hand. Nothing above this
heading was changed.

**Sources (WebFetch on 2026-12-11, before 01:41Z; values as returned by the fetch tool's reader, quoted verbatim):**
- **Headline SA.** https://fred.stlouisfed.org/data/CPIAUCSL is a live copy. It was read twice and both reads agree; the second read may be the tool's 15-minute cache. It
  shows "Series ID | CPIAUCSL", "Seasonal Adjustment | Seasonally Adjusted", "Date Range | 1947-01-01 to 2026-11-01",
  "Last Updated | 2026-12-10 8:03 AM CST", "2026-10-01 | 337.476" and "2026-11-01 | 337.196".
- **Core SA.** https://fred.stlouisfed.org/series/cpilfesl is a live copy, read once. It shows "Latest observation: Nov 2026:
  340.732", "Last updated: Dec 10, 2026 8:04 AM CST", "Oct 2026: 339.900" and "Series: CPILFESL, Index 1982-1984=100,
  Seasonally Adjusted, Monthly". Oct is unrevised and equals the 339.900 used in the pre-registration.
- **NSA, confirmed again.**
  - https://www.bls.gov/news.release/pdf/cpi.pdf (stored copy, retrieved 2026-12-10 15:31Z), release of Thursday December
    10, 2026, Table 1: All items 324.122 / 337.511 / **336.040**; core 330.425 / 339.921 / **339.968**; SA Oct-Nov -0.1 and
    0.2.
  - https://www.bls.gov/news.release/CPI.htm (stored copy, 2026-12-10 22:14Z) gives the same six indexes and the same SA
    changes.
  - Both pages say Table 1 has no SA index levels.
- **Stale or blocked; not used for Nov values.**
  - Stored copies made before the 12-10 FRED update (latest observation Oct 2026): /data/CPIAUCSL.txt, /data/CPILFESL.txt,
    /data/CPILFESL, /series/CPIAUCSL, /series/cpiaucsl, /series/CPILFESL and alfred.stlouisfed.org/series?seid=CPILFESL.
  - Blocked (permission timed out): https://www.bls.gov/news.release/cpi.t01.htm and https://www.bls.gov/news.release/cpi.htm.
- **Consistency.** Both SA changes round to the published values (-0.1, 0.2). Core SA is 0.0052 pp from the 0.25 rounding
  edge. Core rests on one fetch.

**Realised (computed in local Python from the levels above):**

| | SA MoM | NSA MoM | **Realised g = SA - NSA** |
|---|---|---|---|
| Headline | 337.196 / 337.476 - 1 = **-0.08297%** | 336.040 / 337.511 - 1 = -0.43584% | **0.35287 pp** |
| Core | 340.732 / 339.900 - 1 = **+0.24478%** | 339.968 / 339.921 - 1 = +0.01383% | **0.23095 pp** |

**Score (sigma = 0.020, the pre-registered 1-sigma):**

| | Estimate | Error (realised - est.) | In sigma |
|---|---|---|---|
| Headline, pre-registered 0.311 | 0.311 | +0.0419 | +2.09 |
| Headline, pre-registered conditional 0.3235 + 0.030 x (-0.43584) | 0.3104 | +0.0424 | +2.12 |
| Headline, market 07:48Z / 11:37Z | 0.321 / 0.322 | +0.0319 / +0.0309 | +1.59 / +1.54 |
| Core, pre-registered | 0.192 | +0.0390 | +1.95 |
| Core, market 07:48Z / 11:37Z | 0.210 / 0.213 | +0.0210 / +0.0180 | +1.05 / +0.90 |

**Verdict.**
- **The market was closer on both.**
  - Headline: by 0.010-0.011 pp (about 0.5 sigma).
  - Core: by 0.018-0.021 pp (about 1 sigma).
- The pre-registered estimate **fails** its own pass test (|error| ≤ 0.02) on both: it is 2.1 sigma and 1.95 sigma low.
- Both the estimate and the market were low. The realised g is above both on both series.
- **The 0.2163% claim checks out against the 11:37Z market.**
  - The pre-reg wins iff g < (0.192 + 0.213)/2 = 0.2025, i.e. SA core < 0.2025 + 0.01383 = 0.2163%.
  - Against the 07:48Z market 0.210 the cut is 0.2148%.
  - Realised SA core is 0.2448%, so the pre-reg loses either way.
- The headline cut (g < 0.3165, i.e. SA < -0.119%) also fails: realised SA is -0.083%.

**Reading.** The "2026 factors equal 2025 factors" method (M0) under-predicted November g by about 0.04 pp on both series.
The realised values are close to the current-vintage Novembers in MACRO-005's table:
- headline 0.353 against 0.338-0.365 (2021-2024);
- core 0.231 against 0.228-0.229 (2023-2024).

So the 2025 November factor, which drove the lower estimate, did not carry over as assumed.
- MACRO-005 measurement gate, release 1 of 3: the realised g was outside ±0.01 of the market's g on both series, so the
  market misjudged g. The pre-registered estimate did not beat the market.
- No capital is implied. The gate needs 3 releases.
