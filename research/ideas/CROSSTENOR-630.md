---
id: CROSSTENOR-630
title: Brent/WTI same-close lock (YES at one rung + NO at another, or one strike on two tenors) on recorded books - measured null
family: crosstenor
desk: P1
mandate: P1
author: Quant P1 (bell C, 2026-12-30)
status: killed
claimed_by: null
created: 2026-12-30
---

## Hypothesis
Separate books for KXBRENTD/W/MON and KXWTI/W/DIRY leave a moment where ask_yes(A) + ask_no(B) < $1 after fees on the same close, a riskless lock (CROSSTENOR-102 leg a).

## Mechanism (why the edge exists and who is on the other side)
A stale quote on one tenor while the other reprices. Tested, not assumed: the counterparty is a stale maker; the fee (about 1c a leg) and a 1-3c spread per book are the wall.

## Markets and data
KXBRENTD, KXBRENTW, KXBRENTMON, KXWTI, KXWTIW, KXWTIDIRY; all 471 recorded 30-minute frames 2026-12-19..12-30 (`panel.frames`). Slow clock. Script `research/notes/code/p1_samestrike_lock_scan_2026-12-30.py`.

## Expected edge net of fees and spread, and capacity
Measured: 0 profitable locks of 1,310 same-strike and 89,655 nested candidate pairs. Best net -1c (same strike) and -2c (nested, with size). Mean gross overround on same-strike pairs +2.5c before 2c of fee. Capacity zero.

## Kill condition (pre-declared)
Killed now. Re-open only if a re-run on near-close two-minute frames (after the 12-31 22:00Z triple close) shows at least 5 independent closes with a positive lock of at least 1c and 20+ contracts displayed.

## Risks and failure modes
30-minute sampling misses a minutes-long lock; same-strike n is 8 distinct pairs; settlement sources are assumed identical (Pyth Brent), not checked against rules text for MON.

## Sources
- `research/notes/p1-samestrike-lock-scan-2026-12-30.md` (+ .out.txt, near-miss script and output, subagent blind re-derivation matched)
- `research/notes/p1-history-rerun-brent-2026-12-27.md`: the model leg on hourly history loses.

## Re-open test, 2027-01-01 (Quant P1)
Run on 3,598 frames including the two-minute near-close frames after the 12-31 22:00Z triple close: 0 locks of 2,294 same-strike and 119,450 nested pairs; best net -1c; 0 closes against the bar of 5. Blind re-derivation identical. Stays killed. `research/notes/p1-lock-fine-and-1231-gates-2027-01-01.md`.
