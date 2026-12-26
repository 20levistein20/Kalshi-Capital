# Independent audit: P4 AAA last-hour shoulder NO (2026-12-26)

Code: `p4-shoulder-audit-2026-12-26.py` (own implementation; reads only `engine.panel.history_frames` and
`panel.outcomes`; output in `.out.txt`). Staleness cross-check: `.xcheck.py` / `.xcheck.out.txt`.
Blind to prior desk notes. Candle frames only (yb/ya = closing bid/ask of the hour, depth unknown).

## Setup
- KXAAAGASD + KXDIESELD, strike type `greater`, both sides quoted, spread <= 5c, YES mid 10-25c.
- Entry: last candle frame with 0.5 <= hours-to-close <= 1.5; buy NO at 1 - yb; hold to the panel outcome.
- Fee per contract = ceil_to_cent(0.07 x 100 x p(1-p)) / 100 (about 0.88c at 85c).
- Close day = UTC date of the close = the ticker date. Gas closes 03:59Z/04:59Z; diesel 05:59Z (Aug-Oct), 03:59Z, 04:59Z.
  Per-day value = mean of that day's event nets. t = mean/(sd/sqrt(days)) over close days.
  (Grouping by ET calendar date instead puts gas and diesel on separate days: 59 days, t ~ +3.9. Both in the .out.txt.)

## Result, window 0.5-1.5 h (every frame used is 59 min before the close)
| rung rule | events | days | net c/event | net c/day | t (day) | losing days | YES hits | avg mid | avg NO px | break-even YES hit |
|---|---|---|---|---|---|---|---|---|---|---|
| first in-band rung above ladder centre (= lowest in-band strike) | 67 | 56 | +9.65 | +8.89 | +2.98 | 3 | 3/67 = 4.5% | 16.2c | 85.0c | 14.1% |
| bot rule (max edge, shrink 0.5, edge >= 3c, px <= 92c) | 64 | 53 | +9.74 | +8.95 | +2.83 | 3 | 3/64 = 4.7% | 16.5c | 84.7c | 14.4% |
| mean of all in-band rungs, per event | 67 (70 rungs) | 56 | +9.40 | +8.73 | +2.93 | 3 | 3/70 = 4.3% | 16.0c | 85.2c | 13.9% |

Ladder centre = highest strike whose best-estimate YES price (mid, else the lone side) is >= 50c. "First rung above centre"
turned out identical to "lowest in-band strike" in all 67 events.
Losing days (same 3 for every rule; each is a YES hit on the chosen rung):
- 2026-10-05 KXAAAGASD strike 4.365, yb 0.21 / ya 0.23: -80.2c
- 2026-10-24 KXDIESELD strike 6.335, yb 0.20 / ya 0.21: -81.1c
- 2026-11-05 KXAAAGASD strike 4.100, yb 0.14 / ya 0.15: -86.9c

Exact binomial P(<= 3 hits | true rate = break-even 14.1%) = 0.011. Day-bootstrap 95% CI of the mean daily net: [+2.5, +14.0]c.
**It reproduces: +9.7c/event, +8.9c/day (claim about +8c), 56 close days, 3 losing days.**

## Where it is thin
- Only 3 losses. Each costs about 8 average wins, so the +9c is sensitive to the count of YES hits.
- First half (before 2026-10-08): 39 events, 1 hit, +11.5c/event, t 3.1. Second half: 28 events, 2 hits, +7.2c/event, t +1.45,
  P(<=2 hits | break-even) = 0.22, bootstrap CI [-3.5, +14.9]c: not distinguishable from zero by itself.
- Gas alone +9.2c (t 2.6, 2 losing days); diesel alone +10.2c (t 2.9, 1 losing day).
- By mid bucket (all in-band rungs): 10-15c: 1/36 hit, +7.4c; 15-20c: 0/13, +15.2c; 20-25c: 2/19, +8.8c. Small cells.

## (a) Stale candle quote?  No, on the evidence available.
- Frame times are hour ends; every close is at :59, so for EVERY observation (all 67 first rungs, 64 bot rungs, all 70 in-band rungs)
  the minutes between frame time and close is exactly 59 (min = median = max = 59.0). The 1.5-2.5 h frame is exactly 119 min.
  The candle ending at ts is the hour [ts-60, ts]; its closing bid/ask is the quote as of ts, never before the last 0.5 h.
- 65 of the 67 first-rung quotes come from a candle with trades in that same hour (2 had none: +13.6c, immaterial).
  Mean |mid - last trade of that hour| = 1.6c; mean spread 2.4c.
- Limits: sizes are unknown (0), so fill depth at 1-yb is untested; candles show a closing quote, not a fill. I could not compare candle
  closes against recorded frames: the candle history ends at 2026-12-19 04:00Z, and no market has both within 150 s
  (`.xcheck.out.txt`: 0 pairs).
- A selection note: two-sided means the candle had a non-null closing ask; many deep rungs show a bid and no ask. That is part of the claimed rule, but I did not test how it filters.

## (b) Hour before, and trimmed ends
| entry window | sample | events | days | net c/event | net c/day | t (day) | losing days | hits |
|---|---|---|---|---|---|---|---|---|
| 0.5-1.5 h (59 min) | all | 67 | 56 | +9.65 | +8.89 | +2.98 | 3 | 3 |
| 0.5-1.5 h | skip first 5 and last 5 close days | 57 | 46 | +8.94 | +7.83 | +2.17 | 3 | 3/57 |
| 1.5-2.5 h (119 min) | all | 80 | 62 | +7.96 | +7.68 | +2.63 | 5 | 5/80 |
| 1.5-2.5 h | skip first 5 and last 5 close days | 70 | 52 | +9.83 | +10.14 | +4.28 | 3 | 3/70 |
(Same picture with the bot rule and the mean-of-rungs rule; see `.out.txt`.)
It survives both: the sign and size hold at the earlier hour (the two earliest/latest-edge losers 2026-08-31 and 2026-12-18 fall at 1.5-2.5 h and are removed by the trim),
and trimming the ends costs about 1c/day at 0.5-1.5 h. After trimming, the 0.5-1.5 h bootstrap CI is [0.0, +14.0]c (bot rule [-0.6, +14.3]c) and t about 2.0-2.2.

## Bottom line
Numbers reproduce (slightly better than the claim). No staleness artefact: the quotes are the closing quote of the hour ending 59 min before close.
The edge is a 3-loss record: 3 YES hits in 67 against 14.1% needed to break even (p about 0.01), with the second half of the sample and the trimmed sample statistically weak (t 1.5-2.2).
It is a lead on candles, not proven size: depth at the bid is unknown.
