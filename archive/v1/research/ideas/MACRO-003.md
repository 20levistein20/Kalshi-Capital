---
id: MACRO-003
title: Sell upper-tail CPI/unemployment strikes as maker 2-5 weeks out, gated by a fresh Cleveland Fed nowcast
family: macro
mandate: P5
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Upper-tail strikes (YES priced about 3-15c) on Kalshi inflation and unemployment ladders are
priced slightly above physical probability several weeks before release. Two forces push them up:
hedging demand for "inflation surprises up" and the longshot premium seen across Kalshi. A
passive seller of those tails earns a small premium. The nowcast is used only as a veto. It
never sets the trade direction, and it never makes the bot fight the market.

## Mechanism (why the edge exists and who is on the other side)
- Risk premium and hedgers. Diercks/Katz/Wright (Fed FEDS 2026-010) find Kalshi macro
  distributions mostly well calibrated. They do report some evidence that risk premia overstate
  the odds of higher inflation and unemployment, with borderline PIT rejections at the 28-day
  horizon (p = 0.03 for headline CPI and unemployment). Buyers of upside-inflation tails include
  people hedging real-world exposure, and they pay for insurance.
- Longshot buyers. Bürgi/Deng/Whelan find that across Kalshi (2021 to Apr 2025), buyers of
  contracts costing 10c or less lost over 60% of their money on average, and makers outperformed
  takers. This is cross-category evidence, not macro-specific.
- The counterparty is the tail buyer (hedger or lottery-seeker) who crosses to buy YES at the
  ask where our post-only NO bid rests.

The base case should be skeptical. Diercks et al. find Kalshi CPI forecasts at least as
accurate as the Bloomberg consensus (headline MAE about 7bp against about 8bp), and "in no case
significantly worse". A level bet against Kalshi has no support. This idea harvests a premium
only and is sized as if the premium might be zero.

## Markets and data
- Kalshi series: KXCPI-<YYMON>-T<x.x> (headline MoM), KXCPICORE-<YYMON>-T<x.x>, KXCPIYOY,
  KXCPICOREYOY, KXU3 (unemployment). Example ladders seen 2026-12-01: KXCPI-26NOV-T0.0 5/6c,
  T-0.1 28/29c; KXCPICORE-26NOV-T0.3 9/10c, T0.4 1/2c.
- External (ctx.ext): Cleveland Fed inflation nowcast. It is updated each business day around
  10:00 ET. On 12/01 it showed Nov CPI MoM -0.00, core 0.21; Dec CPI 0.41, core 0.24; Nov YoY
  3.79 and 2.87. Also the BLS ICS release calendar.
- Clock: slow (30 min). This is premium harvesting over weeks and needs no speed.

## Expected edge net of fees and spread, and capacity
The rule has four parts:
1. Eligible window: 14-35 days before the scheduled release, which matches the 28-day horizon
   where the bias was reported.
2. Eligible strike: YES mid between 3c and 15c, on the upper side of the distribution only.
3. Nowcast gate: (YES threshold - nowcast) >= G. The YES threshold is the unrounded value that
   publishes as a YES, e.g. 0.35 for "above 0.3". G = 1.5 x the measured RMSE of the nowcast at
   that horizon. Until the fund has recorded enough nowcasts to measure RMSE, G = 0.15pp for MoM
   and 0.20pp for YoY.
4. Post-only NO bid at (1 - YES mid) - 1c, i.e. selling YES 1c above mid.

Worked gate check on today's snapshot. Core "above 0.3" needs >= 0.35 against a nowcast of 0.21,
a distance of 0.14 < 0.15, so it is not eligible. Headline "above 0.0" needs >= 0.05 against
-0.00, a distance of 0.05, so it is not eligible. The market prices headline lower than the
nowcast here, and the gate correctly keeps the bot out of a disagreement it has no edge in.
Today's Nov ladders give no trade, which is the intended behaviour.

Fee arithmetic. KXCPI charges maker fees. Buying NO at 0.92 as maker for C=100 costs
ceil(0.0175*100*0.92*0.08) = ceil(0.1288) = $0.13, or 0.13c/contract. KXCPICORE is not on
the maker-fee list, so 0c there if the fee field agrees.

Edge per contract, selling YES at 8c:
- Breakeven true probability = (8 - 0.13)/100 = 7.87%.
- If the tail is fairly priced (the Diercks calibration case): edge is about 0 minus adverse
  selection, i.e. slightly negative.
- If the cross-Kalshi longshot loss (>60% for <=10c) applied in full: true probability <= 3.2%,
  so edge is about 8 - 3.2 - 0.13, or about +4.7c/contract.
- Honest prior: somewhere in 0 to +4.7c. The kill condition decides.

Capacity: worst case per market for NO at 92c is 92c/contract, so <= 54 contracts for $50.
Nested strikes on one number all lose together, and the engine sums them exactly, so the $150
subject cap limits a subject to about 160 contracts of tail. At about 2c average realised edge,
that is about $3 per subject per month. Several subjects per month (headline MoM, core MoM,
YoY, U3) give roughly $10-15/month per $10k bot if the premium exists.

## Kill condition (pre-declared)
- Kill if after 120 filled contracts across >= 4 release subjects, or by 2027-03-31 if sooner,
  the realised edge at fill vs outcome is below +1c/contract.
- Kill if any single subject loses more than its $150 cap. That would mean the sizing guard
  failed.
- Kill if fewer than 3 subjects pass the gate by 2027-02-28. In that case the gate makes the idea
  idle, which is acceptable, but then it is not worth a seat.

## Risks and failure modes
- KA-014 repeat (−$2,545 on one macro number from buying more as the price moved against the
  forecast). Guards built in:
  1. Forecast expiry: a nowcast value older than 2 business days, or older than the latest
     relevant input release (CPI, PCE, the weekly EIA gas print), invalidates all quotes on that
     subject until refreshed.
  2. No adding into adverse moves: if YES mid rises >= 3c above our average sale price, or the
     gate distance falls below G, cancel all resting quotes on the subject and freeze it (hold or
     reduce, never add) until release.
  3. Per-subject cap of $150, computed by the engine across all strikes.
  4. One entry ladder per subject per release. No re-quoting below the previous fill price
     without a refreshed nowcast that still passes the gate.
- Correlated tails: a gasoline or tariff shock hits headline, core and YoY together. Treat
  headline MoM, core MoM and the YoY pair for the same month as one fund-level risk bucket
  (fund-wide <= 3% of AUM).
- The Cleveland nowcast missed months in 2025 (its page has a note on the missing Oct/Nov 2025
  CPI). A data gap means the gate fails closed.
- Calibration may hold (Diercks). The kill condition measures this directly.
- Overlap: LONGSHOT-003 (P1) sells NO on 4-15c macro-release tails. The two share subjects, so the fund-wide per-subject cap (<= 3% AUM) must be shared, and the reviewer should consider merging them. MACRO-003 differs by its 14-35-day window and its nowcast gate.

## Sources (each opened by the author; the reviewer opens them again)
- [Cleveland Fed Inflation Nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting) - table dated 12/01: Nov CPI MoM -0.00, core 0.21; Dec 0.41, 0.24; updated each business day about 10:00 ET; inputs include weekly EIA gasoline and daily Brent; no data download offered on the page.
- [Cleveland Fed EC 2023-06, real-time assessment of the nowcast](https://www.clevelandfed.org/publications/economic-commentary/2023/ec-202306-real-time-assessment-inflation-nowcasting-cleveland-fed) - beats SPF on headline CPI by 0.41pp on average (1999Q2-2022Q4); core improvements not statistically significant. The gate trusts headline more than core.
- [Diercks, Katz, Wright, FEDS 2026-010 (PDF)](https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf) - Kalshi headline CPI MAE 0.069 (mean) against Bloomberg 0.081; core no difference; PIT borderline rejections at 28 days for headline CPI and unemployment (p = 0.03); risk premia may overstate odds of higher inflation and unemployment.
- [Bürgi, Deng, Whelan, UCD WP25/19 (PDF)](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) - buyers of <=10c contracts lose over 60% on average; makers -11.99% against takers -31.46%.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - KXCPI, KXCPIYOY and KXU3 carry maker fees; KXCPICORE is not listed.
- Kalshi public API via MCP get_event_odds: KXCPI-26NOV and KXCPICORE-26NOV, 2026-12-01 - ladder quotes above.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting — opened twice; the page served to the reviewer showed a table updated 10/26 (Oct 2026 rows only). The 12/01 values (Nov −0.00 / core 0.21; Dec 0.41 / 0.24; YoY 3.79 / 2.87) could NOT be confirmed. Update schedule (business days ~10:00 ET), EIA gasoline and Brent inputs, missing-2025-CPI note, and no download confirmed.
- https://www.clevelandfed.org/publications/economic-commentary/2023/ec-202306-real-time-assessment-inflation-nowcasting-cleveland-fed — opened; 0.41pp over SPF on headline CPI; core gains not significant. Found.
- https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf — opened. Corrections: 0.069 is Kalshi's mean MAE (not significant); the significant gain is median/mode 0.063 vs Bloomberg 0.081. The 0.03 is the K-statistic; bootstrap p-values are 0.04 (CPI) and 0.03 (unemployment). The risk-premium and "in no case significantly worse" statements are found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXCPI, KXCPIYOY, KXU3 listed; KXCPICORE not. Found.
- Kalshi KXCPI-26NOV / KXCPICORE-26NOV quotes — not re-pulled by the reviewer.
- fee arithmetic: correct (maker 100@0.92 → $0.13; breakeven 7.87%; ~4.7c upper case; ≤54 contracts). The worked gate example depends on the unconfirmed nowcast values. Re-verify them before use.
