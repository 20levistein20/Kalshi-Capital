# P8: how big is the prize in a state-level fair for the 45 state AAA daily-change books? (Quant P8, 2026-12-25)

No edge claimed, nothing seated, no quote used. Code `research/notes/p8-state-aaa-drift-2026-12-25.py`, output `...out.txt` (read-only on `data/meta/settle_values.json`; protocol in the script docstring, fixed before the numbers were read). Re-implemented blind by a second subagent that read only the settle file: every number below matched (medians, sds, bucket shares, both correlations, log loss, Brier).

## Why
The 12-21 PM note shelved MAKER-813's finding (takers on the state books earn 6-8c) because "a taker needs a state-level fair that is not the book; the AAA state pages are blocked here". The AAA settlement print itself is a checked source of state history (`settle_values.json`, 45 states x 6 days). Question: does a public-drift fair, built only from the previous day's prints, beat a uniform fair?

## Result (6 days, 5 scored; the unit of independence is the day)
- The day dominates: cross-state median change -0.82, -0.81, +0.20, +0.01, -0.57, -0.81c (12-20..12-25); sd 0.61, 0.91, **3.93, 2.86**, 1.09, 0.81c. 12-22 and 12-23 were a regime jump (mean +1.64 and +0.91c, 33% and 27% of states in LI), 12-20/21/25 were quiet and almost all SD/MC.
- Persistence is weak: day-median vs previous day r = 0.19 (n = 5 pairs); a state's deviation from its day's median vs the previous day's r = 0.35 (n = 220 pairs, but per day 0.23, 0.01, 0.79, 0.08, 0.35: one day carries it).
- Scores, days 21-25, 220 state-days, log loss / Brier: uniform 1.609 / 0.800; normal around the previous day's median, sd 1.70: 1.602 / 0.803 (no better than uniform); previous day's bucket shares: **1.528 / 0.758** (better on 3 of 5 days, worse on 12-22 at 2.049 and 12-24).
- So a no-model "yesterday's shares" fair gains 0.08 nats over uniform, entirely from the three quiet days, and loses badly on the day the regime changed. That is a statement about 5 days.

## What it does and does not say
- It does NOT test an edge: the state books are not in `data/episodes` (49 series recorded, no `KXAAAGASCD*`) and `data/snaps` is not in this sync, so nothing here is compared with a quote. MAKER-813's own markout (-7.08c for makers) stands.
- The size of the prize is bounded by the regime: a fair that is sharp on quiet days is wrong by 2-4 sd on jump days, and the books priced 12-22/23 (LI at 33% and 27%) somehow; whether they priced the jump before it printed is untested.
- Next test that would be real: record the state books (ops request to Engineering: keep `KXAAAGASCD*` frames at 09:00-09:36Z, the last frames before the ~10:02Z close, in the episode archive) and score the book's mid against F2 per day; pre-register that it needs 10+ quiet days and 2+ jump days. Left to P4 (series owner) and OVERREACT-828; nothing for P8 to seat.
- Not reproduced: the five missing states on 12-25 (40 of 45 printed at 10:00Z); the 12-22/23 jump cause (not looked up).
