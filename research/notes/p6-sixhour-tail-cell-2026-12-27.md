# P6: the 6-hour version of the daily-ladder "sell the upper tail" cell (gold + silver), checked for drift, capacity and neighbours (quant, bell C, 2026-12-27)

Measurement only. Nothing built or seated; nothing outside `research/` and `pods/P6/NOTES.md` touched; no account tools. Cell numbers come from
`python3 scripts/cell.py --series KXGOLDD,KXSILVERD --band 10-25 --side no --h 5.5-6.5 --horizons 4,5,6,7,8,10,12,16 --placebo KXWTI,KXCOPPERD,KXBRENTD --tried 4 --no-write`
(candle quotes from Kalshi's own history, taker fee included, nested rungs one bet, one UTC close day one observation). The drift bound is
`research/notes/code/p6_sixhour_drift_bound.py` (+ `.out.txt`, `python3 -I`, deterministic).

## Why
The seat bar the PM set on 12-27 (bell B) for the shoulder-NO cell was: recorded books show 20+ contracts AND the pool reaches t 2 on 60+ close days. The 0.5-1.5 h cell
has 41 close days (t 1.46). `cell.py`'s horizon table shows the same cell at 6 h has 67 close days. Nobody had read it. I looked at it once, with the neighbours.

## Result (buy NO on a rung with YES mid 10-25c, spread <= 5c, hold to settlement)
| hours to close | close days | NO 10-25c (sell upper tail), net/day, t | mirror YES 75-90c (sell lower tail), net/day, t |
|---|---|---|---|
| 4 | 66 | -1.94c, -0.45 | -1.79c, -0.42 |
| 5 | 67 | +2.77c, 0.77 | -2.77c, -0.64 |
| **6** | **67** | **+7.34c, 2.65** (halves +8.60 / +6.11; 9 losing days; worst day -86.4c) | +2.24c, 0.65 |
| 7 | 67 | +4.87c, 1.56 | -2.62c, -0.68 |
| 8 | 67 | +5.61c, 1.94 | -4.22c, -0.97 |
| 10 | 66 | +0.38c, 0.11 | -8.09c, -1.80 |
| 16 | 67 | +0.70c, 0.21 | -13.15c, -2.70 |

Per series at 6 h: gold +8.24c (t 2.88, 66 events), silver +6.37c (t 1.95, 67); both halves positive in both. Placebo series, same cell: WTI -5.46c (t -1.27), Brent -3.31c (-0.69), copper ladder +0.89c (0.23).
Verdict line from cell.py, whole: "holds on candle quotes: +7.34c a contract, t 2.65, 9 losing of 67 close days, worst -86.4c, halves +8.60c / +6.11c. A lead to confirm on recorded books, not a seat on its own."

## What it is and is not
1. **It is a block, not one lucky hour.** Windows centred 5, 6, 7 and 8 h out are all positive (+2.8, +7.3, +4.9, +5.6c); it fades by 10 h and is negative at 4 h. A 1-hour artefact would not show a ridge.
2. **It is one-sided, so it is not a width error.** The mirror (sell the lower tail) is positive only at 6 h (t 0.65) and negative at 4, 5, 7, 8, 10, 16 h (-13c, t -2.7 at 16 h). A ladder that was simply too wide would pay both wings. This is the same signature as the 0.5-1.5 h cell and as the 12-27 audit's finding.
3. **The sample's downtrend explains part, not all.** Gold -18.0% and silver -41.1% over the 107 days of perp candles. `p6_sixhour_drift_bound.py`: the mean 6 h drift alone moves P(YES) on a rung at the cell's mean mid (z about 0.96) by **1.6c (gold) and 1.9c (silver)** (trend-only 1.7 / 2.0c). That takes the 7.34c to about 5.5c and t from 2.65 to roughly 2.0 (scaled, not re-scored). The 1/2/3 h cells show the rest is not a stable premium (negative at 2 and 3 h on the same days).
4. **Multiplicity.** 4 horizons in the cell.py table + the 4 neighbours I added = 8 looks, one band, one side; the pre-existing lead (0.5-1.5 h) counts as a ninth. At 8 looks a t of 2.65 is p about 0.008 two-sided per look, about 0.06 family-wise (Bonferroni). After the drift adjustment it does not survive. So: not told apart from luck, again.
5. **The recorded books say the money is dust.** 4 recorded close days, 7 events, 8 rungs: net -9.05c a day (one -84c day, 12-23, on the gold and silver daily), displayed size at the quote taken **median 13, 10th percentile 0 contracts**. At 13 lots and ~5.5c (post-drift) the expected take is about $0.70 an event, $1-2 a day with gold and silver together; the paper engine fills half of what is displayed. A real +5c is worth less than the cost of a seat (a Rookie slot, and a -86c-per-contract tail day that costs $11 at 13 lots but $26 at the 30-lot size the shoulder bot would use).

## Verdict
**Lead, not a seat.** It meets the t bar on 67 days only before drift, multiplicity and the one-sided pattern are taken into account; it fails the capacity bar by an order of magnitude. It adds one fact to the shoulder-NO file: the effect is not confined to the last hour. It does not change the 12-27 decision (do not seat `p6_gold_silver_shoulder_no`).

## Tried (honest count)
Horizons 1, 2, 3, 6 (cell.py default) + 4, 5, 7, 8, 10, 12, 16; one band (10-25), one side, two series, three placebos. No parameter was tuned; the 6 h row was picked because it was the largest, which is the selection effect point 4 charges for.

## Next
- Re-run the exact command above after about 20 more close days (about 2027-01-16: 87 close days) and again at 60 recorded days; read the SIZE row first (it must reach 20+ at 6 h), then t on the drift-adjusted cell.
- Needs a forward test, not a bot: log the 6 h rung quotes of KXGOLDD/KXSILVERD each close day and score the cell at settle. No order needed for that.
