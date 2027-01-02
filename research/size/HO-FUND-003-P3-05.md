# Size card: HO-FUND-003 on KXNATGASD for P3

Cell: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because at the plan rate (2.8% lost: the pool's bound) the cell makes -0.26c a contract against a break-even of 2.5%.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 52 | 1 | 1.9% | 6.2% |
| these series, out of sample (the look) | 62 | 1 | 1.6% | 5.2% |
| the look's whole pool, in sample | 542 | 6 | 1.1% | 1.8% |
| the look's whole pool, out of sample | 532 | 10 | 1.9% | 2.8% |

Stake 97.5c a contract (price and fee). A winning event makes 2.5c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.8 an event, the pool's 6 losing in-sample events cost 63.1c), so the bet breaks even at 2.5% lost. Pooled rate of these series 1.8%: +0.78c a contract. **Plan rate 2.8% (the pool's bound): -0.26c a contract**, Kelly 0.0% of capital. Alone, at their own bound (6.2%), these series read -3.68c: a slice does not prove itself, the pool is the claim. In sample the cell bet on 52 close days, 3.2 a week, 1.00 events a bet day (most 1).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $1,250 / 1.00 events a day |
| bot ladder | $75.44 | 6.04% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $308 | market $308; subject $925 over the 1 events of the fullest day (desk capital $61,682, room $3,084) |

Contracts an event at the card's stake: 20 (mean over 8 recorded events, the paper taker gets 0.5 of what is displayed; under 10 events: days, not months).

**P3-05 is seated at $20.00 an event on $1,250 (Rookie: half of $2,500): 100% of the card; at that stake 0% of paths halve it in 20 bet days.** The trader can go to $30.00 inside the file's BANDS.

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-21 | K:KXNATGASD-26DEC2117 | +2.2c | 1500 | 20 | +0.43 |
| 2026-12-22 | K:KXNATGASD-26DEC2217 | +0.9c | 270 | 20 | +0.19 |
| 2026-12-23 | K:KXNATGASD-26DEC2317 | +1.4c | 1000 | 20 | +0.28 |
| 2026-12-24 | K:KXNATGASD-26DEC2417 | +4.7c | 1001 | 20 | +0.93 |
| 2026-12-28 | K:KXNATGASD-26DEC2817 | +1.9c | 1516 | 20 | +0.37 |
| 2026-12-29 | K:KXNATGASD-26DEC2917 | +0.9c | 1000 | 20 | +0.19 |
| 2026-12-30 | K:KXNATGASD-26DEC3017 | +2.8c | 1000 | 20 | +0.56 |
| 2026-12-31 | K:KXNATGASD-26DEC3117 | +2.6c | 2000 | 20 | +0.51 |

Equal weight +2.17c an event; weighted by the contracts got +2.17c a contract (+3.47 dollars on 160 contracts). 0 of 8 events had no contract to take.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
