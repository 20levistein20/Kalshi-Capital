# Inventory direction (P7): census of weekly EIA / Baker Hughes markets, and the one that is testable (researcher, 2026-12-22)

Read-only. Nothing under `data/`, `engine/`, `fund/`, `scripts/`, `strategies/`, `tests/` edited; no account tools; no orders; no scheduled tasks. Kalshi reads were public connector tools only. Script and output: `inventory_weekly_census_2026-12-22.py` / `.out.txt` (run `python3 -I`, stdlib only). Idea file: `research/ideas/INVENTORY-706.md`.

## 1. Census: every open commodity market that settles on a weekly EIA or Baker Hughes number

Connector `search_markets`, first page (10 events) of each query, 2026-12-22T07:29-07:39Z; upstream hit counts in brackets: "EIA distillate stocks" [178], "oil rig count Baker Hughes" [232], "EIA gasoline stocks weekly" [247], "US crude oil production EIA" [193], "rig count week" [236], "Cushing crude stocks" [153], "refinery utilization weekly" [239], "EIA weekly petroleum status report" [192], "natural gas rigs total rig count Baker Hughes" [239], "crude oil imports EIA weekly" [213]. The Dec-21 notes add: SPR, Cushing, natural gas storage, gasoline inventories, refinery utilisation. Search is a relevance ranking, not a catalogue, so "none found" means none in the first page of any of 15 queries, not that none exists.

| Market | Settles on | Time | Open two-sided rungs | Spread (touch) | Volume | Status here |
|---|---|---|---|---|---|---|
| **KXOILRIGS-26** (US oil rigs, end of 2026) | Baker Hughes "Oil" column (not Total), table at aogr.com; rules say only "reported at the end of 2026" | close 2026-12-30T17:59Z; expected expiry 2027-01-07 | 5 of 16: 460 .97/.98, 470 .91/.97, 480 .25/.28, 490 .02/.03, 500 .01/.02; 550 and 600 ask .01 with no bid; 380-450 bid .99 with no ask | 1c, 6c, 3c, 1c, 1c | lifetime 128 / 910 / 1,128 / 300 / 1,316; OI 480: 690, 470: 776; vol24 only the 500 rung (201) | **NEW, not covered. Tested below.** The ledger recorded 470 (85 frames), 500 (100) and 480 (46, last frame 12-20 22:29Z when vol24 fell to 0) |
| KXEIACRUDEW-26DEC23 (weekly crude stocks) | EIA WPSR, week to 12/18 | closes 15:29Z 12/23 (before the 15:30Z print) | 12 rungs, 1c wide | 1c | thousands on the wings | covered, rejected (OVERREACT-814, INVENTORY-705) |
| KXSPRLVL-26DEC23 | EIA SPR level | 12/23 | only T259-T260 two-sided | 8c | thin | covered (INVENTORY-704) |
| KXEIACRUDEXPM / KXEIAREFUTILM / KXEIAGASINVM -27JAN29 | EIA monthly first print | 2027-01-29 | few | 5-8c | thin | monthly, covered (705, STORAGE-305) |
| Weekly distillate stocks, weekly gasoline stocks, weekly refinery utilization, weekly crude production, Cushing, weekly imports/exports, gas rigs, total rigs | - | - | - | - | - | **no such market in any of the 15 queries** |
| KXBARRELS-26 (US oil production per day this year), KXTXOIL / KXOKOIL / KXNDKOIL / KXNMCOIL / KXAKCRUDEOIL / KXPAGAS (state production, monthly or annual YoY) | EIA / state data | Jan-Mar 2027 | not read | not read | not read | annual or monthly, not weekly. `get_event_odds KXBARRELS-26` returned HTTP 429 and was not retried; its rules were not read |

Conclusion of the census: the weekly EIA surface on Kalshi is exactly what Dec-21 found (crude stocks, SPR); the only open weekly-Baker-Hughes-sourced market is KXOILRIGS-26, an annual ladder whose answer is the last 2026 weekly print, two prints from now. Distillate, gasoline, refinery utilization and production have no weekly ladder to test.

## 2. KXOILRIGS-26 against a persistence / drift model of the weekly oil-rig count

Source data (typed into the script from pages opened this session; the script cross-checks the page's own week-over-week column against level differences):
- AOGR (Baker Hughes data) weekly tables for 2023, 2024, 2025: 156 weekly changes. One internal inconsistency on the 2025 page (05/30 461 then 06/06 442 with a printed change of -9; level difference is -19), so the script builds the series from the printed change column. The 2023 page has one row dated 04/21/2022 inside the 2023 table (read as a typo).
- 2026: only partial. Consecutive weekly changes Aug 14 to Dec 18 (n = 15, with a hole Oct 16-30): 455, 452, 447, 449, 450, 452, 455, 456, 462, then 463 (Nov 6, inferred from Nov 13 "unchanged"), 463, 469, 470 (Nov 25), 470 (Dec 4), 472, **476 (Dec 18)**. AOGR's 2026 page was refused (PROVENANCE_REQUIRED), so Jan-Aug 2026 are missing.

Results (all in the `.out.txt`):
- Weekly change, 2023-25: mean -1.26, sd 4.12; 2024 alone sd 2.96; 2026 H2 sample mean +1.40, sd 2.80. Lag-1 autocorrelation of weekly changes +0.03 (se 0.08): increments are not serially correlated, so any predictability is a slowly varying drift (regime), not a one-week reaction.
- Two-print change: sd 5.91 pooled (3.96 if 2026 volatility holds). The ladder's own fitted normal (470 and 480 mids): centre 476.62, sd 4.58, i.e. an implied drift of **+0.62 rigs** over the two prints left (last print 476).
- Trailing momentum: forward two-print change on the trailing 4/6/8/10/13-print change has slope +0.16/+0.15/+0.09/+0.08/+0.055 with t +3.0/+4.0/+2.9/+2.8/+2.3 (overlapping windows, so the t's are inflated about 2x). Held-out by year at k = 8: momentum beats no-change in 2023 (6.42 vs 7.48 RMSE) and 2025 (5.80 vs 6.45) and loses in calm 2024 (4.58 vs 4.34). Not validated on 2026.
- Drift the models put on the next two prints: 0 (random walk); +1.7 to +2.65 (momentum through the origin, trailing 13 over 6 prints and 7 over 4); +2.34 (2026-H2 trend of 1.17 per print). With the intercept left in (the 2023-25 average fall of 1.3 per print) the k = 6 fit gives only +0.7, so the sign of the edge turns on whether the intercept is regime or structure.
- Fair P(final >= K), grid of drift x noise (noise A pooled 2023-25, noise B 2024 only):

| drift over two prints | P(>=470) A / B | **P(>=480) A / B** | P(>=490) |
|---|---|---|---|
| 0 | .82 / .88 | **.28 / .18** | 0 |
| +1.66 (momentum k4) | .90 / .92 | **.41 / .28** | 0 |
| +2.34 (2026 trend) | .90 / .96 | **.41 / .38** | 0 |
| +2.65 (momentum k6) | .90 / .96 | **.48 / .38** | .006 / 0 |
| ladder mid | .94 | **.265** | .025 |

- Edge at the touch, net of the taker fee (series fee `quadratic`, m 1.0; maker 0): buy YES 480 at ask .28 (size 300), fee 100 x .07 x .28 x .72 = 1.41, charged $1.42, break-even fair .294. Buy NO (YES bid .25, size **5**; next .24 size 76) costs .75, fee 1.32c, needs fair < .237. So the no-trade band is [.237, .294] around a .265 mid; the model fairs run from .18 to .48. Edge of YES 480 at the ask, net of fee, across the models: -13.9c (raw 2023-25 two-print changes, fair .155) / -11.4c (zero drift, noise B, fair .18) to +11.2c (2026 trend, pooled noise, fair .406) / +18.3c (momentum k6, noise A, fair .477). The 470 NO leg (cost .09, size 200) shows +8.5c under pooled noise and about 0 under the 2026-regime fairs: that is the 2023 volatility, not an edge. 490 and 500 are 1-2c books on a value of about 0.00-0.03: nothing.
- Capacity: 300 contracts at .28 = $84 at risk; edge of +10c on all of it is about $30, once.

## 3. What can and cannot be measured

- One subject (the final 2026 print), two prints from now. n_eff = 1: a settlement cannot separate drift +0.6 from drift +2.6 (fair .27 vs .41; outcome is binary). The drift question is answerable only on the weekly series, which keeps printing (a public, keyless forecast test), not on the ladder.
- Settlement date is not in the rules text: "the figure in the Oil column ... reported at the end of 2026". AOGR's 2025 table ends at 12/30/2025 (Baker Hughes released early for New Year's Day), 2026's New Year's Day is a Friday, so the last 2026 row is probably 12/30 or 12/31; I could not open the 2026 table or a Baker Hughes holiday schedule. TradingEconomics lists the next release as 12/23 (Wed), consistent with 2026-11-25 (Thanksgiving week, released Wednesday per boereport). Two remaining prints is therefore ASSUMED.
- Recorder: the 480 rung left `data/snaps` at 12-20 22:29Z because vol24 hit 0; after the 12/23 print only a connector read can see the repricing. This is the same Engineering request as in INVENTORY-705 (record every two-sided rung of an open commodity ladder regardless of vol24).

## 4. Pre-registered (written before the 12/23 print; see script section 10)
- 12/23 oil rigs: point 477 (comparator 476), 80% interval 472-481 (calm-regime weekly 10th/90th percentiles -4/+5, n = 66). Score: |print - 477| vs |print - 476|. One observation; no verdict.
- Final 2026 print: point 478 (comparator 476), ladder-implied median 476.6.
- After the print: conditional fair P(final >= 480 | X) from script section 9 (e.g. X = 478: .20-.29 at drift 0, .27-.29 at drift +1.17; X = 479: .27-.53; X = 480: .47-.73) against the live 480 ask/bid read with `get_market`; trade rule in the idea file.

## 5. Not verified
- AOGR 2026 table, Baker Hughes site, ycharts, macrotrends: refused or not answered (PROVENANCE_REQUIRED); not retried.
- Baker Hughes' own 2026 year-end release schedule; KXBARRELS-26 rules (HTTP 429); the Dec 18 prior forecast "consensus 471" shown by TradingEconomics is a calendar field, not used.
- The 2026 Jan-Aug oil-rig changes and Oct 16-30; the intercept question (regime vs structure) cannot be settled with three years.

## 6. Sources opened
- Kalshi connector, 2026-12-22: `get_event_odds KXOILRIGS-26` 07:29:38Z (16 open rungs, rules, settlement source The American Oil & Gas Reporter aogr.com/web-exclusives/us-rig-count/2026); `get_market KXOILRIGS-26-480` 07:34:53Z; `get_market_orderbook` same ticker (YES bids .25 x5, .24 x76, .23 x10, ...; NO bids .72 x300, .71 x10, ...); 10 `search_markets` queries 07:29-07:39Z.
- AOGR weekly tables https://www.aogr.com/web-exclusives/us-rig-count/2025 (retrieved 2026-12-21 13:31 UTC, stored copy), /2024 (17:55 UTC), /2023 (stamp not shown).
- boereport.com Baker Hughes reports 2026-11-13 (oil 463, 0), 11-20 (469, +6), 11-25 (470, +1, released Wednesday for Thanksgiving), 12-04 (470, unchanged), 12-11 (472, +2), 12-18 (476, +4, highest since April 2025; total 612, +70 y/y); rigzone 2026-12-21 (oil 476 +4, gas 126, total 612); oilprice.com 2026-12-18 (476, "70 above this same time last year"); oilandgas360 12-18 (total 612, +4); tradingeconomics.com/united-states/crude-oil-rigs (Dec 11 472, Dec 18 476, previous 470, next release 12/23; retrieved 2026-12-18 21:30 UTC); investing.com Baker Hughes oil-rig history (Aug 14 to Oct 9: 455, 452, 447, 449, 450, 452, 455, 456, 462; retrieved 2026-10-09 17:09 UTC); worldoilmonitor.com/rig-count (Fridays about 1 p.m. ET); bnnbloomberg 2025-12-30 (412, +3, released early for New Year's Day); breakingthenews (406, -8, week ending Dec 19).
