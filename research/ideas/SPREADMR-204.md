---
id: SPREADMR-204
title: Brent-WTI OU open-book with a holiday / early-close guard (mutant m3 of P2-03)
family: spreadmr
desk: P2
mandate: P2
author: "quant P2 (mutation of P2-03)"
parent: P2-03
status: gated
claimed_by: null
created: 2026-12-21
---

## Hypothesis
The seated Brent-WTI open-book OU bot (P2-03, `p2_brent_wti_ou_m2`, idea SPREADMR-203/m2) flattens only on Friday (`near_close` = Friday from 20:00Z, no entries from Friday 16:00Z). The two crude perps and the product perps do not close on the same schedule around US exchange holidays: the Kalshi connector shows `next_close_ts` of Thu 2026-12-24 18:45:00Z for KXDIESELFUTURE and KXRBOBFUTURE (read 22:30Z on 12-21; the trader's 20:30Z note says "about 20:25Z", which does not match this reading), and the crude perps show `next_close_ts` null while their daily break is on. A position held into a holiday closure can have one leg frozen and the other still trading, or both legs closed with no way out for days. A calendar guard that is flat before the closure removes that risk. This is a risk-control change, not alpha.

## Mechanism (why the edge exists and who is on the other side)
No new edge: the mechanism is the parent's (physical arbitrage pulls Brent-WTI back; the other side is outright crude flow, rolls and venue-specific shocks). The guard exists because a dollar-neutral two-leg book is only neutral while both legs can trade. Leaving a leg unhedged over a closure turns the spread bot into an outright crude position with a gap on reopening; the other side of that gap is whoever trades the first print after the break. The cost of the guard is the round trips it forbids (entries blocked before a closure, positions cut early).

## The single change (inside the EVOLVE-BLOCK, versus P2-03 / m2)
- The SDK quote does NOT expose a close time. `engine/adapters/perps.py` `normalise()` keeps `open` and `next_open` (from `schedule.next_open_ts`) and drops `schedule.next_close_ts`; `engine/sdk.py` `ctx.perp(t)` returns that dict; `engine/sim.py` has `perps_open(now)` only; `data/meta/perp_tape.json` and `perp_bars.json` carry no schedule field (bars are `[ts, mid, ref, spread, open-flag]`). So the guard is a deterministic rule calendar computed from `ctx.now` (pure integer date arithmetic, Easter by the anonymous Gregorian algorithm; no ticker, no price, no per-year hard-coded date).
- Closure days: New Year's Day, MLK (3rd Mon Jan), Presidents (3rd Mon Feb), Good Friday, Memorial (last Mon May), Juneteenth, July 4, Labor (1st Mon Sep), Thanksgiving (4th Thu Nov), Christmas. A fixed-date holiday on a Saturday also closes the Friday, on a Sunday the Monday (conservative: some venues do not observe it). Early-close days: Dec 24, July 3, the day after Thanksgiving. Closure session = 23:00Z the evening before to 23:00Z.
- New PARAMS `hol_flat_h` = 15.0 (UTC hour from which the bot is flat on the last trading day before a closure and on early-close days; BANDS [11, 19]; 15:00Z is 3.75 h before the earliest early close seen, 18:45Z) and `hol_noentry_h` = 18.0 (no entries within this many hours of the next holiday flatten start; BANDS [6, 36]; roughly one half-life of the parent's typical fit, a judgement not a tuned value).
- `on_tick`: `near_close` = Friday rule OR holiday flat window (flatten tag "holiday flatten" when it is the holiday rule); the entry gate adds the `hol_noentry_h` refusal. The Friday rules are unchanged.
- Limits, said plainly: the calendar is an assumption about venue behaviour. It is NOT verified for the crude perps (only the product close on 12-24 was read from the connector). A flatten can only be sent while the book is open (`on_tick` returns when either leg is closed, as in the parent), so the guard protects only if the early flat hour is before the venue closes. If the engine later exposes the live `next_close`, it should replace the calendar (request below); note the crude daily break at 22:00Z would appear as a next_close every evening and would need filtering.
- Non-behavioural logging added (not part of the change): at most 3 `ctx.log` lines per tick plus the existing `enter` line (SDK cap is 6): a funnel line (bars per leg, joint open bars have/need, fit usable or the reason it is not: bars/flat/b>=0/t/mu far, z, live spread), a holiday-guard line when within the no-entry window, and one line naming which gate rejected (no fit, near close, Friday no-entry, holiday no-entry, cooldown, z/hl, no cost, margin, size, qty). `book closed` logs once when a leg is closed. These lines change no order, no state and no return path (every former bare `return` is `return self.gate_(...)`, which logs and returns None).
- Unchanged: n, min_bars, z levels, hl window, costs/margin, sizes, cooldown, the open-book bar filter of m2.

## Markets and data
- Perps: KXBRENTFUTURE and KXWTIFUTURE; underlying = perp price / contract size; bars from ctx.perp_hist(res='bars', und=True); calendar from ctx.now only.
- Clock: slow (30 min), as the parent.

## Expected edge net of fees and spread, and capacity
Per-trade economics are the parent's (hurdle: expected reversion must exceed margin 1.1 x the sum of both legs' ctx.perp_cost_bps; perps 12 bps of notional per fill in the paper broker, plus funding which is not modelled). The guard adds no edge per trade: it removes a tail risk and forbids entries in the hours before closures (about 18 h before each flatten, e.g. from Wed 21:00Z for the Dec 24 early close) and during closures. Expected cost: a few percent of calendar hours per year (about 10 closures, each blocking up to a day plus the 18 h run-up). Capacity is the parent's.

## Variants tried
Gate: defaults only (`hol_flat_h` 15.0, `hol_noentry_h` 18.0). Backtester (`scripts/backtest.py`), all four runs: default, `{"hol_flat_h": 12.0}`, `{"hol_noentry_h": 36.0}`, `{"hol_flat_h": 18.0, "hol_noentry_h": 6.0}`. All four gave identical numbers to the parent m2: sim#0 pnl 62.27, 40 fills, fees 27.67; sim#1 pnl -1.01, 6 fills, fees 2.89; snaps 0 fills; candles 0 fills (known artefact, ops/requests/P2-candle-backtest-seeding.md). The identity is expected, not a result: the sim runs 2026-12-01 for 480 half-hours (about 10 days) and the candle cache starts 11-20 with no seeded bars, so no run crosses a holiday window and the guard never fires. Sim P&L is plumbing only. The guard's behaviour is evidenced by the unit table (calendar output and a fake-ctx check), not by the backtests.

## NO real-data P&L evidence
There is NO real-data P&L evidence for this mutant or for its parent. The guard was unit-tested only on its calendar output and on a fake ctx (a held position is closed with tag "holiday flatten" on Thu 2026-12-24 16:00Z and is not closed on a normal Tuesday); that shows the code does what it says, not that the calendar matches the venue.

## Kill condition (pre-declared)
Kill (or replace by a schedule-driven guard) if the venue's actual close on any holiday differs from the calendar by more than hol_flat_h's margin and a position is stuck over it; or if, once it has 20 round trips live, its net P&L after fees and funding is below the parent's over the same period; or if it has no fill in 5 days (idle rule).

## Risks and failure modes
- Calendar wrong for the crude perps: a leg could close before 15:00Z on an early-close day (then the flatten never gets sent), or the venue could trade through a day the calendar closes (cost: lost entries only).
- The guard flattens at a loss if the spread is against us at the cut; the hold-through-the-holiday alternative is unhedged, not neutral.
- The run-up block (18 h) removes entries that the parent would take; it is a judgement, tunable in BANDS.
- Near-duplicate of the parent by construction (the gate's duplicate check may flag it: see the final report).
- Lessons: LESSONS batch-1 rule 3 (a bot whose funnel cannot be read from the ledger): the funnel lines are the answer; rule 2 (the P2-03 candle backtest shows 0 fills, an artefact, ops/requests/P2-candle-backtest-seeding.md).

## Engine request (for the lead / Head of Engineering)
Expose `schedule.next_close_ts` as `next_close` in `normalise()` (engine/adapters/perps.py), so a bot can flatten before the real close; the Kalshi API returns it (read 2026-12-21 22:30Z: products 1798137900 = Thu 2026-12-24 18:45:00Z; crude null during the daily break).

## Sources (each opened by the author)
- Kalshi public read tool get_perps_market, KXBRENTFUTURE / KXWTIFUTURE / KXDIESELFUTURE / KXRBOBFUTURE, fetched 2026-12-21 22:30Z — `schedule.next_close_ts`, `next_open_ts` as quoted above.
- pods/P2/desk/2026-12-21.md and pods/P2/NOTES.md — the trader's holiday-hazard note and request for a guard and funnel counters.
- engine/adapters/perps.py — `normalise()` keeps `open` and `next_open` only.
