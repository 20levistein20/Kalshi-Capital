# P8: five calibration.py favourite cells, counted in days (2026-12-25)

**Verdict: no cell is distinguishable from calibration, and none can be at this n. No edge is claimed.** Each cell spans 4-5 settle days of one holiday week and replicates `latest.json` exactly.

| cell (YES) | events / days / underlyings | net c (day-bootstrap 90%) | P(wins ≥ obs), calibrated: ρ 0 → .25 / .5 / 1 | 80%-power MDE |
|---|---|---|---|---|
| 2-6h 75-90 | 27 / 4 / 9 | +13.9 (13.2..14.6) | .014 → .043 / .093 / .41 | 13.6c of 14.4c ceiling; none at ρ ≥ .5 |
| 2-6h 90-100 | 44 / 5 / 11 | +2.4 (2.0..2.7) | .27 → .34 / .43 / .74 | unreachable |
| 6-24h 90-100 | 41 / 4 / 10 | +2.7 (2.4..2.9) | .22 → .30 / .41 / .79 | unreachable |
| 6-24h 75-90 | 34 / 4 / 10 | +9.3 (1.6..14.4) | .078 → .17 / .26 / .46 | 13.3c of 15.8c; none at ρ ≥ .5 |
| 72h+ 90-100 | 19 / 4 / 15 | +2.7 (1.9..3.6) | .58 → .63 / .69 / .86 | unreachable |

- **n is days.** Events per day are 4.8-10.2, so events overstate n 5-10x; 0-7 per cell are daily/weekly twins.
- **No-loss SEs mislead.** With no loser, the day-cluster SE (0.2-0.5c) measures only the spread of asks paid; the calibrated-null SE is 2.5-6.7c.
- **"Unreachable":** even all wins gives p > .05 (P(all win) .22-.58 at ρ=0).
- **Only nominal signal:** 2-6h 75-90 at ρ=0 (p .014), picked from a 62-test table (Bonferroni ×5: .07). It vanishes under a day shock above ρ≈.3; ρ is not estimable, so it is a sweep.
- **Leave-one-day-out** means stay positive; 6-24h 75-90 day means are +1.9, +16.0, +0.9, +14.1 (t-interval +0.3..+18.3).

**Regime.** Settle z against each ladder's own fitted centre and width has rms 0.69-0.96 per cell. Across all ladders of these series it is 0.78 at 4h (day-bootstrap 90%: 0.54-0.95) and 0.69 at 12h. The 12-24 half-day is 0.32; others 0.75-1.0. Mean z is +0.2 to +0.5 (upward drift, which favours YES). The 90-100 rungs cleared strikes by 0.9-4.4 sd. The ladder's own fit prices 75-90 rungs 1.5-1.6c below their asks and 90-100 rungs 0.6c above (fee 0.2c): not cheap.

**Selection.** No dropped market with a bid was a favourite that lost. In 2-6h and 6-24h, 397 and 129 slots were dropped: 226 and 82 had a bid, no ask, and resolved YES (unbuyable); the rest resolved NO. In 72h+, two no-bid asks (90c, 95c) resolved NO; counting them moves that cell from +2.65c to −6.46c.

**Caveats.** The 72h+ label misleads: 16 of 19 events are AAA state early-resolve markets that settled a median 1.7h after the decision frame, 11 on one day. Day = UTC date of min(close, first settle_ts). AAA ladders mostly fail the fit.
