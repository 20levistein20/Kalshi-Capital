# Size card: HO-FUND-005 on KXGOLDD, KXSILVERD for P6

Cell: buy NO on rungs with a YES mid of 10-25c, 0.5-1.5 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**The card: $33.00 an event on a bot holding $1,250; the bot ladder binds.** Expected $2.77 a week at the plan rate, $7.14 at the pooled rate; worst day $-66.00 (0.10% of the desk); 10% of paths halve the bot in 20 bet days.

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 57 | 5 | 8.8% | 14.8% |
| these series, out of sample (the look) | 79 | 0 | 0.0% | 2.0% |
| the look's whole pool, in sample | 212 | 16 | 7.5% | 10.2% |
| the look's whole pool, out of sample | 267 | 18 | 6.7% | 9.0% |

Stake 85.5c a contract (price and fee). A winning event makes 14.3c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.0 an event, the pool's 16 losing in-sample events cost 83.1c), so the bet breaks even at 14.3% lost. Pooled rate of these series 3.7%: +10.65c a contract. **Plan rate 10.2% (the pool's bound): +4.12c a contract**, Kelly 28.8% of capital. Alone, at their own bound (14.8%), these series read -0.45c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 41 close days, 2.5 a week, 1.39 events a bet day (most 2).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $64.78 | 0.25 x 28.8% x $1,250 / 1.39 events a day |
| bot ladder | $33.09 | 2.65% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $340 | market $340; subject $995 over the 2 events of the fullest day (desk capital $68,009, room $3,316) |

Contracts an event at the card's stake: 19 (mean over 3 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

**P6-06 is seated at $10.00 an event on $1,250 (Rookie: half of $2,500): 30% of the card; at that stake 0% of paths halve it in 20 bet days.** The trader can go to $12.00 inside the file's BANDS; beyond that it takes a mutant with wider caps, gated, and seated with `--parent`.

## What an allocation buys (`pods/<POD>/allocations.json`, $2,500 to $30,000 a bot)

| allocation asked | bot holds | stake an event | binds | contracts | $ a week, plan | $ a week, pooled | worst day | paths halved |
|---|---|---|---|---|---|---|---|---|
| $2,500 | $1,250 Rookie (half) | $33.00 | ladder | 19 | $2.77 | $7.14 | $-66.00 | 10% |
| $2,500 | $2,500 after the first week | $66.00 | ladder | 32 | $4.58 | $11.82 | $-132 | 10% |
| $5,000 | $2,500 Rookie (half) | $66.00 | ladder | 32 | $4.58 | $11.82 | $-132 | 10% |
| $5,000 | $5,000 after the first week | $132 | ladder | 57 | $8.15 | $21.05 | $-264 | 10% |
| $10,000 | $5,000 Rookie (half) | $132 | ladder | 57 | $8.15 | $21.05 | $-264 | 10% |
| $10,000 | $10,000 after the first week | $264 | ladder | 90 | $12.92 | $33.35 | $-528 | 10% |
| $20,000 | $10,000 Rookie (half) | $264 | ladder | 90 | $12.92 | $33.35 | $-528 | 10% |
| $20,000 | $20,000 after the first week | $340 | locked | 90 | $12.92 | $33.35 | $-680 | 2% |
| $30,000 | $15,000 Rookie (half) | $340 | locked | 90 | $12.92 | $33.35 | $-680 | 6% |
| $30,000 | $30,000 after the first week | $340 | locked | 90 | $12.92 | $33.35 | $-680 | 0% |

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-29 | K:KXGOLDD-26DEC2917 | +14.1c | 42 | 21 | +2.96 |
| 2026-12-30 | K:KXGOLDD-26DEC3017 | -88.7c | 0 | 0 | +0.00 |
| 2026-12-31 | K:KXGOLDD-26DEC3117 | +12.2c | 501 | 37 | +4.51 |

Equal weight -20.81c an event; weighted by the contracts got +12.89c a contract (+7.47 dollars on 58 contracts). 1 of 3 events had no contract to take (1 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
