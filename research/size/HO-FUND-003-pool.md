# Size card: HO-FUND-003 on KXWTI, KXBRENTD, KXNATGASD, KXGOLDD, KXSILVERD, KXCOPPERD, KXAAAGASD, KXDIESELD, KXTTFD for P8

Cell: buy NO on rungs with a YES mid of 0-10c, 0-2 h before the close, spread at most 5c. Look: CONFIRMED. Rules fixed in `scripts/size.py`: a quarter of Kelly at the plan rate, at most 10% of paths halved in 20 bet days, the locked limits.

**PROBE ONLY: $20.00 an event, because at the plan rate (2.8% lost: the pool's bound) the cell makes -0.30c a contract against a break-even of 2.5%.**

## The evidence, per event

| sample | events | lost | rate | one-sided 90% upper bound |
|---|---|---|---|---|
| these series, in sample (candle quotes) | 542 | 6 | 1.1% | 1.8% |
| these series, out of sample (the look) | 532 | 10 | 1.9% | 2.8% |
| the look's whole pool, in sample | 542 | 6 | 1.1% | 1.8% |
| the look's whole pool, out of sample | 532 | 10 | 1.9% | 2.8% |

Stake 97.5c a contract (price and fee). A winning event makes 2.5c; a losing one is counted at the whole stake (a file that takes the rungs nearest the money loses all of it; on the look's even spread over the band's rungs, 1.8 an event, the pool's 6 losing in-sample events cost 63.1c), so the bet breaks even at 2.5% lost. Pooled rate of these series 1.5%: +1.00c a contract. **Plan rate 2.8% (the pool's bound): -0.30c a contract**, Kelly 0.0% of capital. In sample the cell bet on 120 close days, 7.0 a week, 4.52 events a bet day (most 9).

## The stakes, per event

| limit | stake | how |
|---|---|---|
| quarter Kelly | $0.00 | 0.25 x 0.0% x $30,000 / 4.52 events a day |
| bot ladder | $384 | 1.28% of the bot's capital: above it more than 10% of 4000 paths reach -10% in 20 bet days |
| locked | $218 | market $654; subject $1,961 over the 9 events of the fullest day (desk capital $130,829, room $6,537) |

Contracts an event at the card's stake: 19 (mean over 55 recorded events, the paper taker gets 0.5 of what is displayed).

An allocation does not change a probe: the stake is not limited by the bot's capital.

## The recorded events of the cell (the engine's own frames: real quotes, displayed size)

| close day | event | net a contract | displayed | contracts at the card's stake | dollars |
|---|---|---|---|---|---|
| 2026-12-20 | K:KXDIESELD-26DEC20 | +0.9c | 4000 | 20 | +0.19 |
| 2026-12-21 | K:KXAAAGASD-26DEC21 | -93.5c | 1034 | 21 | -19.63 |
| 2026-12-21 | K:KXDIESELD-26DEC21 | +1.9c | 3000 | 20 | +0.37 |
| 2026-12-21 | K:KXBRENTD-26DEC2117 | +0.9c | 533 | 20 | +0.19 |
| 2026-12-21 | K:KXCOPPERD-26DEC2117 | +0.9c | 508 | 20 | +0.19 |
| 2026-12-21 | K:KXNATGASD-26DEC2117 | +2.2c | 1500 | 20 | +0.43 |
| 2026-12-21 | K:KXWTI-26DEC2118 | +1.9c | 238 | 20 | +0.37 |
| 2026-12-22 | K:KXAAAGASD-26DEC22 | +2.8c | 2591 | 20 | +0.56 |
| 2026-12-22 | K:KXDIESELD-26DEC22 | +2.8c | 4001 | 20 | +0.56 |
| 2026-12-22 | K:KXNATGASD-26DEC2217 | +0.9c | 270 | 20 | +0.19 |
| 2026-12-22 | K:KXWTI-26DEC2218 | +3.4c | 1883 | 20 | +0.69 |
| 2026-12-23 | K:KXAAAGASD-26DEC23 | +0.9c | 309 | 20 | +0.19 |
| 2026-12-23 | K:KXDIESELD-26DEC23 | +2.8c | 8000 | 20 | +0.56 |
| 2026-12-23 | K:KXBRENTD-26DEC2317 | +0.9c | 512 | 20 | +0.19 |
| 2026-12-23 | K:KXCOPPERD-26DEC2317 | +0.9c | 99 | 20 | +0.19 |
| 2026-12-23 | K:KXGOLDD-26DEC2317 | +1.9c | 525 | 20 | +0.37 |
| 2026-12-23 | K:KXNATGASD-26DEC2317 | +1.4c | 1000 | 20 | +0.28 |
| 2026-12-23 | K:KXWTI-26DEC2318 | +1.9c | 867 | 20 | +0.37 |
| 2026-12-24 | K:KXAAAGASD-26DEC24 | +3.7c | 6093 | 20 | +0.75 |
| 2026-12-24 | K:KXDIESELD-26DEC24 | +2.8c | 4001 | 20 | +0.56 |
| 2026-12-24 | K:KXCOPPERD-26DEC2413 | +1.4c | 11 | 5 | +0.07 |
| 2026-12-24 | K:KXGOLDD-26DEC2413 | +0.9c | 561 | 20 | +0.19 |
| 2026-12-24 | K:KXSILVERD-26DEC2413 | +0.9c | 530 | 20 | +0.19 |
| 2026-12-24 | K:KXBRENTD-26DEC2417 | +1.9c | 500 | 20 | +0.37 |
| 2026-12-24 | K:KXNATGASD-26DEC2417 | +4.7c | 1001 | 20 | +0.93 |
| 2026-12-25 | K:KXAAAGASD-26DEC25 | +7.5c | 2017 | 21 | +1.57 |
| 2026-12-25 | K:KXDIESELD-26DEC25 | +1.9c | 4001 | 20 | +0.37 |
| 2026-12-26 | K:KXAAAGASD-26DEC26 | +0.9c | 7953 | 20 | +0.19 |
| 2026-12-26 | K:KXDIESELD-26DEC26 | +3.7c | 4065 | 20 | +0.75 |
| 2026-12-27 | K:KXAAAGASD-26DEC27 | +1.9c | 7133 | 20 | +0.37 |
| 2026-12-27 | K:KXDIESELD-26DEC27 | +2.3c | 4045 | 20 | +0.47 |
| 2026-12-28 | K:KXDIESELD-26DEC28 | +1.9c | 1040 | 20 | +0.37 |
| 2026-12-28 | K:KXCOPPERD-26DEC2817 | +1.9c | 347 | 20 | +0.37 |
| 2026-12-28 | K:KXGOLDD-26DEC2817 | +2.8c | 0 | 0 | +0.00 |
| 2026-12-28 | K:KXNATGASD-26DEC2817 | +1.9c | 1516 | 20 | +0.37 |
| 2026-12-28 | K:KXSILVERD-26DEC2817 | +0.9c | 512 | 20 | +0.19 |
| 2026-12-28 | K:KXWTI-26DEC2818 | +2.8c | 1074 | 20 | +0.56 |
| 2026-12-29 | K:KXAAAGASD-26DEC29 | +4.7c | 1067 | 20 | +0.93 |
| 2026-12-29 | K:KXDIESELD-26DEC29 | +2.8c | 1000 | 20 | +0.56 |
| 2026-12-29 | K:KXBRENTD-26DEC2917 | +7.5c | 681 | 21 | +1.57 |
| 2026-12-29 | K:KXCOPPERD-26DEC2917 | +2.8c | 0 | 0 | +0.00 |
| 2026-12-29 | K:KXNATGASD-26DEC2917 | +0.9c | 1000 | 20 | +0.19 |
| 2026-12-29 | K:KXSILVERD-26DEC2917 | +3.7c | 500 | 20 | +0.75 |
| 2026-12-29 | K:KXWTI-26DEC2918 | +2.8c | 635 | 20 | +0.56 |
| 2026-12-30 | K:KXAAAGASD-26DEC30 | +2.8c | 2345 | 20 | +0.56 |
| 2026-12-30 | K:KXDIESELD-26DEC30 | +2.8c | 1001 | 20 | +0.56 |
| 2026-12-30 | K:KXCOPPERD-26DEC3017 | -99.1c | 2 | 1 | -0.99 |
| 2026-12-30 | K:KXNATGASD-26DEC3017 | +2.8c | 1000 | 20 | +0.56 |
| 2026-12-30 | K:KXWTI-26DEC3018 | +1.4c | 1030 | 20 | +0.28 |
| 2026-12-31 | K:KXAAAGASD-26DEC31 | +3.7c | 3077 | 20 | +0.75 |
| 2026-12-31 | K:KXDIESELD-26DEC31 | +1.3c | 14955 | 20 | +0.26 |
| 2026-12-31 | K:KXBRENTD-26DEC3117 | +1.9c | 500 | 20 | +0.37 |
| 2026-12-31 | K:KXNATGASD-26DEC3117 | +2.6c | 2000 | 20 | +0.51 |
| 2027-01-01 | K:KXAAAGASD-27JAN01 | +2.8c | 3001 | 20 | +0.56 |
| 2027-01-01 | K:KXDIESELD-27JAN01 | +0.9c | 1040 | 20 | +0.19 |

Equal weight -1.25c an event; weighted by the contracts got +0.29c a contract (+3.02 dollars on 1029 contracts). 2 of 55 events had no contract to take (0 of them lost): neither a replay nor a seat can lose on a book that is not there, so read the weighted line, not the count of wins.

Quote the card with its caveats (the module docstring): recorded events are days, not months; the plan rate is a bound, not a forecast; nothing here is evidence that the cell pays.
