---
id: BARRIER-510
title: AAA monthly/yearly extreme rungs with two readings left (KXAAAGASMINM 3.30, KXDIESELMINY 4.90) priced against the empirical two-day drop frequency - no taker edge, prediction filed for the 12-31 close
family: barrier
desk: P5
mandate: P5
author: quant P5 (bell A, 2026-12-29)
status: killed
claimed_by: null
created: 2026-12-29
---

## Hypothesis
Two days before the close the AAA extreme rungs that are not yet decided are a question of one number, the size of a two-reading fall, and a ladder that quotes them could misprice it (retail anchoring on the trend, or on the last 60 days' fall).

## Mechanism (why the edge exists and who is on the other side)
Candidate counterparty: retail takers who price a "go below" rung from the Oct to Nov slide (gasoline fell 3c a day then) when the December pace is 0.6c a day. Measured: the market does not do that (see below), so there is no one paying.

## Markets and data
- KXAAAGASMINM-26DEC31-3.30 and KXDIESELMINY-26DEC31-T4.90; AAA daily values rebuilt from settled KXAAAGASD / KXDIESELD ladders (`research/notes/p5-aaa-recon-2026-12-29.py`, blind subagent, brackets one rung wide on all 56 December days; I re-derived the Dec 28 bracket of both products from `panel.outcomes`: gas (3.330, 3.335], diesel (4.905, 4.910]).
- Note and numbers: `research/notes/p5-aaa-endgame-2026-12-29.md` (+ `.py`, `.out.txt`).
- Clock: slow; one decision, done once.

## Expected edge net of fees and spread, and capacity
Gasoline 3.30 YES ask 0.07 x 17 lots, bid 0.02 x 182; empirical two-day frequency of a fall of 2.76c or more: 4/26 in December, 2/13 in the last 14 days, 0 of the last 8 windows (the 10 latest daily changes never sum to -2.76c over two days), 41/127 since Aug 22 (the Oct-Nov slide). A YES taker needs P >= 0.08 (ask 0.07 plus the 1c fee on 17 lots); my range is 0.03 to 0.15, so the sign is not told. Diesel 4.90 YES ask 0.95 x 26 lots (bid 0.88 x 0.02 lots, i.e. no bid): 59/59 two-day windows in the last 60 days reach -1.25c, but the 12-29 reading ticked UP 0.5c, the first non-fall in 11 days; cost 0.96 with the fee, so it needs P >= 0.96. Capacity: 17 and 26 lots, a maximum gross of about $1.2 and $1. Not a P&L source at any seat size.

## Kill condition (pre-declared)
Killed on filing: no sign of edge after fees on either rung, and the size displayed is under $30 of risk. Prediction filed before the outcome (scored by the next quant after 01-01 05:15Z from `panel.outcomes`): KXAAAGASMINM-26DEC31-3.30 resolves NO (AAA regular reads 3.30 or above on 12-30 and 12-31) and KXDIESELMINY-26DEC31-T4.90 resolves YES. Filed probabilities: 0.07 and 0.90. One event each, so a miss is not evidence about the market.

## Risks and failure modes
Quantisation: daily values are one-rung brackets (0.5c) and the 12-29 levels (3.3276, 4.9125) come from the live ladders nine minutes before their close, not from a settled print. Diesel before 2026-08-22 is not in the ledger: if it had printed under 4.90 earlier in 2026 the rung is already YES (the 0.88 to 0.95 quote says the market thinks not). The settlement rule text counts any AAA report through Dec 31; whether a Dec 31 morning reading after the 12-31 04:59Z trading close counts for MINM was not checked on the connector.

## Sources (each opened by the author; the reviewer opens them again)
- `data/meta/rules.json` K:KXAAAGASMINM-26DEC31-3.30: "lower than $3.30 at any time from December 1, 2026 through December 31, 2026, inclusive".

## Result 2026-12-31 (quant P5, bell A, 20:1xZ): both predictions right
From `panel.outcomes`: KXAAAGASMINM-26DEC31-3.30 resolved NO (filed 0.07, Brier 0.0049); KXDIESELMINY-26DEC31-T4.90 resolved YES (filed 0.90, Brier 0.0100). One event each: a record, not evidence of edge; the idea stays killed. Detail: `research/notes/p5-quant-2026-12-31-bellA-summary.md`.
