---
id: FAVLADDER-001
title: KXAAAGASD daily ladder favourite (YES mid 90-98c) three hours before the close, taker YES at the ask, held to the AAA print
family: NEW:favladder
desk: P4
mandate: P4
author: Developer subagent for the P4 Quant
status: gated
claimed_by: null
created: 2027-01-01
---

## Hypothesis
On the AAA national-average gasoline DAILY ladder (KXAAAGASD, closes about 04:59Z, settles on AAA's print) the rungs that are already far in the money about 3 h before the close (YES mid 90-98c) win slightly more often than they are priced. On Kalshi's hourly candle closes the cell paid +3.01c a contract net of the taker fee, t 3.65, 1 losing of 64 close days, worst -46.7c; the mirror (NO at 2-10c) is flat (+1.11c, t 0.59). UNPROVEN: one horizon, one series, a lead under the scan's Bonferroni bar.

## Mechanism (why the edge exists and who is on the other side)
A claim, not a finding: retail takers who sell or short a near-certain rung to lock in a few cents accept a price a few cents under its win rate; the holder is paid a small premium for carrying a rare near-total loss (about -95c on the rung the day AAA's print moves against it). A premium of this size is also what a short-tail book earns between its rare losses, so a sample with one loss cannot tell a premium from a tail that has not come yet. It is one-sided (the mirror is flat), so it is not a width error of the ladder.
Why to doubt it: the neighbouring horizons are weaker (2 h t 1.09, 6 h t 0.61, 1 h t 0.42); the placebo KXDIESELD is +2.26c, t 1.44 (same sign, not significant); the scan counted 798 cells and its own bar is t 3.84 (this cell is 3.65).

## Markets and data
- KXAAAGASD only (exact series match; KXDIESELD is the placebo and is not traded). Kalshi hourly candle closes (history mode, size assumed 20) and the recorded books (fine mode, displayed size).
- Clock: slow (30 min). The bot acts on the last slow tick inside the 2.5-3.5 h window, once per event.
- Source of the cell: research/notes/p4-aaagasd-fav3h-cell-2027-01-01.md (scripts/cell.py).

## Expected edge net of fees and spread, and capacity
Fee (taker) ceil(0.07*C*P*(1-P)) on a 100 lot: at a 0.96 ask about 0.3c a contract. The bot pays the ask (mid plus half a spread of at most 3c), so the claim to beat is the cell's own +3.01c (cell picks a rung per event by its own rule; this bot picks the tightest spread, then the lowest ask, so the two numbers differ). Capacity on recorded books: displayed ask size median 2040, 10th percentile 773 contracts over 4 events; the paper engine takes at most half of what is displayed, the bot asks for 40% and is capped at $100 an event.

## Kill condition (pre-declared)
Wrong if after 20 settled events the realised net per contract after fees is not above 0, OR 3 of any 10 consecutive settled events lose, OR the displayed YES ask is under 100 contracts deep on median over 10 bets, OR the fills average under 5 contracts a bet.

## Evidence this shift (2027-01-01; file strategies/p4_fuel/p4_aaagasd_fav3h.py)
Gate: `python3 scripts/admit.py strategies/p4_fuel/p4_aaagasd_fav3h.py` -> `SHIP: strategies/p4_fuel/p4_aaagasd_fav3h.py  (clock: slow)` at the first run.

History, default params: `python3 scripts/backtest.py strategies/p4_fuel/p4_aaagasd_fav3h.py --mode history --series KXAAAGASD`
- `history: 2690 steps, pnl 11.1 (0.00111), dd 0.00077, sharpe 2.36, fills 64 (perp 0), fees 1.78, edge@fill 0.01258, errors 0`
- `bets by close day (ladders closing the same day move together): 64 (63 won, 1 lost), net 11.1, mean 0.17, worst -7.56, best 0.67, t 1.39, best is 6% of the profit`
- `verdict: positive but not told apart from luck: t 1.39 on 64 close days (2+ wanted); 1 losing days, worst -7.56 against a mean of 0.17`
- The replay assumes 20 displayed contracts, so the bot sizes 8 (40% of 20): the dollars are small and are not the cell's cents. Derived by me, not printed: 11.1 over about 64 x 8 contracts is about 2.2c a contract, under the cell's +3.01c (different rung pick).

Fine (recorded books, about 5 days), default params: `python3 scripts/backtest.py strategies/p4_fuel/p4_aaagasd_fav3h.py --mode fine --series KXAAAGASD`
- `taker fills 2: 208 contracts got of 3822 displayed at the fill (5%), median displayed 3049, 0 fills under 5 contracts`
- `one tick later (the same 2 taker orders as market orders at each market's next recorded row, median 120 s after the quote they took): 2 at the same price, 0 cheaper, 0 dearer, 0 with no quote left on that side and taken out of the result; +0.00c a contract over 208 contracts (-0.00 dollars). ...`
- `verdict (unit: close day): positive on only 2 independent close days: not evidence yet (20+ wanted)  [one tick later: net 9.7, t None on 2 close days]`
- 6 events on the recorded books, 2 bets: 4 events had no rung the bot could take (band, spread or no YES ask).

Variants tried (3 of 3, all reported; history mode, same command plus `--params`):
1. `{"max_spread":0.02}`: 58 bets (58 won, 0 lost), net 17.64, mean 0.3, worst 0.07, t 13.79. The one loss disappears because the rung that lost is not in this set; t 13.79 is an absence of variance, not evidence. Not adopted.
2. `{"mid_lo":0.93}`: 52 bets (52 won, 0 lost), net 11.61, mean 0.22, worst 0.07, t 15.48. Same remark. Not adopted.
3. `{"h_lo":2.0,"h_hi":3.0}`: no closed bet (the bot only acts on the last slow tick of its window, and the hourly candle frames fall at about 2.98 h and 1.98 h, outside 2.0-2.52 h): uninformative, a fragility of the "last tick in the window" rule against the hourly frame phase, not a result.
Defaults stay at 2.5/3.5, 0.90/0.98, 3c; none of the variants is a claim.

## Risks and failure modes
- A long run of wins then one loss near -95c a contract: 1 loss in 64 days is the edge's whole evidence.
- Fewer bets than the cell implies on recorded books (2 of 6 events), and a bet can be skipped when the favourite has no YES ask.
- The window rule assumes slow ticks fall inside the window; a clock drift or a missed tick skips the event. Candle quotes are hourly closes and carry no size: the replay assumes 20 contracts.
- LESSONS.md: a taker favourite whose "no loss yet" record is the same state that has bitten other desks' favourite files.

## Sources (each opened by the author)
- research/notes/p4-aaagasd-fav3h-cell-2027-01-01.md (the cell, the horizons table, the mirror, the recorded books)
- research/backtests/p4_aaagasd_fav3h.json (the replays of this shift; the file holds the last run, variant 3)
- research/gate/p4_aaagasd_fav3h.json (the gate report)
