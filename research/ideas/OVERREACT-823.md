---
id: OVERREACT-823
title: Rung-residual reversion - does a rung that sits 3c+ off its own neighbours' interpolation (ladder-vs-ladder, no perp input) snap back by the next 30-minute frame? REJECTED on 113 frame pairs and 69 event-day clusters (reversion 2.6% per frame; net -3.4c; the best subset's upper bound is still negative)
family: overreact
desk: P8
mandate: P8
author: researcher subagent for the Head of Research (overreact direction), 2026-12-22
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
On a strike ladder, a rung whose mid sits at least 3c away from the probit-linear interpolation of its two nearest two-sided neighbours (leave-one-out, "LOO residual") is a stale or lone quote, and the residual shrinks by the next 30-minute frame by more than a taker's round-trip cost. A taker buys the cheap rung at the ask (or sells the rich one at the bid) and exits at the opposite touch one frame later, with no view on the underlying and no perp input. **Falsified:** the residual does not revert (slope -0.026 per frame), and even the fresh, perp-backed subset reverts about a third of what the cost wall needs.

## What I checked first (novelty) and how this differs
Angle (1), strike-ladder coherence, is already measured three times, so I did not repeat it:
- `research/notes/p8-ladder-crossing-scan-2026-12-22.py` (monotonicity, higher-strike YES bid >= lower-strike YES ask). I re-ran it on today's 115 frames: 80 crossings, 0 net positive after taker fees (every crossing is a touching book, gross 0).
- `p8-bucket-threshold-identity-2026-12-22.md` (exclusive sets: 1,235 complete event-frames, 0 net positive) and `p8-cross-series-identity-2026-12-22.md` (same number in two series: gold only, about 0.6c on 91 lots).
- LESSONS "Fees and spreads" already states that adjacent rungs of one series stay ordered to the cent.

Ideas read and not repeated: OVERREACT-802/805/806/807 (ladder-LEVEL basis fades vs the perp), 808 (reopen), 809/811 (cross-metal and tenor lag), 810 (wings), 812-815, 816 (2-minute perp move and depth imbalance on prints), 817 (perp overshoot), 818/819 (closing-window pin), 820-822. MAKER-805 (LOO maker, a passive-quote test on gold and WTI only: +0.69c at mid, -0.28c at bid), `p8-eia-ladder-frame` (taker edge against the fit, a static check: negative on every rung), `p8-ladder-flow-markout` (passive quotes).
**Difference:** those test the ladder's LEVEL against a perp, or the static edge against the fit. This tests the *dynamics of a rung's own shape residual* with a taker round trip, across every `greater` ladder in the recorded commodity universe (49 `greater` series recorded; 25 had at least one trigger), using only ladder-vs-ladder information.

## Mechanism (candidate, not supported by the data)
Who pays: a resting maker or retail limit order on one rung that did not re-quote when its neighbours moved (a stale quote). Why they would keep paying: quoters of a 20-30 rung ladder update the central rungs first, so wing and off-centre rungs lag. The data say otherwise: 93% of the 1,256 triggers are on 62 rungs that stay triggered for 3+ consecutive frames (standing shape, not a stale print), and the 251 fresh triggers revert 1.09c of a 5.3c residual, about 20%.

## Markets and data
- All commodity `greater` ladders in `data/snaps/*/*.json.gz` (115 frames, 2026-12-19 23:36Z to 12-22 10:04Z; 113 consecutive pairs 20-45 min apart, 1 pair longer). Fields: `strike.floor`, `yb`, `ya`, `ybs`, `yas`, `event`, `series`, `fee`. 49 `greater` series; `fee = ['k', 1.0, 0]` on all, taker `ceil(0.07*C*P*(1-P))` (engine/fees.py checked), maker fee-free except KXAAAGASM.
- Script: `research/notes/overreact-823-rung-residual-2026-12-22.py`, output `overreact-823-rung-residual-2026-12-22.out.txt` (`python3 -I -W ignore`, deterministic seed). Rules declared in its docstring before the first output: trigger |residual| >= 3c, target spread <= 2c, neighbour spread <= 4c, neighbour gap <= 3 grid steps, mid in [0.05, 0.95]; entry at the touch, exit at the opposite touch at t+1; fee on both legs at a 100-lot order with the cent rounding; exploration (before 12-21 12Z) vs confirmation (after) split; cluster = (event, UTC date). The "fresh / perp-backed" cuts were added after the first run and are labelled as such; they are secondary.
- Funnel: 10,871 rung-frame pairs with a LOO residual -> 1,778 with |res| >= 3c -> 1,256 with target spread <= 2c -> 251 fresh (not triggered at t-1) -> 95 fresh on perp-backed D/W ladders (21 clusters).
- Clock: slow (30 min). LESSONS "first fills at two vols" does not apply (no vol or perp input); "replay on live frames with today's depth" is exactly what this is (median entry depth 530 lots all, 66 fresh, 40 perp-backed).

## Expected edge net of fees and spread, with the arithmetic (measured, all per contract)
- Pooled: residual slope of next-frame change on residual = **-0.026** (n 10,871; -1 would be full reversion). Mean |residual| at the trigger 9.5c (mostly a fit that fails on non-normal shapes: KXAAAGASM, KXHORMUZ*, KXDIESEL*).
- All triggers: gross -1.10c, **net -3.39c**, 90% cluster-bootstrap [-3.60, -3.14] (1,256 triggers, 69 clusters); only 5% of triggers are net positive. Exploration -3.61c [-3.85, -3.30] (46 clusters), confirmation -3.06c [-3.33, -2.79] (44 clusters): the same sign in both halves.
- Fresh residuals (251, 61 clusters): reversion captured at mid +1.09c; gross -0.39c, **net -2.89c** [-3.34, -2.37]. Best case that ignores the exit spread (exit at the t+1 mid, entry half-spread, one fee at p = 0.5): -1.32c.
- Perp-backed D/W ladders (WTI, Brent, gold, silver, copper, natgas; 147 triggers, 21 clusters): gross +0.52c, net -1.81c [-2.37, -1.05]; fresh and perp-backed (95 triggers, 21 clusters): gross +1.03c, **net -1.42c [-2.23, -0.39]**. The upper 90% bound is negative, so this is a measured null, not an underpowered one. Only KXNATGASD (13 triggers, 2 clusters, median depth 1 lot) and KXDIESELD (5, 1 cluster) show a positive net mean; neither can carry a position.
- Arithmetic of the wall (per contract, 100-lot orders): half-spread in and out 0.5-1.0c each (target spread <= 2c) = 1-2c; taker fee each leg 1.75c at p = 0.5 falling to about 0.6-1.0c at p = 0.1-0.2 or 0.8-0.9, so two legs 1.2-3.5c (measured: gross -1.10c to net -3.39c means 2.3c of fees on average). Wall about 2.2-5.5c against a measured reversion of 1.09c at the mid on fresh triggers.
- Capacity: nil as an edge. Median depth of a fresh perp-backed trigger is 40 lots, about $20 at risk.

## Kill condition (pre-declared; the idea is closed, this is the re-open test)
Rejected now. Re-open only if a forward sample of at least 12 further trading days (earliest 2027-01-12, the desk's re-open date) holds at least 30 *fresh, perp-backed* clusters (event-days) and their 90% cluster-bootstrap lower bound of net per contract, with the same trigger and fee rules and the script unchanged, is above +0.5c. Kill it again if that lower bound is below 0 or the depth at the trigger is under 25 lots in more than half the triggers. A positive mean on KXNATGASD or KXDIESELD alone (13 and 5 triggers) does not count.

## Risks and failure modes
- **Not independent days:** 69 clusters are event-days on 4 calendar days, so the events share each day's perp shocks; the effective n is closer to 4 days than 69. The negative sign is stable in both halves, but the interval is narrower than the data justify.
- **The fit is the instrument:** a 9.5c mean residual says the probit-linear LOO is wrong on many shapes (wings, step-shaped path ladders); that is why the fresh and 3-6c cuts are shown. A better fit (a per-ladder fitted vol) could change the count of triggers, not the reversion arithmetic: the cost wall is 2.2-5.5c against a captured 1.09c.
- Quotes are 30-minute snapshots; a faster clock could catch a stale quote before it moves, which this cannot measure (the recorder keeps nothing faster; OVERREACT-816 hit the same limit).
- `data/snaps` drops vol24 = 0 markets and the recorder keeps 62% of live two-sided rungs (`p8-recorder-coverage`), so unrecorded stale rungs are not seen. I did not build a live full-book census: the connector returns 12 of 23+ rungs per page, rate-limited (HTTP 429), and the wings in a first probe (KXWTI-26DEC2218) had asks only and no bids, so no crossing was possible there.
- LESSONS repeated if seated: "a mean-reversion bot needs a named counterparty and a markout" and "anchors must be older than and independent of the rung they price" (neighbour anchors here are same-frame, so a lone quote that moved with the news is the information, not the error).

## Sources (each opened by the author; the reviewer opens them again)
No web page was opened or cited: every number comes from the repo ledger and scripts above. Local files read and relied on: `engine/fees.py` (the taker and maker formulas, cent rounding), `LESSONS.md`, `pods/P8/NOTES.md`, `research/notes/p8-ladder-crossing-scan-2026-12-22.py` (re-run: 80 crossings, 0 net positive), `p8-bucket-threshold-identity-2026-12-22.md`, `p8-cross-series-identity-2026-12-22.md`, `p8-recorder-coverage-2026-12-22.md`, `maker-replay-2026-12-21.md`, `p8-eia-ladder-frame-2026-12-22.out.txt`. One connector read for the probe (`get_event_odds` KXWTI-26DEC2218, 10:11Z, 12 of 23+ rungs; no further census).

## Review (source check, 2026-12-22, Head of Research)
VERIFIED WITH CORRECTIONS. No web source is cited; every number comes from repo frames and the script, which I re-read in its output: all triggers net -3.39c per contract, the best fresh perp-backed cut -1.42c [-2.23, -0.39]. Correction: the 69 clusters are event-days on 4 calendar days, so effective n is nearer 4; the verdict (rung residuals do not revert on 30-minute frames) stands as a null on a short sample, not a proof. Status stays rejected; re-open only on the author's test (30+ fresh perp-backed clusters, earliest 2027-01-12, lower bound above +0.5c).
