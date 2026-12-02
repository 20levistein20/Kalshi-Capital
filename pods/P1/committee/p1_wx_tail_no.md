Previous view: SEAT — fix the hourly-max bias (+1F highs, −1F lows) at the first evolution, judge on fill count by day 7.

# Committee memo (re-review): p1_wx_tail_no (LONGSHOT-001, "Weather tail NO, NWS-calibrated")

Gate: SHIP, hash 78ab91a1e91b640f (matches), clock fast (churn cleared). Smoke: 7-11 maker fills per world, +$16.01 to +$24.70, all synthetic. Replay: 0 fills.

The fix is in: `bias_f` = 1.0 (:52-55) is applied as +1F for highs and −1F for lows (:158). TTL is now 24 slow ticks (:59), so a resting bid no longer drops to the back of the queue every 2 h.

## Bull
- **Mandate fit.** Maker NO on 3-12c city-temperature tails. No maker fee on KXHIGH, and settlement the next day.
- **Counterparty.** Takers at 10c or less, the group BDW find losing most (Climate & Weather slope 0.031***).
- **Flow exists.** Live D-1: NY T48 at 2/3c (24h volume 1,055), B52.5 at 4/5c (1,593); CHI T53 at 7/8c (852).
- **Model as veto only.** The forecast is unbiased now (:158) and still only vetoes (:160). It fails closed without a feed (:156-157).
- **Withdraws before observations.** All quotes come down ~12 min before LST midnight (:126-128, :143).
- **Cluster cap.** Regions get 2× the subject cap (:198, :206), as LONGSHOT-001 asks.
- **Correct fair.** The fair is P(YES) (:162).
- **Small losses.** $25 per market and $75 per city-day as a Rookie.

One correction to the previous memo: the veto sells the tail that NWS makes *less* likely. If the market is right, we hold an FLB-only position, not an adverse one. The cost of the veto is frequency, not selection.

What must be true: m ≥ ~0.16 among our fills.

How fast the ledger shows it: fill count by day 7. The z-test needs ~400 fills over 60 city-days, so 21 days shows only gross failure.

## Bear
- **Sparse.** CHI Dec-2 T53 (bid 7c) needs Φ((52.5−μ)/3) ≤ 5c, i.e. μ ≥ 57.4F and fc ≥ 56.4F, while the ladder centre is ≈55 (B55.5 at 61/63). It quotes only when NWS and the market disagree by ~1.5F or more, and only 7 of 18 cities have feeds (:65-69).
- **Duplicate in P4.** P4's p4_tail_no_maker is the same idea on the same tails, same side, same queue. If both are seated, the paper broker fills both on the same prints (engine/broker.py:322-367), so the fund doubles a correlated tail bet and counts the capacity twice.
- **Temperature-format brittleness.** `float(pr["temperature"])` (:93) raises on NWS QuantitativeValue dicts, and the bot then goes silent. It fails closed, but silently. The P4 bots handle the dict (p4_night_floor.py:238-240).
- **Queue position.** Improving one tick (:150-151) puts us first in line, so fills include through-prints.

Committee view: SEAT — the must-fix is in, the mechanism, fees, horizon and fail-closed design hold, and losses are capped; the fund should run this one KXHIGH tail-NO book, so coordinate with P4 (p4_tail_no_maker) to avoid holding the same tails twice.
