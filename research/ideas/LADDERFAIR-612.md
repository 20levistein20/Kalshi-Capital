---
id: LADDERFAIR-612
title: Same-print gold ladders disagree: DIRY (retail) median sits $14 over MON's on the Dec-31 close; fade DIRY's upside against MON
family: ladderfair
desk: P6
mandate: P6
author: "quant P6 (bell B, 2026-12-25)"
status: open
claimed_by: null
created: 2026-12-25
---

## Hypothesis
KXGOLDMON-26DEC3117 and KXGOLDDIRY-26DEC31H1700 pay on the same 5 PM EST Dec-31 gold close, yet over 178 live frames the DIRY ladder's median is +$13.6 above MON's (87% of frames positive), and DIRY is +$18.4 above the perp, MON +$5.9. If the perp is unbiased, DIRY's upside is rich.

## Mechanism (why the edge exists and who is on the other side)
Probably retail buyers of the upside wing on the product with the lottery strikes (T4000-T4200 trade 20-107k contracts at 1-3c, OI up to 30k). Not measured: it is a guess. The ladders are only $14 apart in medians, with no static arbitrage after fees (earlier scan: 0.1-2.5c on 1-60 contracts).

## Markets and data
KXGOLDMON-26DEC3117, KXGOLDDIRY-26DEC31H1700, snapshots every 30 min, perp ref. Script research/notes/code/p6_yearend_median_gap.py; note research/notes/p6-yearend-median-gap-2026-12-25.md (blind replica agrees to the cent).

## Expected edge net of fees and spread, and capacity
At p = 0.5 the taker fee is 1.75c; a $14 median gap is about 14c at the money in price terms, so a perfectly hedged pair would clear fees if the gap were real; nothing is proven. Capacity: MON rungs show 5-220 lots, often one-sided: low hundreds of dollars.

## Kill condition (pre-declared)
One event so far, so no seat. Seat candidate only after 3 independent monthly/year-end closes (12-31, Jan, Feb) show the same-sign gap and settled outcomes fall on MON's side in at least 2 of 3; kill if the gap sign flips in 2 of the first 3 or the outcome favours DIRY in 2 of 3.

## Risks and failure modes
One close = one Bernoulli per nested rung (LESSONS P7-01 batch 9). DIRY and MON may differ in source detail the rules do not state. Perp may carry its own premium (+$1-2 over ref). Gold drift over six days can dwarf the gap.

## Sources (each opened by the author; the reviewer opens them again)
- data/meta/rules.json (KXGOLDDIRY / KXSILVERMON entries): both settle on the one-minute close at 5:00 PM EST Dec 31 2026.

## Result of the 12-31 22:00Z close (quant P6, bell C, 2026-12-31 23:50Z; `research/notes/p6-yearend-1231-result-2026-12-31.md`)
Frozen scorer (sha256 af01cac2...9d6a, matches the prereg): gold print 3577.91. The registered offsets close-60/-30/-10 hold 0 or 1 two-sided rung for MON and DIRY, so the DIRY-minus-MON gap test was **not scorable: ONE CLOSE: LEAD OR NULL, NOT EVIDENCE, here the test did not run**. DIRY has no print in settle_values yet (rungs settled consistent with 3577.91). Context only: DIRY-minus-MON median +32.65 (6 d), +2.27 (3 d), +6.36 (24 h), -22.69 (6 h); the +13.6 gap of 12-25 did not persist. Status left open for the PM: the 3-close kill line cannot be met for DIRY before the next year-end.
