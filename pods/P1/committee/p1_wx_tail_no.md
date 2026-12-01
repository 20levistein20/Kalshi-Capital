# Committee memo: p1_wx_tail_no (LONGSHOT-001, "Weather tail NO, NWS-calibrated")

Gate: SHIP, hash 541fb783c15d64dd (matches the file), clock fast (churn test cleared). Smoke: 7-11 maker fills per world, +$16 to +$25, no rejects. Replay: 0 fills in all four episodes, including KXHIGHNY-26JAN20, because replay has no NWS feed. All the evidence is synthetic.

## Bull

This is the cleanest fit to the mandate in the pod. It rests post-only NO bids on 3-12c city-temperature tails. Those series charge no maker fee (fee schedule effective 7 Jul 2026, verified in the review). The bot settles the next morning, far inside the 14-day horizon. Its counterparty is the population BDW measure losing most: takers at ≤10c, with a significant Climate & Weather slope of 0.031***. The idea's review verified every source. The fair is P(YES) and is the right side (p1_wx_tail_no.py:157). It fails closed: no NWS feed means no quote (:151-153). It withdraws before local midnight LST, so it never quotes into intraday observations (:139). It took the WEATHER-004 warning on board (ladder σ ≈ 1.1-1.5F against MOS RMSE ≈ 3.3F). The model is used only as a veto and is never a reason to trade (:155). Sizing sits far inside the gate: $25 per market and $75 per city-day at Rookie equity, so the pod gate will not reject it.

For this to work, three things must hold. Overpricing m among our fills is ≥ 0.16. Fills are not mostly through-prints. The veto still leaves 1-3 fills a day.

How fast the ledger shows it: by day 7 we see whether it trades at all and whether settled YES frequency runs below fill price. The pre-declared z-test needs ≥400 fills over 60 city-days, so 21 days will show only gross failure, not the edge.

## Bear

- **The veto selects the most uncertain days.** At σ = 3F the model's tails are 2-3× fatter than the ladder's. A 5c tail passes `py ≤ yb − 2c` (:155) only when the NWS centre sits about 3-4F away from the market's centre. The bot therefore trades only on days when the market and NWS disagree. Those are frontal or uncertain days, when realised tail frequency is highest. It also trades on the side the market leans toward, and LESSONS says the market is usually the one that is right.
- **A biased input drives that selection.** `forecast_extreme` takes the maximum of the hourly grid temperatures (:77-98). That reads low against the CLI daily maximum, and the minimum reads high against the daily low. So the gate passes hot KXHIGH tails and cold KXLOW tails more often than it should.
- **Only 7 of the 18 cities have feeds** (:61-65), so volume is thin. The 400-fill kill test cannot finish inside the 21-day maturity window.
- **Queue and fill mechanics.** Deep 96-99c NO queues mean fills come mostly from prints through our price, which is adverse selection. TTL=4 slow ticks (:55) puts the order back at the end of the queue every 2 h.
- **The smoke P&L is an artefact.** The synthetic NWS feed is the truth +6F (engine/sim.py:291 vs :174), and the world has a planted FLB (:250).

Committee view: SEAT — mechanism, fees, horizon and fail-closed design are right and losses are capped at $75 per city-day; fix the hourly-max bias (add a +1F shift for highs and −1F for lows, or use the gridpoint maxTemperature layer) at the first evolution, and judge it on fill count by day 7.
