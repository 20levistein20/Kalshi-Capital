# Size card: HO-FUND-003 on KXAAAGASD for P4

Cell: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because at the plan rate (2.8% lost: the pool's bound) the cell makes -0.22c a contract against a break-even of 2.6%.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 95 | 0 | 0.0% | 1.7% |
| these series, out of sample (the look) | 106 | 1 | 0.9% | 3.1% |
| the look's whole pool, in sample | 542 | 6 | 1.1% | 1.8% |
| the look's whole pool, out of sample | 532 | 10 | 1.9% | 2.8% |

Stake 97.4c a contract (price and fee). A winning event makes 2.6c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.8 an event, the pool's 6 losing in-sample events cost 63.1c), so the bet breaks even at 2.6% lost. Pooled rate of these series 0.5%: +2.08c a contract. **Plan rate 2.8% (the pool's bound): -0.22c a contract**, Kelly 0.0% of capital. Alone, at their own bound (3.1%), these series read -0.53c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 95 close days, 5.6 a week, 1.00 events a bet day (most 1).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $1,250 / 1.00 events a day |
| bot ladder | $76.94 | 6.16% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $500 | market $500; subject $1,473 over the 1 events of the fullest day (desk capital $100,052, room $4,910) |

Contracts an event at the card's stake: 20 (mean over 11 recorded events, the paper taker gets 0.5 of what is displayed).

**P4-08 is seated at $75.00 an event on $1,250 (Rookie: half of $2,500): 375% of the card; at that stake 10% of paths halve it in 20 bet days.** The trader can go to $150 inside the file's BANDS.

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXAAAGASD-26DEC21 | -93.5c | 1034 | 21 | -19.63 |
| 2026-12-22 | K:KXAAAGASD-26DEC22 | +2.8c | 2591 | 20 | +0.56 |
| 2026-12-23 | K:KXAAAGASD-26DEC23 | +0.9c | 309 | 20 | +0.19 |
| 2026-12-24 | K:KXAAAGASD-26DEC24 | +3.7c | 6093 | 20 | +0.75 |
| 2026-12-25 | K:KXAAAGASD-26DEC25 | +7.5c | 2017 | 21 | +1.57 |
| 2026-12-26 | K:KXAAAGASD-26DEC26 | +0.9c | 7953 | 20 | +0.19 |
| 2026-12-27 | K:KXAAAGASD-26DEC27 | +1.9c | 7133 | 20 | +0.37 |
| 2026-12-29 | K:KXAAAGASD-26DEC29 | +4.7c | 1067 | 20 | +0.93 |
| 2026-12-30 | K:KXAAAGASD-26DEC30 | +2.8c | 2345 | 20 | +0.56 |
| 2026-12-31 | K:KXAAAGASD-26DEC31 | +3.7c | 3077 | 20 | +0.75 |
| 2027-01-01 | K:KXAAAGASD-27JAN01 | +2.8c | 3001 | 20 | +0.56 |

Equal weight -5.61c an event; weighted by the contracts got -5.95c a contract (-13.21 dollars on 222 contracts). 0 of 11 events had no contract to take.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
