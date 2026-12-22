# INVENTORY-709 working note: 14-day calendar of inventory/fundamentals markets, and the state-production ladders (researcher, 2026-12-22)

Read-only. Nothing under `data/`, `engine/`, `fund/`, `scripts/`, `strategies/`, `pods/` edited. Kalshi reads were the connector's public tools only
(`search_markets`, `get_market`, `get_market_orderbook`; `get_event_odds` returned HTTP 429 on every try after 08:35Z and was not worked around).
Script and output for every number in the idea: `inventory-709-state-annual.py` / `.out.txt` (`python3 -I`, stdlib, no network, no repo reads).

## 1. What resolves in the next 14 days, and the release calendar I could verify

| Event | Date / time | What I opened | Status of my check |
|---|---|---|---|
| EIA Weekly Petroleum Status Report, week to 12/18 | Wed 2026-12-23 10:30 ET (15:30Z) | https://www.eia.gov/petroleum/supply/weekly/schedule.php (WebFetch, stored copy): "December 2026: no exception dates listed; standard release Wednesday 10:30 a.m. eastern" | VERIFIED by me. The only 2027 exception shown is week ending 2027-01-15, released Thu 2027-01-21 12:00 ET (MLK Day). So 12-23 and 12-30 are ordinary Wednesdays. |
| Kalshi KXEIACRUDEW-26DEC23 (weekly crude stocks) | closes 2026-12-23T15:29Z, one minute before the print | `search_markets` "EIA crude oil inventories week" 08:35:06Z lists it as the only weekly EIA stock market on page 1 | covered by STORAGE-307 / INVENTORY-705; not re-tested here |
| EIA natural gas storage report | **Wed 2026-12-23 12:00 ET**, not Thu 12-24 | https://ir.eia.gov/ngs/schedule.html is **blocked for me (PROVENANCE_REQUIRED)**; the Head of Research's review of STORAGE-305 (2026-12-21) quotes the row "December 23, 2026 (Updated) / Wednesday / 12:00 p.m. / Christmas Eve and Christmas Day" | **NOT opened by me.** The task brief's "Thu 12-24" conflicts with that review; 12-24 is the Thursday that would normally carry it. Treat Wed 12-23 12:00 ET as the working date and have the reviewer re-open the page. |
| Kalshi natural gas storage (Bcf) market | none | `search_markets` "natural gas storage EIA weekly" 08:35:06Z: 10 events, all price/range/production markets (KXNATGAS15M, KXNGASMIN, KXNATGASW, KXNATGASHIGHM/LOWM, KXNATGASMON, KXPAGAS, KXMARCELLUSGAS ...), no storage series | no Bcf market exists in the first page; same finding as STORAGE-305 (not a catalogue proof) |
| Baker Hughes rig count (KXOILRIGS-26) | Wed 12-23 and Wed 12-30 (holiday schedule) | not opened by me; INVENTORY-706 cites rigcount.bakerhughes.com and its review re-opened boereport | covered by INVENTORY-706 |
| SPR level (KXSPRLVL-26DEC23) | with the 12-23 WPSR | not re-read | covered by INVENTORY-704 |
| EIA Petroleum Supply Monthly (October data, state tables) | **2026-12-31** | https://www.eia.gov/dnav/peT/pet_crd_crpdn_adc_mbbl_m.htm and the TX/NM monthly pages (WebFetch): "Release Date 11/30/2026, Next Release Date 12/31/2026" | VERIFIED as the page's own next-release field. This is the print that carries October state production (used in INVENTORY-709) and the national October number (KXBARRELS, INVENTORY-708). |

## 2. State production ladders (annual totals for 2026), connector reads 2026-12-22 08:35-08:44Z

| Ticker | Strike (fixed, from rules) | Book (YES bid / ask, size) | OI / lifetime volume / vol24 | Year-to-date arithmetic (script section 5, 1) |
|---|---|---|---|---|
| KXNDKOIL-27FEB26-T421.101 (North Dakota) | > 421,101 thousand bbl | .02 (16,511.93) / .04 (995.57), next ask .05 (781.32) | 11,028 / 57,655 / 0.37 | Jan-Sep EIA 312,096; Oct-Dec must exceed 109,005 = 1,184.8 kb/d; Sep 1,170.1; DMR Oct 1,183.5. **Not decided.** |
| KXNMCOIL-27FEB26-T819.225 (New Mexico) | > 819,225 | .98 (74) / .99 (1,500) | 470 / 1,290 / 0 | Jan-Sep 641,620; Oct-Dec needs 59,202 a month vs Sep 73,359. Decided (YES). |
| KXOKOIL-27FEB26-T147.89 (Oklahoma) | > 147,890 | .02 (33,180) / .03 (11,440) | 4,479 / 21,672 / 0 | Jan-Sep 106,399; Oct-Dec needs 13,830 a month vs Sep 11,786 and the 2023-25 maximum month about 13.1k. Decided (NO). |
| KXAKCRUDEOIL-27MAR01-T153.607 (Alaska) | > 153,607 | .96 (32,149) / .97 (39,507) | 11,669 / 55,601 / 5.1 | Jan-Sep 116,017; Oct-Dec needs 408.6 kb/d vs Sep 464.5, Q4-2025 431.0. Decided (YES). |
| KXTXOIL-27MAR31-T5.7 / T5.8 (Texas, annual-average kb/d) | > 5.7 / > 5.8 mb/d | 5.7: .96 / .97; 5.8: .04 (4,792) / .05 (35,606) | 5.7: 11,480 OI; 5.8: 10,332 OI, vol24 4,735 | Jan-Sep 1,570,020; > 5.7 needs Q4 5,549 kb/d (Sep 5,706); > 5.8 needs 5,945 (Sep 5,706, Q4-2025 5,799). Both decided by arithmetic. |
| KXPAGAS-27FEB26 (Pennsylvania marketed gas, > 7.675792 Tcf) | fixed | .85 (1,000) / .90 (1,000) | 1,041 / 30,704 / 0 | **not analysed** (EIA gas pages not opened) |
| KXMARCELLUSGAS-27MAR31 (> 9.75 Tcf dry gas, summed from monthly STEO rates) | fixed | .60 (3,382) / .61 (4,442) | 5,566 / 30,530 / 0 | **not analysed** |

Four of the five oil ladders I analysed are priced to the arithmetic (YES 96-99 where the strike is already cleared, 2-4 where it cannot be reached). North Dakota is the one the arithmetic does not decide and the one the book prices as decided. That asymmetry is the idea. Winner's curse: I looked at 7 ladders and kept the outlier; shrink accordingly.

Vintage of the strikes (inference, not verified): EIA's current annual 2025 values (https://www.eia.gov/dnav/pet/PET_CRD_CRPDN_ADC_MBBL_A.htm, release 2026-09-30, next release 2027-08-31) are ND 427,561, NM 804,950, OK 147,467, AK 154,033; the Kalshi strikes are ND 421,101 (-1.51%), NM 819,225 (+1.78%), OK 147,890 (+0.29%), AK 153,607 (-0.28%). The rules say the strike is the 2025 value at launch and does not move on revision, so each strike sits one data vintage away from today's EIA 2025 number. I did not find the launch-day EIA number anywhere, so "launch vintage" is the simplest reading, not a measurement. The P(YES) computation for North Dakota does not depend on it.

## 3. Not done / blocked

- https://ir.eia.gov/ngs/schedule.html, `ir.eia.gov`, and the EIA LeafHandler URLs that were not first returned by a search (MCRFPND2, MCRFPNM2, MCRFPOK2, MCRFPAK2 variants) returned PROVENANCE_REQUIRED and were not retried; the xx1/xx2 variants that a WebSearch had returned did open.
- Shell `curl` to eia.gov: HTTP 403 from the proxy (host not allowed).
- The Dec 18 DMR Director's Cut PDF (`Directors_Cut_2026-12-18.pdf`) was blocked; the October figure comes from `2026monthlystats.pdf` only. I found no preliminary November estimate.
- EIA's ND/OK/AK monthly pages are stored copies from 2026-10-15/19 (data to July); August-September come from the all-states table (release 2026-11-30). January-March are therefore taken as unrevised (April and May are identical between the two vintages, June moved +55, July -9).
