# Size card: HO-FUND-006 on KXCOPPERD for P7

Cell: buy NO on rungs with a YES mid of 2-10c, 8.5-9.5 h before the close, spread at most 5c. Look: REJECTED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because the look reads REJECTED: there is no out-of-sample result to size on.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 64 | 2 | 3.1% | 7.3% |
| these series, out of sample (the look) | 52 | 3 | 5.8% | 11.4% |
| the look's whole pool, in sample | 196 | 7 | 3.6% | 5.7% |
| the look's whole pool, out of sample | 193 | 13 | 6.7% | 9.4% |

Stake 97.2c a contract (price and fee). A winning event makes 2.8c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 5.2 an event, the pool's 7 losing in-sample events cost 18.2c), so the bet breaks even at 2.8% lost. Pooled rate of these series 4.3%: -1.48c a contract. **Plan rate 9.4% (the pool's bound): -6.60c a contract**, Kelly 0.0% of capital. Alone, at their own bound (11.4%), these series read -8.59c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 64 close days, 3.9 a week, 1.00 events a bet day (most 1).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $1,250 / 1.00 events a day |
| bot ladder | $34.52 | 2.76% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $633 | market $633; subject $1,899 over the 1 events of the fullest day (desk capital $126,616, room $6,331) |

Contracts an event at the card's stake: 11 (mean over 6 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXCOPPERD-26DEC2117 | +5.6c | 0 | 0 | +0.00 |
| 2026-12-22 | K:KXCOPPERD-26DEC2217 | +3.1c | 270 | 20 | +0.62 |
| 2026-12-23 | K:KXCOPPERD-26DEC2317 | +4.0c | 16 | 7 | +0.28 |
| 2026-12-24 | K:KXCOPPERD-26DEC2413 | +6.5c | 0 | 0 | +0.00 |
| 2026-12-28 | K:KXCOPPERD-26DEC2817 | +3.3c | 501 | 20 | +0.65 |
| 2026-12-29 | K:KXCOPPERD-26DEC2917 | +1.9c | 533 | 20 | +0.37 |

Equal weight +4.07c an event; weighted by the contracts got +2.88c a contract (+1.93 dollars on 67 contracts). 2 of 6 events had no contract to take (0 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
