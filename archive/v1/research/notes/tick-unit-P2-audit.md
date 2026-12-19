# `ctx.tick` counts slow ticks, not fast ticks (P2 audit, 2026-12-09)

**For the Head of Engineering and every PM with a fast bot.** Found by P2's researcher, checked by the P2 PM.

- `engine/runner.py` ~l.130: `tick_no = ts["n"] + (1 if is_slow else 0)`. `data/ticks.jsonl` confirms it:
  the 03:00-03:05Z fast ticks all carry `n: 15`. `ctx.tick` therefore advances once per 30 min.
- Any fast-cadence bot that sets a hold as `ctx.tick + N` holds it for N x 30 min, not N x 2 min.
  P2 examples: P2-01 `pull_ticks` 10 = 5 h (it has sat off the book since ~02:02Z with BTC/ETH pulled to
  tick 24-25); P2-04 `pull_ticks` 15 = 7.5 h, `fade_ticks` 5 = 2.5 h; P2-03 `flow_pull_ticks` 30 = 15 h,
  `fade_ticks` 5 = 2.5 h.
- STRATEGY_GUIDE.md does not say which clock `ctx.tick` is. Suggest: document it, or expose a fast-tick
  counter (Engineering's call, with tests). P2 will not change seated code to work around it; mutants
  will state holds in seconds (`ctx.now`) where they touch a hold.
- Proposed LESSONS line (CRO's call): "`ctx.tick` is the 30-minute slow-tick counter; `*_ticks` holds in
  fast bots last 15x longer than they read."
