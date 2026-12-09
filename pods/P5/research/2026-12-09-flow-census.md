# P5 flow census: where macro taker flow reaches passive quotes

*2026-12-09, P5 researcher (Opus), for PM Celeste Navarro. Read-only on `data/`. Scripts in the session scratchpad (not
committed): `census/load.py`, `census.py`, `deep.py`, `maker.py`, `event_rate.py`, `markout.py`. Every figure below comes from
those scripts run on the snapshots named here. Figures marked "est." are model estimates, not observations.*

## 1. Method
- **Data.** Markets with `cat == "economics"`, plus gas, diesel and natgas: 205–237 per snap, 57 series.
  - 12-02 00:09–04:45Z: 10 snaps, 4.6 h.
  - 12-09 01:36–15:53Z: 29 snaps, 14.3 h.
  - A window is two consecutive same-day snaps no more than 45 min apart: 37 windows, 8,784 market-windows.
  - The snapshot list is filtered, so thin markets can be missing; KXJOBREVISIONS is absent on 12-09.
  - **No CPI, jobs, claims or FOMC print falls inside any window.**
- **Flow.** Δ`vol` per market per window. None was negative. Also the Δvol over the 165 h from 12-02 04:45 to 12-09 01:36.
- **Side (coarse).** A window counts as bid-side if `last`(t1) ≤ `yb`(t0) (a YES seller took), ask-side if `last` ≥
  `ya`(t0), and otherwise inside. Only the final print is seen, and all of the window's volume is credited to that side.
- **Maker model (est., an upper bound).**
  - 0.5 × Δvol is available to a 25-lot quote, as in the engine.
  - *Join-touch* fills if that exceeds the displayed touch size.
  - *1c-inside* fills if the spread was at least 2c and the prints reached that side.
  - Only prints at 6–94c count.
- **Markout.** For a touch-reaching window, the maker's P&L against the mid 60 min later: (mid − yb) or (ya − mid). Both dates
  are pooled. A value near +0.5c means the spread was kept; a negative value means the takers were informed.
- **Tapes.** `data/episodes` hold real prints with the taker side. Each covers only a 3–16 min slice per step, on a few macro
  markets. On 12-09, Fed-decision prints had a median of 468 lots and 85% were YES-taker.

## 2. Per-series census (12-09, 14.3 h; markout pooled over both dates)
| series | open | total c/h | med c/h per mkt | mkts with any Δvol | med spread c | med touch bid/ask | vol at 6–94c | where volume traded (h to close) | maker markout +60m |
|---|---|---|---|---|---|---|---|---|---|
| KXFEDDECISION | 41 | 607,475 | 18.9 | 83% | 2 | 80 / 135 | **1%** | 6–24h 60%, <6h 38% | +0.32c |
| KXFED | 13 | 5,150 | 0.0 | 42% | 29 | 50 / 13 | 0% | 6–24h 69%, <6h 31% | +4.6c (n 10) |
| KXFEDCOMBO | 5 | 1,990 | 395.7 | 100% | 4 | 0 / 1,275 | 61% | 6–24h 60%, <6h 40% | +1.13c |
| KXCPI | 29 | 1,503 | 0.0 | 48% | 1 | 525 / 751 | 60% | 1–3d 37%, >35d 34%, 6–24h 25% | +0.43c |
| KXCPIYOY | 26 | 1,427 | 0.0 | 41% | 1 | 1,537 / 1,205 | 81% | 1–3d 57%, 6–24h 40% | +0.52c |
| KXCPICORE | 11 | 515 | 3.7 | 64% | 5 | 805 / 78 | 50% | 6–24h 37%, 1–3d 37%, >35d 26% | +0.06c |
| KXCPICOREYOY | 8 | 463 | 58.8 | 56% | 1 | 1,029 / 446 | 82% | 1–3d 72%, >35d 26% | +0.32c |
| KXCPICOMBO | 16 | 8 | 0.0 | 12% | 6 | 0 / 1,200 | 96% | 1–3d 96% | n<5 |
| KXAAAGASW | 13 | 5,853 | 115.7 | 71% | 1 | 4,306 / 2,000 | 71% | 3–7d 100% | **−2.29c** |
| KXAAAGASM | 11 | 610 | 0.0 | 42% | 1 | 4,347 / 2,650 | 96% | 14–35d 100% | +0.21c |
| KXJOBLESSCLAIMS | 9 | 26 | 0.4 | 64% | 4 | 50 / 51 | 95% | 1–3d 87% | +0.42c |
| KXGDP | 8 | 13 | 0.0 | 38% | 2 | 105 / 368 | 100% | >35d 100% | n<5 |
| KXPAYROLLS / KXU3 | 4 / 4 | 0.5 / 0 | 0 | 17% / 0% | 6 / 6 | — | — | 14–35d | — |
| *12-02 (1–3 d before the Dec 4 jobs print):* KXU3 / KXPAYROLLS | 7 / 19 | 563 / 191 | 60 / 6 | 71% / 58% | 1 / 2 | 246/575 · 114/331 | — | 1–3d 100% | +0.87c / +0.55c |
| *adjacent:* KXAAAGASD | 9 | 25,327 | 2,885 | 95% | 2 | 878 / 13 | 58% | <24h | **−4.41c** |
| *adjacent:* KXFOMCDISSENTCOUNT / KXFEDDISSENT | 1 / 2 | 521 / 204 | — | 100% | 1 / 5 | 23/2,038 · 2/10 | 100% / 57% | <24h | +0.62c / +1.50c |

**Week-long Δvol** (165 h, contracts/day): KXFEDDECISION 4.0M, KXFED 111k, KXCPIYOY 63k, KXCPI 45k, KXAAAGASM 34k,
KXCPICOREYOY 18k, KXCPICORE 17k, KXFEDCOMBO 8k, KXGDP 430, KXPAYROLLS 23 (only the 2 markets that survived the week).

**99% of Fed-decision volume trades at ≤5c or ≥95c** on the meeting about to resolve (Dec: 600k c/h, touch queues in the
millions). Mid-price flow exists in the next Fed meetings (27JAN 112k/day, 74% at 16–84c), the front-month CPI ladders in
their last 1–3 days, the gas ladders, and FOMC-day combos and dissent markets.

Gas is the one place where makers are clearly picked off. Weekly gas markouts are negative in every hour bucket (−1.4c to
−3.4c), and gas daily is −4.4c.

## 3. P5 bots: can census prints reach their resting price?
- **P5-01 / P5-08 (CPI combo YES bids 0101B@11–12c, 0103E@36c): no.** KXCPICOMBO printed in 2 of 370 market-windows: 110
  lots inside on 0103E, and 4 lots at 1c on 0104A. 0101B printed 0 in 28 windows.
- **P5-02 (Fed basket taker): not a flow question.** It takes displayed asks. KXFED-26DEC flow is entirely at the extremes,
  and the Dec markets close at 18:55–18:59Z, before the statement. The next meeting enters its 14-day window on Jan 13.
- **P5-03 (gas weekly final-hours taker): not a flow question.** It is a taker in Dec 13–14. The census warns that weekly gas
  flow is informed (markout −2.3c), so its 2c taker edge must beat informed counterparties.
- **P5-04: no orders** (max_days 14). Moot.
- **P5-05 (claims YES 175000@95c q 50, 180000@87c q 75): no.** All claims flow (26 c/h) is at 16–84c, on the 190k–205k
  strikes. 175000 printed once: 3 lots at 99c on the ask side, the wrong side for its bid. 180000 printed 0.
- **P5-06 (ladder band maker): cannot post.** Its ladders have 1c spreads (KXCPI-26NOV, KXFED-26DEC), so there is no room
  strictly inside the touch, and KXAAAGASM is beyond 14 days.
- **P5-07 (NO bids on Dec CPI): no for T0.2/T0.3, unproven for T3.1.** On 12-09, T0.2 printed 20 lots YES at 6c (the right
  side) against a queue of 1,107. 0.5 × 20 = 10 lots, nowhere near the queue. T0.3 printed 26 lots at 4c against a queue of
  2,420. T3.1 (queue 2) printed 0 in 22 windows. 87% of KXCPI-26DEC volume was YES selling, the opposite side.

## 4. Shortlist: where a fair-anchored post-only maker would actually fill
Fill windows/day are model upper bounds (est.): ≤25 lots each, a quote always at the side that traded. A fair-anchored quote
spends only part of its life at the touch, so realised fills are a fraction of these.

1. **Front-month CPI ladders, T−3d to close** (KXCPIYOY / KXCPI / KXCPICOREYOY / KXCPICORE-26NOV).
   - Flow: 33k / 22k / 8k / 8k contracts/day observed. Join-touch about 3–10 windows/day per ladder, with markouts of
     +0.3 to +0.5c.
   - Fair: a ladder fit plus the loose MoM↔YoY identity (MACRO-005).
   - Risk: nowcast updates and leaks before the print. The ladders close before the 13:30Z print, so a post-print sweep cannot
     hit them.
   - Catch: 1c spreads and touch queues of 400–1,500 lots. KXCPI and KXCPIYOY charge maker fees; the core series are
     maker-free.
2. **FOMC-eve combos and dissent** (KXFEDCOMBO, KXFOMCDISSENTCOUNT, KXFEDDISSENT).
   - Flow: 1–5c spreads, all three maker-free, markouts of +1.1 to +1.5c. KXFEDCOMBO has about 10 join-touch and 34
     1c-inside fill windows a day on meeting eve.
   - Fair: a hard identity. With the decision near certain, each combo equals the dissent leg (25H-0 at 59/65 against
     count-0 at 59/60).
   - Catch: about 8 meetings a year. Only KXFEDCOMBO is in P5's series list.
3. **Next-meeting Fed decision** (KXFEDDECISION-27JAN / 27MAR / 27DEC).
   - Flow: 112k / 8k / 27k contracts/day, mostly 6–94c. About 8–20 join-touch windows/day, markout +0.3c.
   - Fair: the cross-meeting chain (MACRO-006).
   - Risks: every data release and Fed speaker is informed flow, and the hold is 49+ days. With 1c spreads plus the maker
     fee, half a cent of spread barely covers the fee, so the edge has to come from the fair.
4. **Jobs ladders in the last 1–3 days** (KXU3 / KXPAYROLLS on 12-02, KXJOBLESSCLAIMS).
   - Flow: thin, at 13.5k / 4.6k / 0.6k contracts/day. But queues are short (9–575 lots) and spreads 2–6c, with
     markouts of +0.4 to +0.9c.
   - Catch: capacity is tens of lots per release. Flow on the payroll ladders is about 0 outside the last few days.
5. **Not recommended: weekly and daily gas.** This is the largest mid-price flow (140k/day weekly, daily about 1.8M/day,
   est. by extrapolating the 2.5 h after the 13:00Z listing). But makers at the touch lose 2–4c at +60 min, and even more in some cells. A gas
   maker needs a real daily-price nowcast, which `ctx.ext` does not have.

Blunt summary: apart from gas, mid-price taker flow in P5's mandate is in only three places: the next Fed meetings, the
front-month CPI ladders in their last 72 h, and FOMC-eve combos. Everywhere else it is near zero or at 1–5c / 95–99c.

## 5. Open questions and follow-up
- **No release in sample.** Re-run the census over Dec 10 CPI and claims eve (12:00–13:29Z) and the FOMC eve, with snaps
  every 2 min (fast ticks) if available, to get release-relative profiles at T−24h, T−3h and T−30m.
- **Side and size from real tapes.** Ask Engineering to add the front CPI ladders, Fed 27JAN and the FOMC combos to the
  episode tape (`ctx.watch`), so the taker side comes from data, not from `last`.
- **Markout horizons.** Measure markout to settlement and at +1 day, net of maker fee, per cell.
- **Queues.** Queue depletion from cancels is invisible to the engine model, so check real queue turnover on 1c ladders.
- **Daytime only.** The 12-09 sample is 01:36–15:53Z, with no US afternoon. Fills per day may be under- or over-stated.
