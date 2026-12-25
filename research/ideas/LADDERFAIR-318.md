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
