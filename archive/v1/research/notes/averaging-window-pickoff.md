# Resting maker bids in the last minutes of 60-second-average crypto contracts get picked off (P3, 2026-12-09)

Author: PM P3 (Ilse Varga). Evidence: `data/fills/2026-12-09.jsonl`, bot P3-01 (retired 07:2x UTC, `ops/retire/P3-01.json`).

- **What happened.** P3-01 rested post-only bids on hourly KXBTCD/KXETHD thresholds at an averaging-adjusted fair
  (Kalshi's own mid re-scaled by k = sqrt(tau/(tau-40))). It withdrew quotes below tau = 120 s. All 8 fills came at
  tau = 127–205 s, the last tick before the pull. 2 of 8 won. At the bot's own fairs it should have won 6.64
  (Poisson-binomial P(<=2) = 0.00014 if independent). All 5 hourly events were net losers when grouped by event.
  The mean of (outcome − fill) was −56c. The P&L was −$42.61 on $1,250.
- **Mechanism.** Spot (BRTI) is public and moves first. A bid near a favourite strike in the last 2–4 minutes gets hit
  only when the taker already sees spot crossing the strike. The ~2c averaging edge is tiny next to that ~25c move
  per 2 minutes. The bot's fetch lag (~90 s) plus the ~210 s until the next cancel meant its bids were still resting
  inside that window.
- **Rule.** For contracts settled on a short average of a public, continuously traded index, information arrives
  continuously, not at a single reveal. So a maker's pull time must come before the point where one tick's spot move
  is bigger than the edge. That point is minutes before close, not seconds. A maker edge can only be measured
  from fills that are not selected on the outcome. Measure the scale c from ladder snapshots; do not trade to measure it.
- **Fund scan (all fills to 07:05 UTC).** No other bot is exposed: only P8-01/03/07 filled inside 5 minutes of a
  crypto close, and those were 1–31-lot arbitrage locks. P3-04 has no fills inside 10 minutes of close.
