# P8-05 mandate drift: m4 drops KXCOPPERD (gate, tests, replays), 2026-12-29

Quant P8 developer, paper only, read-only on `data/`, no edge claim. File: `strategies/p8_flow/p8_fastclock_flat_maker_m4.py` (idea MAKER-822). Nothing is seated; the PM decides.

## Gate and tests
- `python3 scripts/admit.py strategies/p8_flow/p8_fastclock_flat_maker_m4.py --parent P8-05`: **SHIP** on the first run (clock: fast); warnings: "phantom-edge: edge is never computed net of fees" and "never traded in three synthetic worlds" (both the parent's, a post-only fee-0 probe). Lineage exemptions printed for the parent, m1, m2, m3. Writes `research/gate/p8_fastclock_flat_maker_m4.json`.
- `python3 -m pytest -q tests`: 542 passed. `python3 scripts/validate.py --strict`: valid (34 roster entries, 34 active bots, 8 pods).
- Where the change sits: inside the EVOLVE-BLOCK (class constant `MANDATE` and a `continue` at the top of the series loop). PARAMS is outside the block; the PARAMS route was not tried because this one was accepted without a finding.

## Diff, m4 against the parent
```
1c1
< """Fast-clock (2-minute) probe maker on the six commodity daily ladders: far-dated rungs only, wide books only, only while the
---
> """Fast-clock (2-minute) probe maker (m4: P8 mandate filter, no KXCOPPERD) on the six commodity daily ladders: far-dated rungs only, wide books only, only while the
4c4,6
< edge claim: the book mid is its fair, so the only edge it can book is the half-spread it is paid for standing in the queue."""
---
> edge claim: the book mid is its fair, so the only edge it can book is the half-spread it is paid for standing in the queue.
> Mutant m4 changes one thing: it skips KXCOPPERD, which config universe.series_by_pod gives to P7, so the bot quotes only series in
> P8's mandate (a mandate fix, not an edge change)."""
41a44,45
>     MANDATE = ("KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXNATGASD")   # the P8 series this bot may quote (copper is P7's)
> 
93a98,99
>             if ser not in self.MANDATE:
>                 continue
```

## Replays (`--mode fine`, default window, each run once)
Window printed by every run: recorded books **2026-12-27 00:29Z to 2026-12-29 22:49Z** (138 full 30-minute frames, 1461 near-close frames, 1599 replayed ticks). Frames before 2026-12-29 19Z see a market more than 3 h from its close only every 30 minutes (trade-through only), so far-market fills are UNDERCOUNTED in 12-27, 12-28 and 12-29 until 19:00Z; only the last 3.8 hours of the window have the two-minute book for every traded market. Raw output files were in the session scratchpad; the lines below are copied whole.

### m4 (mandate filter), --prints volume
```
  fine: 1599 steps, pnl -4.53 (-0.00045), dd 0.00055, sharpe -14.14, fills 4 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 17696 steps became prints (7.29978e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1281 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 1783 dropped with no side; maker fills 4 (15 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: in 1089 of 1599 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +24 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
      bets by close day: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
        KXWTI: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
      verdict (unit: close day): LOSES on the recorded books: -4.53 over 1 close day (mean -4.53 each)  [4 maker fills made from volume steps (--prints volume), not from recorded prints]
```

### m4, --prints strict
```
  fine: 1599 steps, pnl -4.53 (-0.00045), dd 0.00055, sharpe -14.14, fills 4 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 16750 steps became prints (7.25727e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1167 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 2729 dropped with no side; maker fills 4 (15 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: in 1089 of 1599 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +24 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
      bets by close day: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
        KXWTI: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
      verdict (unit: close day): LOSES on the recorded books: -4.53 over 1 close day (mean -4.53 each)  [4 maker fills made from volume steps (--prints strict), not from recorded prints]
```

### m4, --prints volume --perp-lag 1
```
  fine: 1599 steps, pnl -5.22 (-0.00052), dd 0.00063, sharpe -14.25, fills 3 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 17696 steps became prints (7.29978e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1281 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 1783 dropped with no side; maker fills 3 (14 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: --perp-lag 1: each tick was served the perps of the recorded tick 1 before it (median age of the index against the tick's start 96 s; 1 ticks had none that far back). LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, this one a tick old
      bets by close day: 1 (0 won, 1 lost), net -5.22, mean -5.22, worst -5.22, best -5.22, t None
        KXWTI: 1 (0 won, 1 lost), net -5.22, mean -5.22, worst -5.22, best -5.22, t None
      verdict (unit: close day): LOSES on the recorded books: -5.22 over 1 close day (mean -5.22 each)  [3 maker fills made from volume steps (--prints volume), not from recorded prints]
```

### parent P8-05, --prints volume
```
  fine: 1599 steps, pnl 3.07 (0.00031), dd 0.00048, sharpe 5.25, fills 7 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 17696 steps became prints (7.29978e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1281 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 1783 dropped with no side; maker fills 7 (36 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: in 1089 of 1599 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +24 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
      bets by close day: 1 (1 won, 0 lost), net 3.07, mean 3.07, worst 3.07, best 3.07, t None, best is 100% of the profit
        KXCOPPERD: 1 (1 won, 0 lost), net 7.6, mean 7.6, worst 7.6, best 7.6, t None, best is 100% of the profit
        KXWTI: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
      verdict (unit: close day): positive on only 1 independent close day: not evidence yet (20+ wanted)  [UPPER BOUND: this file reads the perps and the perp index is newer than the quotes in 68% of the replayed ticks; re-run with --perp-lag 1 and count the result only if that run is positive too]  [UPPER BOUND ON FILLS: 7 maker fills were made from volume steps (--prints volume); re-run with --prints strict and count the result only if that run is positive too]
```

### parent P8-05, --prints strict
```
  fine: 1599 steps, pnl 3.07 (0.00031), dd 0.00048, sharpe 5.25, fills 7 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 16750 steps became prints (7.25727e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1167 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 2729 dropped with no side; maker fills 7 (36 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: in 1089 of 1599 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +24 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected
      bets by close day: 1 (1 won, 0 lost), net 3.07, mean 3.07, worst 3.07, best 3.07, t None, best is 100% of the profit
        KXCOPPERD: 1 (1 won, 0 lost), net 7.6, mean 7.6, worst 7.6, best 7.6, t None, best is 100% of the profit
        KXWTI: 1 (0 won, 1 lost), net -4.53, mean -4.53, worst -4.53, best -4.53, t None
      verdict (unit: close day): positive on only 1 independent close day: not evidence yet (20+ wanted)  [UPPER BOUND: this file reads the perps and the perp index is newer than the quotes in 68% of the replayed ticks; re-run with --perp-lag 1 and count the result only if that run is positive too]  [7 maker fills made from volume steps (--prints strict), not from recorded prints]
```

### parent P8-05, --prints volume --perp-lag 1
```
  fine: 1599 steps, pnl 2.38 (0.00024), dd 0.00056, sharpe 3.91, fills 6 (perp 0), fees 0.0, edge@fill 0.01, errors 0
      recorded books 2026-12-27 00:29Z to 2026-12-29 22:49Z: 138 full 30-minute frames and 1461 near-close frames (about two minutes apart), 10742 markets on 722 events (series all)
      prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 17696 steps became prints (7.29978e+06 contracts; 9551 between frames more than 300 s apart, trade-through only; 1281 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 1783 dropped with no side; maker fills 6 (35 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
      perp clock: --perp-lag 1: each tick was served the perps of the recorded tick 1 before it (median age of the index against the tick's start 96 s; 1 ticks had none that far back). LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, this one a tick old
      bets by close day: 1 (1 won, 0 lost), net 2.38, mean 2.38, worst 2.38, best 2.38, t None, best is 100% of the profit
        KXCOPPERD: 1 (1 won, 0 lost), net 7.6, mean 7.6, worst 7.6, best 7.6, t None, best is 100% of the profit
        KXWTI: 1 (0 won, 1 lost), net -5.22, mean -5.22, worst -5.22, best -5.22, t None
      verdict (unit: close day): positive on only 1 independent close day: not evidence yet (20+ wanted)  [UPPER BOUND ON FILLS: 6 maker fills were made from volume steps (--prints volume); re-run with --prints strict and count the result only if that run is positive too]
```

## What the replay says
| | fills | contracts | P&L | close days with a bet | per-series bets |
|---|---|---|---|---|---|
| parent, volume | 7 | 36 | +3.07 | 1 | KXCOPPERD +7.60 (1 event), KXWTI -4.53 (1 event) |
| parent, strict | 7 | 36 | +3.07 | 1 | same |
| parent, volume, perp-lag 1 | 6 | 35 | +2.38 | 1 | KXCOPPERD +7.60, KXWTI -5.22 |
| m4, volume | 4 | 15 | -4.53 | 1 | KXWTI -4.53 |
| m4, strict | 4 | 15 | -4.53 | 1 | KXWTI -4.53 |
| m4, volume, perp-lag 1 | 3 | 14 | -5.22 | 1 | KXWTI -5.22 |

- m4 differs from the parent by exactly the copper fills: the parent's KXCOPPERD bet (+7.60, in all three runs) is absent in m4, the KXWTI bet is identical to the cent in each pair (-4.53, -4.53, -5.22), and the parent-minus-m4 differences are 3 fills and 21 contracts (volume, strict) and 3 fills and 21 contracts (lag), all of them copper. Limit of this check: the report prints per-series P&L only for series with a settled bet, and fills only in total. Only WTI and copper settled in the window, so "every other series' fills identical" is shown by identical totals after removing copper and identical WTI P&L, not by a per-series fill table.
- Volume and strict agree in both files (same fills, same P&L), so the fills are trade-throughs. The perp-lag run is lower by 0.69 in both files and has one fewer fill.
- Reading: the whole replay is ONE close day with fills (WTI), 4 fills, 15 contracts, P&L -4.53 ([`LOSES on the recorded books`], verdict whole above). The parent's +3.07 was copper's +7.60 on one event offset by WTI's -4.53; dropping copper removes the only winning line of the window. This is a sample of one bet per line, not evidence of anything (the verdict asks 20+ close days). No edge is claimed. The desk's own measurements say makers on these ladders are adversely selected (`p8-maker-family-fine-replay-2026-12-29.md`: the same family file +3.07 on 1 day; `p8-ladder-printmarkout-2026-12-29-rerun.md`: Brent -2.20c, gold -0.62c, natgas -3.54c, silver -0.20c at 10 min on one close day each).

## What the ledger says about the copper fills (read-only, `data/fills`)
The trader's note and the brief say P8-05 filled copper twice (12-24 4 lots, 12-29 6 lots at 0.63). The ledger's `data/fills/*.jsonl` shows six buy fills in KXCOPPERD by P8-05, 30 contracts, none on 12-24:

| UTC | rung | side | lots | px |
|---|---|---|---|---|
| 12-26 13:40 | T5.50 | NO | 5 | 0.38 |
| 12-26 18:26 | T5.52 | NO | 1 | 0.52 |
| 12-27 04:37 | T5.52 | NO | 4 | 0.45 |
| 12-27 08:51 | T5.54 | NO | 10 | 0.52 |
| 12-27 18:28 | T5.58 | YES | 4 | 0.42 |
| 12-29 20:01 | T5.40 | YES | 6 | 0.63 |

P8-05's buy fills by series over its life (fills, contracts): KXBRENTD 9, 36; KXWTI 5, 37; KXCOPPERD 6, 30; KXGOLDD 5, 41; KXNATGASD 2, 3. Copper is 6 of 27 buys and 30 of 147 contracts, so the drift is larger than "twice". The 4 lots the CIO named on 12-28 are most likely the 12-27 18:28 YES fill (inferred from size and date). The other copper fills in the ledger are P7-01's (hundreds of lots, 12-20 and 12-21), which is the desk the series belongs to.
