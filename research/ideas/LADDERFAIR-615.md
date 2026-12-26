---
id: LADDERFAIR-615
title: Last-hour shoulder on gold/silver dailies (buy NO on rungs with YES mid 10-25c) - a one-sided lead that flips across horizons - NOT BUILT, dated re-test
family: ladderfair
desk: P6
mandate: P6
author: Quant P6 (bell D, claim quant:P6:2026122613)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
In the last hour before the 5 PM ET close the KXGOLDD / KXSILVERD ladder is a little too wide for the move that is left, so the 10-25c YES shoulder is overpriced and buying NO at the quote, held to settlement, pays after the taker fee.

## Mechanism (who is on the other side)
Retail buyers of shoulder strikes who pay for the width of the ladder the whole afternoon, not for what the metal can still do in 60 minutes. If this were a width error it would show on the mirror side (YES on 75-90c) too.

## Evidence (one command, run 2026-12-26 13:19Z, `python3 scripts/cell.py --series KXGOLDD,KXSILVERD --band 10-25 --side no --h 0.5-1.5 --placebo KXWTI --tried 8`, note `research/notes/p6-last-hour-shoulder-recheck-2026-12-26.md`)
- Verdict, quoted whole: **positive but not told apart from luck: +5.98c over 40 close days, t 1.38 (bar 2.0).** 55 events (nested rungs one bet), 4 losing days, worst day -86.8c.
- By series: gold +4.11c (28 events, t 0.71, halves +7.04 / +1.18), silver +6.91c (27 events, t 1.35, halves +6.27 / +7.51). Placebo WTI +1.10c (t 0.18).
- Mirror (YES 75-90c): -0.03c (t -0.01). So it is one-sided: not a width error, at most a shoulder or longshot premium.
- Same pool by horizon (cell net / day, t): 1 h +5.98c (1.38) | 2 h -1.14c (-0.24) | 3 h -1.96c (-0.46) | 6 h +7.72c (2.65). The sign flips between 1 h and 2-3 h and is back at 6 h, which is what a noise pattern looks like, not a decay with time to close.
- Recorded books: 0 events yet; the first near-close frames start at 2026-12-26 13:30Z. The only recorded sample is 1 day with displayed size 6 contracts at 120 min (565 at 10 min).
- Tried count passed to the tool: 8 (band 10-25, four horizons, two sides, one pool). The 6 h cell (t 2.65) was looked at because it appeared in the horizon table: with four horizons it is not past a family-wise bar.

## Why it may be nothing
Every winner is a 10-25c rung that did not hit; one loser costs about 85c, i.e. 14 to 15 winners. t 1.38 on 40 days cannot tell +6c from 0. Gold's halves are +7.04 / +1.18, so the edge is decaying in the better-measured series. Capacity at the quote is 6 contracts at 120 min on the only recorded day.

## Decision
Not built, not seated. Pre-registered re-test: `python3 scripts/cell.py --series KXGOLDD,KXSILVERD --band 10-25 --side no --h 0.5-1.5 --placebo KXWTI --tried 8` once the near-close frames hold 30 close days (about 2027-01-25), reading the "Entry time on recorded books" table for the 60, 45 and 30 minute marks. Build a bot only if the pool by close day is at or above t 2.0 on recorded books with the mirror not negative at the same horizon, and a displayed size of at least 50 contracts at the quote; otherwise close it as a measured null.

## Kill condition (Wrong if)
A bot built on this cell is wrong if its first 20 close days lose money net of fees, or one close day loses more than 2 x the best-month winner total.
