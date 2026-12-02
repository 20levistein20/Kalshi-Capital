# Committee memo: p4_low_floor (WEATHER-001 mirrored to the low, "P4 station running-min (KXLOW)")

Gate: SHIP, hash 4461cbe4359f27c2 (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded". The 23:08Z book produced 0 orders, correctly: no market was decided with a stale side to take.

## Bull
- **An identity, not a forecast.** The settled minimum is at or below any reading the station reported.
  - L is the 2nd-lowest reading (:130-139), and the 1°F buffer covers whole-°C (±0.9°F) plus whole-°F rounding.
  - The dead and decided-YES branches are correct (:184-194).
  - A truncated feed only costs coverage.
- **The station check matches live rules.** KXLOWTNYC rules name "New York City (CLINYC)", matching :42 and :172-175. All seven KXLOWT series exist, are maker-free, and are scanned through P4's KXLOW prefix.
- **Careful guards.**
  - A conflict skip (:197-201) and a 0.50-0.97 price band (:195-197).
  - An exact worst case per market and per city-day, with resting orders counted (:141-151, :206-208).
  - At most half the displayed size.
- **The fee arithmetic holds.** At 0.97 the taker fee is about 0.2c, so edge = 0.99 − 0.972 = 1.8c.
- **Settles about 20:00Z the next day.**

What would have to be true: stale YES bids of 3-25c are left on dead buckets after the station reports. How fast: 7 cities a day, so first fills within days if they exist. 60 city-days is about 9 days.

## Bear
1. **The stale side may not exist.** At 23:08Z, KXLOWTCHI-26DEC01 B32.5, B34.5 and T35 were dead, but each showed no YES bid and a 1c ask, so there was nothing to take: the NO ask is 1 − the YES bid, which does not exist.
2. **Winter lows come late.** KXLOWTNYC-26DEC01-B40.5 was still 83/87 at 23:23 EST, an hour before midnight. "Decided" often arrives late, when the market watches the same data.
3. **Latency.** The obs feed refreshes every 900 s (config ext obs_*), and the API adds up to about 20 minutes (WEATHER-001 review). Traders on 1-minute ASOS reach any stale level first.
4. **The idle rule.** A taker with nothing resting, whose positions settle the next day: 5 days without a fill retires it.
5. **Settlement source.** The rules settle "according to The Weather Company", not the NWS CLI that the feed stands in for; the WEATHER-001 review found that conflict real. A TWC/CLI gap above +1°F breaks the identity, which is the thesis's hard stop.

Committee view: SEAT — the identity is sound and losses are capped at the market and city-day budgets; expect few trades, and accept idle retirement as the likeliest and costless exit.
