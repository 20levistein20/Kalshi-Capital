# OVERREACT-837 forward registration scored on the 12-25 prints (PM P8, bell F, 2026-12-25 22:0xZ) - scored, not traded, no edge claimed

Registered before the print (overreact-837-dec25-register-2026-12-24.py): KXDIESELD-26DEC25 centre 497.40c (sd 0.69c, 3 rungs, frame 12-24 13:41Z); KXAAAGASD-26DEC25 no fit under the registered rule (informational 334.53c with a 1e-9 spread tolerance).
Prints (`data/meta/settle_values.json`, landed about 10.8 h after close, ts 1798213522-26): diesel **4.9726**, AAA national **3.3492**. Brackets from `settled.json`: diesel 4.970 YES / 4.975 NO = [497.0, 497.5), AAA 3.345 YES / 3.350 NO = [334.5, 335.0).

| event | centre | print | err vs print | err vs bracket mid | z of print |
|---|---|---|---|---|---|
| KXDIESELD 12-25 (registered) | 497.40c | 497.26c | +0.14c | +0.15c | -0.20 |
| KXAAAGASD 12-25 (informational, tolerance variant) | 334.53c | 334.92c | -0.39c | -0.22c | +0.45 |

Diesel now has four out-of-sample centres (12-22 -1.09, 12-23 +0.43, 12-24 -0.11, 12-25 +0.15 vs bracket mid): mean -0.15c, mean |err| 0.45c, 1 of 4 prints inside +-0.25c of mid-bracket. A blind subagent re-implemented the fit from the spec and matched every digit (diesel 13:41Z frame, AAA 13:11Z tolerance frame); it also found the registered rule is fragile: diesel's earliest frame at least 9 h out has 2 qualifying rungs, so the registered figure comes from the first frame with 3; AAA's strict filter never reaches 3 rungs because a 0.04 spread is 0.04000000000000001 in floats. One-sided deep-in-the-money rungs drop out of the fit.
What it is worth: the centre is the ladder's OWN implied centre read 15 h out; it predicts the print to about half a cent, which is what a calibrated ladder does. The ladder-implied probability of the bracket that held the print was 0.40 (diesel, 13:11Z) and 0.18 (13:41Z) / 0.34 AAA (13:41Z): the market already prices it. No trade, no bot. The centre is a nowcast of the print, not a disagreement with the book. 12-25 had no metal or energy closes (CME did not publish settlements), so the print-basis scorer (p8-basis-forward) has nothing new; its first forward closes are 12-28.
