# Size card: HO-FUND-005 on KXAAAGASD, KXDIESELD for P4

Cell: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**The card: $37.00 an event on a bot holding $1,250; the bot ladder binds.** Expected $5.39 a week at the plan rate, $11.32 at the pooled rate; worst day $-74.00 (0.07% of the desk); 9% of paths halve the bot in 20 bet days.

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 66 | 3 | 4.5% | 9.1% |
| these series, out of sample (the look) | 71 | 6 | 8.5% | 13.7% |
| the look's whole pool, in sample | 212 | 16 | 7.5% | 10.2% |
| the look's whole pool, out of sample | 267 | 18 | 6.7% | 9.0% |

Stake 86.3c a contract (price and fee). A winning event makes 13.5c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.0 an event, the pool's 16 losing in-sample events cost 83.1c), so the bet breaks even at 13.5% lost. Pooled rate of these series 6.6%: +6.94c a contract. **Plan rate 10.2% (the pool's bound): +3.30c a contract**, Kelly 24.5% of capital. Alone, at their own bound (13.7%), these series read -0.16c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 55 close days, 3.8 a week, 1.20 events a bet day (most 2).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $63.72 | 0.25 x 24.5% x $1,250 / 1.20 events a day |
| bot ladder | $37.75 | 3.02% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $500 | market $500; subject $1,470 over the 2 events of the fullest day (desk capital $100,043, room $4,901) |

Contracts an event at the card's stake: 36 (mean over 3 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

**P4-07 is seated at $100 an event on $1,250 (Rookie: half of $2,500): 270% of the card; at that stake 54% of paths halve it in 20 bet days.** The trader can go to $200 inside the file's BANDS.

## What an allocation buys (`pods/<POD>/allocations.json`, $2,500 to $30,000 a bot)

| allocation asked | bot holds | stake an event | binds | contracts | $ a week, plan | $ a week, pooled | worst day | paths halved |
|---|---|---|---|---|---|---|---|---|
| $2,500 | $1,250 Rookie (half) | $37.00 | ladder | 36 | $5.39 | $11.32 | $-74.00 | 9% |
| $2,500 | $2,500 after the first week | $75.00 | ladder | 64 | $9.71 | $20.41 | $-150 | 10% |
| $5,000 | $2,500 Rookie (half) | $75.00 | ladder | 64 | $9.71 | $20.41 | $-150 | 10% |
| $5,000 | $5,000 after the first week | $150 | ladder | 121 | $18.22 | $38.29 | $-300 | 10% |
| $10,000 | $5,000 Rookie (half) | $150 | ladder | 121 | $18.22 | $38.29 | $-300 | 10% |
| $10,000 | $10,000 after the first week | $301 | ladder | 234 | $35.39 | $74.35 | $-602 | 10% |
| $20,000 | $10,000 Rookie (half) | $301 | ladder | 234 | $35.39 | $74.35 | $-602 | 10% |
| $20,000 | $20,000 after the first week | $500 | locked | 381 | $57.53 | $121 | $-1,000 | 5% |
| $30,000 | $15,000 Rookie (half) | $452 | ladder | 348 | $52.50 | $110 | $-904 | 10% |
| $30,000 | $30,000 after the first week | $500 | locked | 381 | $57.53 | $121 | $-1,000 | 1% |

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-23 | K:KXAAAGASD-26DEC23 | +13.2c | 1134 | 42 | +5.52 |
| 2026-12-29 | K:KXAAAGASD-26DEC29 | +9.4c | 1154 | 40 | +3.75 |
| 2027-01-01 | K:KXAAAGASD-27JAN01 | +12.2c | 50 | 25 | +3.05 |

Equal weight +11.57c an event; weighted by the contracts got +11.51c a contract (+12.32 dollars on 107 contracts). 0 of 3 events had no contract to take.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
