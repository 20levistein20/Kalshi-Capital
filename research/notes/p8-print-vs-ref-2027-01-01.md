# P8: settlement print vs perp `ref`, eight closes and a forward score of the 12-25 basis rule (2027-01-01, research only, no edge claimed, nothing seated)

Author: quant, desk P8 (bell C, claim quant:P8:2027010102). Reruns the 12-25 study unchanged on the four closes that came after it (12-28 to 12-31). Reproduce: `python3 -I research/notes/p8-print-vs-ref-2026-12-25-A.py > research/notes/p8-print-vs-ref-2027-01-01.out.txt` (same script, byte-for-byte; 50 observations, 0 conflicting tape rows), then `python3 -I research/notes/p8-print-basis-rule-2027-01-01.py` (output `p8-print-basis-rule-2027-01-01.out.txt`).

## 1. Gold: OVERREACT-824 is KILLED
print minus `ref` on 8 distinct closes (12-21, 22, 23, 24 18:45Z, 28, 29, 30, 31): -0.53, -0.06, +0.25, +0.19, -0.10, +0.05, +0.11, +0.61 dollars; mean +0.065, sd 0.33, 95% t interval (df 7) **-0.21 to +0.34**. Print minus perp last: mean -2.95, same sign on 8 of 8. The idea's kill line was "n >= 6 and CI upper bound < +$0.75" on the estimand d_ref: n = 8 and the upper bound is +0.34. (The idea's scorer fixes sigma at 1.5 on interval-censored brackets; here the prints are exact, so I used the plain t interval. The result does not depend on it: even the point estimate is 0.07 against a +0.75 bar.) Gold `ref` is the right anchor; the +$1.1 hypothesis is closed. Silver (+0.005, sd 0.012) and copper (+0.0004, sd 0.0023) also sit on `ref`: metals pooled +0.7 bp, sd 2.8 bp, n = 24.

## 2. Brent and natgas: the 12-25 basis was a roll effect and it is gone
Print minus `ref` by close, in order: Brent -0.59, -0.65, -0.47, -0.62 (12-24 frozen quote), then -0.13, -0.06, +0.01, +0.05 (12-31, quote frozen 6917 s); natgas -0.083, -0.076, -0.063, -0.067, then +0.003, +0.025, +0.046, +0.064. The 12-25 note measured -65 bp (Brent) and -230 bp (natgas) on 4 of 4 closes and put it down to a contract-month mismatch; it shrank to a few bp on Brent and flipped sign on natgas after the holiday. That is the roll-weight mechanism OVERREACT-812 predicted. I did not test the mechanism; I only report that the basis is not constant.

## 3. The 12-25 forward rule, scored: "fair = ref + (last fresh print - last `ref`)"
Consecutive fresh closes only (quote frozen under 600 s on both). Error = print minus the rule's fair; RMS:

| underlying | n | ref alone | rule | reading |
|---|---|---|---|---|
| Brent | 4 | 0.402 | 0.107 | rule wins, but 2 of the 4 pairs (12-22, 12-23) sit in the old -0.6 regime, so it is the basis, not the rule, doing the work |
| natgas | 5 | 0.0576 | 0.0171 | same: the basis drifted -0.07 to +0.06 and the rule tracks it |
| gold | 7 | 0.267 | 0.312 | ref alone wins |
| silver | 7 | 0.0131 | 0.0187 | ref alone wins |
| copper | 7 | 0.0023 | 0.0031 | ref alone wins |
| WTI | 5 | 0.398 | 0.705 | ref alone wins (12-30: -0.77) |

Where `ref` has no basis the rule adds the previous close's noise to the error (RMS x1.2 to x1.4: 0.312/0.267, 0.0187/0.0131, 0.0031/0.0023); where the basis is real and moving (Brent, natgas, across the roll) it helps. n = 4 to 7 per underlying in one holiday week: **descriptive, no p-values, no bot rule follows**. The desk's practical reading: a Brent or natgas fair should be checked against the last settled print (a stale-`ref` alarm), not corrected by it, and after the roll `ref` alone is within a few bp.

## 4. Limits
8 closes, 12-21 to 12-31, one holiday week. Frozen-quote closes (Brent 12-24 and 12-31, WTI 12-24/12-31, natgas 12-24) are in the table but excluded from the rule pairs. WTI 19:30Z weeklies counted as their own observations. Nothing here touches engine, `data/` or another desk's files.
