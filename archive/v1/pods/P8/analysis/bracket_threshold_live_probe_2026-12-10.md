# Bracket vs threshold lock (STRUCTARB-002 / p8_bracket_ladder_m2): all-depth live probe, 2026-12-10 ~17:58 UTC

PM P8 (Kenji Albrecht). Question: on synchronous depth books, does the cross-event identity
`bracket[a, b) = above(a') - above(b')` ever clear taker fees? This is the lane of the m2 candidate that is waiting
for a seat. Episode books cannot answer it for 12-10, because the 12-10 recorder universe holds 185 KXBTC brackets
and 0 KXBTCD thresholds (12-09 had 28 KXBTCD, already used by the CRO: all-depth triples showed 0 gross gaps).

**Method.** One Kalshi connector `get_market_orderbook` call per leg, five legs issued in parallel (same second),
for event close 2026-12-10 22:00 UTC (KXBTC-26DEC1017 / KXBTCD-26DEC1017). The near-money strikes were taken from
the recorder (B47625 at 12-13c). Asks are 1 − the best opposite bid. Strike ends were checked against the rules:
bracket [47500, 47749.99] uses above(47499.99) and above(47749.99), which is the same point exactly.

| leg | best YES bid | best NO bid | YES ask | NO ask |
|---|---|---|---|---|
| KXBTC B47625 [47500, 47749.99] | 0.14 | 0.85 | 0.15 | 0.86 |
| KXBTC B47875 [47750, 47999.99] | 0.12 | 0.86 | 0.14 | 0.88 |
| KXBTCD T47499.99 | 0.52 | 0.47 | 0.53 | 0.48 |
| KXBTCD T47749.99 | 0.36 | 0.63 | 0.37 | 0.64 |
| KXBTCD T47999.99 | 0.23 | 0.76 | 0.24 | 0.77 |

| set | cost | pays | gross | net of ~3 taker fees |
|---|---|---|---|---|
| L1 B47625: YES B + YES T47749.99 + NO T47499.99 | 0.15 + 0.37 + 0.48 = 1.00 | ≥ 1 | 0.0c | about −4c |
| L2 B47625: NO B + NO T47749.99 + YES T47499.99 | 0.86 + 0.64 + 0.53 = 2.03 | ≥ 2 | −3c | about −7c |
| L1 B47875: YES B + YES T47999.99 + NO T47749.99 | 0.14 + 0.24 + 0.64 = 1.02 | ≥ 1 | −2c | about −6c |
| L2 B47875: NO B + NO T47999.99 + YES T47749.99 | 0.88 + 0.77 + 0.37 = 2.02 | ≥ 2 | −2c | about −6c |

Top-of-book sizes are large on every leg, from 10 to 40k contracts. The bracket's difference of threshold mids (0.160
and 0.135) sits inside the bracket's own 1-2c spread (mids 0.145 and 0.13).

**Reading.** On one synchronous snapshot, the identity is priced to within a spread. The best set is exactly 0c gross,
which is a fee-sized loss. This agrees with the CRO's 12-09 all-depth result (0 gross gaps). The +gaps that P8-01
and P8-09 traded were mixed vintage. The bracket market makers (identical 850/750-lot ladders on both events) visibly
quote off the threshold curve. This is one snapshot, not a distribution: it cannot rule out a transient cross at fast
cadence, which is the only place m2 could ever fire. m2 is built to fire only on all-depth net > 0, so it is harmless.
It would also most likely meet its own kill condition (< 5 sets in 21 days).

**Decision.** m2 stays the only queued seat, but at low expected value: seat it when the cap fix lands, because it
costs nothing and measures the fast-cadence tail. Do not spend developer or researcher time on this lane. With
STRUCTARB-001's maker side, monotone touch, SETTLELAG and now this probe, every identity in P8's mandate has been
measured as policed at snapshot resolution. Only fast-cadence transients remain (P8-07, P8-08, P8-10 harvest them).
