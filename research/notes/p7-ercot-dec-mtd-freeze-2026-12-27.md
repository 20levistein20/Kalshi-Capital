# P7 INVENTORY-717, first live reading: KXERCOTHOUM-01DEC26 (Houston Hub, December 2026) - frozen 2026-12-27 ~12:20Z, before settlement

Author: PM P7 (bell C, claim `shift:P7:2026122711`). Script `research/notes/code/p7_ercot_dec_mtd_freeze.py`, output `p7-ercot-dec-mtd-freeze-2026-12-27.out.txt` (stdlib, `python3 -I`, reads `data/meta/power_spp.json` and the newest snap; writes nothing to `data/`).
Rules (rules.json): simple average of all 2,976 15-min RT SPPs of Dec 1-31 (CPT), negatives count, equality -> No, first-published prices, resolves from >=95% of intervals; close 2027-01-01 05:59Z.

## 1. What the ledger holds (recorder `engine/powerspp.py`, live since 12-27 ~08Z)
- HB_HOUSTON Dec 3 .. Dec 27 (22 of 96 intervals, last label 0530): **2,326 of 2,976 intervals, sum 56,780.76, MTD mean 24.411.** Missing 650 = Dec 1-2 (192, not yet back-filled) + rest of Dec 27 (74) + Dec 28-31 (384).
- Complete-day means Dec 3-26: 38.8 37.7 38.4 22.6 35.0 36.5 25.9 21.2 22.7 22.4 22.0 25.6 28.0 21.2 23.0 27.8 23.2 23.8 17.7 18.0 20.2 23.2 **9.6 3.7** (mean 24.50, sd 8.3). Max 15-min price 91.06, p99 60.5, 63 intervals >50 (2.7%), none >100. Highest 4.8-day window in the filed month: 34.95.
- Blind audit (subagent, had read none of my numbers; reproduced my sum, count and required-mean table to the cent): 24 complete days of 96 labels, no gaps, duplicates, nulls or out-of-order labels; HB_HUBAVG equals mean(HOUSTON, NORTH, SOUTH, WEST) on all 2,326 intervals (max err 0.0075), so no column shift; ERCOT's dated page for 12-22 (WebFetch) matches all 96 Houston values exactly (same source as the recorder, so a parse check, not independent). callmepower shows Houston RT 9.63 for 12-25: file 9.632. Not independently verified: Dec 3-6, when Houston sat $8-21 above N/S/W (consistent across columns, looks like congestion). Revision risk: the recorder overwrites on re-read.

## 2. The arithmetic (the mean the MISSING intervals must average for YES)
| rung | raw file only (650 missing) | Dec 1-2 imputed at Dec 3-5 mean 38.3 (458 missing) | Dec 1-2 imputed at the lowest day 3.7 (458 missing) |
|---|---|---|---|
| T20 | 4.21 | -10.06 (decided YES) | 4.43 |
| T30 | 50.00 | 54.92 | 69.41 |
| T35 | 72.89 | 87.41 | 101.90 |
| T40 | 95.78 | 119.90 | 134.39 |
| T50 | 141.57 | 184.87 | 199.36 |
| T65 | 210.24 | 282.34 | 296.83 |
| T100 | 370.49 | 509.77 | 524.26 |

Third-party read (a research subagent, `askthegrid.com/views/ercot-houston-hub-price`, retrieved 12-27 ~12:30Z, read through WebFetch, NOT verified, Dec 2 not readable): **Dec 1 = 41.77, MTD Dec 1-27 = 25.20, Dec 27 so far 13.96.** If that holds, Dec 1-2 averaged about 27.6 on the two days jointly (inferred from 25.20 against the file's sum, not a read value), the sum through 12-27 05:30Z is about 63,440 over 2,518 intervals, and the final 458 intervals must average **T30 56.4, T35 88.9, T40 121.4** (T20: decided YES even if they average -8.6). Replace this paragraph with the recorder's own Dec 1-2 once it lands.

## 3. How far is that from anything seen? (no cold event in the window)
- Weather (opened 12-27: NWS Fort Worth zone forecast 5:08 AM CST and discussion 12-26; NWS Austin/San Antonio 3:06 AM; Space City Weather 12-25; WU Houston): Dec 28-31 dry, highs 60s to 70s, lows 30s-40s, warming into New Year's, no front, no hard freeze. No ERCOT Weather Watch, conservation appeal or EEA found for Dec 28-31 (the live ERCOT dashboards would not open, so "none found" is not "none exists"). Stale 2025 hits (a Dec 28 arctic front) were identified and discarded. No usable West Texas forecast.
- Largest Houston Hub daily mean in the 31 days to 12-27 (Ask the Grid): 41.77. Highest 15-min interval on that page: 115.59 (Nov 30).
- History, Houston LOAD ZONE (not Hub) monthly RT from Potomac Economics, labels checked against later prior-year columns: Dec 2021 30.3, Dec 2022 63.5 (Elliott), Dec 2023 20.6, Dec 2024 25.2, Dec 2025 30.1; Jan 2022 31.5, Jan 2023 23.5, Jan 2024 35.0, Jan 2025 30.3, Jan 2026 44.3. Only Elliott (12-23-2022, one day at 557 on a basis the source does not state) and Fern (Jan 2026, day-ahead >1,800, RT under 300 until Jan 28) are stretches in the 2021-26 winters that could have carried a ~55-60 4.8-day mean, and both were forecast days ahead. **I could not compute a rolling 4-5 day base rate from any source; the tail probability below is a judgement, not a measurement.**

## 4. Frozen predictions (written before any Dec 28-31 interval exists)
1. T20 YES, T30 .. T100 NO (all six). The Dec average will be above 20 and not above 30.
2. Expected final Houston Hub mean 22-25 (the rest of Dec 27 .. Dec 31 at 10-25 against Dec 25-26's 3.7-9.6 holiday wind lows and Dec 3-26's 24.5).
3. My P(T30 YES) is about 1% (a 56+ average over 4.8 dry, mild days has no precedent in the filed month and no storm in the forecast); P(T35) <0.5%; P(T40) <0.3%. Judgement.
4. Score on settlement (2027-01-01 ~06:00Z, the `settled.json` rows): one miss on any rung kills INVENTORY-717 per its own rule; also record the final recorded mean against Kalshi's settlement value (the page includes RT reliability adders; NP6-905-CD may differ) so the first-day check the idea asks for is done.

## 5. Quotes at 11:45Z (latest frame) and what a trade would be
T30 YES 0.03/0.09 (bid 100 lots, ask 100), T35 0.02/0.07, T40 0.01/0.04 (ask 27 lots), T20 0.96/0.99 (last seen 12-24). Buying NO costs 0.97 / 0.98 / 0.99 for a 3c / 2c / 1c payoff; taker fee ceil(0.07*C*p*(1-p)) is about 0.2c a contract at 100 lots on T30. At P(YES) 1%, EV is about +2.5c a contract on the best rung, at most 100 lots displayed: **about $2.5 of expected profit against $97 at risk on a single binary event (n_eff 1).** T20 YES at 0.99 is about +0.9c a contract. The market's YES asks (4-9c) are rich for what the filed month shows, but the book cannot pay for it.

## 6. Verdict
INVENTORY-717 is alive and now measurable: the month-to-date exists in the ledger, the rung table is frozen, and one event settles in four days. **No bot, no seat**: capacity is $2-3 of EV on one event, the pre-registered gate needs 5 independent hub-months (the fund records only the Houston monthly ladder; the NORTH, WEST and PJM monthlies are not in the frames), and the desk does not seat a Rookie to fill a slot. A note for the quant: ask Engineering whether KXERCOTNORTHM/WESTM can be recorded, otherwise the idea's n_eff grows one month at a time.
