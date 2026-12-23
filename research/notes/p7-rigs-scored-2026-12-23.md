# P7 rigs: Baker Hughes 12/23 print scored (INVENTORY-706/707 K1) and KXOILRIGS-26 re-priced

Written 2026-12-23 about 22:30Z by a P7 quant researcher. MEASUREMENT ONLY: no order placed or recommended; no account tool called; `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` and `pods/P7/NOTES.md` untouched. Script and output: `research/notes/code/p7_rigs_postprint_fair.py` / `.out.txt` (run `python3 -I`, deterministic, no network).

## 1. The print (week to 2026-12-23)
**Baker Hughes US oil rigs = 477, +1 on 476** (gas 127, +1; total 614, +2; oil highest since April 2025). Released **Wednesday 2026-12-23**, about 13:00 ET / 18:00Z, two days early because Christmas Day is Friday. So it was published, early, not pending.

Sources that agree on oil 477 (+1), each opened by me; retrieval stamps are the ones the fetch tool printed (all "stored copy"):
| Source | URL | What it says | Retrieved |
|---|---|---|---|
| BOE Report | https://boereport.com/2026/12/23/us-energy-firms-add-drilling-rigs-for-third-week-in-a-row-baker-hughes-says/ | oil 477 (+1), gas 127 (+1), total 614 (+2); "released the weekly rig count report two days early due to the US Christmas Day holiday on Friday" | 2026-12-23 20:05 UTC |
| OilPrice.com | https://oilprice.com/Energy/Energy-General/US-Oil-Rig-Count-Continues-to-Creep-Up.html | oil 477 (68 above a year ago), total 614; dated Dec 23 2026 12:53 PM CST | 2026-12-23 19:13 UTC |
| GuruFocus | https://www.gurufocus.com/news/9269450/bkr-rig-count-climbs-to-614-as-oil-rigs-add-one | "Oil-directed rigs rose by one to 477", total 614 (+2), stamped 2026-12-23T18:26Z | 2026-12-23 18:49 UTC |
| SteelOrbis | https://steelorbis.com/steel-news/latest-news/us-rig-count-increases-canada-decreases-week-52-2026-1500220.htm | oil +1 to 477, total 614 (+2), week ending Dec 23 | 2026-12-23 19:38 UTC |
| RBN Energy | https://rbnenergy.com/daily-posts/analyst-insight/us-rig-count-two-613-ahead-christmas-permian-leads | "Oil-directed rigs climbed to 477 (+1)"; total **613** (+2), one rig below the other sources' 614; oil agrees | not shown |
| FX.co | https://www.fx.co/en/forex-news/3346279 | oil rig count 477 from 476, stamped 2026-12-23T18:00 | not shown |
| BizToc/breakingthenews | https://biztoc.com/x/7520f9f9b692991b | 477, up one, "shortened week ending December 23", Baker Hughes report "published on Wednesday" | not shown |
| MQL5 calendar | https://mql5.com/en/economic-calendar/united-states/baker-hughes-us-oil-rig-count | 23 Dec 2026 actual 477, calendar forecast 476 | not shown |

Could not open or not usable: https://www.bakerhughes.com/rig-count, https://tradingeconomics.com/united-states/crude-oil-rigs and https://www.aogr.com/web-exclusives/us-rig-count (all PROVENANCE_REQUIRED, not retried); rigcount.bakerhughes.com opened but is a stale copy (19 Apr 2024); fxempire and the CME Econoday copy are stale (2025). No Rigzone article for 12/23 turned up (only 12/21), so Rigzone is not cited. The AOGR 2026 table (the Kalshi settlement source) was not opened.

## 2. Next release (the last 2026 print)
**Wed 2026-12-30, 1:00 PM** (time zone not printed by the fetch; Baker Hughes' usual 1 p.m. ET = 18:00Z, which is my inference), calendar label "For Dec 31", entries "Baker Hughes Oil Rig Count" and "Baker Hughes Total Rigs Count": https://finviz.com/calendar/economic?dateFrom=2026-12-28 (stored copy, retrieved 2026-12-23 06:54 UTC). **Only one third-party calendar says this.** Not found on any Baker Hughes page (blocked or stale), TradingEconomics (blocked), BOE Report, OilPrice, RBN, MQL5 (lists no later date). Consistent with: the 2025 precedent (12/30/2025 print, CME Econoday copy of the 2025 event) and Kalshi's close of 2026-12-30T17:59Z, one minute before 13:00 ET.

K4 status (INVENTORY-707): the date is identified only from that one calendar; the Kalshi rules still say only "reported at the end of 2026" (expected expiration 2027-01-07T15:00Z, rung `get_market` 22:26:28Z) and I could not open the AOGR 2026 row that settles it. So K4 is **not void on the evidence I have, but not confirmed either**: one source, no Baker Hughes confirmation. Nothing here changes the rule result in section 5.

## 3. K1 score (INVENTORY-707: forecast 477, 80% interval 472-481, no-change comparator 476)
| | value | error vs 477 print |
|---|---|---|
| Pre-registered point forecast | 477 | 0 |
| No-change comparator (M0) | 476 | 1 |
| Print | 477 (+1) | |
| Inside 80% interval 472-481? | yes | |

The forecast beat no-change by 1 rig (exact hit); no miss outside the interval, so the "two consecutive misses" reject condition is not triggered. **One observation, no verdict** (the idea itself says so). INVENTORY-706 stated no separate 12/23 point forecast (only drift +1.85 per two prints), so I do not score it. The drift-0 pick would have been 476 and was wrong by 1; the weekly change distribution gives +1 well inside the calm-regime range (10th/90th percentiles -4/+5).

## 4. KXOILRIGS-26 ladder now (Kalshi public read tools only)
`get_event_odds KXOILRIGS-26` returned HTTP 429 three times (22:25Z-22:27Z), not looped; I read each rung once with `get_market` after waiting.

| Rung | YES bid (size) | YES ask (size) | Last | Volume (24h) | Open interest | fetched_at |
|---|---|---|---|---|---|---|
| 470 | 0.90 (100) | 0.98 (420) | 0.97 | 910.06 (0) | 776.27 | 2026-12-23T22:27:36Z |
| **480** | **0.09 (5)** | **0.49 (4)** | 0.31 | 1,127.68 (0) | 690.12 | 2026-12-23T22:26:28Z |
| 490 | none | 0.04 (225) | 0.01 | 350.00 (50) | 100.00 | 2026-12-23T22:28:00Z |

480 orderbook (`get_market_orderbook`, call between 22:26:28Z and 22:27:36Z; the response carries no fetched_at; truncated to 10 levels per side): YES bids 0.09 x5, 0.08 x200, 0.03 x138, 0.02 x1000, 0.01 x503. NO bids (a NO bid at p is a YES ask at 1-p): 0.51 x4 (YES ask 0.49), 0.45 x200 (0.55), 0.41 x4 (0.59), 0.31 x116 (0.69), 0.30 x200 (0.70), 0.25 x790 (0.75), 0.24 x11, 0.13 x102, 0.12 x260, 0.06 x125. The 480 last trade 0.31 is stale (24h volume 0.00; metadata updated 2026-12-21).

Against 2026-12-22 07:35Z (INVENTORY-706/707: 480 bid 0.25 x5 / ask 0.28 x300): the 480 book is now 0.09 / 0.49, a 40c spread with 4 lots at the ask. The 300-lot 0.28 ask is gone. I cannot say when it moved (no quote timestamp, ledger not read). The 12/23 17:00Z trade gate of INVENTORY-706 (ask <= 0.30) cannot be checked by me: I have no read of the book at that time; the current ask 0.49 is above it.

## 5. Post-print fair and the probe rule, applied as written
Rule (INVENTORY-707 "Expected edge", same logic as 706): c = P(final >= 480 | X) at 2026 weekly noise with drift 0 and at 2024 weekly noise with drift +1.17; lower c for a buy, higher c for a sell; buy YES only if ask + fee <= c - 0.05, at most 100 contracts, taker; NO side analogous. Noise samples are the same as in `inventory_weekly_census_2026-12-22.py` section 9 (2024 n=51, 2026 n=15), and the script reproduces that table exactly.

X = 477, one print left (12/30):
| Reading | P(final >= 480) |
|---|---|
| 2026 weekly noise, drift 0 | **0.133** |
| 2024 weekly noise, drift +1.17 | **0.216** |
| (not in the rule) 2026 noise d+1.17 / 2024 noise d0 | 0.200 / 0.157 |

- Buy YES: c_buy = 0.133, so ask + fee must be <= 0.083. Touch ask 0.49 + fee 0.0175 = 0.5075. **Does not fire** (the next asks 0.55, 0.59, 0.69 are further away). To fire at 0.49 the lower reading would need to be 0.557; no reading on the grid at X = 477 exceeds 0.216.
- Sell via NO: c_sell = 0.216, so NO ask + fee must be <= (1 - 0.216) - 0.05 = 0.734. NO ask = 1 - YES bid = 0.91 (5 lots) + fee 0.006 = 0.916. **Does not fire.**
- **The rule does not fire. No probe.** The model fair .13-.22 is below the book's mid 0.29 (last 0.31), but the quote is 40c wide with 4 lots on the offer and 5 on the bid, so that gap is not a tradable edge under the rule. I make no recommendation and place no order.
- If the rule had fired, the line would be "rule fires, one subject, n_eff=1, PM decides". It did not.

## 6. What is next
- 2026-12-30 about 13:00 ET (18:00Z), per the one finviz entry: last 2026 oil print; score vs the pre-registered 478 and vs fair .13-.22 for >= 480 (needs +3 from 477). Single outcome, n_eff = 1 (INVENTORY-707 K3).
- Confirm the 12/30 date from a second source or the Baker Hughes holiday schedule, and open the AOGR 2026 row (K4); both blocked for me today.
- K2 (by 2027-03-12): weekly momentum forecast vs no-change on the series, public data only; the 12/23 +1 is one more weekly change for it.
- Recorder: the 480 rung is absent from `data/snaps` after 12-20 22:29Z (INVENTORY-706); only connector reads see this ladder. Not a request, just the standing Engineering gap.
