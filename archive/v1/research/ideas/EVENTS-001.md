---
id: EVENTS-001
title: Forecaster beat — US federal fiscal deadlines (CR length, shutdowns, stopgap timing) via CRS base rates + official calendars
family: events
mandate: P7
author: Senior researcher (Research Bazaar seed)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Kalshi's ladders on federal funding deadlines are priced as smooth curves by a fixed-width
quoter. Examples are KXSTOPGAPLEN ("how long will the next CR last"), KXNUMSHUTDOWNS,
KXGOVTSHUTDOWN and KXGOVTSHUTLENGTH. These markets have little trading early in their life,
and their prices do not reflect the historical distribution of continuing resolutions or the
congressional calendar. A forecaster that starts from CRS base rates and updates on official
calendar facts should beat the market early, while the market is still uncertain. TimeSeek
found LLM forecasters competitive only in that window.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.** Early in these markets the counterparty is mostly a liquidity
  provider quoting every strike in a fixed pattern, plus thin retail flow. On 2026-12-01
  22:39-22:41Z, every strike of KXSTOPGAPLEN-27JAN01 and KXNUMSHUTDOWNS-27DEC31 was quoted
  exactly 10c wide with 200 contracts on each side. Several strikes had never traded:
  AL14, AL30 and NUMSHUTDOWNS AL4 showed volume 0. A quoter paid to stay present is not paid
  to price the tail precisely.
  - Kalshi's DLP program rewards two-sided quotes within a maximum spread and minimum size,
    and pays for uptime. Kalshi selects contracts partly for "nascency".
- **Why the outside view helps.** The CRS reference class has a strong shape: 60% of CRs
  enacted in FY1999-FY2012 ran less than 14 days, the median was 8 days, and 2 of 14 years
  ended in full-year CRs. Retail flow in these markets tends to follow the headline story
  ("shutdown fight") rather than this distribution.
- **Why this is not "the model is smarter".** The edge applies only where (a) the price comes
  from presence-paid quoting rather than informed flow, and (b) we enter early and at a
  toss-up. TimeSeek's Claude BSS was +0.167 at Open+1 and +0.301 on toss-ups. It was negative
  past mid-life and in politics overall (-0.379). The beat is built to stay inside the
  favourable cells.

## Markets and data
- **Kalshi series:** KXSTOPGAPLEN, KXGOVTSHUTDOWN, KXGOVTSHUTLENGTH, KXNUMSHUTDOWNS, and
  KXBILLS legs on appropriations.
- **Kalshi fields:**
  - Engine frame: yes/no bid/ask and sizes, open_time, close_time, `expected_expiration_time`,
    rules excerpt, top-5 depth, vol24.
  - Required gap: `engine/adapters/kalshi.py::normalise` currently drops `open_time`,
    `mutually_exclusive` and `expected_expiration_time`. Lifecycle progress cannot be computed
    until these are carried.
- **External, keyless sources:**
  - CRS appropriations status table (the KXSTOPGAPLEN settlement source, congress.gov);
  - congress.gov bill text for CR end dates;
  - House and Senate floor schedules;
  - OMB and OPM operating status (KXNUMSHUTDOWNS settlement sources);
  - CRS RL32614 for base rates.
- **Clock:** slow (30 min). Fiscal-deadline information arrives over hours and days. Forecasts
  last 6h, so refresh at most every 6h, or on a calendar event such as a cloture vote being
  scheduled.

## Expected edge net of fees and spread, and capacity
- **Observed spreads.** Spreads in this beat are about 10c (observed above). The forecaster
  trades through the engine, so a taker trade pays half the spread plus the fee.
- **Taker fee per contract (C=100):**
  - at a 0.50 ask: ceil(0.07·100·0.5·0.5) = $1.75, or 1.75c each;
  - at a 0.30 ask: 1.47c;
  - at a 0.80 ask: ceil(0.07·100·0.8·0.2) = $1.12, or 1.12c.
- **Break-even.** To trade at the ask, the fair value must exceed the ask by at least the fee
  plus a buffer. Taking a 2c buffer, the gate on |fair - ask| is 1.75 + 2 = 3.75c at 0.50.
  - Measured from the mid with a 10c spread, the gate is 5 + 1.75 + 2 = 8.75c.
  - Worked example: fair 0.50 vs ask 0.45 gives 5c gross - 1.74c fee = 3.26c net per contract
    (C=100).
- **Maker fee.** Zero unless the series' fee settings say otherwise. The fee schedule defaults
  the maker multiplier to 0. Check the engine's `fee[2]` flag per series.
- **Expected net edge (planning assumption, not a measurement).** Assume +3c per contract on
  the trades that pass the gate. This rests on TimeSeek's toss-up BSS of +0.30 for Claude, cut
  heavily because politics is the worst category. No study measures net edge on these series.
  The kill condition tests this assumption.
- **Capacity.**
  - About 200 contracts at the touch per strike (observed).
  - Per-market worst-case cap: 0.5% of pod capital. With 6 bots × $10k, that is $300, or about
    600 contracts at a 0.50 entry.
  - The binding limit is the per-subject cap of 1.5%. All strikes of one CR are one subject.
  - Realistic volume: about 20-40 forecasts a month across the beat, and about 200-400
    contracts per forecast.

## Kill condition (pre-declared)
Kill (retire the bot from this beat) on any of these:
- (a) After 30 resolved forecasts, the bot's Brier is no better than the market mid's Brier at
  forecast time. This is the fund rule.
- (b) After 40 fills or 45 days, whichever comes first, realised edge at fill vs outcome is
  below +1c per contract net of fees, or net P&L is below 0.
- (c) More than 20% of forecasts were issued on markets with lifecycle progress above 0.5, or
  mid outside 0.25-0.75. That is a hygiene breach. Fix it, then restart the sample.

## Risks and failure modes
- **Correlated resolution.** One CR vote resolves the whole ladder, so 10 forecasts can be
  1 independent outcome. The subject cap handles this, but Brier sample counts overstate
  the evidence. Report the number of independent subjects next to the number of forecasts.
- **Rules traps.**
  - KXSTOPGAPLEN counts "no CR enacted before Jan 1" as 0 days.
  - It ignores program-specific dates.
  - It uses the earliest end date across areas.
  Misreading any of these flips the sign of a forecast.
- **Bad search in politics.** TimeSeek found search hurt politics on average. Cap the search
  budget, as in the method note.
- **Lessons repeated.** LESSONS.md does not exist in this repo yet. The closest external lesson is
  Prediction Arena: off-category bets and high trade counts without accuracy drove losses.
  This beat is deliberately narrow.

## Sources (each opened by the author; the reviewer opens them again)
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/html/2604.04220). Claude Opus 4.5 BSS: +0.167 at
  Open+1, -0.829 at Close-1; +0.301 on toss-ups; -0.379 in politics. Search helped politics
  for only 3 of 10 models.
- [Prediction Arena, arXiv 2604.07355](https://arxiv.org/pdf/2604.07355). Six models lost
  16.0-30.8% on Kalshi over 57 days. Initial accuracy drove results; research volume did not.
- [CRS RL32614, Duration of Continuing Resolutions in Recent Years](https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html).
  FY1999-FY2012 had 86 CRs, median 8 days by our count from its Table 3, 60% under 14 days,
  and full-year CRs in FY2007 and FY2011.
- [CFTC filing, Kalshi DLP Market Making Program (Oct 14, 2026)](https://www.cftc.gov/filings/orgrules/rules10142633803.pdf).
  DLPs must quote within a maximum spread at a minimum size, are rewarded for uptime, and
  Kalshi picks contracts by need (for example, nascency).
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?). Taker fee is
  0.07·C·P·(1-P). The maker multiplier defaults to 0 unless the market specifies otherwise.
- Kalshi MCP public reads, 2026-12-01:
  - KXSTOPGAPLEN-27JAN01 at 22:39:46Z: AL7 0.79/0.89, AL50 0.75/0.85, AL110 0.43/0.53,
    AL140 0.05/0.14, all 200 lots, AL14/AL30 volume 0.
  - KXNUMSHUTDOWNS-27DEC31 at 22:41:49Z: AL1 0.76/0.85, AL2 0.49/0.59, AL3 0.22/0.32,
    AL4 0.05/0.15 at 200 lots.
  - Orderbook KXSTOPGAPLEN-27JAN01-AL30: best YES bid 0.77×200, best NO bid 0.13×200.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- arXiv 2604.04220 (TimeSeek) — opened via https://arxiv.org/html/2604.04220 (abs and v1 variants are the same paper). Claude BSS +0.167 Open+1, −0.829 Close-1, +0.301 toss-ups, −0.379 politics; search helped politics for 3 of 10 models. Found.
- arXiv 2604.07355 (Prediction Arena) — opened abs and PDF. Six live models lost 16.0–30.8% over 57 days; research volume uncorrelated; initial accuracy a main driver. Found.
- https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html — opened; 86 CRs FY1999–FY2012 and full-year CRs in FY2007/FY2011 confirmed. The 60% (<14 days) and median 8 days are not stated in the report but recompute exactly from Table 3 (51/85; median 8), as the idea says.
- https://www.cftc.gov/filings/orgrules/rules10142633803.pdf — opened; Oct 14 2026; max spread, minimum size, uptime rewards, selection by nascency. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; formulas as stated. Found.
- Kalshi KXSTOPGAPLEN-27JAN01 (public get_event_odds 22:56Z) — AL7 0.79/0.89, AL50 0.75/0.85, AL110 0.43/0.53, AL140 0.05/0.14, 200 lots, AL14/AL30 volume 0 — all match. KXNUMSHUTDOWNS-27DEC31-AL2 0.49/0.59 × 200 matches.
- fee arithmetic: correct (1.75c at 0.50, 1.47c at 0.30, 1.12c at 0.80; worked example 5 − 1.74 = 3.26c).
