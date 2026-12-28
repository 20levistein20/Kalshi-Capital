---
id: PASSTHROUGH-431
title: AAA daily ladders, last hourly quote before the close - sell the 3-10c 'above' rung (NO, taker, held to the print); the low-band mutant of PASSTHROUGH-420. A LEAD on a very short tail, not an edge
family: passthrough
desk: P4
mandate: P4
author: "quant P4 developer subagent (the mutant file, gate, backtests, replay); cell.py numbers re-run here; the 'one rung per event' and 'zero in-band frames' measurements are the PM's (fine_scan.py, spacing.py), not re-derived here"
status: rejected
claimed_by: null
parent: PASSTHROUGH-420
created: 2026-12-28
---

## Hypothesis
Since mid-November the AAA daily ladders (KXAAAGASD, KXDIESELD) are so sharp an hour before the close that the parent's 10-25c zone is almost always empty (PM's measure: about one rung priced between 2c and 98c per event; events with a 10-25c rung 10 of 14 a week in Sep-Oct, 0-2 of 14 in Dec; 0 in-band frames on 266 two-minute frames from 2 h to 0, so the 30-minute clock is not the constraint). The rung that is there is the 3-10c 'above' rung, the first rung above the ladder's centre. Selling it (NO at the ask, held to the AAA print) collects a small premium (win about +3 to +6c a contract) against a rare near-total loss (about -95c). This is the SAME claim as PASSTHROUGH-420 moved one step further out the ladder; it is a lead, not an edge.

## Mechanism (why the edge exists and who is on the other side)
**The payer is not identified.** The candidate is the parent's: takers who buy a cheap 'above' ticket on a move in the national average in the hour when the ladder has the least left to move (the print is known to inside one rung). The data do not say it is that. Two facts argue against reading this as a one-sided longshot premium: on the same pool the MIRROR cell (YES on 90-97c rungs) also pays, +2.32c, t 2.26 over 68 close days with 2 losing days (worst -47.2c) - a width error (rungs priced for a wider distribution than the print has left) pays on both sides, so this cell is at least as compatible with 'the rungs are too wide an hour out' as with a longshot bias. And at 3-10c the 'premium' is the whole price: a 4.5c YES against a hit rate that has been 1 in 106. Neither mechanism is established on 106 events.

## Markets and data
- Series KXAAAGASD, KXDIESELD (daily, strike type 'greater'). Close 04:59Z; the AAA print settles the rungs 9-11 h later.
- Data: the market's own `yb`, `ya`, `ybs`, the clock. No perp, no AAA feed, never `ctx.settled`.
- Clock: slow (30 min). The window is 0.5-1.25 h, 45 minutes wide, so at least one slow tick falls inside it. The PM measured that a faster clock is not what limits the parent (and rejected a fast variant); none is built here.
- Bot: `strategies/p4_fuel/p4_aaa_lasthour_shoulder_m1.py`, a mutant of P4-07 (`--parent P4-07`). One change versus the parent: the zone. mid_lo/mid_hi 0.10/0.25 -> 0.03/0.10, edge_min 0.03 -> 0.003, event_cap_usd 100 -> 50, and px_cap 0.92 -> 0.98 (forced: 0.92 is a NO-price ceiling, i.e. a YES-bid floor of 8c, which alone would cut the new zone to 8-10c). The EVOLVE-BLOCK is byte-identical to the parent's. BANDS updated for the new zone (mid_lo [0.02, 0.05], mid_hi [0.08, 0.15], edge_min [0.0, 0.03], px_cap [0.90, 0.99] added).

### edge_min, from arithmetic (not fitted)
The bot's own claim is p_yes = 0.5 x mid, so its claimed edge is (1 - 0.5 mid) - no_ask - fee, i.e. yb - 0.5 mid - fee. Fee is `ctx.cost_per` on a 100-lot: ceil(0.07 x 100 x p x (1-p)) cents, over 100. Spread 1c and 2c:

| yb / ya | mid | NO ask | fee | claimed p_yes | claimed edge |
|---|---|---|---|---|---|
| 2 / 4c | 3.0c | 98c | 0.14c | 1.50c | +0.36c |
| 3 / 4c | 3.5c | 97c | 0.21c | 1.75c | +1.04c |
| 3 / 5c | 4.0c | 97c | 0.21c | 2.00c | +0.79c |
| 4 / 5c | 4.5c | 96c | 0.27c | 2.25c | +1.48c |
| 4 / 6c | 5.0c | 96c | 0.27c | 2.50c | +1.23c |
| 5 / 6c | 5.5c | 95c | 0.34c | 2.75c | +1.91c |
| 5 / 7c | 6.0c | 95c | 0.34c | 3.00c | +1.66c |
| 6 / 7c | 6.5c | 94c | 0.40c | 3.25c | +2.35c |
| 6 / 8c | 7.0c | 94c | 0.40c | 3.50c | +2.10c |
| 7 / 8c | 7.5c | 93c | 0.46c | 3.75c | +2.79c |
| 7 / 9c | 8.0c | 93c | 0.46c | 4.00c | +2.54c |
| 8 / 9c | 8.5c | 92c | 0.52c | 4.25c | +3.23c |
| 8 / 10c | 9.0c | 92c | 0.52c | 4.50c | +2.98c |
| 9 / 10c | 9.5c | 91c | 0.58c | 4.75c | +3.67c |
| 9 / 11c | 10.0c | 91c | 0.58c | 5.00c | +3.42c |

Range +0.36c to +3.67c: always positive, below the parent's 0.03 for 12 of 15 pairs (the 3 above it sit at 8-10c, where the claim is largest), so the parent's edge_min refuses most of the zone. The smallest cushion that still demands a positive claim after fee and does not drop any 1-2c-spread pair (the smallest claim is 0.36c) is 0.003. It still refuses what the claim cannot carry: a wide spread (for example yb 2c / ya 7c, mid 4.5c: 0.02 - 0.0225 - 0.0014 < 0). It is not a test of the edge (the claim is a restatement of the mid, as the parent's idea file already says). Note that px_cap 0.98 then also bounds the lowest bid at 2c.

## Numbers (quoted whole; `cell.py`, run 2026-12-28 22:28Z, read-only)
Command: `python3 scripts/cell.py --series KXAAAGASD,KXDIESELD --band 3-10 --side no --h 0.5-1.25 --placebo KXWTI --tried 6 --no-write`

> **Verdict (pool by close day): holds on candle quotes: +2.98c a contract, t 2.46, 1 losing of 84 close days, worst -96.3c, halves +3.84c / +2.13c. A lead to confirm on recorded books, not a seat on its own.**

Reproduces the PM's figures. By series (106 events): KXAAAGASD 58 events, 0 losing, +4.19c, t 18.37 (a t on zero variance: it means 'no loss yet', not strength); KXDIESELD 48 events, 1 losing (worst -96.3c), +2.21c, t 1.04; placebo KXWTI 65 events, 2 losing, +1.01c, t 0.47. Mirror (YES 90-97c): 68 days, +2.32c, t 2.26, 2 losing days. Other horizons for the same pool: 2 h +1.65c (t 1.03), 3 h +1.35c (t 0.79), 6 h +2.08c (t 1.32). Recorded books: 9 events on 6 close days, 0 losing days, net +4.12c a day, displayed size at the quote taken median 3014, p10 103 (the 60-minutes-before-close row: 6 days, 9 rungs, median 2158, p10 1015; the 120-minute row: median 2050, p10 1033). Sibling bands, same command: 5-10c "unproven: no losing day in 49 (a short-tail book has shown nothing until it has lost)"; 10-25c +8.45c, t 2.79, 3 losing of 55 close days; 25-45c +0.15c, t 0.02.

**`--tried` honesty.** The parent's idea counts about 170-500 earlier cells on the national AAA ladders (the lead was named from a scan of 652 and 812 tests). To that add the bands 10-25, 3-10, 5-10 and 25-45 here, the 1/2/3/6 h horizons of each, and three backtest variants below: I count at least 510 and the script gives the same verdict text at `--tried 510` (it does not adjust t). A t of 2.46 does not survive 510 looks and I do not claim it does. The pooled band is also not independent of PASSTHROUGH-420 (same ladders, same print, same hour).

## Tail arithmetic (what the book looks like before and after its first loss)
At the measured pool: win about +4.0c a contract (the pool's mean +2.98c with 1 loss of -96.3c in 84 close days implies about +4.05c), loss about -95c; NO ask 96c + 0.27c fee, so 51 contracts at the $50 event cap. Break-even loss rate = w / (w + L) = 4.0 / 99.0 = **4.04%** (3-5% over the range of asks 0.93-0.97: 6.5%, 4.7%, 3.7%, 2.8% at asks of 93c, 95c, 96c, 97c). Observed: 1 in 106 events (0.9%) with a 95% upper bound near 4.5%, so the data do not exclude break-even.

| true loss rate | EV a contract | EV an event at $50 (51 contracts) |
|---|---|---|
| 1% | +3.01c | +$1.54 |
| 2% | +2.02c | +$1.03 |
| 4% | +0.04c | +$0.02 |
| 6% | -1.94c | -$0.99 |

A win is +$2.04 an event, a loss -$48.45. One loss costs about 24 wins. The P(2 or more losses in 20 events), which is the kill rule below, is 1.7% at a true 1% loss rate, 6.0% at 2%, and 19% at the 4% break-even rate.

## Kill condition (pre-declared; same as the THESIS)
After 30 settled events realised net per contract after fees not above 0, OR 2 losing events in any 20 consecutive settled events, OR after 10 settled events the fills average under 5 contracts a rung. A single loss moves the average by about 24 wins, so the first loss on a Rookie book of $2,500 to $5,000 is about -$48, about 1-2% of it; two losses inside 20 events at a true 2% rate happen by luck 6% of the time, so a retirement by this rule is not proof of no edge, and a survival of 30 events is not proof of one (30 events at a true 4% loss rate has no loss 29% of the time).

## Risks and failure modes
- **The sample is one regime and one-sided.** One falling month, one print; 1 loss in 106 events (diesel). A rung at 4-5c an hour out loses only if the average jumps one more rung in the last hour; that has happened once in the sample.
- **Same print, same hour as P4-07.** Both bots can hold the same event. The mutant's loss (-$48) and the parent's (-$100 on the 10-25c rung) can land together: they are one bet on the print, not two. `risk_check.py` correlation with P4-07: 0.06 on its synthetic sim only, not evidence of independence.
- **Win size is 2.8-6.5c.** A fee tick or a 1c-wider spread moves the break-even by 1c; a fill_frac below the displayed size cannot cure that. The edge test (`edge_min`) is only a claim.
- **Thin recorded evidence.** The mutant's own replay of its filters on the recorded near-close frames (below) finds an order on 3 of 6 closed events. Fills are not seen; the first lives on a ledger will be.
- **Idle rule.** Orders on 3 of 6 closed events in the replay, and the history backtest's longest stretch without a fill is 9.17 days (all series): the 5-day idle rule can retire the seat in a quiet spell; that is a rule decision, not a change here.
- Repeats LESSONS.md's 'models whose fair is the Kalshi mid restated': `fair` is 0.5 x mid.

## Gate, risk check and backtests (all on the mutant file, all quoted whole)
- `python3 scripts/admit.py strategies/p4_fuel/p4_aaa_lasthour_shoulder_m1.py --parent P4-07` -> `SHIP: strategies/p4_fuel/p4_aaa_lasthour_shoulder_m1.py  (clock: slow)`; note: `lineage exemption: strategies/p4_fuel/p4_aaa_lasthour_shoulder.py is 0.987 similar but exempt (the declared --parent)`. First run, no REWORK.
- `python3 scripts/risk_check.py ...`: worst market loss seen 49.58, worst subject loss seen 49.58, rejected orders 0, correlation with P4-07 0.06 (sim P&L meaningless).
- `--mode history --series KXAAAGASD`: `bets by close day (ladders closing the same day move together): 55 (55 won, 0 lost), net 19.62, mean 0.36, worst 0.14, best 0.59, t 18.53, best is 3% of the profit` / `verdict: quotes-only evidence: t 18.53 on 55 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge`
- `--mode history --series KXDIESELD`: `bets by close day (ladders closing the same day move together): 46 (45 won, 1 lost), net 9.9, mean 0.22, worst -7.71, best 0.67, t 1.21, best is 7% of the profit` / `verdict: positive but not told apart from luck: t 1.21 on 46 close days (2+ wanted); 1 losing days, worst -7.71 against a mean of 0.22`
- `--mode history` (no --series): `bets by close day (ladders closing the same day move together): 79 (78 won, 1 lost), net 29.52, mean 0.37, worst -7.71, best 1.26, t 3.45, best is 4% of the profit` / `verdict: quotes-only evidence: t 3.45 on 79 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge`. By event 101 (100 won, 1 lost), out-of-sample half pnl 12.21, 52 fills. Dollars are for about 8-10 contracts a bet (20 assumed displayed, taker gets half), not the $50 cap. It is the same cell run through the engine, not a second sample.
- `--mode snaps`: pnl 17.35, 9 fills, fees 1.28, edge@fill 0.01736, out-of-sample half pnl 15.44 on 4 fills, longest stretch without a fill 2.18 days. This mode prints no verdict line. 9 fills on the recorded days is a plumbing check on real books, not evidence of an edge (no loss in it).

### Parameter variants (3 only, via `--params`, history mode, all series; none selected, defaults stay)
| `--params` | bets by close day | verdict | note |
|---|---|---|---|
| `{"px_cap":0.92}` | 17 (17 won, 0 lost), net 11.77, mean 0.69, t 14.08 | `positive on only 17 independent close days: not evidence yet (20+ wanted)` | what the parent's px_cap does to the new zone: a YES-bid floor of 8c, 19 fills of 101; justifies the px_cap change |
| `{"mid_lo":0.05}` | 49 (49 won, 0 lost), net 28.88, mean 0.59, t 15.16 | `quotes-only evidence: t 15.16 on 49 close days. The size behind the quotes is ASSUMED, ...not proof of an edge` | the 5-10c sub-band: no loss at all, which cell.py calls 'unproven'; this t is zero-variance |
| `{"max_spread":0.02}` | 70 (69 won, 1 lost), net 24.14, mean 0.34, t 2.84 | `quotes-only evidence: t 2.84 on 70 close days. The size behind the quotes is ASSUMED, ...not proof of an edge` | fewer fills, the same one loss |

## Replay of the bot's own filters on recorded near-close frames
A replay of the code's own `on_tick` (the real class, a real `Context`, cash assumed $5,000) on `panel.frames('data', start=2026-12-26, fine=True)`: 272 frames of AAA/diesel markets, 8 events, last frame 2026-12-28 22:08Z. This is a replay of the filters on recorded books. It says nothing about whether the cell pays. First frame at which the mutant sends an order, per event:

| event | first order (UTC) | h | rung | yb / ya | NO ask | qty | displayed ybs | claimed edge |
|---|---|---|---|---|---|---|---|---|
| KXDIESELD-26DEC26 | 12-26 03:58 (slow frame) | 1.01 | 4.95 | 4 / 5c | 96c | 51 | 4000 | 0.0148 |
| KXAAAGASD-26DEC27 | 12-27 03:45 (fine) | 1.22 | 3.345 | 7 / 8c | 93c | 53 | 3022 | 0.0279 |
| KXDIESELD-26DEC27 | 12-27 03:45 (fine) | 1.22 | 4.92 | 4 / 5c | 96c | 51 | 1295 | 0.0148 |
| KXAAAGASD-26DEC26 | no order (one slow frame in the window; rungs 3.35 at 85-86c and 3.355 at 2/3c, a 2.5c mid) | | | | | | | |
| KXAAAGASD-26DEC28 | no order (23 fine frames; one rung priced between 2c and 98c: 28/29c) | | | | | | | |
| KXDIESELD-26DEC28 | no order (23 fine frames; rungs at 97/99c and 56/91c) | | | | | | | |
| KXAAAGASD / KXDIESELD-26DEC29 | not yet in their window | | | | | | | |

Events with an order 3, without 3 (of 6 whose window has passed); 2 more not yet in the window. The parent's code on the same frames: 0 orders on 8 events. Quantities are what the code asks for (the $50 cap and fill_frac 0.4 of the displayed size: the cap binds, the 0.4 x size does not); what the engine fills is a different question. The 12-26 gas event and the 12-26 diesel event have one slow frame only because the fine frames start 13:30Z on 12-26.

## Sources (each opened by the author)
- `research/ideas/PASSTHROUGH-420.md` and `pods/P4/bots/P4-07.md` - the parent, its gate, its kill rule, the 170-500 count.
- `scripts/cell.py` output above (this idea, 2026-12-28 22:28Z) - the cell, its mirror and sibling bands.
- `strategies/p4_fuel/p4_aaa_lasthour_shoulder_m1.py`, `research/gate/p4_aaa_lasthour_shoulder_m1.json`, `research/backtests/p4_aaa_lasthour_shoulder_m1.json` (the last backtest run, snaps).
- The PM's fine_scan.py and spacing.py measures (about one rung between 2c and 98c per event; 0 in-band frames on 266 near-close frames): quoted from the brief, not re-run by this author; my own replay above is consistent with them (events with a single 2-98c rung at mid-window: 12-27 gas, 12-28 gas).
