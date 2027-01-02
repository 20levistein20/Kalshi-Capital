# Size card: HO-FUND-003 on KXBRENTD for P1

Cell: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because the three limits carry $11.13 an event on $5,000 (kelly binds), under the probe size.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 53 | 0 | 0.0% | 3.0% |
| these series, out of sample (the look) | 74 | 2 | 2.7% | 6.3% |
| the look's whole pool, in sample | 542 | 6 | 1.1% | 1.8% |
| the look's whole pool, out of sample | 532 | 10 | 1.9% | 2.8% |

Stake 97.2c a contract (price and fee). A winning event makes 2.8c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.8 an event, the pool's 6 losing in-sample events cost 63.1c), so the bet breaks even at 2.8% lost. Pooled rate of these series 1.6%: +1.25c a contract. **Plan rate 2.8% (the pool's bound): +0.03c a contract**, Kelly 0.9% of capital. Alone, at their own bound (6.3%), these series read -3.51c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 53 close days, 3.2 a week, 1.00 events a bet day (most 1).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $11.13 | 0.25 x 0.9% x $5,000 / 1.00 events a day |
| bot ladder | $309 | 6.17% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $499 | market $499; subject $1,458 over the 1 events of the fullest day (desk capital $99,860, room $4,860) |

Contracts an event at the card's stake: 20 (mean over 5 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

**P1-04 is seated at $20.00 an event on $5,000 (Rookie: half of $10,000): 100% of the card; at that stake 0% of paths halve it in 20 bet days.** The trader can go to $30.00 inside the file's BANDS.

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXBRENTD-26DEC2117 | +0.9c | 533 | 20 | +0.19 |
| 2026-12-23 | K:KXBRENTD-26DEC2317 | +0.9c | 512 | 20 | +0.19 |
| 2026-12-24 | K:KXBRENTD-26DEC2417 | +1.9c | 500 | 20 | +0.37 |
| 2026-12-29 | K:KXBRENTD-26DEC2917 | +7.5c | 681 | 21 | +1.57 |
| 2026-12-31 | K:KXBRENTD-26DEC3117 | +1.9c | 500 | 20 | +0.37 |

Equal weight +2.61c an event; weighted by the contracts got +2.66c a contract (+2.69 dollars on 101 contracts). 0 of 5 events had no contract to take.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
