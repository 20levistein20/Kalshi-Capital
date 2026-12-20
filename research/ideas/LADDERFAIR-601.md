---
id: LADDERFAIR-601
title: Gold daily/weekly ladder priced off the gold perp level and trading-time realised vol
family: ladderfair
desk: P6
mandate: P6
author: "quant P6 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXGOLDD (daily, $10 strikes) and KXGOLDW (weekly, $20 strikes) rungs are priced by flow that anchors on round strikes and stale vol. The gold perp settles off the same Pyth index with a 1-2 bps book, so its level plus realised vol gives a lognormal fair for every rung that Kalshi's ladder did not set. Buy the side whose ask sits below fair by fee + margin; exit when the bid pays fair.

## Mechanism (why the edge exists and who is on the other side)
Retail buyers of lottery rungs and sellers of near-certain rungs, insensitive to time-to-close and vol; a thin ladder that is slow to re-centre after a gold move. The perp is the faster price. Model risk is mostly vol, so entry uses the worse of fair at vol x0.85 and x1.15.

## Markets and data
- Series: KXGOLDD, KXGOLDW (matched exactly); perp KXGOLDPERP (ref / contract size = underlying).
- Data: perp ref and 30-min bars (336 bars, gaps over 1.1h skipped); ctx.cost_per for fees. Clock slow.
- Time to close is in TRADING time: calendar seconds minus the perp's weekend closure (Fri 22:00 to Sun 23:00 UTC), over a 365-day year; vol is computed on the same clock. Blend 0.5 x realised + 0.5 x 15% long-run, floored at 12%.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07*C*P*(1-P)) is ~1.7c at 50c; entry needs fair(conservative) - (ask + fee) >= 5c (band 3-10c). Maker bids (post-only, ttl 1 tick) at fair - 7c when the spread is >= 4c. Size: min(0.9 x market_loss, 0.8 x subject_loss and 700 per event, 0.25 Kelly of equity) x size_mult. Capacity: ~10-30 contracts per rung given thin books; a few hundred dollars per event.

## Backtest numbers (all synthetic unless stated)
- Gate: SHIP (full). Smoke worlds: fills 19 / 47 / 0, edge@fill ~0.10 (sim ladders are planted-mispriced, so this is plumbing evidence only; smoke pnl was negative -635/-645 mostly from marking unsettled rungs at the bid).
- Backtest sim (10 days, 1 seed, default params): 11 fills, fees 19.86, edge@fill 0.0813, reported pnl 5031.09 (harness shows a +/-5,000 equity offset; ~+31), dd 2.8%. Only the default was run to completion (3-mode multi-seed runs timed out on a loaded host); no other variants tried.
- Snaps/candles: recorded by the backtester run; candles skipped (no perp candles cached yet).

## Kill condition (pre-declared)
After 60 settled ladder trades, mean realised edge at fill < +1c per contract, or net P&L after fees negative over 21 days. Also kill if realised vs model vol differs by >30% persistently without the bump absorbing it.

## Risks and failure modes
Perp ref vs Pyth 1-min close at the stated time (basis, 5pm ET vs perp 24/5 index); vol misspec on event days (CPI/FOMC, e.g. the event-window ladders); thin ladder depth caps size; no perp delta hedge is placed (rungs are held to settlement or exited on edge-gone). Lesson: edge only at 1-2c levels is not edge, hence 5c minimum.

## Sources
- Pyth/Kalshi universe note: research/notes/commodity-universe-2026-12-19.md (KXGOLDD strike $10, Pyth feed 3712, perp tight 1-2 bps).
- [Black%E2%80%93Scholes_model](https://en.wikipedia.org/wiki/Black%E2%80%93Scholes_model) — textbook background for the lognormal / OU maths used. NOT opened by the author: the page fetch was blocked in this session, so the reviewer must open it; the empirical inputs come from the repo note above.
