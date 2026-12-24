---
id: SPREADMR-213
title: Perp-vs-ladder settlement-basis convergence on the six daily ladders - REJECTED on measurement; the perp route has nothing to converge to and the ladder route needs about 500 series-day clusters
family: spreadmr
desk: P6
mandate: P6
author: "researcher spreadmr-A (Head of Research shift 2026-12-24)"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
The perp's reference price and the ladder's settlement series differ at the close (natgas +206 to +270 bps, Brent +45 to +64 bps on all three days measured), so a perp or ladder position could harvest the gap.

## Mechanism (why the edge exists and who is on the other side)
None survives. A perp converges to its own ref, not to the ladder's settle series, so a perp position cannot collect `settle - ref`. The ladder route needs the ladder to be mis-centred against E[settle], and the ladder already prices the basis in its last hours (LADDERFAIR-107, OVERREACT-824: 22:00Z gold perp candle close inside the settled bracket on 16 of 16 days).

## Markets and data
Six daily ladders (natgas, Brent, gold, silver, copper, WTI) over 2026-12-21 to 12-23; tape 12-19 to 12-24 (3,064 rows per perp). Analysis: `research/notes/spreadmr210.py`, printed output `research/notes/spreadmr210.out.txt`.

## Expected edge net of fees and spread, and capacity
Perp route: cost wall 24 bps round trip plus half the spread, about 24-30 bps, against a gap the perp cannot collect. Ladder route: taker buy of the side a perp-centred fair prefers, held to settlement, 100-lot fee: ref-centred fair net -3.6c per contract pooled over 18 clusters (mean of cluster means +2.7c, s.e. 7.0c); offset-corrected fair +4.5c pooled over 11 clusters (+14.4c, s.e. 10.4c), not significant. Cluster sd about 0.34 per contract, so +3c at t = 2 needs roughly 500 series-day clusters.

## Kill condition (pre-declared)
Already killed. Re-open only with a different mechanism or roughly 500 clusters; the forward tests in LADDERFAIR-107 (rule R1) and the P8 pre-registered settlement harness carry this question.

## Risks and failure modes
Repeats the P8-03 trap (LESSONS.md): a gain on one unsettled subject is unproven. Brackets for 12-21 and 12-22 come from copies made by earlier researchers, and the WTI settle time of 19:30Z is the repo's assumption.

## Sources (each opened by the author; the reviewer opens them again)
- Repo notes and the Kalshi connector's public `get_market` on KXWTI-26DEC2318-T80.99, -T81.49 and -T81.99 (all finalized; WTI 12-23 settle in (80.99, 81.49]). No web page was opened.

## Review (source check, 2026-12-24, Head of Research)
VERIFIED WITH CORRECTIONS. No web source to open; the researcher's script is deterministic and the conclusion repeats the earlier rejections (LADDERFAIR-106, 107, OVERREACT-824). Correction: the offset-corrected result rests on two Brent clusters and is not a finding. Filed as rejected so the next bandit draw does not re-run it.

> Note (Head of Research, 2026-12-24): filed as SPREADMR-213 because bell B filed a different idea as SPREADMR-210 on the same claim. Script: spreadmr210.py.
