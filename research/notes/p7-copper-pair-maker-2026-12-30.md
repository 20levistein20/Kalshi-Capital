# P7 copper pair maker (MAKER-701): replay on the recorded two-minute books, 2026-12-30

Quant P7 developer (subagent). Paper only, read-only on `data/`. File: `strategies/p7_industrial/p7_copper_pair_maker.py`; idea: `research/ideas/MAKER-701.md` (full variant log). Nothing is seated; the PM decides.

## Verdict: NULL on this evidence (no edge shown; not seat-ready). The sample is too small to be a measured null of the mechanism
- The gate says SHIP (first run). The replay says the file LOSES: -4.97 (volume), -4.29 (strict), -5.92 (volume, perp-lag 1), -5.24 (strict, perp-lag 1). Volume and strict agree in sign and size within 0.7; the lagged runs are lower; all four are negative, so there is no UPPER-BOUND-only result to explain away.
- The hypothesis (matched YES+NO pairs lock the spread) is not shown: in the baseline replay **5 of the 56 maker lots bought** ended as a matched pair held to settlement, and that one pair (YES 0.71, then NO 0.05 after copper rose) was a lone leg's gain locked by a cheap completing bid (+24c a pair), not a 3c spread lock. No pair of two joined bids locked the spread in the unlagged runs. The naked remainder is -6.17 (volume) / -5.49 (strict) and is the whole result.
- Why it is not a measured null: 3 close days (2 settled, 1 flat before its close), books that undercount far-market fills for most of the window, one print per market per tick. It is a loser on the recorded books, not a refutation. Re-run after about 20 close days with two-minute far-market books (they start 2026-12-29 19Z; about 2027-01-18).

## Gate
`python3 scripts/admit.py strategies/p7_industrial/p7_copper_pair_maker.py` -> **SHIP** on the first run (clock: fast). Warning: "phantom-edge: edge is never computed net of fees". Smoke: 51 / 42 / 30 fills (40 / 31 / 22 maker), 0.66 to 0.87 ms/tick; the seven recorded-episode replays made 0 fills. (No edit to the file after the gate run.)

## What the file does (one design, as built)
Quotes only `m.series` exactly KXCOPPERD or KXCOPPERW (intersected in code with `config universe.series_by_pod["P7"]`), rungs with spread >= 3 ticks and book mid 0.15 to 0.85, the 3 nearest 50c per event, post-only at the best bid on both sides, <= 5 lots a side, no fresh quote inside 1 h of the close. Caps: 5 lots a side over the other per rung, 10 lots of unmatched remainder per event, 15 a side per rung. A quote is pulled when `|ln(S/S_posted)| > 0.5 * max(|ln(S/K)|, 0.003)` and the rung stands out 240 s. A lone remainder is SOLD AT THE BID inside 0.75 h of the close or after 4 h held (carry cap 0 lots: it is direction with no model, and carrying it makes the P&L one print). Fair on every buy is the perp-lognormal P(YES) (perp `ref`, realised vol floored at 0.22, open hours only), not the book mid; a rung is skipped when it differs from the mid by more than 0.10. The perp must be open, with a fresh index, within 1.5% of the book; otherwise nothing is quoted.

## Window and counting (state these with any number below)
- Recorded books **2026-12-27 00:29Z to 2026-12-30 12:36Z**: 165 full 30-minute frames and 201 near-close frames, 125 markets on 5 events. The frames before **2026-12-29 19Z** see a market more than 3 h from its close only every 30 minutes (trade-through only), so far-market fills are UNDERCOUNTED for the first 2.8 of the 3.5 days; only 12-29 19Z to 12-30 12:36Z (about 17.6 h) has the two-minute book for every traded market.
- Independent close days with a bet: **3** by the tool's count: KXCOPPERD 12-28 (-2.66), 12-29 (-0.93), 12-30 (-1.38). Only the first two have settled. The 12-30 event closes 22:00Z, after the window ends: its bet is three rungs sold at the bid before the close, no position open. KXCOPPERW: 0 fills, 0 bets. The verdict wants 20+; t figures on 3 days mean nothing in either direction.
- The "taker fills 19" line is the bot's own lone-remainder exits (sells at the bid, 46 contracts), not entries.

## Exact commands and output lines (quoted whole; `prints`, `perp clock`, `taker fills`, `bets by close day`, `verdict`)
Each run once, default params, from the repo root. The gate: `python3 scripts/admit.py strategies/p7_industrial/p7_copper_pair_maker.py`; validation at the end: `python3 scripts/validate.py --strict`.

### A. defaults, --prints volume
```
$ python3 scripts/backtest.py strategies/p7_industrial/p7_copper_pair_maker.py --mode fine --series KXCOPPERD,KXCOPPERW --prints volume
fine: 366 steps, pnl -4.97 (-0.0005), dd 0.00071, sharpe -14.58, fills 36 (perp 0), fees 0.46, edge@fill 0.03433, errors 0
recorded books 2026-12-27 00:29Z to 2026-12-30 12:36Z: 165 full 30-minute frames and 201 near-close frames (about two minutes apart), 125 markets on 5 events (series KXCOPPERD,KXCOPPERW); 1666 near-close frames held no such market and were skipped
prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 322 steps became prints (22481.5 contracts; 155 between frames more than 300 s apart, trade-through only; 44 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 20 dropped with no side; maker fills 17 (56 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
perp clock: in 192 of 366 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +25 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
bets by close day: 3 (0 won, 3 lost), net -4.97, mean -1.66, worst -2.66, best -0.93, t -3.2
taker fills 19: 46 contracts got of 5044.44 displayed at the fill (1%), median displayed 9, 14 fills under 5 contracts
one tick later (the same 19 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 1 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result, 1 with no quote left but kept as filled (a sell, or a token also sold), 11 with no row in time and kept as filled; -0.33c a contract over 15 contracts (+0.05 dollars). Bets by close day one tick later: 3 (0 won, 3 lost), net -4.92, mean -1.64, worst -2.61, best -0.93, t -3.27. Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, the size shown a tick later not checked
verdict (unit: close day): LOSES on the recorded books: -4.97 over 3 close days (mean -1.66 each)  [17 maker fills made from volume steps (--prints volume), not from recorded prints]
```

### B. defaults, --prints strict
```
$ python3 scripts/backtest.py strategies/p7_industrial/p7_copper_pair_maker.py --mode fine --series KXCOPPERD,KXCOPPERW --prints strict
fine: 366 steps, pnl -4.29 (-0.00043), dd 0.00071, sharpe -13.09, fills 36 (perp 0), fees 0.43, edge@fill 0.04182, errors 0
recorded books 2026-12-27 00:29Z to 2026-12-30 12:36Z: 165 full 30-minute frames and 201 near-close frames (about two minutes apart), 125 markets on 5 events (series KXCOPPERD,KXCOPPERW); 1666 near-close frames held no such market and were skipped
prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 310 steps became prints (21638.4 contracts; 155 between frames more than 300 s apart, trade-through only; 39 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 32 dropped with no side; maker fills 17 (52 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
perp clock: in 192 of 366 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +25 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
bets by close day: 3 (0 won, 3 lost), net -4.29, mean -1.43, worst -2.66, best -0.7, t -2.31
taker fills 19: 42 contracts got of 5045.44 displayed at the fill (1%), median displayed 9, 15 fills under 5 contracts
one tick later (the same 19 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 1 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result, 1 with no quote left but kept as filled (a sell, or a token also sold), 11 with no row in time and kept as filled; -0.33c a contract over 15 contracts (+0.05 dollars). Bets by close day one tick later: 3 (0 won, 3 lost), net -4.24, mean -1.41, worst -2.61, best -0.7, t -2.35. Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, the size shown a tick later not checked
verdict (unit: close day): LOSES on the recorded books: -4.29 over 3 close days (mean -1.43 each)  [17 maker fills made from volume steps (--prints strict), not from recorded prints]
```

### C. defaults, --prints volume --perp-lag 1
```
$ python3 scripts/backtest.py strategies/p7_industrial/p7_copper_pair_maker.py --mode fine --series KXCOPPERD,KXCOPPERW --prints volume --perp-lag 1
fine: 366 steps, pnl -5.92 (-0.00059), dd 0.00093, sharpe -13.71, fills 39 (perp 0), fees 0.46, edge@fill 0.0242, errors 0
recorded books 2026-12-27 00:29Z to 2026-12-30 12:36Z: 165 full 30-minute frames and 201 near-close frames (about two minutes apart), 125 markets on 5 events (series KXCOPPERD,KXCOPPERW); 1666 near-close frames held no such market and were skipped
prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 322 steps became prints (22481.5 contracts; 155 between frames more than 300 s apart, trade-through only; 44 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 20 dropped with no side; maker fills 20 (71 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
perp clock: --perp-lag 1: each tick was served the perps of the recorded tick 1 before it (median age of the index against the tick's start 120 s; 1 ticks had none that far back). LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, this one a tick old
bets by close day: 3 (0 won, 3 lost), net -5.92, mean -1.97, worst -2.51, best -1.38, t -6.03
taker fills 19: 46 contracts got of 5044.44 displayed at the fill (1%), median displayed 9, 14 fills under 5 contracts
one tick later (the same 19 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 1 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result, 1 with no quote left but kept as filled (a sell, or a token also sold), 11 with no row in time and kept as filled; -0.33c a contract over 15 contracts (+0.05 dollars). Bets by close day one tick later: 3 (0 won, 3 lost), net -5.87, mean -1.96, worst -2.46, best -1.38, t -6.23. Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, the size shown a tick later not checked
verdict (unit: close day): LOSES on the recorded books: -5.92 over 3 close days (mean -1.97 each)  [20 maker fills made from volume steps (--prints volume), not from recorded prints]
```

### D. defaults, --prints strict --perp-lag 1
```
$ python3 scripts/backtest.py strategies/p7_industrial/p7_copper_pair_maker.py --mode fine --series KXCOPPERD,KXCOPPERW --prints strict --perp-lag 1
fine: 366 steps, pnl -5.24 (-0.00052), dd 0.00093, sharpe -12.43, fills 39 (perp 0), fees 0.43, edge@fill 0.0291, errors 0
recorded books 2026-12-27 00:29Z to 2026-12-30 12:36Z: 165 full 30-minute frames and 201 near-close frames (about two minutes apart), 125 markets on 5 events (series KXCOPPERD,KXCOPPERW); 1666 near-close frames held no such market and were skipped
prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 310 steps became prints (21638.4 contracts; 155 between frames more than 300 s apart, trade-through only; 39 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 32 dropped with no side; maker fills 20 (67 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
perp clock: --perp-lag 1: each tick was served the perps of the recorded tick 1 before it (median age of the index against the tick's start 120 s; 1 ticks had none that far back). LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, this one a tick old
bets by close day: 3 (0 won, 3 lost), net -5.24, mean -1.75, worst -2.51, best -0.7, t -3.23
taker fills 19: 42 contracts got of 5045.44 displayed at the fill (1%), median displayed 9, 15 fills under 5 contracts
one tick later (the same 19 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 6 at the same price, 1 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result, 1 with no quote left but kept as filled (a sell, or a token also sold), 11 with no row in time and kept as filled; -0.33c a contract over 15 contracts (+0.05 dollars). Bets by close day one tick later: 3 (0 won, 3 lost), net -5.19, mean -1.73, worst -2.46, best -0.7, t -3.27. Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, the size shown a tick later not checked
verdict (unit: close day): LOSES on the recorded books: -5.24 over 3 close days (mean -1.75 each)  [20 maker fills made from volume steps (--prints strict), not from recorded prints]
```

## P&L split: completed pairs vs the naked remainder (baseline file)
Method: the fill rows of each replay (appendix script, run through `scripts/backtest.py`'s own `main()`; the totals tie to the `pnl` of each run to the cent). Pair rung = a rung where both sides were held to settlement; its P&L is the rung's whole net (the engine's average cost, so an extra lone lot on the same rung is inside it). Remainder = every other rung (lone legs sold at the bid, plus legs that settled).

| run | total | pair rungs (lots held on both sides) | rest (the remainder) | maker lots bought | lots sold at the bid |
|---|---|---|---|---|---|
| A volume | -4.97 | +1.20 (12-29 T5.42, 5 lots: YES 0.71 at 20:01Z + NO 0.05 at 20:47Z = +24c a pair, a locked gain, not a spread) | -6.17 | 56 | 46 |
| B strict | -4.29 | +1.20 (same rung) | -5.49 | 52 | 42 |
| C volume, lag 1 | -5.92 | +0.29 = -0.71 (12-28 T5.46, 5 lots: YES 0.49 + NO 0.48 = a 3c lock, +0.15, then a second NO lot at 0.18 sold at 0.01) + 1.00 (12-29 T5.42, YES 0.75 + NO 0.05) | -6.21 | 71 | 46 |
| D strict, lag 1 | -5.24 | +0.29 (same two rungs) | -5.53 | 67 | 42 |

Counts: pair rungs sit on 1 close day (A, B) or 2 (C, D); the remainder on 3. The only spread-lock pair of two joined bids (12-28 T5.46 in the lagged runs, 5 lots at 3c = +/bin/bash.15) is the mechanism working once, on a rung that lost 0.71 because of an extra lone lot. Pairs earn at most +.20 of a loss of - to -: nothing here is credited to the half-spread.

Exit versus carry (checked after the fact on the settled events, baseline volume run): the 46 lots sold at the bid on 12-28 and 12-29 brought 8.29 net of fee; the same lots held to settlement would have paid 8.00 (the 12-30 event is unsettled and excluded). So on this window the exit rule neither cost nor saved money; it is risk control.

## The three parameter sets tried (all of them)
Chosen from the mechanism after the baseline lost, not from each other's results; none dropped. Close days = the same 3 in every run.

| # | `--params` | volume | strict | volume, lag 1 | strict, lag 1 |
|---|---|---|---|---|---|
| 0 | `{}` | -4.97 | -4.29 | -5.92 | -5.24 |
| 1 | `{"improve":1,"lock_min":1}` | -6.38 | -6.23 | -7.53 | -7.38 |
| 2 | `{"pull_frac":0.25,"fair_band":0.05}` | +0.18 | -0.63 | -5.96 | -5.96 |

Variant 1 (leapfrog the queue by a tick; lock falls to 1c): more fills (20 to 22 maker fills vs 17 to 20), worse in all four runs. Variant 2 (stricter pull and fair band): fewer fills (7 to 14), the only positive number in the table (+0.18, volume, unlagged), which is an upper bound twice over (volume fills, perp index newer than the quote), is 583% of its own profit (the one 12-29 pair, +1.05), and is negative in the strict and both lagged runs: not counted. Variant lines (the `bets by close day` and `verdict` lines as printed):

```
v1 {"improve":1,"lock_min":1} --prints volume
  bets by close day: 3 (0 won, 3 lost), net -6.38, mean -2.13, worst -3.54, best -1.24, t -2.98
  verdict (unit: close day): LOSES on the recorded books: -6.38 over 3 close days (mean -2.13 each)  [21 maker fills made from volume steps (--prints volume), not from recorded prints]

v1 {"improve":1,"lock_min":1} --prints strict
  bets by close day: 3 (0 won, 3 lost), net -6.23, mean -2.08, worst -3.54, best -1.24, t -2.83
  verdict (unit: close day): LOSES on the recorded books: -6.23 over 3 close days (mean -2.08 each)  [20 maker fills made from volume steps (--prints strict), not from recorded prints]

v1 {"improve":1,"lock_min":1} --prints volume --perp-lag 1
  bets by close day: 3 (0 won, 3 lost), net -7.53, mean -2.51, worst -3.54, best -1.6, t -4.46
  verdict (unit: close day): LOSES on the recorded books: -7.53 over 3 close days (mean -2.51 each)  [22 maker fills made from volume steps (--prints volume), not from recorded prints]

v1 {"improve":1,"lock_min":1} --prints strict --perp-lag 1
  bets by close day: 3 (0 won, 3 lost), net -7.38, mean -2.46, worst -3.54, best -1.45, t -4.07
  verdict (unit: close day): LOSES on the recorded books: -7.38 over 3 close days (mean -2.46 each)  [21 maker fills made from volume steps (--prints strict), not from recorded prints]

v2 {"pull_frac":0.25,"fair_band":0.05} --prints volume
  bets by close day: 3 (2 won, 1 lost), net 0.18, mean 0.06, worst -1.26, best 1.05, t 0.09, best is 583% of the profit
  verdict (unit: close day): positive on only 3 independent close days: not evidence yet (20+ wanted)  [UPPER BOUND: this file reads the perps and the perp index is newer than the quotes in 52% of the replayed ticks; re-run with --perp-lag 1 and count the result only if that run is positive too]  [UPPER BOUND ON FILLS: 8 maker fills were made from volume steps (--prints volume); re-run with --prints strict and count the result only if that run is positive too]  [one tick later: net 0.18, t 0.09 on 3 close days]

v2 {"pull_frac":0.25,"fair_band":0.05} --prints strict
  bets by close day: 3 (1 won, 2 lost), net -0.63, mean -0.21, worst -1.26, best 1.05, t -0.31
  verdict (unit: close day): LOSES on the recorded books: -0.63 over 3 close days (mean -0.21 each)  [7 maker fills made from volume steps (--prints strict), not from recorded prints]

v2 {"pull_frac":0.25,"fair_band":0.05} --prints volume --perp-lag 1
  bets by close day: 3 (0 won, 3 lost), net -5.96, mean -1.99, worst -3.29, best -0.7, t -2.66
  verdict (unit: close day): LOSES on the recorded books: -5.96 over 3 close days (mean -1.99 each)  [14 maker fills made from volume steps (--prints volume), not from recorded prints]

v2 {"pull_frac":0.25,"fair_band":0.05} --prints strict --perp-lag 1
  bets by close day: 3 (0 won, 3 lost), net -5.96, mean -1.99, worst -3.29, best -0.7, t -2.66
  verdict (unit: close day): LOSES on the recorded books: -5.96 over 3 close days (mean -1.99 each)  [14 maker fills made from volume steps (--prints strict), not from recorded prints]
```

## Caveats the reader should hold onto
- n = 3 close days; the one profitable thing is a single 5-lot rung on one day. No claim of edge or of its absence beyond this window.
- The replay starts flat; the quotes are one print per market per tick; a joined bid is counted at 115% / 162% (volume) or 63% / 89% (strict) of what could hit it (`maker-replay-first-output-2026-12-29.md`); your own quote would have changed the flow.
- The perp-reading part: 192 of 366 ticks hold a perp index newer than the quotes; the lagged runs are the lower bound and lose more.
- `research/gate/p7_copper_pair_maker.json` and `research/backtests/p7_copper_pair_maker.json` were written by the tools (the last backtest run before this note was the default volume run).

## Appendix: the split script (scratch, run as `python3 split_harness.py <label> <path to the file> --mode fine --series KXCOPPERD,KXCOPPERW --prints volume`; then `python3 split_analysis.py <label>.fills.json`)
It wraps `scripts/backtest.py` unchanged: it imports it, captures the fill rows handed to `fine_events`, and writes them to `<label>.fills.json`.

```python
# split_harness.py
"""Scratch harness (not part of the repo): run scripts/backtest.py main() unchanged, capture the sandbox fill rows passed
to fine_events, and print the completed-pairs vs naked-remainder split. Usage: split_harness.py <label> <backtest args...>"""
import sys, json, runpy, importlib.util, collections
sys.path.insert(0, "/home/claude/kalshi-capital")
sys.path.insert(0, "/home/claude/kalshi-capital/scripts")
spec = importlib.util.spec_from_file_location("bt", "/home/claude/kalshi-capital/scripts/backtest.py")
bt = importlib.util.module_from_spec(spec); sys.modules["bt"] = bt; spec.loader.exec_module(bt)
label = sys.argv[1]
cap = {}
orig = bt.fine_events
def wrap(fills, open_pos, meta):
    cap["fills"] = fills; cap["open"] = open_pos; cap["meta"] = meta
    return orig(fills, open_pos, meta)
bt.fine_events = wrap
sys.argv = ["backtest.py"] + sys.argv[2:]
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try:
        bt.main()
    except SystemExit:
        pass
open(f"{label}.report.txt", "w").write(buf.getvalue())
fills = cap["fills"]
json.dump(fills, open(f"{label}.fills.json", "w"))
print("fill row sides:", collections.Counter((f.get("side"), bool(f.get("maker"))) for f in fills))
print("example", fills[:2])

# split_analysis.py
import json,sys,collections,time
def analyse(path, verbose=False):
    fl=json.load(open(path))
    tok=collections.defaultdict(lambda: {"bq":0.0,"bc":0.0,"sq":0.0,"sc":0.0,"settle":0.0,"fee":0.0})
    for f in fl:
        t=tok[f["inst"]]; t["fee"]+=f.get("fee") or 0.0
        if f["side"]=="buy": t["bq"]+=f["qty"]; t["bc"]+=f["qty"]*f["px"]
        elif f["side"]=="sell": t["sq"]+=f["qty"]; t["sc"]+=f["qty"]*f["px"]
        elif f["side"]=="settle": t["settle"]+=f["qty"]*f["px"]
    rungs=collections.defaultdict(dict)
    for inst,t in tok.items():
        m=inst.rsplit(":",1)[0]; rungs[m][inst[-1]]=t
    tot=pair_pnl=0.0; pairs=0.0; rows=[]
    ev=collections.defaultdict(lambda:[0.0,0.0])
    for m,d in rungs.items():
        net=sum(t["sc"]+t["settle"]-t["bc"]-t["fee"] for t in d.values())
        hy=d["Y"]["bq"]-d["Y"]["sq"] if "Y" in d else 0.0
        hn=d["N"]["bq"]-d["N"]["sq"] if "N" in d else 0.0
        k=min(hy,hn)
        pp=0.0
        if k>0.01:
            ay=d["Y"]["bc"]/d["Y"]["bq"]; an=d["N"]["bc"]/d["N"]["bq"]
            pp=k*(1-ay-an)
        pairs+=max(k,0); pair_pnl+=pp; tot+=net
        e=m[2:].rsplit("-",1)[0]; ev[e][0]+=pp; ev[e][1]+=net-pp
        rows.append((m[2:],round(net,2),round(k,2),round(pp,2)))
    return {"total":round(tot,2),"pairs_lots":round(pairs,2),"pairs_pnl":round(pair_pnl,2),"remainder":round(tot-pair_pnl,2),
            "by_event":{e:(round(a,2),round(b,2)) for e,(a,b) in sorted(ev.items())},"rows":rows,
            "buys":sum(1 for f in fl if f["side"]=="buy"),"buy_lots":sum(f["qty"] for f in fl if f["side"]=="buy"),
            "sells":sum(1 for f in fl if f["side"]=="sell"),"sell_lots":sum(f["qty"] for f in fl if f["side"]=="sell"),
            "fees":round(sum(f.get("fee") or 0 for f in fl),2)}
if __name__=="__main__":
    for p in sys.argv[1:]:
        r=analyse(p); print(p.split("/")[-1], {k:v for k,v in r.items() if k!="rows"})

```
