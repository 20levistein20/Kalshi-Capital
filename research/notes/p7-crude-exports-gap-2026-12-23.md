# P7 - K1 backtest of INVENTORY-705 (monthly crude exports vs weekly path), 2026-12-23

Script `research/notes/code/p7_crude_exports_gap.py`, raw numbers `research/notes/code/p7_crude_exports_monthly_weekly.csv` (every row has a source), stdout `research/notes/p7-crude-exports-gap-2026-12-23.out.txt`. Units kb/d. gap = monthly MCREXUS2 minus weekly proxy.

## Verdict (K1 / K2)
- **K1: KILL on the mean.** Primary definition (4-week average ending on the last Friday of the month, the idea's own): n = 17, mean **+103**, sd **197**, **71%** positive (12/17), 95% CI of the mean [+2, +205]. Kill line is mean < +150; promotion needs >= +250. sd (197) and share positive (71%) do not trigger the kill by themselves (sd <= 350, positive >= 70%), but the mean fails and the promotion bar is missed on mean and share positive. The +250 claim is not supported; the market-implied +153 is about 50 kb/d above the measured mean (about 1 se).
- Second definition (simple mean of the weeks ending inside the month), n = 15: mean +147, sd 180, 80% positive. Still just under +150. The two definitions only differ in 5-Friday months, and I could fill in only Jan-25 and Aug-25 of those.
- **The 36-month test was NOT done: n = 17 months (Dec-2024 to Sep-2026, with holes), not 36.** Weekly values before Dec 2024 were not available to me (below).
- **Evidence is thin and regime-dependent:** 2025 (12 months) mean +67, 67% positive; the 13 contiguous months Dec-24..Dec-25 (no selection by availability) mean +51, 62% positive. The four 2026 months I could get (Feb, Apr, Aug, Sep) average +272, 4/4 positive - but Apr and Aug were months the idea's author had already picked, so treat 2026 as selected, not independent.
- **K2 (measurability): partly failed.** The monthly series is readable keyless; the weekly long history (WCREXUS2 LeafHandler page and xls) could not be opened here. The engine-recording part of K2 is not something I checked.

## Resolved: the series is crude-only
The review worry (product selector "Total Crude Oil and Petroleum Products") does not apply to the numbers in the idea: the MCREXUS2 monthly page I opened gives Apr-Sep 2026 = 5,593 / 5,728 / 4,735 / 3,556 / 3,992 / 4,098, identical to those on the epc0 page. Cross-checks that it is crude-only: (a) MCREXUS2 annual page 2023 = 4,082, 2024 = 4,093, 2025 = 3,961 and the mean of the 12 monthly values for 2025 = 3,963.5; (b) EIA Today in Energy 2026-07-08 (id 67825) says April 2026 crude exports averaged 5.6 million b/d, 21% above the Dec-2023 record; 4,622 x 1.21 = 5,593 (Dec-2023 = 4,622 on the monthly page).

## What was opened (all via WebFetch; the tool returns a summariser's reading and "stored copies", so numbers are as read by that tool, not eyeballed from the raw page)
- EIA MCREXUS2 monthly `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=mcrexus2&f=m` (release 11/30/2026): monthly values 2022-2026 (2026 through Sep). **Current values, possibly revised vs. first print.**
- EIA MCREXUS2 annual `...&s=mcrexus2&f=a` (release 9/30/2026).
- ycharts `us_crude_oil_exports_4week_average` (SECONDARY copy of EIA 4-week average, Dec 2024 - Nov 2025, 49 weeks). Spot checks against EIA-table copies (fedprimerate PDFs, year-ago columns): 12/27/24, 1/3/25, 2/7, 2/14, 2/21, 2/28, 4/25, 8/8, 8/29 all identical.
- fedprimerate.com copies of the EIA WPSR Table 1 (third party): Dec 26 2025, Jan 02, Feb 06/13/20/27, Apr 24, AUGUST 07, AUGUST 28, DECEMBER 11 2026 (current, week-ago and year-ago columns). Directory index `https://www.fedprimerate.com/docs/Crude-Oil/`: starts at the week ending Dec 26 2025 (no 2023/2024 files).
- EIA weekly pages: `pet_move_wkly_dc_nus-z00_mbblpd_4.htm` (stored copy of 2026-10-01: 4-week series 8/21-9/25/26, the Sep-26 proxy 3,775), `pet_move_wkly_dc_nus-z00_mbblpd_w.htm` (stored 2026-10-26: weekly 9/11-10/16/26), `eia.gov/dnav/pet//pet_move_wkly_dc_NUS-Z00_mbblpd_w.htm` and `..._4.htm` (release 12/16/2026, Nov-26 weeks). Each EIA weekly page holds only six weeks.
- EIA Today in Energy 67825 (Apr-26 crude exports 5.6 mb/d), ajot.com copy of it; Today in Energy 67184 (products only, not used); tradingeconomics (USD value of Census exports, not kb/d, not used).

## What could not be opened (report of blocked URLs; I did not retry or work around them)
- WebFetch permission was refused/timed out ("PROVENANCE_REQUIRED") for: `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=MCREXUS2&f=M` (the idea's original URL; the lower-case variant from search worked), `...s=WCREXUS2&f=W` and lower-case `s=wcrexus2&f=w` (**weekly long history**), `https://www.eia.gov/dnav/pet/hist_xls/WCREXUS2w.xls`, `https://www.eia.gov/dnav/pet/pet_move_wkly_a_epc0_eex_mbblpd_w.htm`, and fedprimerate PDFs for Jan 09/16/30, Mar 06/13/20/27, May 29, Jun 26, Sep 04, Oct 02. Only URLs with a stored copy worked.
- Not tried: hist_xls MCREXUS2m.xls, EIA opendata API, FRED, PSM tables (the monthly page already worked; the weekly gap is the binding constraint). ycharts weekly page `us_crude_oil_exports_wie` returned empty.
- Consequence: months without a last-Friday 4-week average (Jan, Mar, May, Jun, Jul-2026 and everything before Dec 2024) are missing, not imputed. Jul-26 (idea: +165) uses the 4-week window ending 8/7, not the last Friday of July, so it is only in a printed sensitivity (n = 18: mean +107, sd 192, 72% positive; same verdict).

## Table (DEF2 = monthly minus 4-week average at last Friday; DEF1 = minus mean of weeks ending in month)
| month | monthly | 4wk @ last Fri | gap2 | gap1 |
|---|---|---|---|---|
| 2024-12 | 3,752 | 3,893 | -141 | -141 |
| 2025-01 | 3,968 | 4,153 | -185 | +30 |
| 2025-02 | 4,263 | 4,154 | +109 | +109 |
| 2025-03 | 3,985 | 4,106 | -121 | -121 |
| 2025-04 | 3,835 | 4,004 | -169 | -169 |
| 2025-05 | 3,610 | 3,771 | -161 | NA |
| 2025-06 | 3,761 | 3,556 | +205 | +205 |
| 2025-07 | 3,499 | 3,207 | +292 | +292 |
| 2025-08 | 3,998 | 3,911 | +87 | +206 |
| 2025-09 | 4,356 | 4,064 | +292 | +292 |
| 2025-10 | 4,401 | 4,349 | +52 | NA |
| 2025-11 | 3,818 | 3,546 | +272 | +272 |
| 2025-12 | 4,068 | 3,932 | +136 | +136 |
| 2026-02 | 4,345 | 4,160 | +185 | +185 |
| 2026-04 | 5,593 | 5,153 | +440 | +440 |
| 2026-08 | 3,992 | 3,850 | +142 | +142 |
| 2026-09 | 4,098 | 3,775 | +323 | +323 |

By year (DEF2): 2024 n=1 -141; 2025 n=12 mean +67, sd 185, 8/12 positive; 2026 n=4 mean +273, sd 136, 4/4 positive. Sign test on 12/17: one-sided p = 0.07.

## Limits (read before using)
1. **Revision:** the monthly values are what the EIA page shows on 2026-11-30, not first prints. The only first print I found is Apr-26 (Today in Energy, rounded 5.6 mb/d vs 5,593 now: no visible revision). The market settles on the first print, so any systematic revision would shift the gap; unmeasured. (A first-print series could be built from archived PSM releases; not done.)
2. **Definitions:** 4-Friday months: the two definitions are identical (4wk avg = mean of the 4 weeks; verified for Feb-26: mean of the 4 weekly values = 4,159.75 vs 4,160). DEF1 in 5-Friday months needs the first-Friday week: Jan-25 from the Jan 02 2026 PDF year-ago column (3,078), Aug-25 derived as w(8/29) - 4 x (A(8/29) - A(8/22)) = 3,316 (derived, +-2 rounding); May-25 and Oct-25 not obtainable (NA).
3. **Sep-26 and the weekly pages:** the summariser labelled the `_4.htm` row "weekly" but 8/28/26 = 3,850 equals the 4-week average in the Aug 28 PDF, and 9/11-9/25 values reconcile with the weekly values (implied w(9/4) = 3,418; predicted 4wk at 9/18 = 4,003.2 vs 4,003). Treated as the 4-week average.
4. **Secondary sources:** ycharts and fedprimerate are third-party copies of EIA tables; spot checks match EIA-table copies, but 2025 4-week values (other than the nine checked) rest on ycharts alone.
5. Selection: 2026 months are the ones with a retrievable 4-week value, which overlap the idea's own picks; 2025 is complete for 13 contiguous months and has the weaker gap (+51).
6. n = 17 with sd 197 gives se 48: the data reject +250 (mean is 3 se below), cannot separate +103 from the market's +153 (1 se), and do not support a trade; they also do not prove the gap is zero (CI [+2, +205]).
7. Nov-26 context (no trade claimed): the four weekly values for weeks ending in Nov 2026 (3,455 / 4,488 / 3,269 / 3,722) average 3,733.5, matching the idea's 3,734.

