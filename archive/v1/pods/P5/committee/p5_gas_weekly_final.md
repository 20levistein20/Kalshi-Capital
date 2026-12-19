# Committee memo: p5_gas_weekly_final (MACRO-004, "AAA gas weekly final-hours")

Gate: SHIP, hash 8996922f70e687f8, clock fast. Smoke and replay: 0 fills ("never traded"). Live check, 2026-12-01 23:23Z: KXAAAGASW-26DEC07 closes 04:59Z Dec 7 and settles about 15:00Z Dec 7, about a day after entry.

## Bull

- **The mechanism is information timing, not forecasting.** On Sunday evening only one daily change of a slow national average remains. A strike well outside the recent daily-move band is about 99/1.
- **It buys only stale asks.** Each strike is bought at most once (:94-95, :112-116), and only when it clears `fair` - 1c by a 2c hurdle after the taker fee (:97-109). The arithmetic: a YES ask of 96c costs 96.27c with fee, against a fair of 99c, so +2.7c. A 97c ask fails the hurdle.
- **Series matching is exact** (:63). The daily KXAAAGASD series cannot leak in.
- **`fair` is P(YES)** for both sides (:97-100).
- **Positions settle within about a day of entry**, so the ledger shows each weekly outcome by Monday.
- **The kill rule is sharp.** Any traded strike more than 3c out that settles against the bot fails the idea.
- **What would have to be true:** weekday makers leave asks at 96c or lower (or NO equivalents) on strikes 3c or more from consensus into Sunday.
- **How fast the ledger shows it:** inside 2-3 weekends.

## Bear

- **Must-fix bug: the band splices two different ladders.** History records the consensus of whichever weekly ladder closes next (:67-73). When KXAAAGASW-26DEC07 closes at 04:59Z Monday, the "level" jumps to the DEC14 ladder's target. That jump is a week's drift, not a one-day move: 13-19c per week in November per EIA, unconfirmed by the reviewer. Every 14-day window holds two rollovers, so `band` = 1.5 × max diff (:132-137) sits near 20-30c in a trending market, and the bot never trades.
  - **Fix:** key `hist` by event (`hist[ev][day]`) at :68-73, and take day-to-day diffs only within one event in `band()` (:132-137).
- **No AAA feed.** The anchor is the ladder's own mid (:118-130). If the whole ladder is stale, so is the consensus.
- **The `eps` = 1% assumption** (:42) is unmeasured. At a true probability of 98% the 2c hurdle is roughly breakeven.
- **No evidence of stale asks.** Today the ±7c strikes already sit at 2/3c and 97/98c six days out.
- **Capacity:** the Rookie market cap is $25 (:78), so about 26 contracts at 96c, about $0.70 per trade.
- **The idle rule:** fills come only in an 18h window per week (:36, :87) and positions settle Monday. The bot then has nothing open for about 5.8 days, so the daily idle check is likely to retire it before the next Sunday even after a good week. No parameter change short of trading another series fixes this.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the hist-by-event fix at :68-73/:132-137 (without it the band balloons at every weekly rollover and the bot never trades), as a 1-2 weekend measurement that the idle rule will probably end.
