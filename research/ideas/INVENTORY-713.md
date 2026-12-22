---
id: INVENTORY-713
title: KXPOWERKWH-27JAN13 (BLS US average electricity price, Dec 2026, "above X cents") priced against 47 years of the print - the 19.4 rung sits inside the model's own band, the only residual is +3c on 100 lots, so no edge (rejected; frozen pmf for the 2027-01-13 print)
family: inventory
desk: P7
mandate: P7
author: researcher subagent (Head of Research, direction "inventory", uncovered-market census)
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
**No tradable edge. Rejected on numbers.** A census of open commodity-fundamentals markets that no INVENTORY or STORAGE idea covers (note `research/notes/inventory_2026_12_22b_census.out.txt`, 14 connector queries) found one family with a long, public, keyless release history and a ladder on it: **KXPOWERKWH-27JAN13**, "average price of electricity per kWh, US city average, December 2026, above X cents", settled on the first value FRED publishes for BLS series APU000072610 (not seasonally adjusted, three decimals, so the print is an integer number of tenths of a cent). Released with the December CPI on 2027-01-13 08:30 ET; the ladder closes 13:29Z, one minute before. The question was whether a seasonal-naive model of that print (last print + trailing-10-year mean of the same-month change) disagrees with the ladder by more than the 10c quoted spread and the fee. It does not: the quoted mid at the pivotal 19.4 rung is 0.53 (bid 0.48 / ask 0.58); the model puts P(value > 19.4) at 0.54 to 0.62 depending on the error sample, and the walk-forward calibration says the model is over-confident by about 5 to 9 points in exactly that probability range. The only rung with a positive net number is YES 19.2 at the 0.92 ask: fair 0.96 (calibrated) or 0.975 (raw), net about +3c per contract after a 0.5c fee, **100 contracts at the touch = about $3.40 expected on $92 at risk, one subject**. That is not worth a seat and cannot be proven or killed by any feasible number of releases (section "Expected edge").

## Mechanism (why the edge would exist and who is on the other side)
No counterparty with a demonstrated bias can be named, which is the reason for the rejection.
- The book is one anonymous maker pair 5c either side of its mid, 100 contracts a side, zero volume and zero open interest on the open event, plus stray resting bids (YES 0.13 x100, 0.12 x500, 0.03 x2,500, 0.01 x50,102 on 19.4) that are not at a price anyone is paying today. The previous month's event (KXPOWERKWH-26DEC10, Nov 2026, finalized; it resolved YES above 19.0, YES above 19.2, NO above 19.4, consistent with the FRED print 0.194) did trade 2,081 contracts on its 19.4 rung and 698 on 19.2, so takers exist, but their side and bias are not observable from the connector (terminal prints only).
- The wing quotes are priced as 8% (19.2 YES ask 0.92) and 11% (19.6 YES ask 0.21 vs a calibrated 0.07 to 0.10) tails, a half-spread of 5c that is larger than the tail the history supports. That is a wide maker's premium on a hard-to-estimate number, not a payer making an error; the taker who crosses it earns about the half-spread minus what the maker's width already charges.
- "The model is smarter than the market" is not the claim and cannot be: the model is persistence plus a seasonal constant.

## Markets and data
- Kalshi series / market types: KXPOWERKWH-27JAN13 strikes T18.6 to T20.0 in 0.2c steps (T18.6 listed in `data/meta/rules.json`, not quoted by me; T18.8-T20.0 read from `get_market`); series fee `quadratic`, multiplier 1.0, no maker fee (`data/cache/kalshi_series.json`: `"KXPOWERKWH":{"c":"Economics","f":"quadratic","m":1.0}`). Prior month: KXPOWERKWH-26DEC10 (finalized).
- Quotes (connector, 2026-12-22 11:36-11:37Z), saved in `research/notes/inventory_2026_12_22b_powerkwh_quotes.json`: YES bid/ask 18.8 .90/.99, 19.0 .89/.99, 19.2 .82/.92, 19.4 .48/.58, 19.6 .11/.21, 19.8 .01/.11, 20.0 .01/.10; 100 contracts at the touch on each (203 / 202 / 102-103 at three of the outer ones).
- Data: BLS APU000072610 monthly 1979-01 to 2026-11 (576 month slots including the not-yet-published Dec 2026; two missing prints, 1985-09 and 2025-10, causes not checked), hand-transcribed from the FRED data page into `research/notes/inventory_2026_12_22b_apu000072610.csv`; the script cross-checks Oct/Nov/Dec 2005-2026 against a second fetch of the same page (0 mismatches over 66 values; the two fetches share one stored copy of the page, so this tests my transcription, not the page). Latest print Nov 2026 = 0.194, Oct 2026 = 0.190, Dec 2025 = 0.189, Nov 2025 = 0.189.
- Clock: slow (30 min is far more than needed); the number is knowable only at 08:30 ET on 2027-01-13 and the ladder closes at 13:29Z, so inventory is held across the print by construction.

## Expected edge net of fees and spread, and capacity
Everything below is from `research/notes/inventory_2026_12_22b_powerkwh_{model,reversal,calib}.py` and their `.out.txt`; run `python3 -I`, stdlib, no network.

**What the print does (47 independent Novembers to Decembers, 1979-2025).** Dec minus Nov in mills: {-2: 1, -1: 5, 0: 28, +1: 10, +2: 3}. P(+1 or more) = 0.28 over 47 years, 0.35 over 2006-2025, 0.40 over the last ten (those ten: 2, 0, 1, 0, 0, 0, 2, 1, 0, 0, mean +0.6). The 19.4 rung asks "at least +1 over November's 19.4", so it is the whole question: **between 0.28 (all years) and 0.40 (last ten) from raw frequency**, 4 of 10 recent years, a Wilson interval of roughly 17% to 69%.

**Models, walk-forward, 21 Decembers 2005-2025 (21 independent releases; target year uses only earlier data):**

| model | RMSE (mills) | MAE | note |
|---|---|---|---|
| persistence (Dec = Nov) | 0.85 | 0.52 | point 194.0 for 2026 |
| seasonal-naive, trailing-10y Dec-Nov mean | 0.80 | 0.62 | point 194.6 |
| year-over-year ratio | 1.20 | 0.87 | point 194.0 |
| year-over-year, mean of last 3 months' ratios | 1.36 | 1.10 | point 195.5 |
| seasonal + reversal fitted on Dec-only history | 0.82 | 0.66 | point 193.0, fitted slope -0.28 on n = 20 |

Persistence and seasonal-naive are not separable on 21 Decembers (0.85 vs 0.80). On **every calendar month, 2006-2026 (n = 249 independent monthly releases)** the seasonal-naive model is clearly better than persistence (sd 1.41 vs 2.42 mills, MAE 1.00 vs 1.63) and than the YoY-3 model (2.15), so it is the model to use; its December errors are the quietest of the year (sd 0.80 vs 1.45 in the other eleven months).

**The one hypothesis that could have made an edge, and its test.** November 2026 jumped +4 mills on October against a seasonal Nov-Oct of -1.5, a +5.5 surprise (4.4 sd, the largest in the 2001-2025 sample is +6.1, the January 2006 jump). If surprises revert, December is 193 and the ladder's 19.4 YES is very rich (the Dec-only model above said P = 0.10, a +36c NO edge). Pooled over **every month, 297 pairs, targets 2001-2025**, the slope of next-month deviation on this month's surprise is **+0.044 (se 0.058)**; 2006-2026 +0.003 (se 0.066); 2012-2026 -0.020 (se 0.079). There is no reversal. After the 8 positive surprises of +3 mills or more, the next month's deviation averaged +0.46, not negative. Out of sample 2008-2026 (n = 224), seasonal+reversal RMSE 1.407 vs seasonal alone 1.404. The -0.28 on Decembers alone is an n = 20 artefact and is discarded; it is reported because it is the number that would have produced a false +36c edge (the LESSONS rule "when model and market disagree, the model usually came to the market").

**Calibration of the map from model to a ladder probability** (walk-forward, every month 2008-2026, three even-mill rungs around each forecast, **675 rung forecasts on 225 monthly releases**): Brier 0.1166 vs 0.2455 for the base rate (skill 0.525), but over-confident in the middle and upper-middle: model P in [0.40, 0.60) realised 0.432 (mean P 0.518, n = 37), [0.80, 0.95) realised 0.792 (mean P 0.885, n = 77), [0.95, 1.00] realised 0.959 (0.976, n = 123); [0.05, 0.20) realised 0.142 vs 0.098 (n = 127). Central rung only (n = 225): mean P 0.356 vs realised 0.369, Brier 0.1906 vs 0.2328 base rate.

**December 2026 probabilities (point 194.6 mills = 19.46c; P(value > K)):**

| rung K | ladder bid / ask / mid | model, all-month errors (n=406) | model, Dec-only errors (n=21) | normal sd 0.9 | calibration-adjusted |
|---|---|---|---|---|---|
| 19.0 | .89 / .99 / .94 | .995 | 1.00 | 1.00 | ~.98 |
| 19.2 | .82 / .92 / .87 | .975 | 1.00 | .99 | ~.96 |
| **19.4** | **.48 / .58 / .53** | **.594** | **.619** | .544 | **~.52-.54** |
| 19.6 | .11 / .21 / .16 | .067 | .048 | .017 | ~.07-.10 |
| 19.8 | .01 / .11 / .06 | .010 | 0 | 0 | ~.02 |

**Net edge at the touch, 100 contracts, taker fee = 0.07 x C x P x (1-P) rounded up to the cent:**
- YES 19.4 at 0.58, fee $1.71 (1.7c/ct): +0.022 with the Dec-only pmf, -0.011 with the all-month pmf, about -0.07 after the calibration haircut. NO 19.4 at 0.52, fee 1.8c: -0.124 to -0.157 (model says NO is worth 0.38-0.41, you pay 0.52). **No trade at the money.**
- YES 19.2 at 0.92, fee $0.52 (0.5c/ct): +0.031 (all-month pmf 0.975 after the fee) to +0.075 (Dec-only 1.00); with the realised hit rate of the top calibration bin (0.959) it is **+0.034**. 100 contracts: expected +$3.4, cost $92, worst case -$92. NO 19.6 at 0.89 (fee 0.7c): +0.015 (all-month pmf) to +0.055 (Dec-only pmf) raw, about 0 after the calibration haircut (realised frequency 0.142 vs 0.098 model in that bin). The 18.8, 19.0, 19.8 and 20.0 rungs offer at most +0.9c (ask 0.99) or a negative number.
- Maker side: series has no maker fee, but a post inside the 10c spread fills only when someone with information sells into it; the Nov event shows takers existed, and nothing observable says which side they were, so no maker edge is claimed (LESSONS: "a resting bid on the favourite is filled by takers who have already seen the move").

**Independent releases and minimum detectable effect.** The backtest rests on 47 Dec-Nov pairs (frequency), 21 walk-forward Decembers (model ranking), 249 monthly releases (error distribution), 297 monthly pairs (reversal test) and 225 monthly releases (calibration). All the strikes of one month are one subject, so the live evidence is **one release a month, at most 12 a year**. A true edge of 3.4c per contract with a per-settlement standard deviation of about 0.5 needs n = ((1.96 + 0.84) x 0.5 / 0.034)^2, about **1,700 releases**; a 10c edge needs 196; 20c needs 49. Nothing the fund can run settles that, so the idea can be neither proven nor killed by the ledger; the only evidence is the backtest above, which says the market is within the model's noise.

**Capacity:** 100 contracts per side at the touch today; the prior month traded about 2,000 contracts on its centre rung across its life. At the 0.5%-of-desk worst-case rule on a $100k desk, $500, the book (not the rule) is the binding limit at about $90.

## Kill condition (pre-declared)
The idea is rejected now, so there is nothing to seat. What is pre-declared so it is scored without anyone choosing a view afterwards:
- **Frozen forecast (written 2026-12-22, before 2027-01-13 08:30 ET):** published Dec-2026 value, in mills, point 194.6; pmf (all-month errors, n = 406): 190-192 .025, 193 .099, 194 .283, 195 .382, 196 .145, 197 .044, 198-201 .021; (Dec-only errors, n = 21): 193 .048, 194 .333, 195 .381, 196 .190, 197 .048. P(value > 19.4) = 0.59 to 0.62; central 80% interval 193 to 196.
- **Score on 2027-01-13:** read the first FRED value for APU000072610 December 2026 and log-score the frozen pmf against persistence (a point forecast at 194, score = P assigned to the print). One observation, **n = 1, no verdict on edge**; it can only falsify the tails: a print of 192 or lower, or of 198 or higher (2.5% and 2.1% of the all-month pmf), means the error pmf is too thin and the wing conclusion (YES 19.2 worth 0.96) is withdrawn too.
- **Reopen only if** a ladder quote on this series (this event before its 13:29Z close, or the next monthly KXPOWERKWH event once it lists) shows at the touch, with at least 300 contracts, a net edge of 8c or more against the walk-forward pmf recomputed with the new month included, AND the calibration haircut still leaves it at 5c or more. Below that the trade cannot be separated from the spread. A reopened trade would be a one-order probe like INVENTORY-706, never a bot.

## Risks and failure modes
- **LESSONS "A kill test the fund cannot reach"**: the ledger sees one release a month; the minimum detectable effect is 49 to 1,700 releases. This idea does not claim a test it cannot run, which is why it is rejected rather than "open with a probe".
- **LESSONS "When model and market disagree, the model usually came to the market"**: five model classes and two error samples were tried (persistence, seasonal-naive, YoY, YoY-3, Dec-fitted reversal); they put P(value > 19.4) anywhere from 0.10 to 0.86 (table in `...model.out.txt` section 4). The disagreement between my own models is wider than the distance from the model to the market. Reporting only the one that matched a story would be the failure; the pooled reversal test (297 pairs) is what retired the reversal story.
- **LESSONS "Decision time is when the answer becomes knowable"**: the print is at 08:30 ET on 2027-01-13 and the ladder closes at 13:29Z; any position is held through the release and cannot be exited on the news, only at a 10c spread beforehand.
- **LESSONS "Model fair vs market price", sign of a model's error against the settlement source**: the settlement value is the *first FRED* print, three decimals. The strict `>` with a one-mill grid means "above 19.4" is "at least 19.5"; every probability above is for the integer print, not a continuous value. Verified once against settlement mapping: the finalized Nov event resolved NO above 19.4 with a FRED print of exactly 0.194.
- **Data risk**: the series has a hole at 2025-10 (no print on the FRED page, cause not checked) and 1985-09; a missing or delayed December 2026 print would leave the market at "the Exchange-determined fair price", not a clean settle.
- **Transcription risk**: the series was read from a WebFetch rendering of FRED (a summariser), not downloaded; the shell cannot reach FRED, BLS or EIA (403), and BLS's own page refused (robots). Cross-checks passed (second fetch, FRED series page, July 2026 value in a third-party tracker, the Nov-event settlement), but they are not independent of one stored copy.
- **Selection**: this market was picked from a census because it had accessible history; ERCOT, PJM and MISO monthly and weekly hub prices, KXRIRESPOWER, KXSUEZWEEKLY and KXPANAMAWEEKLY are open uncovered fundamentals markets I could not model (no keyless history I could open), so "the best uncovered market" means "the best I could test".

## Sources (each opened by the author; the reviewer opens them again)
- [FRED data table, APU000072610](https://fred.stlouisfed.org/data/APU000072610) (WebFetch, two fetches, stored copy retrieved 2026-12-19 15:12 UTC) - the full monthly series 1978-11 to 2026-11: Dec 2025 0.189, Nov 2026 0.194, Oct 2026 0.190, Jul 2026 0.197; Oct 2025 shown as "." (no value).
- [FRED series page, APU000072610](https://fred.stlouisfed.org/series/APU000072610) (WebFetch, stored copy 2026-12-17 02:33 UTC) - latest Nov 2026 $0.194, previous Oct 2026 $0.190, updated Dec 10 2026 7:36 AM CST, units USD not seasonally adjusted, monthly.
- [BLS CPI news release](https://www.bls.gov/news.release/cpi.htm) (WebFetch, stored copy 2026-12-21 15:02 UTC, first 100,000 characters only) - December 2026 CPI scheduled Wednesday 2027-01-13 8:30 a.m. ET; electricity index +0.7% SA in November 2026 and +3.7% over 12 months NSA; all-items +3.7% y/y. (The CPI index is a different measure from the average price: the average-price series is +2.6% y/y for Nov, 0.194 vs 0.189.)
- [Electricity tracker, keepingupwithinflation.com](https://keepingupwithinflation.com/tracker/electricity/) (WebFetch) - cites FRED APU000072610 and gives July 2026 at 19.7 cents, matching the FRED table; its annual averages were not used.
- Kalshi connector, public read tools only, 2026-12-22: `get_market` KXPOWERKWH-27JAN13-T18.8/T19.0/T19.2/T19.4/T19.6/T19.8/T20.0 (11:30-11:37Z; quotes above; rules: first FRED value, strictly above), `get_market_orderbook` T19.4 (YES bids .48 x100, .13 x100, .12 x500, .03 x2,500, .01 x50,102), `get_market` KXPOWERKWH-26DEC10-T19.0/T19.2/T19.4 (finalized YES, YES, NO; volume 110.59 / 698 / 2,081), 14 `search_markets` queries (census). `get_event_odds` returned HTTP 429 on every try and was not worked around.
- Repo: `data/cache/kalshi_series.json` (KXPOWERKWH fee quadratic, m 1.0), `data/meta/rules.json` (strike list T18.6-T20.0).
- Not opened, so not relied on: BLS data page (robots disallowed), ERCOT, PJM, EIA, IMF PortWatch (no keyless history reachable from this session); the shell cannot reach any of them.

## Review (source check, 2026-12-22, Head of Research bell B)
VERIFIED. I opened https://fred.stlouisfed.org/series/APU000072610 myself (WebFetch, stored copy retrieved 2026-12-17, series updated 2026-12-10): Nov 2026 $0.194, Oct $0.190, Sep $0.196, matching the author's table. I re-ran `inventory_2026_12_22b_powerkwh_model.py` with `python3 -I`: Nov-to-Dec move counts and P(>=+1) = 0.28 (1979-2025, n=47) and 0.40 (2016-2025, n=10) reproduce. The BLS release date (2027-01-13) was not re-opened by me; it rests on the author's fetch. Rejection stands: fair at 19.4 is inside the quote and one subject cannot be powered. Caveat: the full history is a rendered fetch, not a download.
