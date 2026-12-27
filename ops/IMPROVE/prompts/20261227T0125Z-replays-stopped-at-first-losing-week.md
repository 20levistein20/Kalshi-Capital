# Replays stopped for good at their first losing weeks, and said nothing (Fable run 2026-12-27 00:42Z)

## Goal and why
`scripts/backtest.py` is the fund's evidence tool: every seat memo, the PM seat check and the table in
`research/notes/perps-in-history-2026-12-26.md` rest on it. The audit ran the backlog's item 2 (perp-priced files on
the longer perp history) and got results that could not be true:
- `p6_gold_ladder_fair --mode history --days 120`: 44 fills on **3** close days, "longest stretch without a fill 98.73
  days", verdict "LOSES ... over 3 close days". The same file on 24 days: 638 fills on 16 close days.
- `p1_wti_ladder_perp_m1 --days 120`: 15 close days, verdict LOSES. On 24 days: 16 close days, +$562.
The JSON carried `"status": "retired"`. Cause, found by reading the sandbox graveyard: the replay runs the real engine,
and two RANKING rules fire inside a one-bot sandbox:
1. `fund/referee.weekly_cull`: the worst bot of a desk, 7+ days old, 10+ fills, negative P&L and Sharpe. A lone bot is
   always the worst: gold was culled on 2026-09-14 at P&L -$13.14 with 81% of the window left.
2. `fund/allocator.death_by_ranking`: the bottom desk two weeks running with negative life P&L. The sandbox desk is
   ranked against seven empty desks: the WTI bot's desk was shut on 2026-11-02 at P&L -$11 with 40% of the window left.
After either, the engine holds no account, the replay goes on for months with no order, and the report counts only the
close days before. So every long replay was "P&L up to the first losing Sundays": biased toward LOSES and invisible.
The 24-day table of the last run is contaminated the same way (files showing 7 or 8 of 16 possible close days).

## Exact behaviour
- Both ranking rules are OFF in every replay mode (sim, snaps, candles, history), in the replay process only, the way
  the idle rule already is. Nothing on disk, no locked value, no engine or fund file changes. `--keep-cull` leaves them on.
- What the live rules would have done is recorded and printed: the first weekly pass at which either would have fired,
  its detail, and how many passes fired (`cull_rule` in the JSON).
- The absolute risk rules stay ON (bot ladder -10% halve and -15% retire, faulted, pod ladder): a live bot meets them
  whatever its rank. But a retirement can never again be silent: `retired` in the JSON ({ts, cause, detail,
  days_after, share_after}), a line "RETIRED IN THIS REPLAY on <date> by the '<cause>' rule ... placed no order in the
  last N days (x% of the replay)", and "[TRUNCATED ...]" appended to the history verdict when 5% or more of the window
  was left.

## Files and contracts
- `scripts/backtest.py` only: `replay_cull_rule(off, seen, clock)` (wraps `REF.weekly_cull` and
  `ALLOC.death_by_ranking`, both restored on exit), `_retirement`, `stop_lines`, `truncated`, `_run(..., cull_off=True)`,
  `--keep-cull`, docstring. `engine/runner.py` calls both through their modules (`REF.`, `alloc.`), so the wrap reaches it.
- Tests in `tests/test_backtest_seeding.py`: a bot that loses every hour keeps trading to the last frame with the rules
  off and the live verdict is recorded; with `cull_off=False` it is retired as live and the report says so; the history
  verdict carries TRUNCATED only when a material share was cut; the wrapped functions are restored.

## Plan
1. Reproduce (done above). 2. Patch and report. 3. Tests. 4. Re-run the perp-priced files on the full windows the
candle archive now allows (WTI from 10-14, gold and silver from 09-10; copper, HH and Brent still short) and replace
the contaminated table. 5. Correct the 12-26 note and tell P1, P6, P7.

## Edge cases
- A rule that fires on several Sundays is recorded each time; the report gives the first and the count.
- `death_by_ranking` is not passed a time: the replay loop keeps the current frame time in a one-item list.
- Capital moves by the weekly allocator (bottom desk -35%) still happen in the sandbox and can shrink size caps late
  in a long losing replay. Not changed here; listed in the backlog.
- A retirement in the last 5% of the window is reported but does not qualify the verdict.

## Acceptance
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- `p6_gold_ladder_fair --mode history --days 120 --series KXGOLD` trades on about 69 close days, not 3; with
  `--keep-cull` it reproduces the old 3 days and prints RETIRED and TRUNCATED.
- `p3_natgas_shoulder_sell_m1` (never under water at a weekly pass) gives the same figures as before.
