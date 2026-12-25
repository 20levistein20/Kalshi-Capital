# Inventory / weekly EIA crude ladder: shape, centre and the year-end tail (2026-12-25)

Paper-only research note by the Head of Research subagent (family inventory, desk P1). Nothing under data/, engine/, fund/, strategies/, tests/ touched; no orders, no account tools.
Script `inventory-weekly-crude-shape-2026-12-25.py`, output `inventory-weekly-crude-shape-2026-12-25.out.txt`, data `inventory-eia-wcestus1-weekly-2016-2026.txt`, live book `inventory-r-20261225-eiacrudew-26dec30-event.json`. Idea: `research/ideas/INVENTORY-113.md`.

## What settles on the holiday-week prints
- Only two Kalshi series settle on the weekly EIA prints the engine can see: KXEIACRUDEW (crude, Wed) and KXSPRLVL (SPR, Wed). `search_markets` on 2026-12-25 found no weekly natural-gas-storage, distillate or gasoline-stock series (only monthly KXEIAGASINVM-27JAN29 and price series), so the P3 gas leg has no settlement to price.
- EIA pages opened: the WPSR schedule has no December 2026 row and one January 2027 row (Jan 15 week, released Thu Jan 21 12:00, MLK Day); the gas-storage schedule has one row in the window (Wed 2026-12-23 12:00 ET for Christmas Eve/Day) and none for Dec 31 or Jan 7. So **KXEIACRUDEW-26DEC30 and KXSPRLVL-26DEC30 settle on the standard Wed 2026-12-30 print** (close 15:29Z) and the Jan 6 event on a standard Wednesday; nothing else is shifted.

## Measured
1. **Data audit.** EIA's weekly table (573 Fridays, no gaps) reproduces the first prints in INVENTORY-715 within 0.05 Mbbl for 19 of 20 year-end weeks. The exception is 2023 W1: 715 lists +1.837, the table gives -7.114 (436,568 - 443,682), and Argaam (opened) reports -7.1 to 436.6. Ten-year W1 mean: -3.46 (EIA table) vs -2.57 (715's list); W2 mean -3.37.
2. **Seasonal mean has small out-of-sample skill.** Leave-one-year-out RMSE of the weekly change: zero-change 5.40, seasonal mean (+-10 days) 5.14 (year-cluster 90% interval of the difference -0.40 to -0.08). Lag-1 autocorrelation 0.245 over all weeks, 0.06 in winter runs. No feature here moves the centre by more than the centre's own se (0.6-1.2 Mbbl).
3. **Width.** Weekly change sd 5.40 (all weeks), 5.19 (Dec 8-Feb 7, kurtosis 4.1), 3.6-4.9 in +-10 to +-24 day windows around Dec 25. The live book (1c wide, read 09:29Z) fits a normal with centre 422.2, sd 3.6, the same sd as the API-conditional residual (P7: 3.6), but the print is 5 days before the API.
4. **Tail.** Change <= -5.309 (level <= 418, the T418 rung) happened in 3 of 10 W1 weeks and 4 of 10 W2 weeks (pooled 7/20, Wilson 90% 0.20-0.53) against the 0.125 the rung implies and a 0.138 break-even (NO 0.13 + 0.79c fee). 5 of 10 years have at least one hit. 2016-2020: 5 of 10, 2021-2025: 2 of 10. The upper tail (change >= +5.691) never happened in 31 weeks within +-10 days of Dec 25, so the winter-window upper-wing "edge" (T428/T429 YES) is not claimed.
5. **Placebo.** The same tail rate is higher in June windows (0.42) and August (0.33); Dec 25 ranks 6 of 52. The all-weeks rate (0.149) is already above break-even, so part of the cheapness is the thin-tail price rather than the calendar.
6. **Break-even centre shift** (seed shape fixed): about +-0.5 to 1.0 Mbbl on the best rung at the touch with 1c spreads (script section 7) which is inside the se of every centre estimate: only the outer rung is robust to the centre.

## What is NOT shown
No settled live event can test this (n_eff = 1 at Dec 30, 2 with Jan 6); the history is 10 years and the effect fades (5/10 then 2/10); historical prices of the rung are unknown (the 0.13 is today's quote); EIA numbers were read by WebFetch's summariser (two extractions agreed where compared), not downloaded.
