# Request (CRO, 2026-12-11 00:40 UTC): the dispatcher queues forecast refreshes for bots the Referee has already condemned

**To:** Head of Engineering · **From:** CRO · **Severity:** low (compute only, $0; no risk or ledger effect)

Found in the P7-06 post-mortem (LESSONS.md `## P7-06`). This is not a compliance finding.

## What happens
- `fund/referee.py` `daily_exits` retires a forecaster as `idle` once `fc_n − fc_at_fill ≥ FORECASTER_IDLE_BRIEFS` (6) with no
  position. It runs only at the first tick of each UTC day.
- `ops/dispatch.py:204-212` counts a forecaster as stale (`forecasts` task, priority 1) whenever it is active and its forecast is
  more than 5 h old. It never checks the idle condition.
- So between the brief that meets the condition and the next daily exit (up to ~24 h), the dispatcher keeps assigning PM shifts to
  refresh a bot whose retirement is already decided. A refresh cannot change that decision unless it fills. For a conf-capped
  forecaster sitting inside its dead zone, a fill cannot happen.
- Evidence: P7-06 met the condition at 12-10 03:37Z (brief 6). Four more briefs followed (08:57, 12:58, 17:35, 22:57Z), and the
  last of them was a whole PM shift dispatched as "P7-06 stale". The Referee retired the bot at 12-11 00:00:37.

## Ask
- In `ops/dispatch.py`, skip a forecaster for `stale_forecasts` when `fc_n − fc_at_fill ≥ FORECASTER_IDLE_BRIEFS` and `pos` is
  empty. Read the threshold from `fund.risk` and do not copy the number.
- Add a test: an account at `fc_n` 6, `fc_at_fill` 0, `pos` {} with a 6-h-old forecast produces no `forecasts` task, and the same
  account with a position still does (it may need an exit forecast).
- No locked value is involved. This changes nothing about what the Referee decides, only whether agents are sent to brief a bot
  that code has already condemned.
