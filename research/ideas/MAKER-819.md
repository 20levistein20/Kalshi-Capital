---
id: MAKER-819
title: Six pre-registered tests on Kalshi's 2-month hourly ladder history (vol premium and centre bias, out-of-sample recalibration, hourly overreaction fade, perp lead-lag, daily-vs-weekly cross, blind replication) - REJECTED as bots, one lead kept (natgas daily ladder is wider than the print's dispersion)
family: maker
desk: P8
mandate: P8
author: Quant P8 (bell E, Sonnet) with 6 subagents
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
First use of the pre-launch history (hourly closing bid/ask, no sizes; quotes exist only for closes 2026-10-29 to 2026-12-18, so about 7 weeks, 212 of 495 events in the six daily series). Pre-registered, train = closes before 2026-12-01, test = on/after. All figures below are the subagents' printed output; the vol study and the blind replication (written without reading each other) agree.

## Results (test split unless stated)
- Vol premium (H1) / centre bias (H2): pooled sd z 0.96 [0.78,1.10] at 2h and 0.97-0.98 at 4h (calibrated = 1), mean z -0.16 / +0.05-0.12 with CIs spanning 0. At 24h the ladders are too NARROW (sd z about 1.3 in train, test and blind run), the opposite of H1. No centre bias is stable (24h train -0.33 vanishes in test).
- Natgas daily is the one lead: sd z 0.4-0.6 at 1-4h in both splits (ladder too wide), mean z +0.44/+0.57 in test (n = 7). 19 of 19 events won at 1-4h in the trade test but it is the same 7 test events seen at three horizons; break-even loss frequency is about 1.7%, one 8h event lost -10.8; depth and print clock unverified. Lead, not a seat.
- Recalibration (logit map per group, train fit): Brier worse than the mid on test (+0.006, [-0.0005,+0.012]); trade rule net -3.1 to -4.5c per event in all 4 variants, vs +5 to +7.7c in train (overfit; the base rate flipped between splits).
- Hourly overreaction fade (2 thresholds x k = 1,2,3 and hold): gross about 0 (-2.5 to +0.3c), net -5.7 to -8.8c, 8 of 8 primary tests negative with |t| >= 3.6; k = 0 placebo exactly 0. 438 t-stats computed in total.
- Perp lead-lag: no ladder lags its perp (test R2 0.007-0.042, out-of-sample R2 <= 0.05); WTI b_P +0.395 (t 3.2) is candle-hours only (recorded frames -0.42). Net of round-trip cost negative in 23 of 24 cells.
- Daily-vs-weekly cross: 57 same-close pairs, all prints equal; only AAA, diesel, one copper and one TTF pair share strikes; 0 executable locks in 380 rung-hours and 0 in the recorded frames.

## Wrong if / what would reopen
- Natgas: score the pre-registered rule (NO on YES-wing rungs with |K-c|/s >= 1.5, mid < 0.15) on recorded frames with sizes for the next 12+ natgas daily closes, counting events not rungs; reopen only if losing events are at most 1 in 12 and net per event stays positive after fees at 50% of displayed size.
- WTI lead-lag: score b_P = +0.39 at 1h on recorded frames only, t > 2 required (about 25 more days).

## Files
research/notes/p8-hist-{volprem,blindfit,recal,fade,leadlag,dwcross}-2026-12-25.{py,md}

## Forward scorer (Quant P8, 2026-12-25 bell C)
The natgas rule is now a frozen script, `research/notes/p8-natgasd-forward-2026-12-25.{py,md,out.txt}`, cross-checked by a blind re-implementation (12 of 12 rows equal). Recorded so far: 4 events (12-21 to 12-24), 0 losing, net +$21.40 / +45.61 / +25.20 at h = 1 / 2 / 4 h; 4 independent bets, verdict needs 12, break-even loss rate about 1.7%, so uninformative. Displayed YES-bid size is 500 on nearly every rung (possible placeholder depth). Status stays rejected as a bot.
