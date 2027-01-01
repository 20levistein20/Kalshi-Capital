---
id: MAKER-825
title: AAA daily pair maker m1 - quote a first leg only where a strictly positive lock exists, quote the second leg only at the locking price, exit stale first legs by taker inside the event cap
family: maker
desk: P4
mandate: P4
author: Quant P4 developer subagent, 2026-12-31 (pre-declared before any run of the mutant)
status: killed
claimed_by: null
created: 2026-12-31
---

**Read this first.** A measurement of ONE change to `strategies/p4_fuel/p4_aaa_pair_maker.py` (mutant `strategies/p4_fuel/p4_aaa_pair_maker_m1.py`). Not an edge claim, not a seat request. Written and committed to disk BEFORE the mutant was gated or replayed. Parent result to beat: `research/notes/p4-aaa-pair-maker-2026-12-30.md` (pairs -8.00c a set on 81 sets, naked remainder -39.0c a contract on 59, total -$29.51 on 3 settled close days; 61 of the 81 sets had legs filled 1 to 6 hours apart, so they locked the MOVE, not the spread).

## Hypothesis
The parent loses because a "pair" is two fills of one rung hours apart: YES + NO = 1.00 - p1 - p2 locks a positive number only if p1 and p2 are the prices the pair was QUOTED at, and the parent joins whatever the best bid is when the second leg is posted, after the ladder has moved. If the second leg is posted ONLY at the price that locks a strictly positive spread net of fees (`1 - p1 - lock_min`), every completed set locks at least `lock_min` (2c) by construction, and a first leg is not opened unless the rung's own book offers that lock (`yes bid + no bid <= 0.99 - lock_min`, i.e. a spread of at least 3 ticks at 1c). What remains is the cost of first legs that never find their second leg: those are exited by a taker sell after `stale_min` minutes (loss = the half-spread or more, plus the taker fee) when the exit fits inside the file's `event_cap_usd` logic, else held to the AAA print.

## Mechanism (who pays, and why the sign could change)
Counterparty: retail and hedger flow crossing a 3c-or-wider book for its own reasons; it pays the spread on both sides over time. The parent note shows the only legs filled within 10 minutes of each other (10 diesel sets, one event) locked +1.50c a set on a 1c-wide book. The mutant asks for wide books only (3c+), where the half-spread is 1.5c a side instead of 0.5c, and refuses to leave an unpaired leg outstanding for more than `stale_min`. The trade-off is explicit: the filter removes most rungs (the parent note: over half the two-sided daily books are ONE tick wide), so fill counts will be small; the stale exit converts the naked-leg bet (-39c a contract in the parent) into a bounded realised loss. Whether exit cost plus the rung's fill scarcity leaves a positive total is exactly the open question.

## The change (the only one, inside the EVOLVE-BLOCK)
1. First leg quoted (joined best bid on its side, post-only, as the parent) only on a rung with `best yes bid + best no bid + maker fees <= 0.99 - lock_min` (parameter `lock_min`, default 0.02, band 0.01-0.05).
2. When a first leg is held unmatched, the opposite side is quoted for the unmatched quantity at exactly `floor_tick(1 - p1 - fees - lock_min)` (p1 = the dearest unmatched lot, so every lot locks at least `lock_min`), never joined at another price; if that price would cross (not post-only valid) nothing is posted. No more first legs on the surplus side while it is unmatched. The pull rule (perp move) applies to first legs only: completing a pair is risk-reducing whatever the perp did.
3. A first leg older than `stale_min` minutes (parameter, default 20, band 10-40; age counted from the tick that first saw the fill, FIFO pairing within a rung) with no second leg is sold by taker at the displayed bid, only if `worst_case(legs after the exit) + realised exit losses already booked in that event + this exit's estimated loss <= event_cap_usd`; else held. No exit inside the last `min_close_min` (13) minutes; held to the print then.
Everything else (POD, charter check from config, series, caps, rung band, qty, ttl, pull rule, THESIS structure) is the parent's. PARAMS and BANDS gain `lock_min` and `stale_min`, THESIS is rewritten to name the changed mechanism (outside the block, required by the gate).

## Markets and data
- KXAAAGASD and KXDIESELD daily ladders, recorded two-minute books (`backtest.py --mode fine`, `--prints volume` and `--prints strict`, `--perp-lag 0` and `1`). Clock: fast (as the parent; the gate decides).
- Unit: the close day. About 5 settled close days exist today (12-27 to 12-30/31); the gate is 20. Under 20, every result is a lead or a warning.
- Replay limits (stated again in the note): resting fills come from volume steps; 45% of intervals trade at several prices or on both sides and the replay sees one print; before 12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through fills; your own better bid would have changed the flow; a taker exit is filled at the recorded displayed bid at the bot's tick, at most 50% of the displayed size.

## Expected edge net of fees and spread, and capacity
Fees: the daily series charge no maker fee (`m.fee[2] == 0`); the taker exit pays `ceil(0.07 * C * p * (1 - p))`, about 1.75c a contract at p = 0.5, less at the tails. A completed set at the lock price earns `lock_min` (2c) or more; an exited leg loses the half-spread (1.5c on a 3c book) plus up to 1.75c taker fee, about -3c, PLUS whatever the ladder moved. So break-even needs roughly 60% of first legs to complete a set inside `stale_min`. Whether that happens is the measurement. Capacity: 5 lots a side a rung, at most 4 rungs an event, event worst case under $60.

## Variants (pre-declared, at most 3 via `--params`; the defaults are the base run, not a variant; all runs recorded, none dropped)
- V1 `{"lock_min": 0.01}` (first leg on 2-tick books, 1c lock): more rungs qualify.
- V2 `{"stale_min": 10}`: exit sooner.
- V3 `{"stale_min": 40}`: exit later.
Order of reading: base first, then V1-V3, all reported whatever their sign. A variant that beats the base is not adopted; it is a reading.

## Kill condition (pre-declared before any run)
Evaluated on SETTLED events only, pooled KXAAAGASD + KXDIESELD, the close day as the unit, with `--prints volume` and `--prints strict` both and `--perp-lag 0` and `--perp-lag 1` both for the base parameters. The idea is **KILLED (dropped, no forward-board registration, no seat)** if ANY of:
- K1: the pooled settled total (pairs + exited legs + held remainder) is at or below 0 in any of the four base runs (volume/strict x lag 0/1): the sign did not change. Or the two `prints` modes disagree on the sign.
- K2: fewer than 10 completed sets pooled in the base run (the wide-book filter leaves nothing to measure): "untestable on this window", dropped as a measurement.
- K3: realised stale-exit losses exceed the locked gain on the completed sets (net of fees) in the base run: the exit costs more than the lock earns.
- K4: the gate says REWORK twice (dropped at once).
It SURVIVES only as a LEAD (never evidence) if none of K1-K3 fires; it is then registered on the forward board by the quant lead, and nothing is said about edge until 20 close days, which at one close a day is not before 2027-01-18. With under 20 close days a negative result is a warning and a positive one a lead; neither moves capital.

## Risks and failure modes
- The wide-book filter removes the rungs where the parent traded, so the result may be "too few fills" (K2).
- The 50%-of-displayed-size taker exit may not clear a lot in one tick; a partial exit leaves a smaller surplus, counted in the split.
- The broker's no-averaging-down rule rejected 23 parent buys (legs 10c+ against); a second leg posted after a big move could be rejected the same way, which would leave the first leg to the stale exit. Counted from the replay's reject line and reported; if it blocks hedging legs, that is an SDK question for `ops/requests/`.
- Lesson repeated if wrong: LESSONS "a quote into a print you cannot see", "edge in 1-2c levels".

## Result (appended after the runs; the text above is unchanged from before the first run)
Note: `research/notes/p4-pair-lock-2027-01-01.md`; script/output `research/notes/p4-pair-lock-2027-01-01.py` / `.out.txt`; diagnostics `-diag.py` / `-diag.out.txt`. Gate: one REWORK (`--quick`, private attribute names, renamed), then SHIP on the full run, hash `89e5d2d4aa0d93d9`.
Base runs (settled events, gas + diesel pooled, 5 close days 12-27 to 12-31), total = sets + exited + held: lag 0 volume **-$42.43**, strict **-$42.79**; lag 1 volume **-$41.45**, strict **-$42.33**; all 5 days negative in every run. Sets lock +2.0c to +2.4c (51 sets, +$1.21); 13-19% of first legs find a second leg; the stale exits cost -$44.08 on 282 contracts (-15.6c a contract, 14.6c of it the ladder's move). The plain parent on the same window: -$44.69 / -$45.32 (lag 0), -$38.74 / -$39.12 (lag 1).
Kill rule: K1 FIRES (all four base totals at or below 0), K2 does not fire (51 sets), K3 FIRES (exit losses $44.08 against $1.21 locked), K4 no (one REWORK). **KILLED**, as declared. Variants (all run, all negative, lag 0, volume / strict): V1 `lock_min 0.01` -$43.13 / -$43.17; V2 `stale_min 10` -$41.95 / -$42.31; V3 `stale_min 40` -$33.01 / -$33.04. 5 close days against a gate of 20: a warning, not evidence. Nothing seated, nothing on the forward board.
