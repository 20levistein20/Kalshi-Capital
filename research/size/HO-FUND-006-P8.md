# Size card: HO-FUND-006 on KXGOLDD, KXSILVERD for P8

Cell: buy NO on rungs with a YES mid of 2-10c, 8.5-9.5 h before the close, spread at most 5c. Look: REJECTED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because the look reads REJECTED: there is no out-of-sample result to size on.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 132 | 5 | 3.8% | 6.5% |
| these series, out of sample (the look) | 141 | 10 | 7.1% | 10.4% |
| the look's whole pool, in sample | 196 | 7 | 3.6% | 5.7% |
| the look's whole pool, out of sample | 193 | 13 | 6.7% | 9.4% |

Stake 96.7c a contract (price and fee). A winning event makes 3.3c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 5.2 an event, the pool's 7 losing in-sample events cost 18.2c), so the bet breaks even at 3.3% lost. Pooled rate of these series 5.5%: -2.23c a contract. **Plan rate 9.4% (the pool's bound): -6.17c a contract**, Kelly 0.0% of capital. Alone, at their own bound (10.4%), these series read -7.12c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 67 close days, 4.1 a week, 1.97 events a bet day (most 2).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $1,250 / 1.97 events a day |
| bot ladder | $17.89 | 1.43% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $654 | market $654; subject $1,961 over the 2 events of the fullest day (desk capital $130,830, room $6,538) |

Contracts an event at the card's stake: 19 (mean over 16 recorded events, the paper taker gets 0.5 of what is displayed).

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXGOLDD-26DEC2117 | +3.1c | 3899 | 20 | +0.62 |
| 2026-12-21 | K:KXSILVERD-26DEC2117 | +3.1c | 2477 | 20 | +0.62 |
| 2026-12-22 | K:KXGOLDD-26DEC2217 | +3.5c | 1847 | 20 | +0.70 |
| 2026-12-22 | K:KXSILVERD-26DEC2217 | +2.5c | 1995 | 20 | +0.50 |
| 2026-12-23 | K:KXGOLDD-26DEC2317 | +4.0c | 2312 | 20 | +0.81 |
| 2026-12-23 | K:KXSILVERD-26DEC2317 | +4.4c | 1501 | 20 | +0.89 |
| 2026-12-24 | K:KXGOLDD-26DEC2413 | +5.6c | 285 | 21 | +1.18 |
| 2026-12-24 | K:KXSILVERD-26DEC2413 | +6.1c | 0 | 0 | +0.00 |
| 2026-12-28 | K:KXGOLDD-26DEC2817 | +5.0c | 1576 | 21 | +1.05 |
| 2026-12-28 | K:KXSILVERD-26DEC2817 | +3.7c | 1990 | 20 | +0.75 |
| 2026-12-29 | K:KXGOLDD-26DEC2917 | +3.7c | 526 | 20 | +0.75 |
| 2026-12-29 | K:KXSILVERD-26DEC2917 | +3.5c | 1554 | 20 | +0.70 |
| 2026-12-30 | K:KXGOLDD-26DEC3017 | +4.0c | 2118 | 20 | +0.79 |
| 2026-12-30 | K:KXSILVERD-26DEC3017 | +3.1c | 1640 | 20 | +0.62 |
| 2026-12-31 | K:KXGOLDD-26DEC3117 | +4.2c | 688 | 20 | +0.84 |
| 2026-12-31 | K:KXSILVERD-26DEC3117 | +3.4c | 556 | 20 | +0.68 |

Equal weight +3.94c an event; weighted by the contracts got +3.80c a contract (+11.48 dollars on 302 contracts). 1 of 16 events had no contract to take (0 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
