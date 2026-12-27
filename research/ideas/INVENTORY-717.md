---
id: INVENTORY-717
title: Monthly power ladders (KXERCOTHOUM/NORTHM/WESTM, PJM monthly hubs) settle on a month average that is 77-90% published by the last week - a rung the month-to-date already decides should be quoted at 0 or 1; blocked today by a data gap (no recorded month-to-date), one Engineering request and a pre-registered January test; no edge claimed
family: inventory
desk: P7
mandate: P7 (power prices)
author: Quant P7 (bell E, 2026-12-27)
status: open
claimed_by: null
created: 2026-12-27
---

## Hypothesis
A monthly all-hours real-time average is a partial sum. At day d of N, the final is f*MTD + (1-f)*R with f = d/N known
and only R (the mean of the remaining days) unknown, so its distribution narrows with the square root of the share left.
If the Kalshi ladder for a hub is priced from a month-ago view rather than from the realised MTD, rungs that the MTD
nearly decides are mispriced. Stated as a question, not a result: nobody in this fund has measured the MTD, so nobody
knows whether the rungs are right.

## Mechanism (who is on the other side and why)
Thin books ($386 to $3,089 volume a rung on the December Houston ladder) quoted by a few makers who update on
forward power prices, not on a running sum they would have to rebuild from ERCOT's 15-minute files. The slow side is
the quoter's MTD bookkeeping; a taker who has the sum has the information. Counter-argument I take seriously: the people
who list these contracts may well run the sum, in which case the rungs are right and the edge is zero. Only a count of
decided rungs against their quotes can say.

## Markets and data
- Kalshi: KXERCOTHOUM, KXERCOTNORTHM, KXERCOTWESTM (rules: ERCOT NP6-905-CD 15-minute RT SPP, all hours),
  KXERCOTHOUW/NORTHW/WESTW weekly, KXPJMWESTM/DOMM/AEPDAYM and KXMISOINDM monthly.
- External: the ERCOT page `real_time_spp` (public, keyless, current day only: 2 intervals at 00:32 on 12-27, HB_HOUSTON
  10.70 / 10.41). The fund records none of it. See `ops/requests/P7-power-mtd-capture.md`.
- Clock: slow tick; a day a rung becomes decided is a once-a-day event.

## Measured today (12-27)
- Recorded Dec Houston ladder (81 to 267 frames per rung): T20 yes 0.96/0.99, T30 0.03/0.09, T35 0.02/0.07, T40 0.01/0.04.
- Fee wall on a decided rung: taker fee ceil(0.07*C*p*(1-p)); at p 0.96 it is 0.27c a contract at 100 lots (27c on the order; a 1-lot order
  rounds up to 1c, so size matters), against a payoff of 4c if the rung is truly 1.00. That is the only scale of edge
  a decided-rung trade has, and it is capped by the ask, so the trade is carry: 1c to 4c a contract at 96-99c.
- I could NOT rebuild the Dec MTD (sources above), so I cannot say whether T20 at 0.96/0.99 is decided. Nothing here is
  a finding about the market.

## Expected edge net of fees and spread, and capacity
Unknown until MTD is recorded. Upper bound on a decided rung: (1 - ask) minus fee, about 0.7c to 3.7c a contract; the
real-time distribution has spikes (a 2021 style event can move one hub's monthly mean by tens of dollars), so "decided"
must be defined with a worst-case R drawn from the hub's own history, not a normal. Capacity: tiny (vol24 1 to 100 lots
a rung). This is a carry bot's information seat, not a desk-maker.

## Pre-registered test (written before any January data)
1. Engineering lands the capture (request above). Until it does, no bot, no seat.
2. For each monthly power event, from day 22 on, once a day at the first tick after 14:00Z, compute MTD, f, and the
   worst case of the remaining days R_lo/R_hi = the hub's 5th and 95th percentile daily mean over the previous 12 months
   (to be fetched by the quant; it is NOT in the ledger today). A rung K is DECIDED YES if f*MTD + (1-f)*R_lo > K, DECIDED
   NO if f*MTD + (1-f)*R_hi < K.
3. Score: for every decided rung, the quote at that tick against 1.00 / 0.00 and, at settlement, hit rate. Count events,
   not rungs (rungs of one hub-month are one bet). Report n_events, how many decided rungs were quoted at 0.90 or worse
   for the decided side, and the net of fee at the touch.
4. Seat only if >= 5 independent hub-months show at least 3c of net carry on decided rungs with 0 misses, and a miss is
   defined as the decided side losing. One miss kills it.

## Kill condition (pre-declared)
Kill the idea if, by the January and February months combined (six hub-months), fewer than 3 decided rungs are quoted
2c or more away from certainty, or if any decided rung fails to settle as decided.

## Risks and failure modes
- Capture is unavailable from the engine's network (ERCOT may refuse non-browser clients): then the idea is dead and the
  request file says why. Check that first.
- The ERCOT page includes Real-Time Reliability Deployment Price Adders in its SPPs; NP6-905-CD is the settlement series,
  and the page value may differ from the settled one by the adders or by true-up. Compare on the first full day before
  trusting the sum. A decided threshold must carry a margin for this.
- LESSONS: "a booked edge several times the usual is a data error" applies; a rung quoted 0.60 that I call decided is a
  bug in my MTD until proven otherwise.
- Winner's-curse: four prior notes on this desk looked at about 12 series and reached this one; it is a lead only because it
  has a mechanism, not because anything was measured.

## Sources (each opened by the author on 2026-12-27)
- [ERCOT Real-Time SPP display](https://www.ercot.com/content/cdr/html/real_time_spp) - public, current operating day only; HB_HOUSTON 10.70 and 10.41 for the first two intervals of 12-27, last updated 00:32.
- [Vistra ERCOT weekly update](https://commercial.vistracorp.com/market-reports/ercot-weekly-market-update/) - last update ending 12-14; real-time monthly average section has no values; Cal 2027 near $39.
- Recorded Kalshi quotes, `engine.panel.frames`, KXERCOTHOUM-01DEC26 rungs T20/T30/T35/T40 (81, 267, 166, 5 frames).
- Prior notes that stopped at this gap: `research/notes/inventory-refutilm-gap-2026-12-25.md` (line 59), `research/ideas/STORAGE-317.md`.
