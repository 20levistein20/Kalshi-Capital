---
id: LADDERFAIR-110
title: Leave-one-out ladder relative value on the crude daily/weekly ladders (fair from the rung's own neighbours, no perp level, no vol, no settle clock) - built and gated, measured NOT SUPPORTED on 9 ladder-days, do not seat
family: ladderfair
desk: P1
mandate: P1
author: "Quant P1 shift 2026-12-25 (bell E)"
status: gated
claimed_by: null
created: 2026-12-25
---

## Hypothesis
A threshold ladder is one distribution. A rung priced off the smooth normal CDF fitted to its OWN neighbours (leave-one-out) is mispriced relative value, and this needs no perp level, no vol estimate and no settlement-clock assumption: the ladder's own centre absorbs the perp-vs-settle offset that sank P1-01, P1-02 and P1-03. Entry is a taker buy of the side with fair - cost >= margin, held to settlement (no exit at own fair, the P6-03 failure).

## Mechanism (why the edge exists and who is on the other side)
Takers who lift one rung at a time without looking at the strip, and makers who requote rungs one by one; the displaced rung should be pulled back to the fit. The measurement says the displacement is mostly short-lived quote noise a slow-clock taker cannot capture (see Result).

## Markets and data
KXWTI, KXBRENTD, KXBRENTW `greater` rungs (KXWTIW is `between` in the ledger: no sample). 243 frames 12-19 to 12-25, 9 settled ladder-days on 4 settle dates (WTI and Brent co-move, effective n nearer 4).

## Expected edge net of fees and spread, and capacity
Result, all cells pre-declared (`research/notes/ladderfair-110-loo-2026-12-25.md`, C=10, per ladder-day, net of fee, hold to settle):
| margin | n ladder-days | mean net | 90% interval | placebo B share >= real |
|---|---|---|---|---|
| 0.02 | 9 | -4.06c | -13.16 to +4.22 | 0.884 |
| 0.04 | 4 | -13.80c | -33.01 to +3.71 | 0.643 |
| 0.06 | 2 | -54.75c | -82.10 to -27.40 | 0.973 |
Cost wall 2.42c (half spread 1.07c + fee 1.35c) against mean |residual| 0.98c; 10.9% of rung-frames exceed the wall, 1.4% / 0.3% / 0.1% exceed wall + 2/4/6c. The same-side signal persists to t+1 for 22.7% and to t+3 for 5.4% of signal frames: quote noise. A +1c effect needs about 1,760 ladder-days. Bot `strategies/p1_crude/p1_ladder_loo_rv.py` (gate SHIP, hash 4f5faa2cdc420380): backtest snaps default +25.13 on 2 fills (94% of it one inferred WTI 12-22 settle), variants margin 0.03 -71.25 (6 fills), min_qty 2 +24.48, rms_max 0.04 -43.24 (all three variants tried; the losses are mainly one 250-lot KXBRENTW YES); candles 0 fills; sim = plumbing only. Funnel: 11 of 3,028 assessed rung-frames clear 4c after fees, 7 die on the size gate. Hindsight Brier of the LOO fair at |fair - mid| >= 3c: 0.1099 vs the rung's own mid 0.1076.

## Kill condition (pre-declared)
Wrong if, after 10 settled ladder-days with signals, the ladder-day mean net after fees is <= 0, or realised edge is below half the stated edge, or the real signal does not beat placebo B at 10%. On the current sample it already fails the placebo test at every margin: do not seat.

## Risks and failure modes
No hedge (carries the underlying's drift); thin top-of-book (median 3 lots); a neighbour of a displaced rung can be flagged (7.5% on narrow ladders, no runner-up check); WTI settle clock 19:30Z still an inference.

## Sources (each opened by the author; the reviewer opens them again)
research/notes/ladderfair-110-loo-2026-12-25.md, research/notes/ladderfair-110-build-2026-12-25.md, ledger data/snaps (synced 12-25 03:29Z).
