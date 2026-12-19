# In-game coherence: agent C (Europa League, Dec 10 2026)

Measurement only. Paper money; public read tool `get_event_odds` only. Games: RBSSPA (Salzburg v Sparta Prague), OLUSG (Lyon v Union Gilloise), LEVLSK (Levski Sofia v Lillestroem). Nine events, two passes. All prices and sizes are exactly as returned (`yes_bid_dollars`, `yes_ask_dollars`, `yes_bid_size_fp`, `yes_ask_size_fp`). NO ask = 1 - yes_bid, NO ask size = yes_bid_size.

**Result: 0 trades with net > 0 in either pass across all five families and all three games (220 trade checks in total, 110 per pass). Even before fees, no trade had a non-negative edge: the best pre-fee edge anywhere was -1 cent per contract (the 3-way baskets).**

Fee rule used: fee per leg = ceil_to_cent(0.07 * q * p * (1 - p)), q = min(displayed ask sizes of the legs, 100). Net cents per contract = net / q * 100.

Fetch notes: Pass 1 was fired as one parallel batch at 20:29:31Z; KXUELSPREAD-26DEC10RBSSPA returned HTTP 429 and was refetched at 20:29:35Z. In pass 2 there were three more 429s (RBSSPA TOTAL twice, OLUSG GAME once), each retried after a 3-4 s pause, so in pass 2 the OLUSG GAME read came after its SPREAD and TOTAL reads. Within a pass, events of the same game are up to 4 s apart in P1 (RBSSPA spread) and up to 3.8 s apart in P2 (RBSSPA total vs game) or 1.8 s (OLUSG); cross-event trades (families 4 and 5 with a GAME leg) are therefore not strictly simultaneous.

## (d) Seconds between pass 1 and pass 2

| event | pass 1 fetched_at | pass 2 fetched_at | seconds |
|---|---|---|---|
| KXUELGAME-26DEC10RBSSPA | 2026-12-10T20:29:31.363374786Z | 2026-12-10T20:29:38.73314401Z | 7.370 |
| KXUELSPREAD-26DEC10RBSSPA | 2026-12-10T20:29:35.254735875Z | 2026-12-10T20:29:38.741258151Z | 3.487 |
| KXUELTOTAL-26DEC10RBSSPA | 2026-12-10T20:29:31.401945207Z | 2026-12-10T20:29:42.555724658Z | 11.154 |
| KXUELGAME-26DEC10OLUSG | 2026-12-10T20:29:31.353056896Z | 2026-12-10T20:29:51.718307734Z | 20.365 |
| KXUELSPREAD-26DEC10OLUSG | 2026-12-10T20:29:31.375929725Z | 2026-12-10T20:29:49.967186151Z | 18.591 |
| KXUELTOTAL-26DEC10OLUSG | 2026-12-10T20:29:31.539099454Z | 2026-12-10T20:29:49.931375756Z | 18.392 |
| KXUELGAME-26DEC10LEVLSK | 2026-12-10T20:29:31.417138924Z | 2026-12-10T20:29:57.520789142Z | 26.104 |
| KXUELSPREAD-26DEC10LEVLSK | 2026-12-10T20:29:31.35927873Z | 2026-12-10T20:29:57.473423558Z | 26.114 |
| KXUELTOTAL-26DEC10LEVLSK | 2026-12-10T20:29:31.428313632Z | 2026-12-10T20:29:57.544308143Z | 26.116 |

## (a) Game state and top of book

### RBSSPA

State: LIVE (~29.5 min after 20:00Z kickoff). All rungs open and two-sided; Over 0.5 at 0.92/0.93 implies 0-0 (inference).

**Pass 1**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:31.363 | TIE | 0.27 | 0.28 | 18512.42 | 28439.78 |  |
| GAME | 20:29:31.363 | SPA | 0.30 | 0.31 | 24759.65 | 40757.87 |  |
| GAME | 20:29:31.363 | RBS | 0.42 | 0.43 | 26750.54 | 40935.37 |  |
| SPREAD | 20:29:35.254 | SPA3 | 0.03 | 0.04 | 5759.90 | 5544.41 |  |
| SPREAD | 20:29:35.254 | SPA2 | 0.12 | 0.13 | 239.01 | 5510.77 |  |
| SPREAD | 20:29:35.254 | RBS3 | 0.07 | 0.08 | 7789.83 | 86.00 |  |
| SPREAD | 20:29:35.254 | RBS2 | 0.20 | 0.21 | 7671.80 | 5596.25 |  |
| TOTAL | 20:29:31.401 | 7 | 0.01 | 0.02 | 9459.17 | 10668.09 |  |
| TOTAL | 20:29:31.401 | 6 | 0.04 | 0.05 | 10352.18 | 11474.60 |  |
| TOTAL | 20:29:31.401 | 5 | 0.11 | 0.12 | 10493.02 | 13341.83 |  |
| TOTAL | 20:29:31.401 | 4 | 0.25 | 0.26 | 10998.91 | 12688.87 |  |
| TOTAL | 20:29:31.401 | 3 | 0.48 | 0.49 | 3930.11 | 19395.92 |  |
| TOTAL | 20:29:31.401 | 2 | 0.73 | 0.74 | 10520.73 | 2543.00 |  |
| TOTAL | 20:29:31.401 | 1 | 0.92 | 0.93 | 10359.73 | 15127.83 |  |

**Pass 2**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:38.733 | TIE | 0.27 | 0.28 | 38513.27 | 41382.49 | size changed |
| GAME | 20:29:38.733 | SPA | 0.30 | 0.31 | 147.01 | 39775.34 | size changed |
| GAME | 20:29:38.733 | RBS | 0.42 | 0.43 | 34999.86 | 36108.00 | size changed |
| SPREAD | 20:29:38.741 | SPA3 | 0.03 | 0.04 | 5759.90 | 5544.41 |  |
| SPREAD | 20:29:38.741 | SPA2 | 0.12 | 0.13 | 239.01 | 5510.77 |  |
| SPREAD | 20:29:38.741 | RBS3 | 0.07 | 0.08 | 7789.83 | 86.00 |  |
| SPREAD | 20:29:38.741 | RBS2 | 0.20 | 0.21 | 7671.80 | 5596.25 |  |
| TOTAL | 20:29:42.555 | 7 | 0.01 | 0.02 | 9459.17 | 8845.68 | size changed |
| TOTAL | 20:29:42.555 | 6 | 0.04 | 0.05 | 10352.18 | 9672.06 | size changed |
| TOTAL | 20:29:42.555 | 5 | 0.11 | 0.12 | 10493.02 | 8765.21 | size changed |
| TOTAL | 20:29:42.555 | 4 | 0.25 | 0.26 | 10998.91 | 9165.37 | size changed |
| TOTAL | 20:29:42.555 | 3 | 0.48 | 0.49 | 3930.11 | 9338.36 | size changed |
| TOTAL | 20:29:42.555 | 2 | 0.73 | 0.74 | 10520.73 | 4762.94 | size changed |
| TOTAL | 20:29:42.555 | 1 | 0.92 | 0.93 | 10149.76 | 9245.27 | size changed |

### OLUSG

State: LIVE. Over 0.5 bid 0.99 with no ask = at least 1 goal scored; USG win 0.60-0.62 vs OL 0.16-0.17 implies USG leads, most likely 1-0 USG (inference).

**Pass 1**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:31.353 | USG | 0.60 | 0.61 | 23678.94 | 2034.10 |  |
| GAME | 20:29:31.353 | TIE | 0.22 | 0.23 | 3832.11 | 27496.69 |  |
| GAME | 20:29:31.353 | OL | 0.16 | 0.17 | 30440.58 | 47260.08 |  |
| SPREAD | 20:29:31.375 | USG3 | 0.12 | 0.13 | 4944.65 | 0.01 |  |
| SPREAD | 20:29:31.375 | USG2 | 0.31 | 0.32 | 6934.58 | 0.01 |  |
| SPREAD | 20:29:31.375 | OL3 | 0.01 | 0.02 | 202.91 | 6825.88 |  |
| SPREAD | 20:29:31.375 | OL2 | 0.05 | 0.06 | 0.01 | 12590.83 |  |
| TOTAL | 20:29:31.539 | 6 | 0.07 | 0.09 | 11108.43 | 0.01 |  |
| TOTAL | 20:29:31.539 | 5 | 0.18 | 0.20 | 10899.09 | 0.01 |  |
| TOTAL | 20:29:31.539 | 4 | 0.39 | 0.41 | 8270.60 | 0.01 |  |
| TOTAL | 20:29:31.539 | 3 | 0.66 | 0.67 | 10984.50 | 37.00 |  |
| TOTAL | 20:29:31.539 | 2 | 0.90 | 0.91 | 8906.71 | 38.00 |  |
| TOTAL | 20:29:31.539 | 1 | 0.99 | None | 117875.34 | 0.00 | DECIDED, excluded |

**Pass 2**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:51.718 | USG | 0.61 | 0.62 | 31.97 | 11.11 | price moved, size changed |
| GAME | 20:29:51.718 | TIE | 0.22 | 0.23 | 88.11 | 24871.35 | size changed |
| GAME | 20:29:51.718 | OL | 0.16 | 0.17 | 0.01 | 53548.04 | size changed |
| SPREAD | 20:29:49.967 | USG3 | 0.12 | 0.13 | 4944.65 | 0.01 |  |
| SPREAD | 20:29:49.967 | USG2 | 0.31 | 0.32 | 6934.58 | 0.01 |  |
| SPREAD | 20:29:49.967 | OL3 | 0.01 | 0.02 | 202.91 | 6825.88 |  |
| SPREAD | 20:29:49.967 | OL2 | 0.05 | 0.06 | 0.01 | 12590.83 |  |
| TOTAL | 20:29:49.931 | 6 | 0.07 | 0.09 | 11232.43 | 0.01 | size changed |
| TOTAL | 20:29:49.931 | 5 | 0.18 | 0.20 | 11021.09 | 0.01 | size changed |
| TOTAL | 20:29:49.931 | 4 | 0.39 | 0.40 | 8270.60 | 137.10 | price moved, size changed |
| TOTAL | 20:29:49.931 | 3 | 0.66 | 0.67 | 10984.50 | 60.00 | size changed |
| TOTAL | 20:29:49.931 | 2 | 0.90 | 0.91 | 9023.71 | 38.00 | size changed |
| TOTAL | 20:29:49.931 | 1 | 0.99 | None | 117875.34 | 0.00 | DECIDED, excluded |

### LEVLSK

State: LIVE. Over 1.5 bid 0.99 with no ask = at least 2 goals; Over 2.5 at 0.84/0.85, LEV 0.56, TIE 0.29 suggest 1-1 (inference). LSK3 (LSK by >2.5) shows ask 0.01 and no bid: excluded under the decided-rung rule, though at 1-1 it is floor-priced rather than logically decided.

**Pass 1**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:31.417 | TIE | 0.29 | 0.30 | 20715.48 | 16674.55 |  |
| GAME | 20:29:31.417 | LSK | 0.13 | 0.14 | 23368.15 | 26558.45 |  |
| GAME | 20:29:31.417 | LEV | 0.56 | 0.57 | 21626.27 | 25918.09 |  |
| SPREAD | 20:29:31.359 | LEV4 | 0.02 | 0.03 | 2665.00 | 114.00 |  |
| SPREAD | 20:29:31.359 | LSK3 | None | 0.01 | 0.00 | 72.00 | DECIDED, excluded |
| SPREAD | 20:29:31.359 | LSK2 | 0.02 | 0.03 | 7802.09 | 4864.93 |  |
| SPREAD | 20:29:31.359 | LEV3 | 0.08 | 0.09 | 10202.06 | 9235.73 |  |
| SPREAD | 20:29:31.359 | LEV2 | 0.25 | 0.26 | 5067.49 | 6849.41 |  |
| TOTAL | 20:29:31.428 | 7 | 0.04 | 0.05 | 199.00 | 206.00 |  |
| TOTAL | 20:29:31.428 | 6 | 0.10 | 0.11 | 200.01 | 12831.66 |  |
| TOTAL | 20:29:31.428 | 5 | 0.27 | 0.28 | 0.01 | 12595.74 |  |
| TOTAL | 20:29:31.428 | 4 | 0.55 | 0.56 | 0.01 | 20030.91 |  |
| TOTAL | 20:29:31.428 | 3 | 0.84 | 0.85 | 1351.11 | 21860.77 |  |
| TOTAL | 20:29:31.428 | 2 | 0.99 | None | 55141.39 | 0.00 | DECIDED, excluded |

**Pass 2**

| event | fetched_at | rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size | note |
|---|---|---|---|---|---|---|---|
| GAME | 20:29:57.520 | TIE | 0.29 | 0.30 | 16068.85 | 16658.67 | size changed |
| GAME | 20:29:57.520 | LSK | 0.13 | 0.14 | 17071.48 | 26096.86 | size changed |
| GAME | 20:29:57.520 | LEV | 0.56 | 0.57 | 25512.87 | 22819.40 | size changed |
| SPREAD | 20:29:57.473 | LEV4 | 0.02 | 0.05 | 1852.00 | 2.00 | price moved, size changed |
| SPREAD | 20:29:57.473 | LSK3 | None | 0.01 | 0.00 | 72.00 | DECIDED, excluded |
| SPREAD | 20:29:57.473 | LSK2 | 0.02 | 0.03 | 2529.01 | 4047.93 | size changed |
| SPREAD | 20:29:57.473 | LEV3 | 0.08 | 0.10 | 9389.06 | 2648.01 | price moved, size changed |
| SPREAD | 20:29:57.473 | LEV2 | 0.25 | 0.27 | 4240.74 | 61.01 | price moved, size changed |
| TOTAL | 20:29:57.544 | 7 | 0.04 | 0.05 | 199.00 | 2.00 | size changed |
| TOTAL | 20:29:57.544 | 6 | 0.10 | 0.11 | 300.01 | 150.00 | size changed |
| TOTAL | 20:29:57.544 | 5 | 0.26 | 0.27 | 5701.31 | 3485.00 | price moved, size changed |
| TOTAL | 20:29:57.544 | 4 | 0.54 | 0.55 | 100.11 | 1645.00 | price moved, size changed |
| TOTAL | 20:29:57.544 | 3 | 0.84 | 0.85 | 1351.11 | 13592.10 | size changed |
| TOTAL | 20:29:57.544 | 2 | 0.99 | None | 55141.39 | 0.00 | DECIDED, excluded |

Totals rung suffix N = "over N-0.5 goals". Spread rung TEAMk = "TEAM wins by more than k-0.5 goals".

## (b) Counts and best net per game, pass and family

"best net" = largest net in cents per contract among the trades checked. "best pre-fee edge" = largest (payoff - sum of asks) in cents, regardless of q. Decided rungs excluded: RBSSPA 0 per pass, OLUSG 1 per pass (TOTAL-1), LEVLSK 2 per pass (TOTAL-2, SPREAD-LSK3); 6 rung-reads in all.

| game | pass | family | checked | net > 0 | best net (c/contract) | legs of best | q | best pre-fee edge (c) |
|---|---|---|---|---|---|---|---|---|
| RBSSPA | 1 | 1 | 1 | 0 | -6.6400 | YES RBS @0.43 + YES TIE @0.28 + YES SPA @0.31 | 100 | -2.00 |
| RBSSPA | 1 | 2 | 1 | 0 | -5.5600 | NO RBS @0.58 + NO TIE @0.73 + NO SPA @0.70 | 100 | -1.00 |
| RBSSPA | 1 | 3 | 21 | 0 | -4.4100 | YES 6 @0.05 + NO 7 @0.99 | 100 | -4.00 |
| RBSSPA | 1 | 4 | 6 | 0 | -11.0100 | YES SPA2 @0.13 + NO SPA3 @0.97 | 100 | -10.00 |
| RBSSPA | 1 | 5 | 15 | 0 | -31.1800 | NO RBS @0.58 + NO SPA @0.70 | 100 | -28.00 |
| OLUSG | 1 | 1 | 1 | 0 | -4.9000 | YES OL @0.17 + YES TIE @0.23 + YES USG @0.61 | 100 | -1.00 |
| OLUSG | 1 | 2 | 1 | 0 | -5.8400 | NO OL @0.84 + NO TIE @0.78 + NO USG @0.40 | 100 | -2.00 |
| OLUSG | 1 | 3 | 10 | 0 | -27.1579 | YES 2 @0.91 + NO 3 @0.34 | 38.00 | -13.00 |
| OLUSG | 1 | 4 | 6 | 0 | -5.4700 | YES OL2 @0.06 + NO OL3 @0.99 | 100 | -5.00 |
| OLUSG | 1 | 5 | 15 | 0 | -20.8900 | NO USG @0.40 + NO TIE @0.78 | 100 | -18.00 |
| LEVLSK | 1 | 1 | 1 | 0 | -5.0400 | YES LEV @0.57 + YES TIE @0.30 + YES LSK @0.14 | 100 | -1.00 |
| LEVLSK | 1 | 2 | 1 | 0 | -5.9800 | NO LEV @0.44 + NO TIE @0.71 + NO LSK @0.87 | 100 | -2.00 |
| LEVLSK | 1 | 3 | 10 | 0 | -7.9600 | YES 6 @0.11 + NO 7 @0.96 | 100 | -7.00 |
| LEVLSK | 1 | 4 | 7 | 0 | -7.7200 | YES LEV3 @0.09 + NO LEV4 @0.98 | 100 | -7.00 |
| LEVLSK | 1 | 5 | 14 | 0 | -18.1800 | NO LEV @0.44 + NO TIE @0.71 | 100 | -15.00 |
| RBSSPA | 2 | 1 | 1 | 0 | -6.6400 | YES RBS @0.43 + YES TIE @0.28 + YES SPA @0.31 | 100 | -2.00 |
| RBSSPA | 2 | 2 | 1 | 0 | -5.5600 | NO RBS @0.58 + NO TIE @0.73 + NO SPA @0.70 | 100 | -1.00 |
| RBSSPA | 2 | 3 | 21 | 0 | -4.4100 | YES 6 @0.05 + NO 7 @0.99 | 100 | -4.00 |
| RBSSPA | 2 | 4 | 6 | 0 | -11.0100 | YES SPA2 @0.13 + NO SPA3 @0.97 | 100 | -10.00 |
| RBSSPA | 2 | 5 | 15 | 0 | -31.1800 | NO RBS @0.58 + NO SPA @0.70 | 100 | -28.00 |
| OLUSG | 2 | 1 | 1 | 0 | -5.9604 | YES OL @0.17 + YES TIE @0.23 + YES USG @0.62 | 11.11 | -2.00 |
| OLUSG | 2 | 2 | 1 | 0 | -301.0000 | NO OL @0.84 + NO TIE @0.78 + NO USG @0.39 | 0.01 | -1.00 |
| OLUSG | 2 | 3 | 10 | 0 | -24.7200 | YES 4 @0.40 + NO 5 @0.82 | 100 | -13.00 |
| OLUSG | 2 | 4 | 6 | 0 | -5.4700 | YES OL2 @0.06 + NO OL3 @0.99 | 100 | -5.00 |
| OLUSG | 2 | 5 | 15 | 0 | -19.9090 | NO USG @0.39 + NO TIE @0.78 | 31.97 | -17.00 |
| LEVLSK | 2 | 1 | 1 | 0 | -5.0400 | YES LEV @0.57 + YES TIE @0.30 + YES LSK @0.14 | 100 | -1.00 |
| LEVLSK | 2 | 2 | 1 | 0 | -5.9800 | NO LEV @0.44 + NO TIE @0.71 + NO LSK @0.87 | 100 | -2.00 |
| LEVLSK | 2 | 3 | 10 | 0 | -7.9600 | YES 6 @0.11 + NO 7 @0.96 | 100 | -7.00 |
| LEVLSK | 2 | 4 | 7 | 0 | -8.7700 | YES LEV3 @0.10 + NO LEV4 @0.98 | 100 | -8.00 |
| LEVLSK | 2 | 5 | 14 | 0 | -18.1800 | NO LEV @0.44 + NO TIE @0.71 | 100 | -15.00 |

Total trade checks: 220; net > 0: 0.

## (c) Net > 0 trades

None in pass 1 and none in pass 2, so there is nothing to test for persistence. Not one trade reached even a zero pre-fee edge: every identity was priced at least 1 cent per contract against the taker on both reads.

## Arithmetic for the best trade per game, pass and family

Per leg: side, rung, ask price p, displayed size. gross = (payoff - sum p) * q; fee = ceil_to_cent(0.07*q*p*(1-p)).

### RBSSPA pass 1

- F1 3-way YES basket (payoff 1): YES RBS p=0.43 size=40935.37; YES TIE p=0.28 size=28439.78; YES SPA p=0.31 size=40757.87. q=100. sum p=1.02; gross=(1-1.02)*100=-2.00; fees: ceil(0.07*100*0.43*0.57=1.7157)=1.72 + ceil(0.07*100*0.28*0.72=1.4112)=1.42 + ceil(0.07*100*0.31*0.69=1.4973)=1.50; net=-2.00-(1.72+1.42+1.50)=-6.64 -> -6.6400 c/contract.
- F2 3-way NO basket (payoff 2): NO RBS p=0.58 size=26750.54; NO TIE p=0.73 size=18512.42; NO SPA p=0.70 size=24759.65. q=100. sum p=2.01; gross=(2-2.01)*100=-1.00; fees: ceil(0.07*100*0.58*0.42=1.7052)=1.71 + ceil(0.07*100*0.73*0.27=1.3797)=1.38 + ceil(0.07*100*0.70*0.30=1.47)=1.47; net=-1.00-(1.71+1.38+1.47)=-5.56 -> -5.5600 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 6 p=0.05 size=11474.60; NO 7 p=0.99 size=9459.17. q=100. sum p=1.04; gross=(1-1.04)*100=-4.00; fees: ceil(0.07*100*0.05*0.95=0.3325)=0.34 + ceil(0.07*100*0.99*0.01=0.0693)=0.07; net=-4.00-(0.34+0.07)=-4.41 -> -4.4100 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES SPA2 p=0.13 size=5510.77; NO SPA3 p=0.97 size=5759.90. q=100. sum p=1.10; gross=(1-1.10)*100=-10.00; fees: ceil(0.07*100*0.13*0.87=0.7917)=0.80 + ceil(0.07*100*0.97*0.03=0.2037)=0.21; net=-10.00-(0.80+0.21)=-11.01 -> -11.0100 c/contract.
- F5 Disjoint pairs, NO + NO: NO RBS p=0.58 size=26750.54; NO SPA p=0.70 size=24759.65. q=100. sum p=1.28; gross=(1-1.28)*100=-28.00; fees: ceil(0.07*100*0.58*0.42=1.7052)=1.71 + ceil(0.07*100*0.70*0.30=1.47)=1.47; net=-28.00-(1.71+1.47)=-31.18 -> -31.1800 c/contract.

### OLUSG pass 1

- F1 3-way YES basket (payoff 1): YES OL p=0.17 size=47260.08; YES TIE p=0.23 size=27496.69; YES USG p=0.61 size=2034.10. q=100. sum p=1.01; gross=(1-1.01)*100=-1.00; fees: ceil(0.07*100*0.17*0.83=0.9877)=0.99 + ceil(0.07*100*0.23*0.77=1.2397)=1.24 + ceil(0.07*100*0.61*0.39=1.6653)=1.67; net=-1.00-(0.99+1.24+1.67)=-4.90 -> -4.9000 c/contract.
- F2 3-way NO basket (payoff 2): NO OL p=0.84 size=30440.58; NO TIE p=0.78 size=3832.11; NO USG p=0.40 size=23678.94. q=100. sum p=2.02; gross=(2-2.02)*100=-2.00; fees: ceil(0.07*100*0.84*0.16=0.9408)=0.95 + ceil(0.07*100*0.78*0.22=1.2012)=1.21 + ceil(0.07*100*0.40*0.60=1.68)=1.68; net=-2.00-(0.95+1.21+1.68)=-5.84 -> -5.8400 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 2 p=0.91 size=38.00; NO 3 p=0.34 size=10984.50. q=38.00. sum p=1.25; gross=(1-1.25)*38.00=-9.5000; fees: ceil(0.07*38.00*0.91*0.09=0.217854)=0.22 + ceil(0.07*38.00*0.34*0.66=0.596904)=0.60; net=-9.5000-(0.22+0.60)=-10.3200 -> -27.1579 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES OL2 p=0.06 size=12590.83; NO OL3 p=0.99 size=202.91. q=100. sum p=1.05; gross=(1-1.05)*100=-5.00; fees: ceil(0.07*100*0.06*0.94=0.3948)=0.40 + ceil(0.07*100*0.99*0.01=0.0693)=0.07; net=-5.00-(0.40+0.07)=-5.47 -> -5.4700 c/contract.
- F5 Disjoint pairs, NO + NO: NO USG p=0.40 size=23678.94; NO TIE p=0.78 size=3832.11. q=100. sum p=1.18; gross=(1-1.18)*100=-18.00; fees: ceil(0.07*100*0.40*0.60=1.68)=1.68 + ceil(0.07*100*0.78*0.22=1.2012)=1.21; net=-18.00-(1.68+1.21)=-20.89 -> -20.8900 c/contract.

### LEVLSK pass 1

- F1 3-way YES basket (payoff 1): YES LEV p=0.57 size=25918.09; YES TIE p=0.30 size=16674.55; YES LSK p=0.14 size=26558.45. q=100. sum p=1.01; gross=(1-1.01)*100=-1.00; fees: ceil(0.07*100*0.57*0.43=1.7157)=1.72 + ceil(0.07*100*0.30*0.70=1.47)=1.47 + ceil(0.07*100*0.14*0.86=0.8428)=0.85; net=-1.00-(1.72+1.47+0.85)=-5.04 -> -5.0400 c/contract.
- F2 3-way NO basket (payoff 2): NO LEV p=0.44 size=21626.27; NO TIE p=0.71 size=20715.48; NO LSK p=0.87 size=23368.15. q=100. sum p=2.02; gross=(2-2.02)*100=-2.00; fees: ceil(0.07*100*0.44*0.56=1.7248)=1.73 + ceil(0.07*100*0.71*0.29=1.4413)=1.45 + ceil(0.07*100*0.87*0.13=0.7917)=0.80; net=-2.00-(1.73+1.45+0.80)=-5.98 -> -5.9800 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 6 p=0.11 size=12831.66; NO 7 p=0.96 size=199.00. q=100. sum p=1.07; gross=(1-1.07)*100=-7.00; fees: ceil(0.07*100*0.11*0.89=0.6853)=0.69 + ceil(0.07*100*0.96*0.04=0.2688)=0.27; net=-7.00-(0.69+0.27)=-7.96 -> -7.9600 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES LEV3 p=0.09 size=9235.73; NO LEV4 p=0.98 size=2665.00. q=100. sum p=1.07; gross=(1-1.07)*100=-7.00; fees: ceil(0.07*100*0.09*0.91=0.5733)=0.58 + ceil(0.07*100*0.98*0.02=0.1372)=0.14; net=-7.00-(0.58+0.14)=-7.72 -> -7.7200 c/contract.
- F5 Disjoint pairs, NO + NO: NO LEV p=0.44 size=21626.27; NO TIE p=0.71 size=20715.48. q=100. sum p=1.15; gross=(1-1.15)*100=-15.00; fees: ceil(0.07*100*0.44*0.56=1.7248)=1.73 + ceil(0.07*100*0.71*0.29=1.4413)=1.45; net=-15.00-(1.73+1.45)=-18.18 -> -18.1800 c/contract.

### RBSSPA pass 2

- F1 3-way YES basket (payoff 1): YES RBS p=0.43 size=36108.00; YES TIE p=0.28 size=41382.49; YES SPA p=0.31 size=39775.34. q=100. sum p=1.02; gross=(1-1.02)*100=-2.00; fees: ceil(0.07*100*0.43*0.57=1.7157)=1.72 + ceil(0.07*100*0.28*0.72=1.4112)=1.42 + ceil(0.07*100*0.31*0.69=1.4973)=1.50; net=-2.00-(1.72+1.42+1.50)=-6.64 -> -6.6400 c/contract.
- F2 3-way NO basket (payoff 2): NO RBS p=0.58 size=34999.86; NO TIE p=0.73 size=38513.27; NO SPA p=0.70 size=147.01. q=100. sum p=2.01; gross=(2-2.01)*100=-1.00; fees: ceil(0.07*100*0.58*0.42=1.7052)=1.71 + ceil(0.07*100*0.73*0.27=1.3797)=1.38 + ceil(0.07*100*0.70*0.30=1.47)=1.47; net=-1.00-(1.71+1.38+1.47)=-5.56 -> -5.5600 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 6 p=0.05 size=9672.06; NO 7 p=0.99 size=9459.17. q=100. sum p=1.04; gross=(1-1.04)*100=-4.00; fees: ceil(0.07*100*0.05*0.95=0.3325)=0.34 + ceil(0.07*100*0.99*0.01=0.0693)=0.07; net=-4.00-(0.34+0.07)=-4.41 -> -4.4100 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES SPA2 p=0.13 size=5510.77; NO SPA3 p=0.97 size=5759.90. q=100. sum p=1.10; gross=(1-1.10)*100=-10.00; fees: ceil(0.07*100*0.13*0.87=0.7917)=0.80 + ceil(0.07*100*0.97*0.03=0.2037)=0.21; net=-10.00-(0.80+0.21)=-11.01 -> -11.0100 c/contract.
- F5 Disjoint pairs, NO + NO: NO RBS p=0.58 size=34999.86; NO SPA p=0.70 size=147.01. q=100. sum p=1.28; gross=(1-1.28)*100=-28.00; fees: ceil(0.07*100*0.58*0.42=1.7052)=1.71 + ceil(0.07*100*0.70*0.30=1.47)=1.47; net=-28.00-(1.71+1.47)=-31.18 -> -31.1800 c/contract.

### OLUSG pass 2

- F1 3-way YES basket (payoff 1): YES OL p=0.17 size=53548.04; YES TIE p=0.23 size=24871.35; YES USG p=0.62 size=11.11. q=11.11. sum p=1.02; gross=(1-1.02)*11.11=-0.2222; fees: ceil(0.07*11.11*0.17*0.83=0.10973347)=0.11 + ceil(0.07*11.11*0.23*0.77=0.13773067)=0.14 + ceil(0.07*11.11*0.62*0.38=0.18322612)=0.19; net=-0.2222-(0.11+0.14+0.19)=-0.6622 -> -5.9604 c/contract.
- F2 3-way NO basket (payoff 2): NO OL p=0.84 size=0.01; NO TIE p=0.78 size=88.11; NO USG p=0.39 size=31.97. q=0.01. sum p=2.01; gross=(2-2.01)*0.01=-0.0001; fees: ceil(0.07*0.01*0.84*0.16=0.00009408)=0.01 + ceil(0.07*0.01*0.78*0.22=0.00012012)=0.01 + ceil(0.07*0.01*0.39*0.61=0.00016653)=0.01; net=-0.0001-(0.01+0.01+0.01)=-0.0301 -> -301.0000 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 4 p=0.40 size=137.10; NO 5 p=0.82 size=11021.09. q=100. sum p=1.22; gross=(1-1.22)*100=-22.00; fees: ceil(0.07*100*0.40*0.60=1.68)=1.68 + ceil(0.07*100*0.82*0.18=1.0332)=1.04; net=-22.00-(1.68+1.04)=-24.72 -> -24.7200 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES OL2 p=0.06 size=12590.83; NO OL3 p=0.99 size=202.91. q=100. sum p=1.05; gross=(1-1.05)*100=-5.00; fees: ceil(0.07*100*0.06*0.94=0.3948)=0.40 + ceil(0.07*100*0.99*0.01=0.0693)=0.07; net=-5.00-(0.40+0.07)=-5.47 -> -5.4700 c/contract.
- F5 Disjoint pairs, NO + NO: NO USG p=0.39 size=31.97; NO TIE p=0.78 size=88.11. q=31.97. sum p=1.17; gross=(1-1.17)*31.97=-5.4349; fees: ceil(0.07*31.97*0.39*0.61=0.53239641)=0.54 + ceil(0.07*31.97*0.78*0.22=0.38402364)=0.39; net=-5.4349-(0.54+0.39)=-6.3649 -> -19.9090 c/contract.

### LEVLSK pass 2

- F1 3-way YES basket (payoff 1): YES LEV p=0.57 size=22819.40; YES TIE p=0.30 size=16658.67; YES LSK p=0.14 size=26096.86. q=100. sum p=1.01; gross=(1-1.01)*100=-1.00; fees: ceil(0.07*100*0.57*0.43=1.7157)=1.72 + ceil(0.07*100*0.30*0.70=1.47)=1.47 + ceil(0.07*100*0.14*0.86=0.8428)=0.85; net=-1.00-(1.72+1.47+0.85)=-5.04 -> -5.0400 c/contract.
- F2 3-way NO basket (payoff 2): NO LEV p=0.44 size=25512.87; NO TIE p=0.71 size=16068.85; NO LSK p=0.87 size=17071.48. q=100. sum p=2.02; gross=(2-2.02)*100=-2.00; fees: ceil(0.07*100*0.44*0.56=1.7248)=1.73 + ceil(0.07*100*0.71*0.29=1.4413)=1.45 + ceil(0.07*100*0.87*0.13=0.7917)=0.80; net=-2.00-(1.73+1.45+0.80)=-5.98 -> -5.9800 c/contract.
- F3 Totals monotone YES over a + NO over b: YES 6 p=0.11 size=150.00; NO 7 p=0.96 size=199.00. q=100. sum p=1.07; gross=(1-1.07)*100=-7.00; fees: ceil(0.07*100*0.11*0.89=0.6853)=0.69 + ceil(0.07*100*0.96*0.04=0.2688)=0.27; net=-7.00-(0.69+0.27)=-7.96 -> -7.9600 c/contract.
- F4 Spread vs ML / spread ladder (same team): YES LEV3 p=0.10 size=2648.01; NO LEV4 p=0.98 size=1852.00. q=100. sum p=1.08; gross=(1-1.08)*100=-8.00; fees: ceil(0.07*100*0.10*0.90=0.63)=0.63 + ceil(0.07*100*0.98*0.02=0.1372)=0.14; net=-8.00-(0.63+0.14)=-8.77 -> -8.7700 c/contract.
- F5 Disjoint pairs, NO + NO: NO LEV p=0.44 size=25512.87; NO TIE p=0.71 size=16068.85. q=100. sum p=1.15; gross=(1-1.15)*100=-15.00; fees: ceil(0.07*100*0.44*0.56=1.7248)=1.73 + ceil(0.07*100*0.71*0.29=1.4413)=1.45; net=-15.00-(1.73+1.45)=-18.18 -> -18.1800 c/contract.

## Families: what was enumerated

- F1: YES on home, tie, away (game event). F2: NO on all three.
- F3: every pair of open total lines a<b: YES over a + NO over b (RBSSPA 7 lines = 21 pairs; OLUSG 5 open lines = 10; LEVLSK 5 open lines = 10).
- F4: for each team, YES team-wins (game) + NO team-by>k for each spread rung, plus every same-team ladder pair YES by>k_small + NO by>k_big.
- F5: every disjoint pair among {A wins, B wins, tie, A by>k, B by>j}: NO + NO, payoff >= 1 (nested same-team pairs skipped).

## Observations

- Every single-market book was 1 tick wide or 2 ticks wide (OLUSG totals 5.5/4.5 two ticks, LEVLSK spread LEV4/LEV3/LEV2 widened to 2-3 ticks in pass 2). With taker asks on both legs, each identity pays at least one full spread, so the pre-fee edge is negative by construction unless rungs are mispriced by more than a spread. They were not.
- Closest to coherent-arb: the 3-way baskets at -1c pre-fee (RBSSPA NO basket, OLUSG and LEVLSK YES baskets), about -5 to -6c after fees at q=100.
- Many asks show a displayed size of 0.01 (OLUSG spread USG3/USG2, OLUSG totals 6/5/4 in pass 1; OLUSG OL2 and OL bid size 0.01). These are dust quotes; at q=0.01 each leg fee rounds up to 1 cent, so they can never clear fees.
- Between passes (3.5 to 26 s) prices were mostly unchanged; changes were a 1-tick move in OLUSG USG (0.60/0.61 -> 0.61/0.62), OLUSG over 3.5 ask (0.41 -> 0.40), LEVLSK over 4.5 and 3.5 (each down 1 tick), and LEVLSK spread asks widening. Sizes changed on most liquid rungs. The RBSSPA and OLUSG spread books were byte-identical across passes.
