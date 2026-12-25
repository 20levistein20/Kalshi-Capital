---
id: OVERREACT-319
title: KXNATGAS15M (hourly "up in the next 15 mins" binary on Pyth NATGAS) - the "feed goes flat on holidays so ties pay YES" structure is NOT supported, and the series has no recorded quotes; parked, measurement only
family: overreact
desk: P3
mandate: P3
author: "PM P3 (Teodor Halvorsen, bell F)"
status: parked
claimed_by: null
created: 2026-12-25
---

## Hypothesis
KXNATGAS15M resolves YES if the Pyth NATGAS 1-minute close at the top of the hour is AT LEAST the close 15 minutes earlier, and "if no data is published ... the most recently available published data will be used". If the feed went flat (weekend, holiday, closed session) both closes would be equal and YES would pay by the tie rule, which a taker could buy below 100c. Structural, no forecast needed, and one settlement per hour would give the desk the sample size the ladders cannot (4 independent days so far).

## What I measured (connector `get_market`, public read, 2026-12-25 07:58-07:59Z; 9 calls, 7 returned)
- The tie structure is NOT visible. The four overnight Christmas windows that exist (12-25 00:00, 01:00, 02:00, 03:00 EST) carry four different targets, 3.08572 / 3.08841 / 3.08264 / 3.09229: Pyth NATGAS kept printing through the holiday night. Three finalized YES (last trade 0.99 each), which is what a feed that moves randomly does a good half of the time; n = 3 says nothing about ties.
- 12-21 12:00 EST (a Sunday, venue closed) finalized NO (target 3.15160, last 0.01); 12-22 12:00 EST finalized YES (target 3.18840). A flat feed would have paid YES on the Sunday. It did not.
- Listing: only on-the-hour windows exist (00:00, 01:00, 02:00, 03:00 returned; 02:15, 02:30, 02:45 are 404), so 24 events a day, not 96. 12-20 12:00 EST is 404 (series not yet listed that day).
- At 07:58Z, 2 minutes before the 03:00 EST close, the live book was YES 95/97, NO 3/5, last 0.94: the last minutes are already priced to the outcome. Any edge has to be earlier in the window, and the connector returns no history.

## Why no bot
(1) Nothing is recorded: KXNATGAS15M is not in `config/fund.json` `series_by_pod`, `data/snaps` has no frame of it and `settled.json` has 0 rows, so no quote-vs-outcome test is possible, and `scripts/calibration.py` cannot see it. (2) The recorder is at its budget (config `recorder._raise_doc`: 160-180 targets, ~95-110 s of the 120 s fast step; P8's ladder-slot request is waiting on that), and a useful record needs quotes inside the last 15 minutes of each hour, not one 30-minute slow frame. (3) A model needs a live Pyth NATGAS minute price; the desk has only the ladder fit (30-minute cadence) and the HH perp (a different series, HHGAS1M, and closed on the weekend). Without it the bot would be guessing the sign of a 15-minute move, which is a coin before fees (taker fee at p = 0.5 is 1.75c a contract).

## Kill condition (pre-declared)
Stays parked. Reopen only if Engineering has recorder room AND a live Pyth NATGAS minute price is available to strategies; then record 10 independent days (240 windows) of quotes at 15, 10, 5 and 2 minutes to the close and score quote vs outcome with `scripts/calibration.py` clustering by event. Reject if no cell clears the fee at t > 3.34 (the fund's Bonferroni line). The tie structure itself is rejected on the evidence above unless a window with an IDENTICAL target to the previous hour (a genuinely flat feed) is ever found.

## Risks and failure modes
Seven windows; one holiday week; connector snapshots are not quotes in time. Ledger cannot confirm or deny anything here, so every statement is a read of the connector, not of the ledger.

## Sources
- Kalshi connector `get_market` on KXNATGAS15M-26DEC250300-00, -250200-00, -250100-00, -250000-00, -211200-00, -221200-00 (fetched 2026-12-25 07:58-07:59Z); `config/fund.json` series_by_pod P3 and recorder._doc; research/calibration/latest.md.
