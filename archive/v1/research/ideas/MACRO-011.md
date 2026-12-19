---
id: MACRO-011
title: AAA gas ladders (KXAAAGASW / KXAAAGASM) priced off a wholesale pass-through ("rockets and feathers") fair - in-sample sign confirmed, no measurable edge over the ladder; shadow forward test only
family: macro
mandate: P5
author: "P5 researcher (Opus), 2026-12-15"
status: open
claimed_by: null
created: 2026-12-15
---

## Hypothesis
Retail gasoline follows wholesale with a lag. When the retail-minus-wholesale margin is wide, the AAA average keeps
falling until the margin closes ("rockets and feathers"). The outside reference here is the EIA New York Harbor
conventional regular spot (FRED DGASNYH), which Kalshi does not set. A fair built on that margin would price the weekly
(KXAAAGASW, Monday settle) and month-end (KXAAAGASM) AAA ladders better than their own mids. Gas ladders list daily and
weekly, so a bot would act inside every 5 days.

## Mechanism (why the edge would exist and who is on the other side), and why it does not hold up
- **The claimed mechanism.** Retail stations reprice slowly, and the margin is public information. A trader anchored on
  AAA's own recent path would under-extrapolate declines when the margin is wide.
- **What was measured** (pods/P5/research/2026-12-15-gas-wholesale-passthrough.md):
  - The in-sample sign is right. b = −5.87c/day per $ of margin (SE 1.26), n = 19 pairs, Sep 1 – Dec 13 2026. But it comes
    from one regime contrast: September margins of 0.78-1.06 with retail rising, against Oct-Dec margins of 1.12-1.36
    with retail falling.
  - The market is fast. The M-26DEC31 ladder repriced (3.30 strike 67/68 → 34/35) within hours of the Dec 11 NYMEX RBOB
    −12.22c settle. The wholesale series we can reach without credentials or terms risk is published weekly, about a week
    late.
  - With up-to-date wholesale (bridged from the Dec 9-11 futures levels, an assumption), the PT fair lands on the live
    ladder's 50% level: W-26DEC21 3.329-3.354 vs 3.325; M-26DEC31 3.203-3.263 vs 3.252. The headline gap
    (+4c on both) comes from the stale input.
- **Counterparty.** None identified. The ladder appears to already be priced by people who watch wholesale.

## Evidence (each source opened by the author on 2026-12-14/15 via WebFetch unless stated)
- **Wholesale.** https://fred.stlouisfed.org/data/DGASNYH, daily Jun 1 – Dec 8 2026, 133 values. Two reads at different
  offsets agree 33/33. https://fred.stlouisfed.org/series/DGASNYH shows Dec 2-8 = 2.374, 2.310, 2.258, 2.231, 2.289; next
  release Dec 16. Raw: `pods/P5/research/data_gas_wholesale/wholesale_nyh_conventional_daily.csv`.
- **Retail.**
  - AAA posts: https://gasprices.aaa.com/national-average-dips-following-record-setting-september/ (Oct 1 4.4137; Sep 24
    4.4825; Sep 1 4.0954; header $3.4171 as of 12/14/26).
  - https://gasprices.aaa.com/national-average-falls-6-cents-but-crude-oil-nears-100-barrel/ (Oct 22 4.2701; Oct 15
    4.3344; Sep 22 4.4750).
  - https://gasprices.aaa.com/news/page/2?draft=live and https://gasprices.aaa.com/news/page/3?lv=true (cent-rounded
    weekly values Sep 17 – Dec 10).
  - Settled Kalshi KXAAAGASW/D brackets Oct 12 – Dec 14 (from pods/P5/research/2026-12-13-gas-trend-persistence.md).
  - Raw: `retail_aaa_points.csv`.
- **Futures.**
  - https://www.spglobal.com/energy/en/news-research/latest-news/refined-products/121126-us-gasoline-tumbles-to-lowest-price-since-march-on-geopolitical-selloff
    (Dec 11 RBOB front-month 2.3563, −12.22c; published 2026-12-11 21:26:46 UTC).
  - https://tradingeconomics.com/commodity/gasoline/news/608355 (Dec 9 "around $2.45").
- **EIA retail cross-check.** https://fred.stlouisfed.org/series/GASREGW/ and https://www.eia.gov/petroleum/gasdiesel/
  (Nov 9 – Dec 7 weekly regular, within 1.5c of the AAA Monday values).
- **EIA daily RBOB spot.** https://www.eia.gov/TODAYinEnergy/prices.php and the dated pages for 20261106, 20261110 and
  20261127 (RBOB NYH spot 2.89 / 2.76 / 2.44 / 2.37; a different product from DGASNYH).
- **Blocked, n = 0.** The shell (403 at the proxy for eia.gov, fred.stlouisfed.org, gasprices.aaa.com, cmegroup.com);
  FRED full tables for GASREGW and WGASNYH (permission not answered); gasprices.aaa.com/news, /2026/10/, ?p=5236; the
  NYSERDA weekly PDF. No daily RBOB settle series was obtained.
- **Measured** (script `pods/P5/research/gas_passthrough.py`):
  - Walk-forward Monday → Monday, n = 9: PT RMSE 8.32c, random walk 12.25c (PT closer 6/9), 14-day trend 6.91c (PT closer
    4/9).
  - Archive (data/snaps, Dec 9-15 only), scored against the ladder 50% level: n = 5 frames on 4 targets. PT 1.01c vs
    market 1.48c RMSE (3/5), which is noise-level.
- **Live, 2026-12-15 02:39Z** (public get_event_odds / get_market):
  - W-26DEC21 ladder 50% 3.3248: 3.30 79/80, 3.34 31/33, 3.36 14/15.
  - M-26DEC31 ladder 50% 3.2519: 3.20 77/78, 3.30 24/25, 3.40 5/6.
  - D-26DEC15 ≈ 3.3975: 3.3950 98/99, 3.4000 1/2.
  - Headline PT (strict wholesale, through Dec 8): W 3.3652, M 3.2911.
  - The market's implied sd is 3.10c (W, 7 d) and 6.92c (M, 17 d). PT's σ is 8.32c / 12.96c.

## Markets and data
- KXAAAGASW-<Mon>, KXAAAGASM-26DEC31, and KXAAAGASD for the origin value. Each reads "strictly greater than $x on <date>
  according to AAA" and closes at 04:59Z.
- The inputs a bot would need:
  - AAA daily, via settled KXAAAGASD in `ctx.settled` or `ctx.memory`.
  - A daily wholesale gasoline price. **No approved keyless feed exists in `ctx.ext`.** DGASNYH via FRED/EIA is weekly and
    lagged, and the EIA Today in Energy page needs a terms check (research/notes/data-sources-P5-P6.md).

## Fee arithmetic
- **Taker** fee = ceil(0.07 · C · p · (1 − p)) cents on C contracts, e.g. at p = 0.15, ceil(0.07·100·0.15·0.85) =
  ceil(0.8925) = 1c per contract on 100 lots; at p = 0.50, ceil(1.75) = 2c.
- **KXAAAGASW maker** pays 0 (not in `config/fund.json` maker_series).
- **KXAAAGASM maker** pays the maker fee: ceil(0.0175·100·0.25) = ceil(0.4375) = 0.44c per contract at p = 0.50, per
  research/notes/data-sources-P5-P6.md.
- **Break-even.** A taker needs |fair − price| > ~1-2c plus half the spread (0.5-1c on the near strikes).
- **The numbers.**
  - The headline PT shows +20-37c per contract on the YES side of W-3.34/3.36/3.38 and M-3.30 (taker, net of fees).
  - Replace the stale wholesale with the bridged value and PT's σ with the market's σ, and the W-3.36 fair moves from
    0.525 to 0.16-0.42 against a 0.145 mid. The M-3.30 fair moves from 0.473 to 0.17 against 0.245, so the sign can flip.
  - Net of fees, the expected edge is **not distinguishable from 0** and **not measured positive** anywhere.
- **Capacity**, were it real: about 1,000-3,000 lots at the top of book on the near W and M strikes (live read).

## Kill conditions (pre-declared; scored by the P5 PM from public reads, no orders)
Frozen: a = +5.863c/d, b = −5.872c/d per $; σ_h = 8.32c·√(h/7); strict wholesale release rule; W̄ = mean of the last 5
released DGASNYH values; origin = latest settled KXAAAGASD. Rows R0 (2026-12-15 02:39Z), R1 (Dec 16, after the FRED
update), R2 (Dec 17 ~16:00Z), R3 (Dec 21 after 15:00Z) and R4 (Dec 23, after the FRED update).

Reject (status → rejected) if ANY of:
- **K1.** The R0 PT probabilities lose to the R0 mids on Brier for BOTH targets:
  - W-26DEC21 over strikes 3.28/3.30/3.34/3.36/3.38/3.40: PT wins only if the Dec 21 AAA is **> 3.36**.
  - M-26DEC31 over strikes 3.20/3.30/3.40: PT wins only if the Dec 31 AAA is **> 3.30**.
- **K2.** |PT mean − realised| > |ladder 50% − realised| in ≥ 4 of 6 comparisons (R0-R2 on W-26DEC21; R3-R4 on
  W-26DEC28; R0 on M). The R0 point midpoints are 3.3450 (W) and 3.2715 (M).
- **K3.** A realised value falls outside the R0 PT mean ± 2σ: W-26DEC21 [3.1989, 3.5315]; M-26DEC31 [3.0319, 3.5503].

Surviving all three earns only a January re-run with the same frozen a and b and a daily wholesale source (which needs
compliance sign-off). It does not earn a bot or a seat. n = 2 targets is weak, and survival is not evidence of edge.

## Risks and failure modes
- **Stale input.** This is the main failure. A weekly wholesale series is a week behind a market that reprices within hours
  (Dec 11).
- **One-episode identification.** b and the equilibrium margin ($1.00/gal) come from one fall. Seasonal RVP grade switches
  move the margin level.
- **σ from a fast regime.** It makes every wing look mispriced (LESSONS P4-09).
- **Data integrity.** The values came through WebFetch's summariser, cross-checked only at two offsets and on the
  series page.
- **Look-ahead risk** if a bot used `lag1` with values published after the decision time. Only the strict release rule is
  allowed.
