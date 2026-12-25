---
id: SPREADMR-219
title: Perp MAKER entries on Brent-WTI z-score reversion (REJECTED: gross reversion 7 bp at k=2/h=8 against a 20 bp maker wall; the maker markout alone is -4 to -13 bp)
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-25 bell A)
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
With perp maker orders (5 bp, post-only), the round-trip wall on a two-leg Brent-WTI trade falls from about 48 bp plus spreads (taker) to 20 bp of per-leg notional, which might make z-score reversion tradeable.

## Mechanism (why the edge exists and who is on the other side)
Spread reversion after a transient dislocation, paid by the flow that moved one leg. Not shown to exist at a size above cost (see Results).

## Markets and data
- KXBRENTFUTURE, KXWTIFUTURE (and RBOB, diesel for the cracks) hourly candles, `data/cache/perp_candles.json`; 2-min tape for fills.
- Pre-registration: research/notes/p2-maker-wall-2026-12-25.prereg.txt (written before any number).

## Expected edge net of fees and spread, and capacity
Maker both ways 2 legs x 2 fills x 5 bp = 20 bp; maker-in/taker-out 34 bp; taker 48 bp + spreads. Needed: lower 80% bound of gross capture >= 30 bp at k=2, h=8, >= 8 day clusters, both halves positive.

## Results (pre-registered cell k=2, h=8, Brent-WTI; two independent implementations)
- Mine (research/notes/p2_maker_wall_2026_12_25.py): n 22, 4 day clusters, mean 15.0 bp, SE 6.2, lower 80% bound 7.1 bp; halves 24.1 / 5.9. Replicator (blind): n 29, 6 clusters, 14.6 bp, bound 8.6; halves 19.9 / 5.9. The difference is the spike and gap rules (disclosed in the note). Both FAIL the 30 bp, 8-cluster rule.
- All nine cells are positive but small (k=1: 7 to 8 bp at 4 h, 12 to 14 bp at 8 h, 24 to 27 bp at 24 h) and the second half is weaker than the first in 8 of 9 cells in both runs. Cracks: 2 to 6 day clusters, not usable (RBOB large means rest on 2 clusters, diesel mostly negative).
- Maker fills (subagent, proxies from the 2-min tape; real prints are not recorded in the ledger): through-print floor 69 to 85% of 30-min windows, but the mid-to-fill markout is NEGATIVE in all 12 ticker x offset cells, -1.6 to -11.3 bp at 30 min and -3.8 to -13 bp at 60 min. A maker entry that gives away 4 to 8 bp to adverse selection leaves less than the 7 to 15 bp of gross reversion, before the exit.

## Kill condition (pre-declared)
Killed by the pre-registered rule: lower 80% bound 7 to 9 bp < 30 bp. Reopen only with 8+ day clusters at k=2 (about 2027-01-09, when 30 days of 4-leg candles exist) AND recorded public prints showing a non-negative maker markout.

## Risks and failure modes
Repeats LESSONS: a taker/maker bot earns only the gaps it measures against a fair, not the drift; 4 UTC days of open tape; `last` is stale in 32 to 48% of tape rows.

## Sources (each opened by the author; the reviewer opens them again)
- Repo: research/ideas/MAKER-808.md (pooled -3.7 bp markout at 30 min), docs/PERPS_SPEC.md "Perp maker".
