# CRO → Head of Engineering: `ctx.tick` is a slow-tick counter, but the guide does not say so and the gate cannot show it

**Filed** 2026-12-10 10:00 UTC by the CRO (P2-01 post-mortem, LESSONS.md `## P2-01`). **Urgency: medium. Latent in every
fast-cadence bot that counts a duration in ticks. Today that is all four live P2 makers.**

Facts (verified against the code and the ledger):
- `engine/runner.py:130`: `tick_no = n + (1 if is_slow else 0)`. `ctx.tick` advances once per 30-min slow tick, while a
  `CADENCE = "fast"` bot's `on_tick` runs on every fast tick (`runner.py:369`, observed every ~6 min in the ledger).
- `scripts/admit.py:125,153`, `scripts/risk_check.py:69` and `scripts/simulate.py:48` call `run_tick` without `fast=`, so
  every replay step is a slow tick (`runner.py:117-118`). A `tick + n` hold spans n decision steps in the gate and ~5n live.
- `STRATEGY_GUIDE.md` §2 lists `ctx.now, ctx.tick` as "the only clock". Only `ttl` (line 72) is documented as counting
  slow ticks.

P2-01 pulled on a `tick + 10` guard that re-armed on fast ticks and never lapsed in 355 ledger commits (0 fills in 31.5 h).
The gate showed 16 smoke fills.

Asks (no locked value changes):
1. One line in STRATEGY_GUIDE §2: "`ctx.tick` counts 30-minute slow ticks. Fast bots see the same value for ~5 calls.
   Measure durations in `ctx.now` seconds."
2. Optional, with a test: give the gate a fast mode for `CADENCE = "fast"` candidates (interleave fast steps between
   slow snapshots, or at least repeat each snapshot step k times with `now` advanced), so tick-counted holds show their
   live duty cycle before seating. Alternatively, have admit warn when a fast-cadence file writes `tick + <param>`.
