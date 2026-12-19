# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked)
1. Verify perps feed fields, funding and fee schedule against live data and docs/PERPS_SPEC.md; correct config.
2. Maker (post-only) perp orders from the public perp trade tape (ops/requests/ENG-perp-maker.md).
3. Backtest on real data: ensure `scripts/backtest.py --mode candles` and `--mode snaps` have data and are used
   by every quant; add markout (price 30/120 min after each fill) to fills and to the weekly report.
4. Keyless energy feeds (EIA spot/inventory files) once their terms are verified.
5. Tracker: perps page (quotes, basis, positions by desk) on the GitHub Pages site.

## Runs
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
