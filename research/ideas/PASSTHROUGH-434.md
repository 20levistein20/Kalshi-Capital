---
id: PASSTHROUGH-434
title: Rule-pinned structure on the AAA/diesel/CPI-gasoline books (pinned path rungs, same-print locks, KXDIESELD identity, CPI vs AAA monthly average) - REJECTED, measured null - pinned rungs have no offers, same-print crossings existed in Aug-Oct candle history and are 0 in 1,626 pair-hours of Nov-Dec, CPI gasoline settles on the SEASONALLY ADJUSTED series so the AAA monthly average is not a deterministic map
family: passthrough
desk: P4
mandate: P4
author: Researcher subagent for the Head of Research (structure-not-forecast brief), 2026-12-30
status: rejected
claimed_by: null
created: 2026-12-30
---

## Hypothesis
Some fuel contract is rule-pinned to another that is already partly or wholly known: (a) a "at any time from ... through ..." path rung (KXAAAGASMAXM / MINM) that a settled daily AAA print has already decided, but which the venue keeps open for hours; (b) two terminal ladders on the same daily print (KXAAAGASD / W / M, KXDIESELD / W / MON) quoted by different pools, so that ask(A YES) + ask(B NO) < 1 net of both taker fees; (c) KXUSGASCPI (CPI gasoline for the month, released about 10 days after month end), whose month is entirely inside the AAA daily prints the fund already holds. If any held, a taker would earn a deterministic, non-forecast edge. **Result: none is tradeable on what the ledger shows.**

## Mechanism (why the edge would exist, and why it does not)
Counterparty that would pay: the quoter of the stale or thinner sister book. Measured: that quoter existed in the first months of each ladder (Aug-Oct) and is gone since November; a pinned rung's sellers withdraw the moment the print is out; the CPI ladder is quoted by people who know more than the AAA average (below).

## Markets and data
- Series: KXAAAGASD/W/M, KXAAAGASMAXM/MINM/MAX/MIN, KXDIESELD/W/MON/YE/MINY/MAXY, KXUSGASCPI. Rules read from `data/meta/rules.json` and the connector's `get_market` (public read, fetched 2026-12-31 00:21Z): KXDIESELD rules_primary "If the Diesel Price on December 31, 2026 is above $4.880" (no source, rules_secondary empty, expected expiration 2027-01-07 08:30Z); KXAAAGASMINM "lower than $3.30 at any time from December 1, 2026 through December 31, 2026, inclusive"; KXUSGASCPI rules_secondary "uses FRED series CUSR0000SETB01 ... Gasoline (All Types) in U.S. City Average, ... published monthly and is **seasonally adjusted**".
- Data: `engine.panel` (`prints`, `history_markets`, `history_frames`, `outcomes`, recorded `frames`). **First close day used: 2026-08-06** (first print date in the lock run; history candle frames from 2026-08-02 17:00Z), last 2026-12-30 23:55Z. The history fill was still in progress (`stats.history.todo` 24,479 on 12-30), so the months before August are not in these runs. Candle quotes are the CLOSING best bid/ask of each hour, sizes unknown (0), so nothing here is a fill.
- Honesty on the hold-out: the exploratory run read BOTH sides of 2026-08-22 (print dates before it: 4, 168 pair-hours). It claims no edge, so no pre-declared cell was needed for the null; the forward cells below are declared before any later data.
- Scripts and outputs (all `python3 -I`, read-only, from the repo root), `research/notes/code/`:
  `passthrough434_pin_census.py`, `passthrough434_pinned_window.py`, `passthrough434_same_print_locks.py` (27 s), `passthrough434_print_identity.py`, `passthrough434_cpi_map.py`, `passthrough434_cpi_window.py`, `passthrough434_cpi_ladder.py`, each with its `.out.txt`.

## Measured results (every number is in the `.out.txt` beside its script)

**1. Pinned path rungs: no offer to take.** 86 settled MAXM/MINM/MAX/MIN rungs in the ledger and history; 27 were decided YES by a settled daily KXAAAGASD print before the venue closed them (Sep 9 to Dec 19). The venue closed them a median 3.8 h after the print's settle time (range -7.3 to +33.5 h; the daily print is filed at about 11:00-12:15Z). In the 52 hourly frames of 19 of those rungs that fall inside that window the YES ask was **absent in all 52** and the bid was 0.97-0.99. A pinned YES is not for sale. (`passthrough434_pinned_window.out.txt`.)

**2. Same-print identical-strike locks (buy YES_A at ask + NO_B at 1 - bid_B, pays at least 1, both taker fees ceil-rounded at 100 lots).** Gas D/W/M: 2,741 pair-hours, 24 print dates, 260 gross crossings, 170 net-positive on 13 print dates, best +17.97c. Diesel D/W/MON: 3,872 pair-hours, 24 print dates, 109 net-positive on 11 print dates, best +22.76c (KXDIESELW vs KXDIESELMON 08-31, 08-28 19:00Z). **They decay to nothing:** Aug-Oct 2,930 pair-hours / 28 print dates, 245 net-positive on 23 print dates; **Nov-Dec 1,626 pair-hours / 20 print dates, 0 net-positive**, by month and pair the last crossing is October (best +1.5c gas D/W, +4.0c diesel D/W). Recorded frames (12-19 on) agree: 0. The only Dec crossings are KXDIESELMON vs KXDIESELYE (34 pair-hours, one print date, best +0.4c; MON and YE name different sources and the identity is unproven until the 12-31 prints). These are hourly candle closes with unknown size, so even the Aug-Oct crossings are not shown to be executable. Path dominance MAXM YES + terminal NO: 35 net-positive pair-hours on ONE print date (09-30, the 4.60 rung, 1c-tick tail), nothing since.

**3. What KXDIESELD settles on.** Same value as KXDIESELW and KXDIESELMON on every shared date: D/W 21 dates, D/MON 4, W/MON 2, **0 differing prints**; settle times within -20 to +27 min of each other. Gas D vs W: 40 shared dates, **1 differing print** (2026-07-13: 3.872 vs 3.876, 0.4c, settle times up to 133 min apart); D/M 9 dates, 0 differ. The source is not named in the diesel rules; it is the same number as the weekly and month-end ladders, daily, with 4 decimals on 139 of 150 prints (KXAAAGASD: 139 of 280). KXDIESELYE has no settled event yet, so MON = YE is not shown. (`passthrough434_print_identity.out.txt`.) The `expected_expiration` of 2027-01-07 is a placeholder; D events settle the same morning.

**4. KXUSGASCPI against the AAA monthly average.** The contract settles on the SEASONALLY ADJUSTED series (Kalshi rules_secondary above). 9 settled prints (Mar-Nov 2026). AAA daily-average month-on-month log change vs CPI change, 7 clean months (May-Nov): correlation 0.976, rmse of CPI minus AAA 1.82% (about 6 index points; strike spacing is 2), the miss grows through the autumn (diff -2.1, +0.1, -0.4, +0.8, +2.4, +1.5, +3.1%), consistent with a seasonal factor (inference, not verified: I could not open BLS or FRED, WebFetch refused both). Window shift: 0 and -2 days fit best of 21 shifts (descriptive, 7 points). The ladder knows more than this map: median interval from the bid and ask curves 5 days before the release vs the print vs the AAA map (CPI_prev x AAA avg ratio): Aug 330.7-331.5 / 332.2 / 333.4; Oct 376.7-379.0 / 376.6 / 367.5; Nov 382.1-382.3 / 380.5 / 374.7; Dec 350.7-351.1 / 347.8 / 337.2 (Sep: one quoted rung, no centre). Ladder error 0.2 to 3.3 points, map error 1.2 to 10.6. For the live December contract (KXUSGASCPI-27JAN13, release 2027-01-13) the AAA map gives 309 (AAA Dec average 3.4059 through 12-30, -11.7% on November's 3.8258) while the ladder's median is about 326 (rungs: T322 0.96/0.99, T324 0.73/0.94, T326 0.43/0.61, T328 0.18/0.21, T330 0.04/0.06); the 5-point-plus gap is the same sign and size as the last three months' seasonal-looking misses, where the ladder was right. No edge, and one release a month means 12 observations a year: the structure cannot be tested faster than the calendar.

## Expected edge net of fees and spread, and capacity
Nil. Same-print lock in the one regime where it existed: 1-4c gross at mid-priced legs is 0.8-2.4c net after ceil(0.07*C*P*(1-P)) on both legs, 22.8c best case on one print date, unknown size; since 11-01 the expectation is 0 on 1,626 pair-hours. Pinned rungs and CPI: no executable price / no edge.

## Kill condition (pre-declared)
The idea is already rejected. It re-opens only if, on RECORDED frames (displayed size at both quotes at least 20 lots), a same-print identical-strike lock (D/W/M or D/W/MON) nets above 0 after both fees on at least **3 distinct print dates between now and 2027-02-28**; otherwise it stays rejected and no desk should rebuild cells 1-3. Forward scores to log, not to trade: (a) KXDIESELMON-26DEC31 vs KXDIESELYE-26DEC31 settle on the same print (differing print kills the identity and the 12-22 MON/YE "lock" reading); (b) the December CPI gasoline print on 2027-01-13: ladder median about 326 vs AAA map 309, one observation, scores the "ladder knows the seasonal factor" reading (a print under 316 or over 336 would be a surprise to the ladder).

## Risks and failure modes
- Candle quotes are hourly closes with no size, and the two markets' quotes need not be simultaneous within the hour: the Aug-Oct crossings may be partly staleness, which makes the null stronger, not weaker.
- Only 3 month-ends in the history (Sep, Oct, Nov) plus December: pinned-rung and path-dominance cells have a handful of events; absence of offers is a pattern, not a rate.
- 7 months for the CPI map: the seasonal-factor explanation is an inference.
- Repeats LESSONS' "crosses show up between series with different quoters": true early in a ladder's life, and the quoters converged.

## Do not rebuild
- Same-print cross-ladder locks on gas D/W/M and diesel D/W/MON (hourly history Aug-Dec plus recorded frames): decayed to zero by November.
- Buying pinned path rungs after the print (no offers); the AAA monthly average as a CPI-gasoline level model (settles SA; ladder beats it).
- A differing print is possible (gas 07-13, 1 in 40): the pairs are not riskless to the last 0.4c, which is an extra reason a 1c lock was never worth it.

## Sources (each opened by the author)
- Kalshi connector `get_market` KXDIESELD-26DEC31-T4.880, KXUSGASCPI-27JAN13-T326, KXAAAGASMINM-26DEC31-3.30 (fetched 2026-12-31 00:21Z): rules_primary / rules_secondary quoted above (CPI is FRED CUSR0000SETB01, seasonally adjusted; diesel D names no source; MINM window Dec 1 to Dec 31 inclusive).
- `data/meta/rules.json` (repo ledger): rule texts of KXAAAGASMAX/MIN/MAXM/MINM, KXDIESELMAXY/MINY/YE/MON, KXAAAGASD/W/M.
- Not opened (blocked: WebFetch refused the permission request, not retried): gasprices.aaa.com, fred.stlouisfed.org/series/CUSR0000SETB01. Nothing here relies on them.

## Review (source check, 2026-12-31, Head of Research)
VERIFIED WITH CORRECTIONS. I opened `data/meta/rules.json` myself: the KXAAAGASMAXM rule text ("maximum price ... greater than $X at any time from December 1 through December 31") matches what the file quotes. I did NOT re-open the Kalshi connector reads (KXDIESELD, KXUSGASCPI, KXAAAGASMINM) nor the FRED seasonal-adjustment claim; the author says WebFetch refused AAA and FRED, so the CPI seasonal-adjustment explanation is an inference and stays one. Numbers are reproducible from `research/notes/code/passthrough434_*.py`; the exploratory run touched 4 hold-out print dates (the file says so). Status rejected stands; nothing seated.
