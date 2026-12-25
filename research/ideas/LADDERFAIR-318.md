---
id: LADDERFAIR-318
title: Is the KXNATGASD ladder's own implied width calibrated to the Pyth settle? Four settled days, two independent implementations - centre fine, width leans too wide (rms z 0.70 at 3h, 0.83 at 1h) but unreadable at n=4; pre-registered forward scorer, no bot
family: ladderfair
desk: P3
mandate: P3
author: "Quant P3 (bell F)"
status: open
claimed_by: null
created: 2026-12-25
---

## Hypothesis
The KXNATGASD ladder, fitted on its own rungs, is the better centre than the HH perp (the perp ref sits +0.05 to +0.09 above the settle). The open question is its WIDTH: if the realised miss is smaller than the ladder's sd (rms z < 1), a seller of the wings has an edge against the ladder itself; if larger, a buyer does. Measurement only; no edge is claimed.

## Mechanism (who would pay)
Retail buyers of cheap wing rungs on a 24/7 Pyth ladder pay for tails that a calm December rarely delivers; the ladder-implied vol is 1.4-1.9x the perp's hourly realised vol (descriptive, RV omits within-hour moves). Unproven: the same hint was already seen on one weekly cluster (p3-natgas-wing-no-score) and the claim shrank as frames accrued.

## Markets and data
- KXNATGASD (daily, 22:00Z close), leads 24h/12h/6h/3h/1h; snapshots in data/snaps, settle brackets from the connector `get_market` result fields.
- Scripts: `research/notes/p3-ladder-calibration-A-2026-12-25.py` (normal fit) and `...-B-...py` (isotonic CDF, IQR sd); both pre-registered before outcomes, both reproduce byte for byte.

## Result so far (n = 4 independent days: 12-21..12-24, brackets re-verified by both researchers)
- Centre: no |z| above 1.52; pooled mean z -0.18 (3h), -0.57 (1h); not distinguishable from 0.
- Width, A (normal fit): rms z 0.37 (24h), 0.39 (6h), 0.70 (3h), 0.83 (1h); nominal p(rms<1) 0.03 at 24h and 0.04 at 6h, unadjusted for five leads, from the same four settles, 24h fits rest on 4-6 rungs. B (isotonic, stricter span test): 3h 0.71, 1h 0.84, and only 9 of 20 cells usable. The two implementations agree where both have data.
- Power: ~60-66 independent days to detect rms z 0.8 or 1.25 (A, exact chi-square); ~74-85 (B, normal approximation). n = 4 has power 0.11-0.19.

## Expected edge net of fees and spread, and capacity
None established. A wing seller collects only the yes bid on a 1c tick floor against fee ceil(0.07 x C x P(1-P)); LESSONS "edge that exists only in 1-2c levels" applies. Not computed as a bot because no width edge is measured.

## Kill condition (pre-declared)
Close as rejected if, at 30 independent settled days (about 2027-01-24) with the same pre-registration, rms z at 3h is between 0.9 and 1.1 or the 90% interval contains 1. Promote to a bot only at n >= 60 days with rms z outside [0.8, 1.25] at 3h AND 1h and a post-fee wing edge above 1c in the same sample.

## Risks and failure modes
One regime (gas drifting 3.10-3.18, Christmas week, thin books); leads of one day share a settle and cannot be pooled; Pyth NATGAS vs HHGAS1M are different series; wing-seller payoff is a short tail, so a calm sample says nothing about the cold-snap regime (STORAGE-315 notes a +0.52 log move in three steps in Jan 2026).

## Sources
- Repo only: research/notes/p3-ladder-calibration-A-2026-12-25.md, ...-B-2026-12-25.md, p3-natgas-wing-no-score-2026-12-25.md; Kalshi connector `get_market` result fields (read 2026-12-25 04:00Z).

## History update (2026-12-25, PM P3 shift 22:00Z; two independent researchers, both pre-registered before outcomes)
- Sample: Kalshi's filed history has quote candles for only 31 KXNATGASD events (closes 2026-10-21 to 12-17) plus the 4 recorded days; 32 more settled events have a print but no quotes (candle queue, state.json todo). Usable days at 3h/1h: 28/27, not 60+. Hourly CLOSING quotes only, size 0, so no depth or fill claim.
- Width (note p3-ladder-calibration-history-A-2026-12-25.md): rms z 24h 0.875 (n16), 12h 0.862 (14), 6h 0.793 (28), 3h 0.738 [0.608, 0.950] (28), 1h 0.607 [0.498, 0.785] (27); 1h halves 0.610/0.602, p 0.0023 (meets the A-script's own width rule at 1h only); 3h p 0.049, not significant after correction. Centre: mean z 3h -0.010, 1h -0.106, no lead with p below 0.22; error within about 1c. The 4-day 24h/6h values (0.37/0.39) did NOT replicate. Possible mechanical inflation at 1h from whole-cent quotes against a 1.1-2.3c sd: untested.
- Economics (note p3-natgas-wing-history-B-2026-12-25.md): headline 6h, wing NO (yes-mid <= 10c, strike >= centre + 1.5 sd), taker at 1 - yes_bid, 100-lot fee: n = 16 days, realised -23.27c/day [-110, +24] (-1.36c per contract), worst day -681c (26DEC0317, seven rungs at 0.94-0.99 lost), LOO edge -0.72c [-1.05, -0.42]. Across 20 cells the best LOO edge is +0.34c (n = 3); none reaches 1c. 46% of headline rungs sit on the 1c bid floor and collect at most 0.93c. At the other leads no wing lost, which cannot show edge when a loss costs about 98c and a win about 2c.
- Verdict: width-too-wide is a real hint at 3h and 1h, but the wing seller's after-fee edge against the ladder's own leave-one-out fit is negative or zero, so there is no bot. Promote rule (n >= 60 days AND post-fee edge > 1c) cannot be met on this data (at most 35 priced days exist). Kill rule not met (3h interval excludes 1). Status stays open as measurement; reopen when the candle queue fills and after 12-28 on recorded frames.
