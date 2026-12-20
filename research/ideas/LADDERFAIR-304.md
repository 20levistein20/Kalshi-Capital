---
id: LADDERFAIR-304
title: Henry Hub ladders priced on the ladder's own centre (basis-corrected, leave-one-out) so only rung shape is traded
family: ladderfair
desk: P3
mandate: P3
author: "quant P3 (mutant m1 of P3-01)"
parent: LADDERFAIR-301
status: open
claimed_by: null
created: 2026-12-20
---

## Hypothesis
P3-01 (LADDERFAIR-301) centres its fat-tailed distribution on the perp reference level. The KXNATGASD/W ladders' own implied median has sat about 0.10 to 0.16 $/MMBtu below that level (replay of data/snaps: mean gap -0.157 over 46 daily-ladder snapshots with the perp closed and a frozen reference, -0.097 at the one open snapshot), and the parent booked 28 to 31c edges on rungs between the two levels. That edge is an unverified perp-versus-Pyth level basis, not rung shape. This mutant changes exactly one thing: the centre is `S + shrink * (ladder median - S)`, with the ladder median read off that event's own tight two-sided rungs, so it can only trade shape (width, fat tails, Thursday storage jump) around the ladder's own centre. It also lifts `vol_floor` from 0.50 to 0.60 (the one allowed exception, see Results and the THESIS).

## Mechanism (why the edge exists and who is on the other side)
Whatever edge survives is a shape edge: price-insensitive retail traders buying cheap tails (and the body on the favourite side) on a ladder quoted around an anchored centre. The fair is perp-derived width, fat tails and storage variance, not the ladder's level. The level of the ladder is taken as given, which is the point: a level the perp cannot verify is not an edge. Counterparty who keeps paying: retail lottery-ticket and favourite-side flow. Whether that edge exists at all is unproven; at ladder-consistent vol the replay finds none (see Results).

Design points that follow from the lessons:
- Fail closed: an event needs at least 4 rungs with bid and ask and spread of 4c or less, and the 0.5 crossing bracketed by them with exactly one crossing; otherwise the event is skipped and the skip and its reason are logged every tick.
- Leave-one-out: the rung being priced is left out of its own centre (its mid is a function of the price paid, LESSONS "Measuring edge"); a rung whose leave-one-out ladder has fewer than 4 rungs or no crossing is not priced. The same fair is used for entry, maker bids and exits.
- Centre is a median: the mixture is mean-matched at its argument, so the argument is lifted by exp(sd^2/2) and the model median equals the centre (checked numerically).
- No look-ahead: only the current snapshot's quotes and the perp are used.

## Markets and data
- KXNATGASD, KXNATGASW (Pyth NATGAS 5pm ET settle) quotes yb/ya, strike floor; KXHHGASFUTURE ref/cs and 30-min bars for vol (floored). Slow clock. No-op when the perp is closed (parent behaviour).
- Clock: slow (30 min), as the parent.

## Expected edge net of fees and spread, and capacity
Unchanged entry arithmetic from the parent: buy only when P_side - (ask + ceil(0.07*C*P*(1-P))/C) >= min_edge (0.08); maker bids need >= 0.04 after the maker fee. At P = 0.5 the taker fee is about 1.75c, so a 4c-spread ladder costs about 2c of half-spread plus 1.75c fee before any edge. The replay says the expected number of trades is very small (see Results): capacity is near zero until the ladder shows real shape dislocation. Caps as the parent ($400 per market, $900 per event, $2,500 total, 3 rungs per event).

## Kill condition (pre-declared)
After 60 settled fills, realised edge vs outcome below +1c per contract, or net P&L negative after fees; or the ladder-implied centre is itself systematically biased against the settled value (median of settled-value minus ladder-median over 20 settled events not within +-1c of zero); or, since the archive suggests it may never trade, no fill inside 5 days of the perp being open on weekdays (the Referee idle rule applies anyway).

## Risks and failure modes
- Eligibility: the archive shows the tight-book snapshots all fall while the perp is closed and the one snapshot where the perp is open has no usable ladder (books re-quote slowly after the weekend gap), so the intersection could be near empty. A patient bot is not a blind one only if the per-tick `centre:` log is watched.
- shrink below 1 re-opens the level bet: with vol_floor 0.60 and shrink 0.75 the frozen-S diagnostic finds 350 positive rung-sides, 244 of them 8c or more (max 12c), i.e. the same unverified basis edge as the parent, scaled. BANDS allow 0.5 to 1.0; a desk trader should not use it until the basis is verified against a Pyth feed (no Pyth price exists in data/).
- vol_floor below about 0.60 turns the shape trade into a bet that the bot's own vol is right (floor 0.50: 165 positive rung-sides, max 3.8c, all from the bot's narrower width than the ladder and than realised vol; floor 0.60: 1 rung-side, max 0.5c). BANDS still allow 0.40 to 0.70.
- Ladder centre stale or wrong (the model "coming to the market" is built in); no outcome has settled in data/, so ladder-median bias is untested (settled.json empty).
- Held positions: if the ladder stops bracketing 0.5 the fair is None and the exit logic does nothing (fail closed); the position then rides to settlement. Parent behaviour is the same when T is short.
- Weekly ladder is nearly absent in data/snaps (snapshots drop vol24 = 0 rungs): 1.1 rungs per snapshot, so weekly events never bracket 0.5 in the archive.
- LESSONS: "Model fair vs market price" (model usually came to the market); "Measuring edge" (fair not a function of price paid: done by leave-one-out); "A booked edge several times the usual is a stale input" (parent's 28 to 31c at the reopen).

## Results
Files: strategies/p3_natgas/p3_hh_ladder_fair_m1.py. Gate (full run, final file): SHIP. Smoke worlds P&L -43.29 / -485.03 / -333.54 (fills 74 / 6 / 47); synthetic worlds, plumbing only, not evidence. Replay of the six episodes: 0 fills.

Backtest (`scripts/backtest.py`; sim = plumbing only, 10 days, 2 seeds, P&L on a $10,000 bot). Four runs recorded, none omitted. The first three were run on the draft file before vol_floor was raised (draft default vol_floor 0.50); they are identical to the final file with `--params '{"vol_floor": 0.5}'` plus the stated change. The cap was default + 3 variants, which these satisfy.

| # | config | sim#0 P&L (out-of-sample half, fills) | sim#1 P&L (out-of-sample half, fills) | snaps | candles |
|---|---|---|---|---|---|
| 1 | vol_floor 0.50, shrink 1.0, min_edge 0.08 | -537.50 (-300.87, 89) | +19.11 (+235.67, 73) | 0 fills | 0 fills |
| 2 | vol_floor 0.50, shrink 0.75 | -678.88 (-349.94, 72) | -548.59 (-341.05, 71) | 0 fills | 0 fills |
| 3 | vol_floor 0.50, min_edge 0.06 | +638.88 (+564.80, 119) | -711.59 (0.0, 57) | 0 fills | 0 fills |
| 4 | final default: vol_floor 0.60, shrink 1.0, min_edge 0.08 | -750.13 (-326.90, 75) | -140.13 (+5.98, 54) | 0 fills | 0 fills |

- The sim world is near-efficient and synthetic: its P&L, whichever sign, proves only that the bot trades and survives. Sign flips between seeds and variants are noise. No variant is evidence of anything.
- Snaps mode: 47 steps, 0 fills, P&L 0.00 in every variant: the perp is closed in 46 of 47 snapshots (the bot no-ops) and at the only open one no ladder has 4 usable rungs. Not a test of the idea.
- Candles mode: 0 fills by construction (perps-only mode: it contains no ladder markets). Not a test of the idea.
- No settled ladder exists in data/ (settled.json empty), so nothing is scored against outcomes.

Diagnostic (read-only replay, not a backtest): every priced rung-side of both ladders over the 47 snapshots with the open gate removed (S held at the frozen Friday reference, so the parent's level gap is at its largest), edge = fair side minus (ask + fee), no depth filter:
| config | rung-sides priced | positive edge | max edge | rung-sides >= 4c / >= 8c |
|---|---|---|---|---|
| parent P3-01 centre = S, floor 0.50 | 1016 | 412 | 49.6c (median 31.2c) | 410 / 384 |
| mutant shrink 1.0, floor 0.50 | 880 | 165 | 3.8c | 0 / 0 |
| mutant shrink 1.0, floor 0.60 (final default) | 880 | 1 | 0.5c | 0 / 0 |
| mutant shrink 1.0, floor 0.70 | 880 | 28 | 0.9c | 0 / 0 |
| mutant shrink 0.75, floor 0.60 | 880 | 350 | 12.1c | 307 / 244 |
Reading: with the ladder's own centre and a vol at or above measured realised and ladder-implied vol (0.61 to 0.65 realised and 0.60 to 0.68 ladder-implied per research/notes/natgas-ladder-basis-2026-12-20.md), the parent's 28 to 31c "edge" is gone and no rung shape is left above 1c; the 3.8c at floor 0.50 is the bot's own narrower vol. Shrinking the centre back toward the perp brings the level gap, and the "edge", back.

Leave-one-out check: over 360 rung leave-outs on the daily ladder, the centre shifts by 0.0000 (median), 0.0007 (p90), 0.0023 (max) $/MMBtu; 10 of 360 leave-outs lose the bracket and are not priced. LOO costs almost nothing here and removes the dependence on the price paid.

### Eligibility calendar (replay of the archive, `data/snaps`, 47 snapshots, 2026-12-19 23:36 to 2026-12-20 22:59 UTC; each snapshot decided only from its own quotes and the perp bars up to its time; nothing written under data/)
| event | snapshots | mean rungs listed | mean usable rungs (two-sided, spread <= 4c) | snapshots with >= 4 usable and 0.5 bracketed | mean ladder median minus perp ref | mutant buys | parent buys |
|---|---|---|---|---|---|---|---|
| daily ladder (the one event in the archive, closes 12-21) | 47 | 11.7 | 7.7 | 46 | -0.157 | 0 | 3 (all taker, in 1 snapshot) |
| weekly ladder (closes 12-24) | 42 (it is absent in 5) | 1.1 | 1.0 | 0 (skipped 'few') | not measurable | 0 | 3 (2 taker, 1 maker) in 1 snapshot |
- Parent buy orders in the whole archive: 5 taker + 1 maker = 6 orders, all in the one snapshot (22:59 UTC Sunday) where the perp is open: daily 3 taker (edges 0.279 to 0.308), weekly 2 taker (0.102, 0.123) and 1 maker bid (fair 0.535, limit 0.29, about 1,379 contracts for $400). In the other 46 snapshots the perp is closed and both bots do nothing (q.open is 0).
- Mutant: 0 buys in all 47 snapshots. In the 46 closed-perp snapshots it does not act (perp closed). In the 22:59 snapshot, the only one it could act in, daily had 12 rungs of which 0 within 4c (1 within 8c, 2 within 12c, 6 within 20c) and weekly 5 rungs of which 0 within 4c (3 within 12c): both events skipped ('few'); logged as `centre: events used=0 skipped=2 {'few': 2}`. Books are stale-wide right after the reopen, which is exactly when the parent trades.
- So: tight, bracketing ladders were available for 46 of 47 snapshots (all of them with the perp closed), usable-and-perp-open in 0 of 1. The archive is one weekend day: it contains no weekday snapshot with the perp open, so how often the intersection is non-empty on weekdays cannot be measured here; the per-tick `centre:` log line will show it (events used / skipped and the reason, mean ladder median gap).
- Per research/notes/natgas-ladder-basis-2026-12-20.md the ladder median moved about 1:1 with the perp across the reopen (a level offset, not a lag; three time points, thin), which is why the corrected centre removes the parent's edge.

## Sources (each opened by the author; the reviewer opens them again)
- strategies/p3_natgas/p3_hh_ladder_fair.py (repo) — the parent P3-01; the mutant copies it except the centre, its helpers, the log lines and the vol floor; opened.
- research/notes/natgas-ladder-basis-2026-12-20.md (repo) — measured ladder median gap -0.157 closed / -0.097 and -0.125 open, ladder-implied vol 0.60 to 0.68, realised 0.61 to 0.65, 46 of 48 bars flat; opened and used for the vol-floor reasoning (that note's numbers were not independently reproduced beyond the gap and the usable-rung counts above).
- LESSONS.md (repo) — "Model fair vs market price", "Measuring edge", "Before seating, replay the bot over the archive"; opened.
