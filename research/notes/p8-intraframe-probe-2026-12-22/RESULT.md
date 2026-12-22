# P8 intra-frame lead-lag probe, 2026-12-22 14:11-14:21Z: INCONCLUSIVE, no edge claimed
Protocol and pass bar: PREREG.md (written before any poll was read). Raw polls: *-raw.json (4 subagents, 24 polls each,
~25 s apart, public connector reads only). Analysis: analyse.py / analyse.out.txt (I ran it; no independent re-implementation).
- **Data yield was poor.** `get_event_odds` returned HTTP 429 on 14-20 of 24 ladder reads per series (four pollers sharing one limit).
  Usable ladder polls: WTI 10, Brent 5, gold 4, silver 6. Gold and silver are void: page 1 of `get_event_odds` is the 12 FAR-OTM
  rungs (gold T3730-T3840 vs perp 3,590; silver T45-47.75 vs 41), no bids, so there is no centre. The at-the-money rungs are on
  pages 2-3 (`more_available: true`); a future probe must fetch those pages or use get_market per rung.
- **WTI** (KXWTI-26DEC2218 vs KXWTIFUTURE, 10 polls, 9 consecutive pairs 24-93 s apart): the ladder centre moved with the perp in 8 of 8 non-zero pairs, contemporaneous slope 0.69 (through the origin), perp-minus-centre offset -0.00 to -0.04 all run. **Brent** (5 polls, 4 pairs): dCentre/dPerp +0.109/+0.140, -0.055/-0.065, then ~0: same sign, centre sits 0.5-0.6 below the perp as usual.
- **Reading:** within the ~25-120 s spacing the ladder re-centres on the perp's move (no sign of a lagging centre). Perp moves were tiny ($0.01-0.14, 2 pairs >= $0.05 in each of WTI and Brent), so the pre-registered bar (>= 6 independent moves worth >= 3c at the ATM rung) is NOT MET and no lag coefficient is estimated. This cannot say the ladder is never stale; it says that in a quiet 10 minutes it was not.
- Next probe (if anyone runs one): poll at most 2 series, ATM rungs only via get_market (one call per rung) or pages 2-3, 45 s spacing to stay under the 429 limit, in a volatile window (EIA print 12-23 15:30Z, 17:00Z gas storage).
