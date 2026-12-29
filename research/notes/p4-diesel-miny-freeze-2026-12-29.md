# KXDIESELMINY T4.90: a year-low touch market priced on 10-day drift while the daily ladder says half that (FREEZE, 2026-12-29 18:15Z)

Paper only; read-only on `data/`. Script `p4-diesel-miny-freeze-2026-12-29.py` (output `.out.txt`; `python3 -I`, run from the repo root); `--score` after the 12-31 print. Written before the 12-30 and 12-31 prints exist.

**Rule (connector `get_market`, 12-29 18:11Z):** YES if the AAA national diesel average is below $4.90 "at any time from Issuance through December 31, 2026, inclusive". Prints so far: 12-28 4.9074, 12-29 4.9125. So YES needs the 12-30 or the 12-31 print under 4.90. The year's low before 08-22 is not in the ledger, but T4.70 and below sit at 0.01, so the touch has not yet happened.

**Quotes at 17:41Z:** MINY T4.90 YES bid 0.76 x 25 / ask 0.84; NO ask 0.24. The 12-30 daily ladder (`KXDIESELD-26DEC30`) puts P(print > 4.900) = 0.925: centre 4.9048, sd 0.35c from 3 rungs (a thin fit), i.e. P(12-30 under 4.90) about 7.5% and an expected move of -0.77c.

**Frozen model (pre-declared):** D30 from the ladder fit, D31 = D30 + N(m, 1.31c), three drifts m fixed in the docstring.

| drift m for 12-31 | P(YES) | fair NO | edge of buying NO at 0.24 |
|---|---|---|---|
| A: ladder-implied (-0.77c) | 0.60 | 0.40 | +0.16 |
| B: zero | 0.40 | 0.60 | +0.36 |
| C: last-10 mean (-1.66c) | 0.81 | 0.19 | -0.05 |

**Reading.** The 0.80 YES price equals drift C: the market assumes the 10-day slide (mean -1.66c, last three changes -3.76, -0.47, +0.51) carries through two more prints. The same market's daily ladder expects -0.77c for 12-30, and the retail margin over the diesel perp has stopped compressing (perp flat 3.19 to 3.20 since 12-10; gap 1.71). Two of three pre-declared drifts say NO is cheap; the one the price implies says it is fair. **This is a record, not a seat:** one expiry (n_eff 1), 25 lots shown on the bid ($6 of risk), the D30 fit rests on 3 rungs, and a -1.66c print tomorrow settles it. P5 filed the opposite prediction (YES, 12-29 endgame note); both get scored.

**Scoring rule:** after the 12-31 print, `python3 -I research/notes/p4-diesel-miny-freeze-2026-12-29.py --score`. NO win rate of drift A/B/C is 1 observation: it can kill "the ladder drift is right" only if it resolves YES at a 12-30 print under 4.90 despite the 7.5%; otherwise log it.
