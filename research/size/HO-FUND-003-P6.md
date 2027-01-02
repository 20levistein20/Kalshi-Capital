# Size card: HO-FUND-003 on KXGOLDD, KXSILVERD for P6

Cell: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because at the plan rate (2.8% lost: the pool's bound) the cell makes -0.38c a contract against a break-even of 2.4%.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 121 | 0 | 0.0% | 1.3% |
| these series, out of sample (the look) | 129 | 2 | 1.6% | 3.7% |
| the look's whole pool, in sample | 542 | 6 | 1.1% | 1.8% |
| the look's whole pool, out of sample | 532 | 10 | 1.9% | 2.8% |

Stake 97.6c a contract (price and fee). A winning event makes 2.4c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.8 an event, the pool's 6 losing in-sample events cost 63.1c), so the bet breaks even at 2.4% lost. Pooled rate of these series 0.8%: +1.62c a contract. **Plan rate 2.8% (the pool's bound): -0.38c a contract**, Kelly 0.0% of capital. Alone, at their own bound (3.7%), these series read -1.26c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 67 close days, 4.1 a week, 1.81 events a bet day (most 2).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $1,250 / 1.81 events a day |
| bot ladder | $49.90 | 3.99% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $340 | market $340; subject $995 over the 2 events of the fullest day (desk capital $68,009, room $3,316) |

Contracts an event at the card's stake: 17 (mean over 6 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-23 | K:KXGOLDD-26DEC2317 | +1.9c | 525 | 20 | +0.37 |
| 2026-12-24 | K:KXGOLDD-26DEC2413 | +0.9c | 561 | 20 | +0.19 |
| 2026-12-24 | K:KXSILVERD-26DEC2413 | +0.9c | 530 | 20 | +0.19 |
| 2026-12-28 | K:KXGOLDD-26DEC2817 | +2.8c | 0 | 0 | +0.00 |
| 2026-12-28 | K:KXSILVERD-26DEC2817 | +0.9c | 512 | 20 | +0.19 |
| 2026-12-29 | K:KXSILVERD-26DEC2917 | +3.7c | 500 | 20 | +0.75 |

Equal weight +1.86c an event; weighted by the contracts got +1.68c a contract (+1.68 dollars on 100 contracts). 1 of 6 events had no contract to take (0 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
