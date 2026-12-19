# Committee memo: p3_stale_pickoff (CRYPTOVOL-003, Stale bracket pickoff)

Gate: SHIP, hash aa1b0bd050b98abb (matches), clock fast. Warning: never traded in the three synthetic worlds. Replay and churn: 0 fills.

## Bull
Staleness is defined honestly:
- the bracket's quote must be unchanged in both price and size from one frame to the next (:131);
- both sibling thresholds must be tight, 2c or less (:216-217);
- the move must be a real jump, max(0.16%, 2.5σ) measured from the bot's own spot samples (:152-172);
- the trade must clear the taker fee plus 3c (:133).

It also measures persistence, meaning whether the stale quote is still displayed one tick later (:174-183). That is the right question for a 2-minute bot.

The fair comes from Kalshi's own deep sibling, not a model. Size is tiny, so risk is tiny: at most 20 contracts and at most 50% of displayed size (:140). Several brackets lifted after one jump are sized as one subject.

What would have to be true: at least 10 jump episodes a week leave set-and-forget bracket orders in place for 2 minutes. If so, the idea's 50-fill test at +1c markout would finish in about 3 weeks.

## Bear
1. **Killed by the idle rule before it can trade.** No order goes out before 7 days of shadow (:77, :91). The Referee retires a quant bot with no fills and nothing open at day 5 (fund/referee.py:47). It dies in shadow.
2. **Event count is inflated.** :135 appends one "event" per bracket-side. With up to 8 brackets per event and 2 events per underlying (:78-79), one BTC jump can log 16 events and meet min_events_wk=10 (:77) on its own. The idea's shelve rule counts qualifying episodes.
3. Persistence is also counted per bracket (:177-183), so a single jump dominates the 50% ratio.
4. **Paper fill realism.** A quote seen in two consecutive 2-minute snapshots is filled instantly in paper at 50% of displayed size. Live, a faster bot may take it between snapshots. The idea itself calls paper P&L an upper bound.
5. **The mechanism is probably sparse.** Daily KXBTC brackets are $250-500 wide (KXBTC-26DEC0417-B60250 is $60,000-60,499.99 in the 03:13Z snapshot). A 0.16% move (about $100) moves a bracket's sibling fair by fee+3c only for the one or two brackets at spot.
6. It shares U:BTC@close with p3_sibling_maker. A pickoff after a jump is a directional bet on spot.

Committee view: DO NOT SEAT — the locked 5-day idle rule retires it before its 7-day shadow ends, so it can never trade; after the small fix (shadow_days 7 → 4 at :77, and count one event per underlying per tick at :135, persistence likewise at :177-183) the view becomes SEAT AT REDUCED ALLOCATION ($2,500).
