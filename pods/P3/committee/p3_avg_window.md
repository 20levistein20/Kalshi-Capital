# Committee memo: p3_avg_window (CRYPTOVOL-002, Settlement-average window)

Gate: SHIP, hash 845edd27dd7fed92 (matches), clock fast. Warning: never traded in the three synthetic worlds. Replay and churn: 0 fills.

## Bull
The mechanism is contract mechanics. Hourly KXBTCD/KXETHD settle on the 60-second BRTI average, so with τ seconds left Var = σ²(τ−40). The reviewer re-derived the ratios.

The bot measures before it trades:
- At the first tick with τ in [120, 360] s, it records the strikes nearest 50c (:121-126).
- It resolves them on Kalshi's own results (:141-152).
- It fits P(YES) = Φ(c·z_mid) by maximum likelihood with a cluster-inflated SE (:95-97).
- It goes live only if the 95% interval excludes 1 (:101).

Live trading is narrow: |z| ≤ 1.5 only (:168), and edge must clear the taker fee plus 1c (:175). Holds last minutes. `fair` is P(YES) on both sides (:180). There is no spot model, so it is not KA-008, and TimeSeek's warning about near-resolution forecasting does not apply.

What would have to be true: Kalshi's last-minutes ladder is priced with point-in-time variance (c ≈ 1.07-1.13 at τ = 3-5 min), and the fit can see it. Then about +1.6c per contract on 1-2 trades per event, and 150 settled trades would take about a week.

## Bear
1. **The locked idle rule kills it in shadow.** No order is placed until `live` (:101, :127). After 5 days with no fill and nothing open, the Referee retires it (fund/referee.py:47). The gate needs 300 events (:77), and there are at most 48 BTC+ETH hourly events a day, so the earliest go-live is about day 6.3.
2. **Underpowered even with time.** At τ ≈ 4 min the strikes nearest 50c have |z| ≤ about 1.4. I simulated 450-900 recorded strikes over 300 events with the bot's cluster factor: SE(c) ≈ 0.11, so the interval excludes 1 only if |c−1| ≥ 0.22. Naive pricing predicts c = sqrt(τ/(τ−40)) = 1.13 / 1.10 / 1.07 at τ = 180 / 240 / 300 s. The bot would therefore kill itself under its own THESIS rule even if the effect is fully there. Reaching significance needs roughly 1,500+ events, about a month.
3. The docstring says BTC and ETH are "counted separately" (:16), but the code keeps one combined n_ev (:151). The cluster factor (:96) treats BTC and ETH events as independent, yet they move together.
4. A confound: generic favourite-longshot compression also produces c > 1. A positive fit would not prove the averaging mechanism, so the THESIS misattributes.
5. Live it is a taker at ~50c: fee 1.75c per contract (ceil(0.07·40·0.25) = $0.70 on 40 lots), plus half the spread.

Committee view: DO NOT SEAT — as built it can never reach its live phase: the locked 5-day idle rule retires it in shadow, and its 300-event test is underpowered for the c ≈ 1.1 it predicts; rework it into a small post-only maker probe at the averaging-adjusted fair inside the window (maker fee 0), which measures while it trades and stays alive.
