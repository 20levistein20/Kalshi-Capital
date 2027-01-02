# Size card: HO-FUND-005 on KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXSILVERD, KXTTFD, KXWTI for P8

Cell: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**The card: $326 an event on a bot holding $30,000; the locked desk limit binds.** Expected $91.15 a week at the plan rate, $169 at the pooled rate; worst day $-1,956 (1.50% of the desk); 4% of paths halve the bot in 20 bet days.

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 212 | 16 | 7.5% | 10.2% |
| these series, out of sample (the look) | 267 | 18 | 6.7% | 9.0% |
| the look's whole pool, in sample | 212 | 16 | 7.5% | 10.2% |
| the look's whole pool, out of sample | 267 | 18 | 6.7% | 9.0% |

Stake 86.0c a contract (price and fee). A winning event makes 13.8c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.0 an event, the pool's 16 losing in-sample events cost 83.1c), so the bet breaks even at 13.8% lost. Pooled rate of these series 7.1%: +6.72c a contract. **Plan rate 10.2% (the pool's bound): +3.62c a contract**, Kelly 26.2% of capital. In sample the cell bet on 88 close days, 5.3 a week, 2.41 events a bet day (most 6).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $815 | 0.25 x 26.2% x $30,000 / 2.41 events a day |
| bot ladder | $429 | 1.43% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $327 | market $654; subject $1,961 over the 6 events of the fullest day (desk capital $130,829, room $6,537) |

Contracts an event at the card's stake: 198 (mean over 16 recorded events, the paper taker gets 0.5 of what is displayed).

## What an allocation buys (`pods/<POD>/allocations.json`, $2,500 to $30,000 a bot)

| allocation asked | bot holds | stake an event | binds | contracts | $ a week, plan | $ a week, pooled | worst day | paths halved |
|---|---|---|---|---|---|---|---|---|
| $2,500 | $1,250 Rookie (half) | $17.00 | ladder | 18 | $8.18 | $15.21 | $-102 | 9% |
| $2,500 | $2,500 after the first week | $35.00 | ladder | 35 | $16.08 | $29.89 | $-210 | 10% |
| $5,000 | $2,500 Rookie (half) | $35.00 | ladder | 35 | $16.08 | $29.89 | $-210 | 10% |
| $5,000 | $5,000 after the first week | $71.00 | ladder | 67 | $30.66 | $57.01 | $-426 | 10% |
| $10,000 | $5,000 Rookie (half) | $71.00 | ladder | 67 | $30.66 | $57.01 | $-426 | 10% |
| $10,000 | $10,000 after the first week | $143 | ladder | 128 | $58.65 | $109 | $-858 | 10% |
| $20,000 | $10,000 Rookie (half) | $143 | ladder | 128 | $58.65 | $109 | $-858 | 10% |
| $20,000 | $20,000 after the first week | $286 | ladder | 190 | $87.30 | $162 | $-1,716 | 10% |
| $30,000 | $15,000 Rookie (half) | $214 | ladder | 170 | $77.91 | $145 | $-1,284 | 10% |
| $30,000 | $30,000 after the first week | $326 | locked | 198 | $91.15 | $169 | $-1,956 | 4% |

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXWTI-26DEC2118 | +12.2c | 352 | 176 | +21.47 |
| 2026-12-22 | K:KXCOPPERD-26DEC2217 | +16.0c | 501 | 250 | +40.03 |
| 2026-12-22 | K:KXWTI-26DEC2218 | +12.2c | 103 | 51 | +6.22 |
| 2026-12-23 | K:KXAAAGASD-26DEC23 | +13.2c | 1134 | 375 | +49.31 |
| 2026-12-23 | K:KXWTI-26DEC2318 | +14.1c | 362 | 181 | +25.52 |
| 2026-12-24 | K:KXCOPPERD-26DEC2413 | +9.4c | 500 | 250 | +23.42 |
| 2026-12-28 | K:KXCOPPERD-26DEC2817 | +16.0c | 500 | 250 | +40.03 |
| 2026-12-28 | K:KXWTI-26DEC2818 | +13.2c | 329 | 164 | +21.57 |
| 2026-12-29 | K:KXAAAGASD-26DEC29 | +9.4c | 1154 | 359 | +33.64 |
| 2026-12-29 | K:KXGOLDD-26DEC2917 | +14.1c | 42 | 21 | +2.96 |
| 2026-12-29 | K:KXWTI-26DEC2918 | +13.2c | 623 | 311 | +40.90 |
| 2026-12-30 | K:KXBRENTD-26DEC3017 | +9.4c | 754 | 359 | +33.64 |
| 2026-12-30 | K:KXGOLDD-26DEC3017 | -88.7c | 0 | 0 | +0.00 |
| 2026-12-31 | K:KXGOLDD-26DEC3117 | +12.2c | 501 | 250 | +30.50 |
| 2026-12-31 | K:KXWTI-26DEC3118 | +15.6c | 307 | 153 | +23.82 |
| 2027-01-01 | K:KXAAAGASD-27JAN01 | +12.2c | 50 | 25 | +3.05 |

Equal weight +6.46c an event; weighted by the contracts got +12.47c a contract (+396.07 dollars on 3175 contracts). 1 of 16 events had no contract to take (1 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
