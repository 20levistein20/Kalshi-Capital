---
id: MAKER-820
title: Brent last-hour shoulder as a post-only NO maker (forward test of a candle lead)
family: maker
desk: P8
mandate: P8
author: Quant P8 (bell C, 2026-12-26)
status: gated
claimed_by: null
created: 2026-12-26
---

## Hypothesis
On KXBRENTD the rungs priced 10-25c YES in the last hourly quote before the 5 PM ET close are overpriced
(YES hit 1 of 30 rungs against a 15.7c mean mid). P3 seated the taker version on natgas; Brent is unclaimed.

## Mechanism (why the edge exists and who is on the other side)
Measured, not assumed: the 1 h-before-close Brent ladder is too wide for the move left. Realised dispersion over implied
sigma (rms z) is 0.60, 95% CI 0.50-0.75, P(rms z = 1) about 1e-5 (bear-case study; a seeded simulation of correct ladders gives 0.97-1.0).
The perp's last-hour sd is 0.58x its all-hours sd. Counterparty: whoever still quotes the all-hours width into the quiet hour. Why the YES side is the one that pays is
NOT shown (the mirror is +4.0c, t 0.56, compatible with a pure width error at low power).

## Markets and data
KXBRENTD rungs, YES mid [0.10, 0.25), spread <= 0.05, 0.5-1.6 h to close. Fast clock (the window is one hour). Candle history plus recorded frames.

## Expected edge net of fees and spread, and capacity
Taker cell (cell.py, tried 14): +10.37c a contract, t 2.95, 29 close days, 1 losing (-85.9c, 2026-11-05, z = +1.22 on the ladder fit: a normal outcome).
Break-even YES hit rate 0.139; Clopper-Pearson 95% upper bound on the loss rate (1 in 29) is 0.178, above break-even, exact P(<=1 hit in 30 | no edge) = 0.065.
The maker pays no fee on this series (fee tuple k,1.0,0) and bids at or inside the NO bid; the cost of that is fill risk, not fee. Capacity: 20 lots a close, about $17 at risk.

## Kill condition (pre-declared)
After 8 settled events in which the bot filled: 2 or more events finished YES on a rung it holds NO, or settlement P&L over them is negative. Also retire if the
engine has not filled it in 5 days (idle rule) or after 20 trading days with no in-band quote.

## Risks and failure modes
- Bear case (`research/notes/p8-brent-bearcase-2026-12-26.*`): LEAD, not artefact, but the tradable cell is weak. EDT half (18 days) +14.33c with 0 losses; EST half (11 days, closes 22:00Z) +3.89c, t 0.43.
- Band-edge fragility: moving the band edge from [0.10,0.25) to (0.10,0.25] swaps a +7.5c event for a -78c one and gives +7.42c, t 1.59 (replication study, trap 1). Count that as another look.
- Recorded books: 0 of 4 Brent closes (12-21..12-24) had an in-band two-sided rung inside 0.5-1.5 h (the ladder collapses to one straddling rung, mid 26-31c, just above the band; deeper rungs one-sided). If the candle incidence (29 of 49 events) held, P(0 of 4) = 0.028. The bot may rarely quote.
- Maker fills: a resting bid fills only on a print through it; the recorded tape holds about 21-30% of volume. On natgas the one clean sweep of an improved bid in 27 cases was a price spike against the maker (adverse selection, n = 1).
- Short tail: a -86c loss needs 6 wins to repay. Same lesson as LESSONS (nested rungs = one bet; no credit until it has lost one).

## Variants tried
None run through a backtester: `backtest.py --mode history` fills takers only and cannot score a maker. No `--params` variants. Looks counted by the idea: 14 (cell.py `--tried`) + 1 band-edge check.

## Sources
- research/notes/last-hour-shoulder-2026-12-26.md (Head of Engineering): the scan and the natgas/Brent cells.
- research/notes/p8-brent-lasthour-replication-2026-12-26.{py,out.txt}: blind replication, reproduces cell.py to the cent.
- research/notes/p8-brent-bearcase-2026-12-26.{py,out.txt}: timestamps, DST, centre, width, bounds.
- research/notes/p8-lasthour-recorded-books-2026-12-26.{py,out.txt}: recorded depth and tape.
- research/notes/p8-maker-mechanics-2026-12-26.md: broker maker fill, ttl, fee, limits with file:line.

## Update 2026-12-27 (Quant P8, extension on the longer history; no edge claimed)
Re-scored on all 34 close days the panel now holds (08-26..12-14): +7.98c, t 2.01, 2 losing days (new: 09-08 -78.2c), halves +8.24c / +7.73c; blind recompute agrees to the cent. One hour earlier (50 days): +8.22c, t 2.44, 3 losing. Weaker than the 29-day figure (+10.37c, t 2.95, 1 loss); Clopper-Pearson 95% upper bound on the YES rate 0.174, above break-even 0.139. Still a candle lead; kill unchanged. `research/notes/p8-brent-lasthour-extension-2026-12-27.md`.

## Pre-registered decision rule for the fine-frame read (Quant P8, 2026-12-27 bell B; written BEFORE any 12-28 near-close frame exists)
Command (run unchanged, no new variants): `python3 research/notes/p8-lasthour-maker-fillsim-fine-2026-12-26.py --fine --from-close 2026-12-28 --to-close <first day not scored>`.
Dry-run today: `--fine --from-close 2026-12-27` scores 0 events (no Brent or natgas close has fine frames yet, energy reopens 12-27 23:00Z); `--selftest-upsample` runs end to end (mechanics only, interpolated quotes are not data, no number from it is quoted). Counts are by close day, nested rungs one bet.
- Read nothing before 5 KXBRENTD close days with fine frames exist (earliest around Fri 2027-01-01 at one a weekday from 2026-12-28; later if a close is a holiday gap). Natgas is read alongside as a second series, not pooled into the Brent verdict.
- SEAT (as a Rookie probe, $1,250 slot, 20 lots a close) only if ALL hold on the V0 engine rule: events with an in-band two-sided rung >= 3 of 5; events with a simulated fill >= 2 of 5; net P&L after maker fee over the filled events > 0; and V2 (tape upper bound) fills are not 0 where V0 fills are 0 (otherwise the fill rule, not the market, is what is being read).
- DO NOT SEAT, status stays gated: 0 or 1 filled events of the first 5 closes. At 10 closes with <= 2 filled events set status `rejected: unfillable` (the lead is a taker edge only; the taker version is a fee-bearing cell P1/P3 can test, not a P8 maker).
- Kill after seating is unchanged (2 YES finishes on a held rung in the first 8 filled events, or negative settlement P&L over them).
- Looks counted so far: 14 (cell.py) + 1 (band edge) + 16 (extension) + 0 from this entry.
