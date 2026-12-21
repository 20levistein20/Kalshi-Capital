---
id: CRACK-203
title: Diesel/RBOB crack OU with a holiday and early-close guard (mutant m2 of P2-04)
family: crack
desk: P2
mandate: P2
author: "quant P2 (mutation of P2-04)"
parent: P2-04
status: gated
claimed_by: null
created: 2026-12-21
---

## Hypothesis
The seated crack bot (P2-04, `p2_crack_ou_m1`, parent idea CRACK-202) only flattens on Friday (flat from 20:00Z, no entries from 16:00Z). The diesel and RBOB perps close early before holidays: the desk trader read `next_close_ts` on the Kalshi connector for both products on Thu 2026-12-24 at about 20:25Z (the trader's 20:30Z shift note, `pods/P2/desk/2026-12-21.md`; no reopen time was shown). A crack position opened Tue night to Thu is therefore held into a closure with the product leg frozen (it cannot be closed or repaired) while the crude leg may keep trading: an unhedged one-sided barrel over a long weekend, exactly the failure the strategy guide forbids ("never hold a leg alone through a weekend close"). A schedule-aware guard removes that tail without changing any signal.

## Mechanism (why the edge exists and who is on the other side)
No new edge: the mechanism is the parent's (refiners and blenders close stretched cracks; the other side is outright product and crude flow). This mutation is risk hygiene: a holiday closure is a scheduled event the model does not handle, so the bot refuses to be exposed across it. The cost is forgone trades in the hours before and on a holiday and a second round-trip cost when a position has to be closed early.

## The single change (inside the EVOLVE-BLOCK, versus P2-04 / `p2_crack_ou_m1`)
- Schedule field check: the SDK does not carry a next-close time. `engine/adapters/perps.py` `normalise()` keeps only `schedule.is_open` (as `open`) and `schedule.next_open_ts` (as `next_open`, which the recorded snapshots do not contain: checked on the 12-19, 12-20 and 12-21 snapshot files and in `engine/sdk.py`); `schedule.next_close_ts` is dropped, and `data/meta/perp_tape.json`, `perp_bars.json` and `data/cache/perp_candles.json` hold no schedule. So a live-field guard is not possible without an engine change (ENG request below) and the guard is a deterministic calendar computed from `ctx.now`.
- Calendar: New Year, MLK (3rd Mon Jan), Presidents (3rd Mon Feb), Good Friday (Gregorian Easter algorithm minus 2 days), Memorial (last Mon May), Juneteenth, July 4, Labor (1st Mon Sep), Thanksgiving (4th Thu Nov), Christmas. Fixed dates on a Saturday are observed on the Friday and on a Sunday on the Monday; New Year on a Saturday is not observed on the Friday. The day after Thanksgiving is an early-close day (not a holiday).
- Guard (UTC): on the eve of a holiday (the UTC day before, including the Sunday before a Monday holiday) and on the day after Thanksgiving, an early close at `hol_close_utc` is assumed; no entries from `hol_noentry_h` before it and flat from `hol_flat_h` before it. On the holiday itself (all UTC day) no entries and any position is flattened. `near_close` becomes `friday flatten OR holiday flatten`, and the entry block becomes `friday no-entry OR holiday no-entry OR cooldown`.
- New PARAMS (and BANDS): `hol_close_utc` 20.0 [16.0, 20.4], `hol_flat_h` 3.0 [2.0, 6.0], `hol_noentry_h` 8.0 [4.0, 14.0]. With the defaults, Thu 12-24: entries allowed to 11:59Z, none from 12:00Z, flat from 17:00Z (3.4 h before the observed 20:25Z), all of Fri 12-25 flat and out. There is no switch to turn the guard off.
- Unchanged: fit, z levels, hl window, costs and margin, sizes, cooldown, open-book bar filter, the Friday rule.
- Funnel logging (NON-BEHAVIOURAL): per tick, at most 4 `ctx.log` lines plus the existing `enter` line (at most 5 of the 6 allowed): calendar and guard state; per product the joint open bars have/need and the fit status (reason when unusable: short history, not mean-reverting, t above `t_max`, mean off sample, no live book) and z; the verdict (blocked by guard/cooldown/Friday, which gate rejected per product, sizing, or ENTER). `fit_` records its reason in a per-tick attribute and `series_`/`view_` the joint-bar count; none of this feeds a decision. Checked: off-holiday orders of m2 equal m1's in a planted-OU unit test (7 shocks) and the sim backtest is identical (sim#1 pnl -39.13, 24 fills for both).

## Markets and data
- Perps: KXDIESELFUTURE or KXRBOBFUTURE (long-crack leg) versus KXWTIFUTURE, as the parent.
- Data: `ctx.now` only for the guard. Clock: slow (30 min).
- Evidence for the early-close assumption: the desk trader's connector read (products only, Thu 12-24 about 20:25Z). The hourly candle cache (`data/cache/perp_candles.json`) shows WTI and Brent with a last candle stamped 20:00Z on both Thu 11-26 and Fri 11-27 against 22:00Z on a normal day (a 1 to 2 h early close depending on whether the stamp is a candle start or end; I did not settle which), but it holds no product candles before 12-10, so no past holiday is observed for diesel or RBOB. Every other holiday's early-close hour is an assumption.

## Expected edge net of fees and spread, and capacity
Expected edge change is about zero or slightly negative: the guard only removes trades, and costs about 2 x (2 fees + spread) of the notional (about 60 bps of notional at diesel and WTI spreads) when a position is flattened early. The value is tail protection (an unhedged leg over a holiday: a 12% crude group shock on a $2,500 leg is about $300 against a $5,000 Rookie allocation). Fewer holiday-adjacent entries add a little idle-rule exposure: this bot already has few trades.

## Kill condition (pre-declared)
Kill the mutant if any position is open at a product perp's scheduled early close or holiday (the guard failed), or if after 40 round trips net P&L after fees and funding is negative (the parent's kill). Retire the guard parameters if the observed early-close hour on the next holiday (seen via the connector `next_close_ts` by the trader) is earlier than `hol_close_utc - hol_flat_h` (then widen `hol_flat_h` inside its band) or if the products show an open book on a day the calendar blocks (then the assumption is wrong and the guard costs entries).

## Risks and failure modes
- The early-close hour on holidays other than Christmas Eve is assumed, not observed; Good Friday, Memorial Day and others may close earlier or later, or not at all for perps.
- A UTC calendar day is not the exchange's trade date (the session opens about 23:00Z the evening before): the guard is deliberately a little wider than the schedule it models; reopen times are unknown so the bot may stay flat for some hours after the product is back (Fri 12-25 is blocked in full; Sun 12-27 evening and later is unblocked).
- Flatten is a taker order: if the product book is already closed the `reduce_only` close is rejected and retried each tick; the 3 h margin before the observed close is the protection, not the retry.
- The calendar is US-centric; non-US closures (UK bank holidays on Brent) are not modelled, and Brent is not a leg of this bot.
- Repeats LESSONS batch-1 rule 3 only in reverse: the logging is added so the ledger can tell blind from patient. First fit still needs 96 joint open bars (46 at the 22:17Z 12-21 snapshot per the real-input check; about Tue 12-22 22:00-24:00Z), so the guard may be live before the first possible trade.

## Variants and backtests (every run recorded)
- Unit test of the guard (scratch script, table in the quant's report): 37 timestamps, 0 mismatches against the expected flags, including Wed 12-23, Thu 12-24 at 16:00Z and 20:00Z, Fri 12-25, Thu 12-31, a normal Tuesday and a normal Friday.
- Gate: SHIP, `python3 scripts/admit.py strategies/p2_spreads/p2_crack_ou_m2.py --parent strategies/p2_spreads/p2_crack_ou_m1.py` (warning only: never traded in three synthetic worlds).
- `scripts/backtest.py` default params: sim#0 0 fills; sim#1 pnl -39.13, 24 fills, fees 22.65 (identical to m1); snaps 92 steps 0 fills; candles 716 steps 0 fills (known seeding artefact: `ops/requests/P2-candle-backtest-seeding.md`, so candles say nothing about the guard).
- Variant `{"hol_flat_h":5.0,"hol_noentry_h":12.0}`: identical results to default (sim#1 -39.13, 24 fills; snaps and candles 0 fills).
- Variant `{"hol_close_utc":16.0,"hol_flat_h":2.0,"hol_noentry_h":4.0}`: identical to default.
- Variant `{"z_in":1.6}`: sim#0 pnl +22.07 (42 fills), sim#1 -34.03 (39 fills), snaps 0, candles 0 fills. Plumbing only.
- The guard params change nothing in the sim runs because the synthetic world starts 2026-12-01 and runs 480 half-hour steps (to about 12-11), so no step falls in a holiday window; candles mode does span Thanksgiving but has 0 fills (seeding artefact). No backtest here exercises the guard; only the unit tests do.

## ENG request (not made by this quant)
`engine/adapters/perps.py` `normalise()` should also keep `schedule.next_close_ts` (as `next_close`) so a bot can flatten before the real close instead of a calendar assumption; Head of Engineering only, with tests.

## Sources (each opened by the author; the reviewer opens them again)
- `pods/P2/desk/2026-12-21.md` (desk trader, 20:30Z): diesel/RBOB `next_close_ts` Thu 12-24 about 20:25Z, no reopen shown.
- `engine/adapters/perps.py` lines 49-59 and `engine/sdk.py` `perp()` docstring: the fields a bot sees.
- `data/cache/perp_candles.json`: WTI/Brent hourly gaps at Thanksgiving 2026 (opened and printed).
