---
id: PASSTHROUGH-420
title: AAA daily ladders, last hourly quote before the close - sell the 10-25c 'above' rung (NO, taker, held to the print); the P3 natgas lead on a different subject. A LEAD on candle quotes with size ASSUMED, not an edge
family: passthrough
desk: P4
mandate: P4
author: "quant P4 developer subagent (the bot, gate and backtests); cell.py numbers are the Head of Engineering's public lead, re-run here"
status: seated
claimed_by: null
created: 2026-12-26
---

## Hypothesis
At the last hourly quote before a daily AAA close (KXAAAGASD, KXDIESELD), rungs whose YES mid is 10-25c on a spread of at most 5c are overpriced: they hit about 1 time in 20 against a 16c mid, so buying NO at the ask and holding to the AAA print collects a longshot premium. The bot takes no view of the national average: its P(YES) is a fixed shrink (0.5) of the rung's own mid, so `fair` states the claim, it is not an independent forecast.

## Mechanism (why the edge exists and who is on the other side)
Candidate payer: retail takers who buy a cheap 'above' ticket one rung above the ladder's centre because a 10-25c price looks like a small bet on a move, in the hour when the ladder has the least left to move (the print is known to inside one rung, gas mean |error| 0.16c; `research/notes/p4-aaa-shoulder-mechanism-2026-12-26.md` section 1, by another agent). **The payer is not identified.** The data are also compatible with a small centre bias of the ladder (-0.04 to -0.07c against the print) plus a width excess (the rung's implied sd is 1.3-1.8x the realised centre error); n = 66 events cannot separate those. The mirror cell (YES on 75-90c rungs) does not pay (-2.37c), so this is one-sided: not a pure width error.

**Same mechanism as an existing P3 bot, on a different subject.** Desk P3 already holds a natgas version of this idea (`strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py`, LADDERFAIR-321: the 10-25c rungs of KXNATGASD, NO, last hour). This is NOT a fork and shares no code: it was written from scratch for KXAAAGASD/KXDIESELD (a different settlement source, AAA's published average posted 9-11 h after the close, instead of a Pyth minute print; a different clock; two series; one capped bet per event). I read the P3 file only for the SDK shape. The natgas lead and this one are two looks at one mechanism and must not be counted as independent evidence for each other; the Head of Engineering's own pooled table says the shoulder "holds on two" series and AAA is "a different mechanism".

## Markets and data
- Series KXAAAGASD, KXDIESELD (daily, strike type 'greater'). Daily AAA markets list only 16-18 h before the close (13:00Z the day before; close 04:59Z = 23:59 ET), so there is no multi-day lead to model; the last hourly quote is the candle ending 04:00Z (23:00 ET), 0.98 h before the close. Rungs settle 9-11 h after the close (the AAA print).
- Data: the market's own `yb`, `ya`, `ybs` (size bid for YES = size offered as NO), the clock. No perp, no AAA feed, never `ctx.settled`.
- Clock: slow (30 min). The window (0.5-1.25 h before the close) is 45 minutes wide, so at least one slow tick falls inside it every day.

## cell.py numbers (quoted whole; run 2026-12-26 20:20Z, read-only, `--no-write`)
Command: `python3 scripts/cell.py --series KXAAAGASD,KXDIESELD --band 10-25 --side no --h 0.5-1.5 --placebo KXWTI --tried 13 --no-write`

> **Verdict (pool by close day): holds on candle quotes: +8.45c a contract, t 2.79, 3 losing of 55 close days, worst -86.8c, halves +10.15c / +6.80c. A lead to confirm on recorded books, not a seat on its own.**

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 39 | 40 | 16.2c | 0.05 | +9.10c | 2.56 | 2 | -86.8c | +13.99c | +4.45c |
| KXDIESELD | 27 | 28 | 15.0c | 0.04 | +9.16c | 2.57 | 1 | -81.1c | +13.13c | +5.48c |
| KXWTI (placebo) | 31 | 31 | 16.2c | 0.13 | +1.55c | 0.26 | 4 | -85.9c | +7.64c | -4.16c |

Mirror (YES 75-90c): 40 days, -2.37c, t -0.43, 8 losing days, halves -14.01c / +9.26c. Other horizons (cell): 2 h +7.40c (t 2.54), 3 h +5.22c (t 1.71), 6 h +3.13c (t 1.03). Recorded books: 1 event on 1 close day, size displayed 1,134 contracts.

**`--tried` honesty.** I passed `--tried 13`, the number the lead was given. It is not the honest count. The mechanism note by another agent counts at least ~170 tested price/side/horizon cells on the national AAA daily and weekly ladders (about 500 counting PASSTHROUGH-416) and the fund-wide scan at m = 812; the natgas cell this idea descends from was itself named by a scan of 652 tests. A t of 2.79 would not survive any of those counts. That note's own cuts of the same cell: spread <= 8c +5.38c (t 1.60, 6 losing days), no spread filter +5.84c (t 2.43), from 10-12 on only gas +7.96c (t 1.16) and diesel +4.03c (t 0.42); the three losing events (gas 10-05, diesel 10-24, gas 11-05) are all before 11-05, with 0 losses on the 12 band rungs after that; the whole window is one falling market (AAA fell 0.54c a day, rose on 29-32% of days), and a rung sitting at the last print needs an up day to lose.

## Expected edge net of fees and spread, and capacity
Taker fee `ceil(0.07 * C * P * (1 - P))` is inside every number above and in the bot's edge: at a YES mid of 16c with yb 14c the NO ask is 86c, fee about 0.8c a contract, fair NO 92c (shrink 0.5), so edge at fill about +5c on paper; the measured cell is +8.45c with a short tail (win about +15c, loss about -85c, 1 in 18 days). Capacity: roughly one rung per event (1.03 rungs per event in the band), about 0.45 events a day per series on candles; displayed size is 1,000+ on the few recorded books, but the bot sizes by a dollar cap ($100 an event, about 115 contracts at 86c), not by the book.

## The bot, and how it tests its own claim
`strategies/p4_fuel/p4_aaa_lasthour_shoulder.py` (POD P4, slow clock). PARAMS (all with BANDS): h_lo 0.5, h_hi 1.25, max_spread 0.05, mid 0.10-0.25, shrink 0.5, edge_min 0.03, event_cap_usd 100, max_rungs 1, px_cap 0.92, fill_frac 0.4. One order per event (an event already held is skipped, a ladder's rungs share one cap), NO at the ask as a taker, no exits, no adding, never reads `ctx.settled`. Every order carries `fair` = 0.5 x the rung's mid.

Pre-declared kill (in the THESIS): **Wrong if** after 20 settled events the realised net per contract after fees is not above 0, OR 3 of any 10 consecutive settled events lose, OR after 10 settled events the fills average under 5 contracts a rung.

**The 5-day idle rule.** Daily markets exist only for the last 16-18 h of a day and the cell exists on only about 46% of close days (55 of ~120 on candles, both series pooled), so gaps with no fill will happen. The bot does NOT widen its band to avoid retirement. A filled event stays open until the print 9-11 h after the close, which counts as open. Measured: the history replay's longest stretch without a fill is 18.5 days (gas), 16.5 days (diesel and both), so the live idle rule WOULD retire this bot in a quiet spell; the 7 recorded days show 3.66. If the PM wants the bot to live, that is a decision about the rule, not about this file.

## Gate
`python3 scripts/admit.py strategies/p4_fuel/p4_aaa_lasthour_shoulder.py` -> **SHIP** (clock slow; `research/gate/p4_aaa_lasthour_shoulder.json`). The first run was REWORK only because the policy refuses private (underscore) method names; I renamed two helpers and the second run shipped. No near-copy flag.

## Backtests (`--mode history`, Kalshi's hourly closing quotes 2026-08-21 to 2026-12-19, ASSUMES 20 contracts displayed on each quoted side, the taker gets half, so each fill is 8-10 contracts; `fill_frac` 0.4 binds)
**The dollars below are for about 8 contracts a bet, not for the $100 cap.** They show hit rate and sign, not P&L at size.

KXAAAGASD (`--series KXAAAGASD`):
```
bets by close day (ladders closing the same day move together): 36 (34 won, 2 lost), net 26.79, mean 0.74, worst -6.95, best 1.74, t 2.41, best is 6% of the profit
verdict: quotes-only evidence: t 2.41 on 36 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge
```
out-of-sample half: pnl 2.06, sharpe 0.65, fills 9. Fills on a quote of an hour the rung did not trade: 0 of 36. Longest stretch without a fill 18.46 days.

KXDIESELD (`--series KXDIESELD`):
```
bets by close day (ladders closing the same day move together): 28 (27 won, 1 lost), net 22.82, mean 0.82, worst -6.49, best 1.74, t 2.91, best is 8% of the profit
verdict: quotes-only evidence: t 2.91 on 28 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge
```
out-of-sample half: pnl 4.9, sharpe 1.53, fills 11. Fills on a quote of an hour the rung did not trade: 2 of 28. Longest stretch without a fill 16.48 days.

Both series, and without `--series` (the same 64 fills; the all-series run adds only ladders the bot never trades):
```
bets by close day (ladders closing the same day move together): 53 (50 won, 3 lost), net 49.61, mean 0.94, worst -6.95, best 2.63, t 3.51, best is 5% of the profit
verdict: quotes-only evidence: t 3.51 on 53 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge
```
out-of-sample half: pnl 6.96, sharpe 1.55, fills 20 (the all-series run: pnl 8.7, sharpe 1.88, fills 21). Bets by event: 64 (61 won, 3 lost), t 3.67. Fills on a quote of an hour the rung did not trade: 2 of 64. The verdict is not LOSES and not luck, and I do not read more into it than "a lead on quotes with the size invented". It matches the cell.py pool (the bot's 53 days against cell.py's 55) because it is the same cell run through the engine; it is not a second sample.

`--mode snaps` (the 7-8 recorded days): **1 fill** (pnl 15.13 on that one fill, fees 0.97, edge at fill 0.0675), out-of-sample half 0 fills, longest stretch without a fill 3.66 days. One fill is not evidence of anything except that the bot can place an order on a recorded book.

### Parameter variants tried (3, all from the BANDS; none selected, defaults stay)
| `--params` | close days | won/lost | net (8-lot) | t | out-of-sample half | note |
|---|---|---|---|---|---|---|
| `{"max_spread":0.03}` | 43 | 40 / 3 | 30.75 | 2.24 | pnl 3.87, 18 fills | the same 3 losses, fewer wins |
| `{"h_lo":0.3,"h_hi":1.5}` | 53 | 50 / 3 | 49.61 | 3.51 | pnl 6.96, 20 fills | identical to the default: hourly frames put exactly one quote in either window, so history cannot test the window |
| `{"mid_hi":0.30}` | 57 | 52 / 5 | 49.85 | 2.88 | **pnl -3.22, sharpe -0.57, 23 fills** | wider band adds 2 losses and the out-of-sample half goes negative: the claim is narrow |

## Kill condition (pre-declared)
The THESIS rule above, applied by settled event on the recorded ledger: realised net per contract after fees not above 0 after 20 settled events; or 3 of any 10 consecutive settled events lose; or fills averaging under 5 contracts a rung after 10 settled events. Also: if the history pool's three losses are followed by a rising-price regime in which this cell loses, that is the failure the sample could not rule out.

## Risks and failure modes
- Worst case per event is the dollar cap: $100 x `size_mult` (and never above `ctx.limits.market_loss`, which is $500 on a $100k desk, or `subject_loss`); the NO side can only lose what it cost, fee included. `risk_check.py` saw a worst market and subject loss of $99.39 in its sim, 0 rejected orders. Gas and diesel are two subjects: both can lose on the same close day, worst day about $200. Three losing events of 10 cost about $260-300 (5-6% of a half-allocation Rookie's $5,000); the bot ladder's -10% rung is about six such losses.
- A short-tail book: 18-20 wins of +15c, then -85c. The cell's t is what a book looks like before its loss.
- The size is not shown anywhere on candles. Only one recorded event (1,134 displayed) says it exists; the bot's `fill_frac` 0.4 and the broker's 50% apply.
- Not independent of P3's natgas bot or of the other desks' last-hour cells (one 5 PM-style quiet-hour mechanism). The AAA print is also a daily series that moved one way (down) over the sample.
- The idle rule (above). Repeats LESSONS.md's warning about a fair that is the Kalshi mid restated: here `fair` IS a shrink of the mid, so the logged edge at fill is a statement of the hypothesis, not evidence; the ledger's realised result is the only test.

## Sources (each opened by the author)
- `scripts/cell.py` output above (this idea, 2026-12-26 20:20Z) - the cell, +8.45c, t 2.79, 55 days.
- `research/notes/last-hour-shoulder-2026-12-26.md` - the fund-wide shoulder table; AAA row +6.32c, t 1.54, 40 days, "a different mechanism".
- `research/notes/p4-aaa-shoulder-mechanism-2026-12-26.md` (another agent) - timing, band 1.03 rungs an event, the 0-of-12 after 11-05 cut, centre-bias vs width, N tried.
- `strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py` - read for the SDK shape only; not copied.

## Quant follow-up, 2026-12-26 22:1xZ (claim quant:P4:2026122621): three checks of the seated lead (no edge claimed)
Three independent sonnet subagents plus my own backtest rerun; I read each report against its .out.txt and re-ran `cell.py` myself (55 close days, +8.45c, t 2.79, 3 losing days: ties to all three). Tried this shift: 6 regime cuts + months (regime note), 4 weekly cells + 2 pooled (weekly note), 4 entry-window/trim variants (audit); the pooled cell itself stays one of 170-500 earlier looks, so no t below survives that count.
1. **Blind recompute** (`p4-shoulder-audit-2026-12-26.md`, own code, did not read this desk's notes): reproduces. First in-band rung above the centre: 67 events, 56 close days, +8.89c a day, t 2.98, 3 losing days (2026-10-05 gas -80.2c, 2026-10-24 diesel -81.1c, 2026-11-05 gas -86.9c), 3 YES hits in 67 events (4.5%) against a break-even 14.1%. Not a stale quote: every entry frame is exactly 59 min before the close. Survives the hour before (1.5-2.5 h: +7.68c, t 2.63) and trimming the first and last 5 close days (+7.83c, t 2.17; bootstrap 0.0 to +14.0c). From 2026-10-08 on: 28 events, 2 hits, +7.2c, t 1.45.
2. **Regime** (`p4-shoulder-regime-2026-12-26.md`): no regime dependence is detectable. Prior-day print up / down +9.77c / +7.97c (p 0.65); trailing-5-day sd high / low +9.82c / +7.73c (p 0.89, flips sign under an expanding median); 5-day cumulative up / down +13.82c / +5.32c (p 0.15, mostly Aug-Sep vs Oct-Dec). By month: Aug +14.1 (3 d), Sep +13.9 (19 d, 0 hits), Oct +3.5 (19 d, 2 hits), Nov +5.9 (12 d, 1 hit), Oct-Dec +4.78c t 0.97. Each sub-cell can only see 7.5-10c a day, about the whole edge, so nothing here is more than a lead either way; the decay from Sep to Oct-Dec is real in the numbers and unexplained.
3. **Weekly replication** (`p4-shoulder-weekly-2026-12-26.md`): cannot be done. KXAAAGASW/KXDIESELW give 7 events on 5 close days, 4 of them already daily cell days on the same AAA print (verdict: "not evidence yet: 5 close days, 20 needed"; +0.60c, t 0.06; the only weekly loss is 2026-08-31). A weekly ladder has a 10-25c rung with spread <= 5c in the last 1.5 h on about 20% of events. A null there is no information; the weekly is not a second sample. Placebo KXWTI +1.55c, t 0.26.
4. **Rerun on my side**: `backtest.py --mode history --series KXAAAGASD` (gas only, 20-lot assumed): 36 bets, 34 won, 2 lost, net 26.79 at 8 lots, t 2.41, out-of-sample half +2.06 on 9 fills (sharpe 0.65); `--mode snaps`: 1 fill. Recorded books (12-23..12-25, gas only): displayed NO size 1,012 to 2,030, median 1,093 on 4 observations; diesel had no in-band rung. `data/fine` is not in this checkout (status: 0 near-close days), so the entry-time table still has 1-2 days per row.
**Verdict: still a LEAD on candle quotes, not an edge.** 3 YES hits in 67 events carry the whole result (each loss costs about 8 wins), the exact binomial for 3 or fewer hits at the break-even rate is 0.011 before the 170-500 earlier looks, and the post-October half is not distinguishable from zero. No change to the seat; the recorded ledger is the only test left.
**Rule mismatch for the PM:** the THESIS says retire at 3 of any 10 losing events; the 12-26 committee line says the 2nd losing event in any 10. At the measured 4.5% loss rate the 2-in-10 rule ends the seat by luck in 7% of paths by event 10, 18% by 20 and 35% by 40 (3-in-10: 3% by event 20); on the real candle sequence it would have fired at event 55 with the book at +454c. A break-even bot (14-15%) trips 2-in-10 76% of the time by event 20. Recommend the PM state one rule; I changed nothing.

## Quant follow-up, 2027-01-01 16:3xZ (claim quant:P4:2027010116): the pooled cell is confirmed; the open question is capture
HO-FUND-005 (the same cell pooled over the eight other daily ladders, no natgas) read CONFIRMED out of sample: +8.25c a close day, t 5.61, 124 hold-out close days, 18 losing; its own AAA rows on the hold-out are the series table's KXAAAGASD +6.42c/event (69 events, 5 losing, t 2.04). That answers "is the premium a property of daily ladders": yes, per the registration's own CONFIRMED line, and HO-P4-001 stays UNSPENT for good (the pooled look covers it). It does NOT answer capture: P4-07 needs a rung in 10-25c on a 5c-or-tighter spread in a 0.5-1.25 h window, and the December ladders show about one rung an hour out.
Tried this shift (all three params left at the seated defaults, nothing tuned): (1) `--mode fine --clock slow` vs `--clock fast` on the seated file, same recorded books 12-27..01-01 (14 events): slow 2 fills, +12.74, t 1.62, edge@fill 0.048; fast the same 2 events, +14.84, t 2.58, edge@fill 0.058. Two close days: a lead on timing, not a measurement. (2) `--mode history` on the seated file (hourly closing quotes, 20 lots ASSUMED): 64 events, 61 won, 3 lost, +49.61, by close day 53 (50 won, 3 lost) t 3.51, KXAAAGASD t 2.41 / KXDIESELD t 2.91; verdict "quotes-only evidence ... supports a capped Rookie seat on recorded books". (3) The one change, `CADENCE = "fast"`, is `strategies/p4_fuel/p4_aaa_lasthour_shoulder_m1.py` (gate SHIP with `--parent P4-07`; its history run did not finish in the shift's time and is not quoted: a fast clock has no extra ticks between hourly frames, so history should equal the parent's).
Not used, on purpose: the pooled table's other horizons (2 h +8.84c, t 6.79 in that hold-out look) are a reading of the vault that was already spent; a 2 h window built on it would be tuned on the hold-out. The 1.25 -> 1.5 h widening is inside P4-07's declared band and is the trader's to tune, not a new file.
Board: FW-P4-003 (fast clock, series KXAAAGASD,KXDIESELD) registered 2027-01-01T16:31Z next to FW-P4-001 (slow): the two read the same close days, so the board shows whether the clock alone changes capture. Kill: no extra fill over the parent after 20 forward close days, or net per contract not above 0. Per the registration's CONFIRMED line a Rookie seat of the m1 file is the PM's call; I do not seat it (P4-07 holds the idle clock until at least 01-06 04:12Z and the desk's evidence is one settled event and one open position).
