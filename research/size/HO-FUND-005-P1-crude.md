# Size card: HO-FUND-005 on KXBRENTD, KXWTI for P1

Cell: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**The card: $140 an event on a bot holding $5,000; the bot ladder binds.** Expected $20.81 a week at the plan rate, $25.06 at the pooled rate; worst day $-280 (0.28% of the desk); 10% of paths halve the bot in 20 bet days.

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 66 | 6 | 9.1% | 14.7% |
| these series, out of sample (the look) | 103 | 10 | 9.7% | 14.1% |
| the look's whole pool, in sample | 212 | 16 | 7.5% | 10.2% |
| the look's whole pool, out of sample | 267 | 18 | 6.7% | 9.0% |

Stake 85.8c a contract (price and fee). A winning event makes 13.8c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.0 an event, the pool's 16 losing in-sample events cost 83.1c), so the bet breaks even at 13.9% lost. Pooled rate of these series 9.5%: +4.37c a contract. **Plan rate 10.2% (the pool's bound): +3.63c a contract**, Kelly 26.3% of capital. Alone, at their own bound (14.7%), these series read -0.81c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 51 close days, 3.1 a week, 1.29 events a bet day (most 2).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $254 | 0.25 x 26.3% x $5,000 / 1.29 events a day |
| bot ladder | $140 | 2.80% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $499 | market $499; subject $1,458 over the 2 events of the fullest day (desk capital $99,860, room $4,860) |

Contracts an event at the card's stake: 143 (mean over 7 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

## What an allocation buys (`pods/<POD>/allocations.json`, $2,500 to $30,000 a bot)

| allocation asked | bot holds | stake an event | binds | contracts | $ a week, plan | $ a week, pooled | worst day | paths halved |
|---|---|---|---|---|---|---|---|---|
| $2,500 | $1,250 Rookie (half) | $35.00 | ladder | 40 | $5.76 | $6.94 | $-70.00 | 10% |
| $2,500 | $2,500 after the first week | $70.00 | ladder | 76 | $11.02 | $13.27 | $-140 | 10% |
| $5,000 | $2,500 Rookie (half) | $70.00 | ladder | 76 | $11.02 | $13.27 | $-140 | 10% |
| $5,000 | $5,000 after the first week | $140 | ladder | 143 | $20.81 | $25.06 | $-280 | 10% |
| $10,000 | $5,000 Rookie (half) | $140 | ladder | 143 | $20.81 | $25.06 | $-280 | 10% |
| $10,000 | $10,000 after the first week | $280 | ladder | 192 | $27.94 | $33.65 | $-560 | 10% |
| $20,000 | $10,000 Rookie (half) | $280 | ladder | 192 | $27.94 | $33.65 | $-560 | 10% |
| $20,000 | $20,000 after the first week | $499 | locked | 202 | $29.37 | $35.38 | $-998 | 6% |
| $30,000 | $15,000 Rookie (half) | $420 | ladder | 202 | $29.37 | $35.38 | $-840 | 10% |
| $30,000 | $30,000 after the first week | $499 | locked | 202 | $29.37 | $35.38 | $-998 | 1% |

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXWTI-26DEC2118 | +12.2c | 352 | 159 | +19.40 |
| 2026-12-22 | K:KXWTI-26DEC2218 | +12.2c | 103 | 51 | +6.22 |
| 2026-12-23 | K:KXWTI-26DEC2318 | +14.1c | 362 | 162 | +22.84 |
| 2026-12-28 | K:KXWTI-26DEC2818 | +13.2c | 329 | 161 | +21.17 |
| 2026-12-29 | K:KXWTI-26DEC2918 | +13.2c | 623 | 161 | +21.17 |
| 2026-12-30 | K:KXBRENTD-26DEC3017 | +9.4c | 754 | 154 | +14.43 |
| 2026-12-31 | K:KXWTI-26DEC3118 | +15.6c | 307 | 153 | +23.82 |

Equal weight +12.82c an event; weighted by the contracts got +12.89c a contract (+129.06 dollars on 1001 contracts). 0 of 7 events had no contract to take.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
