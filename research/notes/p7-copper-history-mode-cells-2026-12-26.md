# P7 copper: history-mode replay of the desk's bots and three more cell checks (2026-12-26, quant, bell A)

Measured nothing new that supports a seat. Numbers, as run today on tick 298 data (history to 2026-12-17 22:00Z).

## 1. The desk's three copper ladder bots on Kalshi's own history (`backtest.py <file> --mode history --series KXCOPPERD`)
| bot | steps | fills | pnl | verdict line (whole) |
|---|---|---|---|---|
| p7_copper_horizon_fair (LADDERFAIR-717) | 2060 | 0 | 0.0 | no closed bet: nothing shown |
| p7_copper_ladder_fair_m1 (LADDERFAIR-701 m1) | 2060 | 0 | 0.0 | no closed bet: nothing shown |
| p7_copper_ladder_fair (P7-01, retired) | 2060 | 0 | 0.0 | no closed bet: nothing shown |
All three: 2,059 hourly frames, 1,282 rungs on 53 KXCOPPERD events, 20-lot depth ASSUMED, taker only. The tool's own
line applies: each source reads perps or `ref`, history frames carry none, so 0 fills says nothing about them.
**History mode cannot judge any P7 copper bot as written.** A copper bot that could be judged there would have to price
from the ladder, the clock and outcomes only; the desk's PIT note (p7-hist-pit-copper-2026-12-25) already measured that
fair (leave-one-out entries +0.34c on 56 entries / 28 clusters, t +0.07), so a bot of that kind has no edge to carry.

## 2. Three cells run with `scripts/cell.py` (`--tried 3`, last frame 0.5-1.5 h before the close)
| cell | close days | verdict (code) | note |
|---|---|---|---|
| KXCOPPERW NO, YES mid 0-10c | 11 | not evidence yet: 11 close days, 20 needed | the NO side of the weekly wing |
| KXCOPPERW NO, YES mid 10-25c | 5 | not evidence yet: 5 close days, 20 needed | |
| KXCOPPERD YES, mid 75-90c | 16 | not evidence yet: 16 close days, 20 needed | mirror NO 10-25c: +1.90c a day, t 0.23, 2 losing days, worst -89.7c, halves -12.43c / +14.64c |
Observed, not claimed: the weekly 0-10c cell's mirror (YES 90-100c, one hour out) shows +2.17c a day on 12 days with 0
losing days; with no loss the t of 6.45 is not a measure. LADDERFAIR-718 already refuted that favourite cell on 316
pooled history events (-0.5c, t -0.56), and the weekly copper ladder is 12 closes. No seat; recheck at 20 close days.

## 3. What is open (all date-gated, unchanged)
12-27 23:00Z copper perp reopen, then the horizon scorer on fresh closes; 12-29 Hormuz; 12-30 EIA/SPR/rigs; 12-31
EIA October print and the copper month-end close.
