---
id: LADDERFAIR-112
title: Brent daily ladder, last hour before the 5 PM ET close - sell the 10-25c YES shoulder (NO, held to settlement); built and gated, NOT seated
family: ladderfair
desk: P1
mandate: P1
author: Quant P1 (bell B, 2026-12-26)
status: killed
claimed_by: null
created: 2026-12-26
---

## Hypothesis
KXBRENTD rungs with a YES mid of 10-25c, one hour before the close, hit YES about 3% of the time against a 15.5c mid (Kalshi hourly candle closes, 30 close days). Buying NO and holding earned +10.37c/contract net of the taker fee, t 3.06, one losing event (-85.9c). Lead from the Head of Engineering (`research/notes/last-hour-shoulder-2026-12-26.md`); same cell P3 seated on natgas.

## Mechanism (counterparty)
Takers buying 'above' lottery rungs, plus a ladder that still prices an ordinary hour of width for the quiet last hour. The ladder-wide width error is measurable (realised |print - centre| / fitted sigma RMS 0.545, 90% [0.43, 0.65], 41 events), but a width error alone does not make a single rung cheap (see Result).

## Markets and data
KXBRENTD only; ladder quotes only; slow clock; window 0.6-1.25 h to close. Bot: `strategies/p1_crude/p1_brent_last_hour_shoulder.py` (gate SHIP, first run, no warnings). Close is 21:00Z in EDT and 22:00Z in EST (the bot reads m.close, never a fixed time).

## Expected edge net of fees, and capacity
Fee 0.07*p*(1-p) per contract: about 1.0c at NO 0.85. fair = 0.6 x mid; entry needs (1 - fair) - NO ask - fee >= 4c, which in practice means mid >= about 14c (17 of the cell's 30 events). Cap $100 per event, 2 rungs, half of displayed size.

## Evidence (all looks counted; pre-registered before any number: `research/notes/p1-brent-shoulder-2026-12-26.prereg.txt`)
- Reproduces to the cent with an independent code path: +10.37c, t 3.06, 30 days, 1 loss (2026-11-05, +1.22 sigma, an ordinary move). Mirror +4.82c t 0.74.
- **Leave-one-out ladder fit FAILS: -4.17c/contract (90% [-5.36, -3.02]), 2 of 24 events positive**; lognormal -4.22c; KXWTI placebo also negative (-5.01c), so the LOO sign is partly a property of the test on a fairly priced ladder, but the seat bar (roles/QUANT.md, desk bar) needs it above the fee and it is not.
- **The cell has stopped firing**: last qualifying event 2026-12-14. Seven Brent events since, including all four recorded ones, had no rung with a 10-25c mid; the ladders are cliffs with one or two transition rungs at 25-30c. The only 500-lot displays seen were on those 25-30c rungs.
- Concentrated and decaying: EDT closes +14.1c (19 events, no loss), EST closes +3.9c (11 events, the loss); Nov +0.5c.
- History backtest of the bot (`--mode history --series KXBRENTD`, size ASSUMED 20/side): default 17 close days, net +18.03 (1 loss), t 1.74, "positive on only 17 independent close days: not evidence yet", out-of-sample half -0.98 on 6 fills. Variants tried (3, all reported): shrink 0.5 -> 27 days, +29.99, t 2.89; max_spread 0.03 -> 15 days, +14.45, t 1.40; h_hi 1.0 -> identical to default. Snaps (recorded frames): 0 fills in 299 steps (no eligible rung quoted); the 5-day idle rule would retire it.
- Looks taken by the validator: 24 (16 pre-registered, 7 post-hoc, 1 cell.py). By me/the developer: 3 variants. cell.py `--tried 14` for the bands 10-25, 10-20, 15-30.

## Kill condition (pre-declared)
Killed now as a seat. Re-open only if (a) the 10-25c cell fires again on at least 5 further recorded close days, AND (b) the rung is on the recorded book with at least 100 lots displayed at the NO ask, AND (c) the width ratio (RMS |print - centre| / fitted sigma, last-hour ladder) stays below 0.8 over the next 20 closes. If the 25-30c transition rungs are the new frontier that is a different, unmeasured cell: do not widen the band to chase it (that would be the 15th look).

## Risks and failure modes
Short-tail NO book (a hit costs 75-90c against a 10-14c gain); LESSONS "Measuring edge": fair = shrink x mid is a function of the price, so booked edge is not a measurement; one season, DST and the falling ladder sigma ($0.49 -> $0.27) are confounded with time; candle quotes carry no size.

## Sources
- `research/notes/p1-brent-shoulder-2026-12-26.md` (+ .py, .out.txt, .prereg.txt, .cellcheck.out.txt): blind validator report.
- `research/notes/p1-brent-shoulder-bot-2026-12-26.*`: gate, backtests, recorded-window check.
- `research/notes/last-hour-shoulder-2026-12-26.md`: the lead.
