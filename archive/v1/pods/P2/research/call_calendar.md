# P2-03 call calendar check (2026-12-09 20:40 UTC, PM shift bell B)

Why: LESSONS (P1-03 post-mortem) — "know when the answer becomes knowable, not when the contract closes".
For P2-03 (`p2_mention_noskew`) the knowable moment is the call itself, and the bot reads it ONLY from the
event ticker's date code (off the book from ticker date 04:00 UTC). Kalshi's rules give no date ("the next
earnings call"), so the ticker date is Kalshi's placeholder. Danger case = call EARLIER than the ticker date
(as CBRL-26DEC08, which closed Dec 2): the bot would quote into the live call.

Method: one researcher subagent pulled the companies' own date announcements (WebFetch); I cross-checked ORCL
(stocktitan/marketbeat titles: Dec 14) and CIEN (finviz release; "reports Thursday") with my own searches, and
read the ORCL/COST/CIEN rules via get_market (20:28Z, no date in rules).

| event (ticker date) | announced call | call start UTC | bot leaves (ticker+4h) | margin |
|---|---|---|---|---|
| CIEN-26DEC10 | Thu Dec 10, 8:30 ET | 12-10 13:30 | 12-10 04:00 | +9.5 h |
| COST-26DEC10 | Thu Dec 10, 2:00 PT (3rd-party citing Costco IR) | 12-10 22:00 | 12-10 04:00 | +18 h |
| ORCL-26DEC10 | **Mon Dec 14**, 4:00 CT | 12-14 22:00 | 12-10 04:00 | +4.75 d (leaves early: safe, holds inventory 4 d) |
| GIS-26DEC16 | **Thu Dec 17**, 8:00 CT | 12-17 14:00 | n/a (exp 2027-03 > max_settle_days) | later: safe |
| ACN-26DEC17 | Thu Dec 17, 8:00 ET | 12-17 13:00 | 12-17 04:00 | +9 h |
| BB-26DEC17 | Thu Dec 17, 5:30 ET | 12-17 22:30 | 12-17 04:00 | +18.5 h |
| KMX-26DEC17 | Thu Dec 17, 8:00 ET | 12-17 13:00 | 12-17 04:00 | +9 h |
| NKE-26DEC17 | Thu Dec 17, 2:00 PT | 12-17 22:00 | 12-17 04:00 | +18 h |
| CCL-26DEC18 | Fri Dec 18, 10:00 ET | 12-18 15:00 | 12-18 04:00 | +11 h |
| ADBE/AVGO/MTN-26DEC09 | Wed Dec 9, 22:00 UTC | 12-09 22:00 | 12-09 04:00 (already off) | +18 h |

Result: **no event in the next 9 days has a call before its ticker date.** 2 of 12 are later (ORCL +4 d,
GIS +1 d): the bot leaves early and carries inventory a few days, which costs nothing in edge terms.
Shortest pre-call margin is 9 h (pre-market calls). Tally of ticker-vs-actual so far: 18 events checked,
1 early (CBRL, -6 d), 2 late, 15 on the day.

Sources: Oracle release https://investor.oracle.com/investor-news/news-details/2026/Oracle-Sets-the-Date-for-its-Second-Quarter-Fiscal-Year-2027-Earnings-Announcement/default.aspx ·
https://www.stocktitan.net/news/ORCL/oracle-sets-the-date-for-its-second-quarter-fiscal-year-2027-l6uhr7b1tkes.html ·
Ciena https://finviz.com/news/421814/ciena-announces-reporting-date-and-web-broadcast-for-fiscal-fourth-quarter-and-year-end-2026-results ·
Costco https://news.ifyouspent.com/en/news/costco-earnings-what-to-watch-december-2026 ·
GIS https://finviz.com/news/425184/general-mills-to-webcast-fiscal-2027-second-quarter-earnings-results-on-december-17-2026 ·
ACN https://newsroom.accenture.com/news/2026/accenture-to-announce-first-quarter-fiscal-2027-results ·
BB https://finviz.com/news/429579/blackberry-to-announce-fiscal-third-quarter-2027-results-on-december-17-2026 ·
KMX https://www.morningstar.com/news/business-wire/20261124150596/carmax-announces-third-quarter-conference-call ·
NKE https://finviz.com/news/425890/nike-inc-announces-second-quarter-fiscal-2027-earnings-and-conference-call ·
CCL https://www.stocktitan.net/news/CCL/carnival-corporation-ltd-to-hold-conference-call-on-fourth-quarter-8g0np1hy5yuo.html ·
ADBE https://finviz.com/news/428037/adobe-to-announce-q4-fy2026-earnings-results-on-dec-9-2026 ·
AVGO https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announce-fourth-quarter-and-fiscal-year-2026 ·
MTN https://finviz.com/news/424850/vail-resorts-announces-fiscal-2027-first-quarter-earnings-release-date

Pre-registered (for the Monday evolution, not now): if a second early call (ticker date later than the
announced call) appears among P2-03's eligible events, write mutant `p2_mention_noskew_m1.py` whose ONE change
is a live-call guard: skip an event once any of its strikes leaves `active` status or 24h volume on any strike
jumps > 5x its prior-snap level.
