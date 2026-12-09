---
id: MACRO-004
title: Weekly AAA gas ladder (KXAAAGASW) - final-24h trading once the prior day's AAA print leaves one daily change to forecast
family: macro
mandate: P5
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
KXAAAGASW-<date> settles on AAA's U.S. average regular price on a Monday. The market closes at
23:59 ET Sunday (e.g. KXAAAGASW-26DEC07 closes 2026-12-07T04:59Z). By Sunday evening the
Sunday AAA print is public, and the only remaining uncertainty is one day's change in a
national average that moves slowly. On strikes 2c apart, contracts whose strike is several
cents from the Sunday print should trade near 1c or 99c. Weekend quotes that are still set
from earlier in the week can be lifted for a near-certain few cents.

## Mechanism (why the edge exists and who is on the other side)
This is an information-timing edge. Resting orders were placed when the outcome was days away,
and their owners (weekday makers, retail limit orders) do not re-quote over the weekend.
The counterparty is a stale order that has not absorbed the latest daily print. No
forecasting skill is claimed. The fair value comes from the published daily series plus an
empirical one-day-change distribution.

Context from 2026-12-01: AAA national average $3.4889 ("price as of 12/1/26"). EIA weekly
retail regular: 3.995 (11/09), 3.805 (11/16), 3.642 (11/23), 3.505 (11/30), weekly falls of 19.0,
16.3 and 13.7c. KXAAAGASW-26DEC07 quotes: >3.48 77/78c, >3.50 46/47c, >3.52 28/29c,
>3.54 12/14c, >3.56 5/6c. The market median is about 3.50 six days out. This idea does not take
a view mid-week. In the current fast-falling market a one-day change can exceed 2c (the recent
pace is about 2c/day), which is why the threshold below is empirical rather than fixed.

## Markets and data
- Kalshi: KXAAAGASW-<YYMONDD>-<x.xxxx> ("strictly greater than $x on <date> according to AAA";
  mutually_exclusive=false). Related ladders: KXAAAGASM (month-end), KXAAAGASMAXM and
  KXAAAGASMINM (monthly max and min), KXAAAGASMAX (yearly max).
- External: the AAA daily national average, recorded once a day into ctx.ext so the fund
  builds its own one-day-change history; EIA weekly retail regular (keyless HTML/XLS) as a
  cross-check; EIA daily spot gasoline (Today in Energy prices page) as a drift
  conditioner.
- Clock: slow (30 min) generally. Fast (2 min) in the final 18 hours before close (Sunday 06:00
  to 23:59 ET), when stale quotes get hit.

## Expected edge net of fees and spread, and capacity
Fair value: P(YES) = P(S_sun + d > K), where d is drawn from the empirical distribution of AAA
one-day changes. That distribution is conditioned on the sign and size of the trailing 7-day
change and estimated from the fund's own recorded AAA series. Until 60 days of history exist,
use the conservative bound |d| <= max(3c, 1.5 x the largest one-day change in the last 14
recorded days), and treat strikes inside that band as untradeable.

Trade only strikes outside the band. Take the stale side if (fair - price - fee) >= 2c, or post a
post-only quote 1c inside if the book is two-sided.

Fees: KXAAAGASW is not on the schedule's maker-fee list (KXAAAGASM is), so making is expected to
be free and taking pays 0.07. Worked example: buy YES at 0.95 for C=100, fee
ceil(0.07*100*0.95*0.05) = ceil(0.3325) = $0.34, or 0.34c/contract.
- If true P = 0.99: edge = 99 - 95 - 0.34 = +3.66c.
- If true P = 0.97: +1.66c.
- If true P = 0.95: -0.34c, which is why the 2c hurdle exists.

Capacity: displayed depth on the snapshot ladder was hundreds to thousands of contracts per
level. The binding limit is risk. YES at 95c has a worst case of 95c, so <= 52 contracts per
market and about 157 contracts per weekly subject ($150). Expect about $1.5-$5 per weekly
event if stale quotes appear. That adds up to perhaps $8-$20/month per $10k bot, and is unproven.

## Kill condition (pre-declared)
- Kill if after 8 weekly events, or 150 filled contracts if sooner (no later than
  2027-02-15), realised edge at fill vs settlement is below +1.5c/contract.
- Kill immediately if any traded strike settles against us when it was more than 3c from the
  Sunday print. That would mean the one-day-change model is broken, for example because AAA
  revised its method or the source timing differs from assumption.
- Kill if the AAA daily feed is unavailable to the engine on 3 of any 8 Sundays. The idea cannot
  run without it.

## Risks and failure modes
- Source and terms: the AAA site (gasprices.aaa.com) offers no API. The value is in the HTML
  (the /news page shows "Today's AAA National Average $X, price as of <date>"). A fetch of the
  AAA homepage was refused in this research session, and no terms of use were found on the
  /news page. Get a compliance sign-off before the engine scrapes it. EIA weekly is the
  compliant fallback, but it is a different number and cannot settle this market.
- Timing assumption: AAA publish time on Sunday is not documented in what I could open. Record
  the first time each new value appears before relying on "Sunday print known by evening".
- Fast markets: one-day moves of 2c+ have been plausible in Nov 2026. The empirical band handles
  this, and a hard-coded 2c would not.
- KA-014 guard: the fair value expires at the next AAA print (24h). No adding to a strike after
  its price moves against us, unless a new AAA print refreshes fair and the strike is still
  outside the band. Per-subject cap is $150.

## Sources (each opened by the author; the reviewer opens them again)
- [AAA Gas Prices - news page](https://gasprices.aaa.com/news) - "Today's AAA National Average $3.4889", price as of 12/1/26; no API, no terms on page; "All Rights Reserved" footer.
- [EIA weekly U.S. retail gasoline prices](https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm?os=__) - regular: 3.995 (11/09), 3.805 (11/16), 3.642 (11/23), 3.505 (11/30); next release 12/8/2026; XLS at /dnav/pet/xls/PET_PRI_GND_DCUS_NUS_W.xls.
- [EIA Today in Energy - daily prices](https://www.eia.gov/TODAYinENERGY/prices.php) - daily wholesale spot gasoline (NY Harbor, Gulf Coast, LA) and crude, updated weekdays 7:30-8:30 a.m.; the copy I saw was dated 10/23/26, so check freshness.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - KXAAAGASM is on the maker-fee list; KXAAAGASW is not.
- Kalshi public API via MCP get_event_odds KXAAAGASW-26DEC07, 2026-12-01 22:37Z - quotes, sizes, close 04:59Z Dec 7, expected expiration 15:00Z Dec 7, settlement source AAA.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://gasprices.aaa.com/news — opened; $3.4889 "Price as of 12/1/26"; no API or terms; "All Rights Reserved" footer. Found.
- https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm?os=__ (and the base URL) — opened, but the copies served showed data only through 10/19/26 (release 10/20). The Nov values (3.995/3.805/3.642/3.505) and the 12/8 next release could NOT be confirmed. The weekly-fall arithmetic is internally consistent.
- https://www.eia.gov/TODAYinENERGY/prices.php — opened; daily spot gasoline and crude, weekdays 7:30–8:30 a.m.; copy dated Oct 23 close, matching the author's freshness warning.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXAAAGASM listed, KXAAAGASW not. Found.
- Kalshi KXAAAGASW-26DEC07 (public get_event_odds) — DIRECNET, not mutually exclusive; "strictly greater than"; source AAA; close 04:59Z Dec 7; expected expiration 15:00Z. Found. Mid-ladder quotes not re-pulled.
- fee arithmetic: correct (0.95, C=100 → $0.34; edges +3.66/+1.66/−0.34c; ≤52 and ~157 contracts).
