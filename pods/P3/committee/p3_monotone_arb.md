# Committee memo: p3_monotone_arb (STRUCTARB-002 on P3 ladders, Threshold monotone arb)

Gate: SHIP, hash d9ea5f3d369a9e7b (matches). **Clock slow**: the churn test found the fast clock only adds fees. Smoke 54/156/106 taker fills, P&L +14.55 / +21.29 / +17.69, fees $8-21. Replay: 0 fills. One-tick probe on the 03:13Z ledger snapshot: no violation.

## Bull
The identity is exact: on one underlying settling at one instant, P(S > a) ≥ P(S > b) when a < b.

The implementation is careful:
- It groups by U:und@close exactly as subject_key does (:98).
- It matches series exactly, not by prefix (:93), so path-dependent KXBTCMAX* series stay out.
- Strikes must be strictly looser (:113), and prices must sit in [2c, 98c].
- Both legs are sized to 50% of the thinner touch and the market cap (:69-71).
- Net is computed after exact taker fees at the real size (:74), and the thinnest leg goes first (:78).

A filled set pays at least $1 in every outcome. The only way to lose is legging, and the THESIS treats that as a hard stop.

It also covers cross-event pairs (KXBTC/KXINX tails against KXBTCD/KXINXU thresholds) that P8's within-event scan cannot see.

What would have to be true: sweeps leave neighbouring quotes stale long enough for a scan to catch them. The ledger shows sets inside a week, or nothing.

## Bear
1. **The clock is slow.** Violations from a sweep last seconds to minutes, and a 30-minute scan will see very few.
2. **The idle rule.** It is taker-only and its positions settle within hours. With no violations it has no fills and nothing open, so it is retired on day 5 (fund/referee.py:47), before the 7-day measurement in its THESIS finishes. It logs only when it trades (:83), so it leaves no measurement behind.
3. **Fees.** A mid-ladder violation must exceed about 3.5c (STRUCTARB-002 table), on books that are HFT-made and 1c wide.
4. **Paper realism.** fetch_light re-quotes 100 tickers per call, so two strikes' quotes can come from calls seconds apart. The paper broker fills both legs at once at those quotes, so some "violations" are snapshot asynchrony and the resulting locks are phantom.
5. **Naked legs.** If the gate trims the first leg (the pod subject budget is shared with five P3 bots), the second leg still goes in at full size. Nothing evens it out afterwards, unlike P8's even_out.
6. **Overlap and mandate.** p8_ladder_order (any_series) scans the same within-event KXBTCD/KXINXU pairs, and STRUCTARB-002 is P8's idea.
7. **Thin cross-event scope.** The "hourly vs daily" pairs are mostly one event (the 5pm daily is the 17:00 hourly). The cross-event pairs left are KXBTC tails, which usually sit under 2c and are excluded.

Committee view: SEAT AT REDUCED ALLOCATION ($2,500) — correct and riskless when it fills, but it will mostly measure and may be idle-retired; add a next-tick evening-out of a trimmed leg (as p8_ladder_order.py:185-197) before it scales.
