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
