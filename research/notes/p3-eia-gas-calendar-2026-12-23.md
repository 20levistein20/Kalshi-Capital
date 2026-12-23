# P3: EIA natural-gas storage calendar (2026-12-23 to 2027-02-26) and the 2026-12-23 print (P3 research subagent, 2026-12-23)

Read-only research. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` touched; no account tools called; nothing committed. Page fetches were WebFetch "stored copy" answers (each states its `retrieved_at`); WebSearch returned link lists only.

## 0. Limits, stated first
- **The EIA schedule page was NOT opened.** `https://ir.eia.gov/ngs/schedule.html` and `https://www.eia.gov/naturalgas/storage/` both returned `PROVENANCE_REQUIRED` (permission request not answered); I did not retry them and did not fetch the `irtest.eia.gov` / `ir.eia.gov/ngs_test` mirrors that search listed. Every release date below is therefore from **secondary** pages that cite the EIA page, not from the EIA page.
- The two EIA pages I could open were stale stored copies and say nothing about December: `https://www.eia.gov/dnav/ng/ng_stor_wkly_s1_w.htm` (table ends week ending 2026-10-16, retrieved 2026-10-26) and `https://ir.eia.gov/ngs/ngs.html` (the 2026-03-26 report). **No EIA primary source for the 12-23 print was opened either.**
- Reuters and Bloomberg consensus polls: not found. No post-release futures price move for 12-23 was found.

## 1. Release calendar (ET = UTC-5 throughout; DST does not start until 2027-03-14)

| Release date | Weekday | ET | UTC | Holiday shift | Status |
|---|---|---|---|---|---|
| 2026-12-23 | Wed | 12:00 | 17:00Z | Moved up for Christmas Eve / Day (federal offices closed Thu 12-24) | Opened 5 secondary pages (natgaschart, tradingnews, FXEmpire x2, thecompanychronicle) that say noon ET Wed; print itself confirmed by Newsquawk/fx.co/ForexFactory/NGI |
| 2026-12-24 | Thu | none | none | No release (moved to 12-23) | Same pages; implied, not an explicit "no release" row |
| 2026-12-31 | Thu | 10:30 | 15:30Z | None (Fri 2027-01-01 holiday; EIA rule below is Thursday as normal) | Opened natgaschart, readgeo, ForexFactory (ForexFactory page retrieved 2026-12-23 17:07Z lists 12-31 10:30am) |
| 2027-01-07 | Thu | 10:30 | 15:30Z | None | Opened natgaschart, readgeo |
| 2027-01-14 | Thu | 10:30 | 15:30Z | None | Opened natgaschart, readgeo |
| 2027-01-21 | Thu | 10:30 | 15:30Z | None (MLK Mon 01-18; rule: Monday holiday leaves Thursday as normal) | Opened natgaschart, readgeo; MLK rule inferred |
| 2027-01-28 | Thu | 10:30 | 15:30Z | None | Opened natgaschart, readgeo |
| 2027-02-04 | Thu | 10:30 | 15:30Z | None | Opened natgaschart, readgeo |
| 2027-02-11 | Thu | 10:30 | 15:30Z | None | Opened natgaschart, readgeo |
| 2027-02-18 | Thu | 10:30 | 15:30Z | None (Presidents Day Mon 02-15; same rule) | Opened natgaschart, readgeo; holiday rule inferred |
| 2027-02-25 | Thu | 10:30 | 15:30Z | None | **Inferred** (default Thursday 10:30 ET); no page I opened lists it (both end 02-18) |

(2027-02-26 is a Friday; no release expected. Weekdays checked with Python `datetime`.)

Holiday rule used for the MLK / Presidents Day / New Year inference: a Reuters-attributed text on `https://www.worldenergynews.com/news/holiday-schedule-for-energy-data-755996` (published 2024-12-20; it points to the EIA schedule page): "Released Thursday at 1030 ET for Monday or Friday holidays", "Released on Friday, 1030 ET for Tuesday or Wednesday holidays", "Released Wednesday, 1200 ET." This is a general 2024 statement, not a 2027 row.

Caveats from the secondary pages:
- natgaschart (`https://natgaschart.com/education/eia-storage-report-schedule`) says it was "last reviewed October 31, 2026" and that EIA had not then posted changes for the Christmas Eve and New Year's Eve weeks. Its 12-23 row ("Moved for Christmas Eve and Christmas Day") and the readgeo (`https://www.readgeo.net/guides/eia-natural-gas-storage-report-schedule`, "last updated December 23, 2026") and ForexFactory 12-31 10:30 entries postdate that. readgeo lists no holiday adjustments for Dec 2026 to Mar 2027 and does not list 12-23 at all.
- natgaschart also says that in 2025 the late-December reports moved to Mon 2025-12-29 and Wed 2025-12-31 at 12:00. That is a precedent that a 12-31 shift is possible; the three pages above, the last retrieved 2026-12-23 17:07Z, show none for 2026.

## 2. Comparison with `strategies/p3_natgas/p3_hh_ladder_fair_m2.py`

| Line(s) | m2 says | Finding |
|---|---|---|
| 44 | `release_utc: 15.5` (15:30Z default) | Matches 10:30 ET in EST for every Thursday 12-31 to 02-25. |
| 65-67 | `"2026-12-23": 17.0`, `"2026-12-24": None` | Matches every source above (Wed 12:00 ET = 17:00Z; no Thu 12-24 release). |
| 95 | `(int(day // 86400) + 3) % 7 == 3` = Thursday | Correct; verified 12-24, 12-31, 01-07 ... 02-25 are True, 12-23, 01-01, 01-18, 02-15, 02-26 False. |
| 59-64 | Dates beyond the table not verified; re-check before adding | Still true for me: I could not open the EIA page either. Secondary pages show no further override for 12-31 to 02-25, so no table entry is indicated. |
| 15-16, 61-62 | "verified on the EIA schedule page", quoting the row text | I could not reproduce that quote from the EIA page; natgaschart's wording is "Moved for Christmas Eve and Christmas Day". Substance agrees. |

**Discrepancies found: none in the dates or times.** Open items: (a) the m2 table is unconfirmed by me against the EIA page; (b) 2027-02-25 is inferred; (c) the 12-31 and 2027 holiday weeks are confirmed only by secondary pages.

## 3. The 2026-12-23 17:00Z release (week ending 2026-12-18)

| Item | Value | Source (opened) |
|---|---|---|
| Net change | **-101 Bcf** (draw), previous -55 | Newsquawk `https://www.newsquawk.com/headlines/us-eia-natural-gas-stocks-change-dec18--101bbcf-vs-exp--102bbcf-prev--55bbcf` (live feed 17:00Z); fx.co `https://www.fx.co/en/forex-news/3346228` (17:00:00); NGI `https://naturalgasintel.com/news/natural-gas-storage-surplus-widens-despite-seasons-first-triple-digit-pull/` (12-23 12:52 pm); ForexFactory `https://www.forexfactory.com/calendar/26-us-natural-gas-storage` (Actual -101B) |
| Working gas | 3,655 Bcf, 6.6% above the 5-yr average | NGI (same article). Consistent with AGA `https://aga.org/research-policy/resource-library/natural-gas-market-indicators-december-17-2026/`: 3,756 Bcf at 12-11 minus 101 = 3,655 |
| 5-year average draw | **109 Bcf** (year-ago draw 166). The 109 comes from pre-release pages (NGI `https://naturalgasintel.com/news/winter-finds-another-gear-but-natural-gas-storage-surpluses-keep-growing/`, 12-21; tradingnews `https://www.tradingnews.com/news/natural-gas-rebounds-to-3-581-eyes-3-74-usd-target-as-models-turn-colder-before-eia-data`, 12-22). Post-release NGI says the draw "trails 5-year average by 8 Bcf", i.e. 109 | Not read from an EIA page |
| Consensus / estimates | Newsquawk "Exp." -102; ForexFactory forecast -100; FXEmpire "the consensus" 101 (`https://www.fxempire.com/forecasts/article/natural-gas-news-colder-forecast-fails-to-hold-buyers-ahead-of-eia-report-1654579`, 12-23 10:04Z, source unnamed); NGI own model 101 (`https://naturalgasintel.com/news/natural-gas-futures-ease-with-seasons-largest-storage-pull-on-tap/`, 12-23); tradingnews ~101 "one closely watched estimate" plus an unnamed forecast under 90; WSJ **96** (as quoted by FXEmpire `https://www.fxempire.com/forecasts/article/natural-gas-eia-report-due-as-219-bcf-surplus-looms-1654694`, 12-23 14:12Z) | **No Reuters or Bloomberg poll figure found.** NGI says the print "lands in line with estimates" |
| Surprise (draw vs estimate) | vs 102: draw 1 Bcf smaller. vs 101: 0. vs 100: 1 Bcf larger. vs WSJ 96: 5 Bcf larger. Vs 5-yr avg: draw 8 Bcf smaller | Arithmetic on the figures above |
| Front-month HH reaction | **Not found.** Pre-release only: NGI says futures "slipped early Wednesday" (no level). FXEmpire ticker "NG" 3.457 at 12-23 10:05Z (+0.38%) and 3.4535 at 14:00Z (+0.28%); contract and symbol not stated, text and ticker disagree on direction, page warns prices may not be real-time. tradingnews: January $3.581 midday Tue 12-22, Monday settle $3.499 | Pages above. Nothing time-stamped after 17:00Z with a price |

Context from the previous print (opened, `https://thecompanychronicle.com/story/natural-gas-storage-55-bcf-draw-futures-fall-december-17-2026`): 12-17 report, -55 Bcf vs a stated 42 Bcf withdrawal consensus, 5-yr avg draw 105; January NYMEX $3.637 at about 10:45 ET, down 26c (6.7%) from $3.897. NGI (`https://www.naturalgasintel.com/news/natural-gas-futures-slump-after-eia-storage-print-shows-ballooning-supply-surpluses/`) has January at $3.631, down 26.6c, around noon ET.

Pages that turned out unusable: `https://www.tradingnews.com/news/natural-gas-rebounds-to-3731-as-record-lng-and-storage-draw-risk-put-395-usd-in-play` (2026-11-24) and `https://naturalgasintel.com/news/january-natural-gas-futures-climb-following-exceptionally-steep-storage-draw/` (2024-12-12): neither concerns the 12-23 print. Search hits dated "Monday, December 22nd" with a $3.965 close (Sprague) are 2025 and were not opened.

## 4. For the P3 desk
- m2's calendar entries are consistent with the secondary sources; no code change indicated by this research. Someone with access to `https://ir.eia.gov/ngs/schedule.html` should confirm 12-31 and the 2027 weeks before the table is called verified.
- The 12-23 print was approximately in line (+/-1 Bcf against the 100-102 estimates). A model that expects a storage jump on 12-23 should treat this as a small surprise; the WSJ 96 figure is the only estimate that implies a 5 Bcf one.
