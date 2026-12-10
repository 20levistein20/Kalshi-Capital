# In-game same-game coherence check, agent A (2026-12-10, ~20:29-20:31Z)

Measurement only. No orders and no code changes. Data came from the public Kalshi `get_event_odds` read tool only. Every price and size below is copied exactly as returned. Prices are in dollars and sizes are in contracts.

## Bottom line

- **0 fee-net-positive trades out of 756 checks** (378 in each pass, across 4 games and 5 identity families).
- **0 trades were even gross-positive before fees.** Every candidate had sum of asks > payoff by at least 1 cent per contract. No trade had cost <= payoff.
- Persistence cannot be measured because nothing appeared in pass 1.
- The tightest pre-fee shortfalls were exactly 1 cent per contract:
  - the soccer 3-way NO baskets (2.01 vs payoff 2),
  - the RSOTOR pass-2 YES basket (1.01),
  - the NCAAMB moneyline pair (1.01).
- At q = 100 the fees add 1.43 to 3.58 dollars on top of that shortfall. The best net anywhere was -2.70 c/contract (RSOTOR pass-2 YES basket, q=100).
- Decided rungs excluded: 4 per pass (8 in total).
  - ACMSUN: SPREAD-SUN3 (ask 0.01, no bid) and TOTAL-1 (bid 0.99, no ask).
  - RSOTOR: SPREAD-TOR3 and SPREAD-TOR2 (ask 0.01, no bid).
- LAMPORT SPREAD-LAM27 and SPREAD-PORT26 have a YES ask of 0.06 but no YES bid. Their NO side therefore has no ask. They are not "decided" by the stated rule, so their YES legs were used. Trades that needed their NO leg were skipped (null ask): 14 in F4 and 15 in F5 per pass.

## Method

- For each event: pass 1 fetched every event back to back, then pass 2 fetched them all again immediately in the same order.
- NO ask = 1 - yes_bid. NO ask size = yes_bid_size.
- q = min(displayed ask sizes of the legs, 100). Fractional sizes are kept as displayed.
- gross = (payoff - sum of asks) * q.
- fee per leg = ceil to the cent of (0.07 * q * p * (1-p)).
- net = gross - fees. "Best" means the largest net per contract (net/q*100 cents).
- Families:
  - F1: YES on all moneyline legs (payoff 1).
  - F2: soccer only, NO on all three legs (payoff 2).
  - F3: totals, YES over a + NO over b for every pair a<b (payoff >= 1).
  - F4: YES team-wins (game) + NO team-by->k for each spread rung of the same team, plus same-team spread ladder pairs YES by>k_small + NO by>k_big (payoff >= 1).
  - F5: NO + NO on every disjoint cross-team pair, where a team event is either "wins" or "by > k". Soccer also includes NO Tie + NO each team event (payoff >= 1).
- Spread suffix N means "wins by more than N-0.5". Total suffix N means "over N-0.5".
- Read issues:
  - The NCAAMB spread and total events return 12 rows by default with more_available=true, and the returned cursor was rejected ("invalid, expired"). I re-fetched both with limit=50 (complete: 14 spread rungs and 18 total rungs). Those complete reads are the pass-1 data for those two events. The 12-row page-1 reads at 20:29:36 are kept in the appendix for the record.
  - The pass-2 LEVBES TOTAL fetch hit HTTP 429 once and was retried successfully at 20:30:06.

## Game state (inferred from quotes only)

| game | state | basis |
|---|---|---|
| ACMSUN (Milan v Sunderland) | live, about 30 minutes in; at least 1 goal scored | TOTAL-1 (over 0.5) bid 0.99 with no ask. Over 1.5 at 0.88/0.89 and Milan win at 0.73/0.74 suggest Milan leads 1-0 (inference only). |
| LEVBES (Leverkusen v Besiktas) | live, likely goalless | Over 0.5 at 0.97/0.98 is not decided. All rungs are open. |
| RSOTOR (Real Sociedad v Torreense) | live, no rung decided by goals | Over 0.5 at 0.96/0.98 is not decided. TOR by>1.5 and by>2.5 have ask 0.01 and no bid (excluded). RSO win at 0.87/0.88. |
| LAMPORT (Lamar v Portland, NCAAMB) | markets open, status active, nothing decided | Lamar 0.55/0.56. The score cannot be inferred from quotes. No rung is decided. Expected expiration is 22:00Z. |

None of the games had finished or settled. All markets had status `active`.

## Totals across games

| family | pass 1 checked | pass 1 net>0 | pass 2 checked | pass 2 net>0 | trades with cost <= payoff (both passes) |
|---|---|---|---|---|---|
| F1 YES basket | 4 | 0 | 4 | 0 | 0 |
| F2 NO basket (soccer) | 3 | 0 | 3 | 0 | 0 |
| F3 totals monotone | 210 | 0 | 210 | 0 | 0 |
| F4 spread vs ML / ladder | 68 | 0 | 68 | 0 | 0 |
| F5 disjoint NO+NO | 93 | 0 | 93 | 0 | 0 |
| **all** | **378** | **0** | **378** | **0** | **0** |

## (c) net > 0 trades

None in either pass, so there was nothing to track for persistence. Displayed-price oddities that are **not** tradable at the asks:
- LAMPORT TOTAL-138 (over 137.5) bid 0.93 sits below TOTAL-139 (over 138.5) bid 0.94 in both passes. That is a bid-side monotonicity inversion. However, YES 138 at 0.97 (pass 2: 0.96) + NO 139 at 0.06 = 1.03 (1.02), which is above 1.
- LEVBES pass 2 had LEV win ask size 1.01 and TIE/BES bid sizes 0.01. With sizes like that, the fee floor of 1 cent per leg dominates any q.

## (d) Seconds between pass 1 and pass 2 (event fetched_at)

| event | pass 1 | pass 2 | gap (s) |
|---|---|---|---|
| ACMSUN GAME | 20:29:30.056 | 20:30:02.709 | 32.65 |
| ACMSUN SPREAD | 20:29:30.096 | 20:30:02.679 | 32.58 |
| ACMSUN TOTAL | 20:29:30.091 | 20:30:03.128 | 33.04 |
| LEVBES GAME | 20:29:30.106 | 20:30:02.656 | 32.55 |
| LEVBES SPREAD | 20:29:30.093 | 20:30:02.715 | 32.62 |
| LEVBES TOTAL | 20:29:30.102 | 20:30:06.870 | 36.77 (429 retry) |
| RSOTOR GAME | 20:29:36.066 | 20:30:06.831 | 30.77 |
| RSOTOR SPREAD | 20:29:36.026 | 20:30:06.832 | 30.81 |
| RSOTOR TOTAL | 20:29:36.079 | 20:30:59.625 | 83.55 |
| LAMPORT GAME | 20:29:36.077 | 20:30:59.591 | 83.51 |
| LAMPORT SPREAD | 20:29:57.487 (limit=50) | 20:31:01.726 | 64.24 |
| LAMPORT TOTAL | 20:29:57.476 (limit=50) | 20:31:01.767 | 64.29 |

## (a)+(b) Per game and pass: top of book, family counts, best case with arithmetic

The "tightest pre-fee edge" column gives max(payoff - sum of asks) in cents over all trades in the family. Every value is negative.

#### ACMSUN pass 1 - decided rungs excluded: 2 (SUN3, TOTAL-1)

GAME fetched_at 2026-12-10T20:29:30.056319702Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TIE | 0.18 | 0.19 | 40213.03 | 54381.95 |
| SUN | 0.08 | 0.09 | 44411.52 | 63219.39 |
| ACM | 0.73 | 0.74 | 52310.16 | 58070.86 |

SPREAD fetched_at 2026-12-10T20:29:30.095646858Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| ACM4 | 0.05 | 0.06 | 5751.0 | 46.0 |
| SUN3 | null | 0.01 | 0 | 2133.0 |
| SUN2 | 0.01 | 0.02 | 11518.26 | 11689.51 |
| ACM3 | 0.18 | 0.19 | 13794.52 | 885.2 |
| ACM2 | 0.43 | 0.44 | 11652.8 | 10026.79 |

TOTAL fetched_at 2026-12-10T20:29:30.090651022Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.01 | 0.02 | 8480.0 | 78.0 |
| 6 | 0.05 | 0.06 | 13458.94 | 18840.51 |
| 5 | 0.14 | 0.15 | 15776.7 | 8034.57 |
| 4 | 0.34 | 0.35 | 1996.34 | 22543.75 |
| 3 | 0.62 | 0.63 | 1990.56 | 26052.3 |
| 2 | 0.88 | 0.89 | 2000.01 | 20177.58 |
| 1 | 0.99 | null | 126009.75 | 0 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -2 | -5.01 | GAME-TIE YES @0.19 (size 54381.95) + GAME-SUN YES @0.09 (size 63219.39) + GAME-ACM YES @0.74 (size 58070.86) | 100 |
| 2 NO basket | 1 | 0 | 0 | 0 | -1 | -3.94 | GAME-TIE NO @0.82 (size 40213.03) + GAME-SUN NO @0.92 (size 44411.52) + GAME-ACM NO @0.27 (size 52310.16) | 100 |
| 3 totals monotone | 15 | 0 | 0 | 0 | -5 | -5.47 | TOTAL-6 YES @0.06 (size 18840.51) + TOTAL-7 NO @0.99 (size 8480.0) | 100 |
| 4 spread vs ML / spread ladder | 7 | 0 | 0 | 0 | -8 | -8.65 | GAME-SUN YES @0.09 (size 63219.39) + SPREAD-SUN2 NO @0.99 (size 11518.26) | 100 |
| 5 disjoint NO+NO | 14 | 0 | 0 | 0 | -9 | -11.42 | GAME-TIE NO @0.82 (size 40213.03) + GAME-ACM NO @0.27 (size 52310.16) | 100 |

Best-case arithmetic per family:

- F1: GAME-TIE YES @0.19 (size 54381.95) + GAME-SUN YES @0.09 (size 63219.39) + GAME-ACM YES @0.74 (size 58070.86). cost/contract = 0.19 + 0.09 + 0.74 = 1.02; payoff 1; q = 100; gross = (1 - 1.02) * 100 = -2.0000; fees = ceil_c(0.07*100*0.19*0.81)=1.08 + ceil_c(0.07*100*0.09*0.91)=0.58 + ceil_c(0.07*100*0.74*0.26)=1.35 -> 3.01; net = -5.0100 $ = -5.01 c/contract
- F2: GAME-TIE NO @0.82 (size 40213.03) + GAME-SUN NO @0.92 (size 44411.52) + GAME-ACM NO @0.27 (size 52310.16). cost/contract = 0.82 + 0.92 + 0.27 = 2.01; payoff 2; q = 100; gross = (2 - 2.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.92*0.08)=0.52 + ceil_c(0.07*100*0.27*0.73)=1.38 -> 2.94; net = -3.9400 $ = -3.94 c/contract
- F3: TOTAL-6 YES @0.06 (size 18840.51) + TOTAL-7 NO @0.99 (size 8480.0). cost/contract = 0.06 + 0.99 = 1.05; payoff 1; q = 100; gross = (1 - 1.05) * 100 = -5.0000; fees = ceil_c(0.07*100*0.06*0.94)=0.4 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.47; net = -5.4700 $ = -5.47 c/contract
- F4: GAME-SUN YES @0.09 (size 63219.39) + SPREAD-SUN2 NO @0.99 (size 11518.26). cost/contract = 0.09 + 0.99 = 1.08; payoff 1; q = 100; gross = (1 - 1.08) * 100 = -8.0000; fees = ceil_c(0.07*100*0.09*0.91)=0.58 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.65; net = -8.6500 $ = -8.65 c/contract
- F5: GAME-TIE NO @0.82 (size 40213.03) + GAME-ACM NO @0.27 (size 52310.16). cost/contract = 0.82 + 0.27 = 1.09; payoff 1; q = 100; gross = (1 - 1.09) * 100 = -9.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.27*0.73)=1.38 -> 2.42; net = -11.4200 $ = -11.42 c/contract

(Gross>0 before fees in this pass: 0)

#### ACMSUN pass 2 - decided rungs excluded: 2 (SUN3, TOTAL-1)

GAME fetched_at 2026-12-10T20:30:02.708569711Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TIE | 0.18 | 0.19 | 16302.62 | 60179.17 |
| SUN | 0.08 | 0.09 | 45736.16 | 75648.11 |
| ACM | 0.73 | 0.74 | 54802.75 | 60187.19 |

SPREAD fetched_at 2026-12-10T20:30:02.679031129Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| ACM4 | 0.05 | 0.06 | 6401 | 135 |
| SUN3 | null | 0.01 | 0 | 2133 |
| SUN2 | 0.01 | 0.02 | 11518.26 | 11689.51 |
| ACM3 | 0.18 | 0.19 | 14444.52 | 915.2 |
| ACM2 | 0.43 | 0.44 | 11652.8 | 2531.48 |

TOTAL fetched_at 2026-12-10T20:30:03.127839671Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.01 | 0.02 | 8480 | 274 |
| 6 | 0.05 | 0.06 | 14946.94 | 18703.51 |
| 5 | 0.14 | 0.15 | 17252.71 | 12985.21 |
| 4 | 0.34 | 0.35 | 1996.34 | 22543.75 |
| 3 | 0.61 | 0.62 | 7928.92 | 18423.53 |
| 2 | 0.87 | 0.88 | 18961.46 | 11774.46 |
| 1 | 0.99 | null | 126009.75 | 0 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -2 | -5.01 | GAME-TIE YES @0.19 (size 60179.17) + GAME-SUN YES @0.09 (size 75648.11) + GAME-ACM YES @0.74 (size 60187.19) | 100 |
| 2 NO basket | 1 | 0 | 0 | 0 | -1 | -3.94 | GAME-TIE NO @0.82 (size 16302.62) + GAME-SUN NO @0.92 (size 45736.16) + GAME-ACM NO @0.27 (size 54802.75) | 100 |
| 3 totals monotone | 15 | 0 | 0 | 0 | -5 | -5.47 | TOTAL-6 YES @0.06 (size 18703.51) + TOTAL-7 NO @0.99 (size 8480) | 100 |
| 4 spread vs ML / spread ladder | 7 | 0 | 0 | 0 | -8 | -8.65 | GAME-SUN YES @0.09 (size 75648.11) + SPREAD-SUN2 NO @0.99 (size 11518.26) | 100 |
| 5 disjoint NO+NO | 14 | 0 | 0 | 0 | -9 | -11.42 | GAME-TIE NO @0.82 (size 16302.62) + GAME-ACM NO @0.27 (size 54802.75) | 100 |

Best-case arithmetic per family:

- F1: GAME-TIE YES @0.19 (size 60179.17) + GAME-SUN YES @0.09 (size 75648.11) + GAME-ACM YES @0.74 (size 60187.19). cost/contract = 0.19 + 0.09 + 0.74 = 1.02; payoff 1; q = 100; gross = (1 - 1.02) * 100 = -2.0000; fees = ceil_c(0.07*100*0.19*0.81)=1.08 + ceil_c(0.07*100*0.09*0.91)=0.58 + ceil_c(0.07*100*0.74*0.26)=1.35 -> 3.01; net = -5.0100 $ = -5.01 c/contract
- F2: GAME-TIE NO @0.82 (size 16302.62) + GAME-SUN NO @0.92 (size 45736.16) + GAME-ACM NO @0.27 (size 54802.75). cost/contract = 0.82 + 0.92 + 0.27 = 2.01; payoff 2; q = 100; gross = (2 - 2.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.92*0.08)=0.52 + ceil_c(0.07*100*0.27*0.73)=1.38 -> 2.94; net = -3.9400 $ = -3.94 c/contract
- F3: TOTAL-6 YES @0.06 (size 18703.51) + TOTAL-7 NO @0.99 (size 8480). cost/contract = 0.06 + 0.99 = 1.05; payoff 1; q = 100; gross = (1 - 1.05) * 100 = -5.0000; fees = ceil_c(0.07*100*0.06*0.94)=0.4 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.47; net = -5.4700 $ = -5.47 c/contract
- F4: GAME-SUN YES @0.09 (size 75648.11) + SPREAD-SUN2 NO @0.99 (size 11518.26). cost/contract = 0.09 + 0.99 = 1.08; payoff 1; q = 100; gross = (1 - 1.08) * 100 = -8.0000; fees = ceil_c(0.07*100*0.09*0.91)=0.58 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.65; net = -8.6500 $ = -8.65 c/contract
- F5: GAME-TIE NO @0.82 (size 16302.62) + GAME-ACM NO @0.27 (size 54802.75). cost/contract = 0.82 + 0.27 = 1.09; payoff 1; q = 100; gross = (1 - 1.09) * 100 = -9.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.27*0.73)=1.38 -> 2.42; net = -11.4200 $ = -11.42 c/contract

(Gross>0 before fees in this pass: 0)

#### LEVBES pass 1 - decided rungs excluded: 0 (none)

GAME fetched_at 2026-12-10T20:29:30.106113262Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TIE | 0.18 | 0.19 | 2761.01 | 32494.78 |
| LEV | 0.66 | 0.67 | 48598.79 | 2934.0 |
| BES | 0.15 | 0.16 | 1573.01 | 74902.8 |

SPREAD fetched_at 2026-12-10T20:29:30.092647219Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| LEV4 | 0.11 | 0.12 | 4595.01 | 50.0 |
| LEV3 | 0.24 | 0.25 | 9080.96 | 533.05 |
| LEV2 | 0.44 | 0.45 | 724.98 | 0.01 |
| BES3 | 0.01 | 0.02 | 650.01 | 6446.32 |
| BES2 | 0.05 | 0.06 | 0.01 | 12149.45 |

TOTAL fetched_at 2026-12-10T20:29:30.10235998Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.04 | 0.07 | 1587.92 | 546.0 |
| 6 | 0.12 | 0.14 | 5395.6 | 535.01 |
| 5 | 0.25 | 0.26 | 120.11 | 0.1 |
| 4 | 0.44 | 0.45 | 5677.72 | 555.1 |
| 3 | 0.67 | 0.69 | 114.01 | 500.01 |
| 2 | 0.86 | 0.87 | 332.01 | 501.01 |
| 1 | 0.97 | 0.98 | 15.01 | 106.0 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -2 | -5.58 | GAME-TIE YES @0.19 (size 32494.78) + GAME-LEV YES @0.67 (size 2934.0) + GAME-BES YES @0.16 (size 74902.8) | 100 |
| 2 NO basket | 1 | 0 | 0 | 0 | -1 | -4.52 | GAME-TIE NO @0.82 (size 2761.01) + GAME-LEV NO @0.34 (size 48598.79) + GAME-BES NO @0.85 (size 1573.01) | 100 |
| 3 totals monotone | 21 | 0 | 0 | 0 | -10 | -11.12 | TOTAL-6 YES @0.14 (size 535.01) + TOTAL-7 NO @0.96 (size 1587.92) | 100 |
| 4 spread vs ML / spread ladder | 9 | 0 | 0 | 0 | -5 | -5.47 | SPREAD-BES2 YES @0.06 (size 12149.45) + SPREAD-BES3 NO @0.99 (size 650.01) | 100 |
| 5 disjoint NO+NO | 19 | 0 | 0 | 0 | -16 | -18.62 | GAME-TIE NO @0.82 (size 2761.01) + GAME-LEV NO @0.34 (size 48598.79) | 100 |

Best-case arithmetic per family:

- F1: GAME-TIE YES @0.19 (size 32494.78) + GAME-LEV YES @0.67 (size 2934.0) + GAME-BES YES @0.16 (size 74902.8). cost/contract = 0.19 + 0.67 + 0.16 = 1.02; payoff 1; q = 100; gross = (1 - 1.02) * 100 = -2.0000; fees = ceil_c(0.07*100*0.19*0.81)=1.08 + ceil_c(0.07*100*0.67*0.33)=1.55 + ceil_c(0.07*100*0.16*0.84)=0.95 -> 3.58; net = -5.5800 $ = -5.58 c/contract
- F2: GAME-TIE NO @0.82 (size 2761.01) + GAME-LEV NO @0.34 (size 48598.79) + GAME-BES NO @0.85 (size 1573.01). cost/contract = 0.82 + 0.34 + 0.85 = 2.01; payoff 2; q = 100; gross = (2 - 2.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.34*0.66)=1.58 + ceil_c(0.07*100*0.85*0.15)=0.9 -> 3.52; net = -4.5200 $ = -4.52 c/contract
- F3: TOTAL-6 YES @0.14 (size 535.01) + TOTAL-7 NO @0.96 (size 1587.92). cost/contract = 0.14 + 0.96 = 1.10; payoff 1; q = 100; gross = (1 - 1.10) * 100 = -10.0000; fees = ceil_c(0.07*100*0.14*0.86)=0.85 + ceil_c(0.07*100*0.96*0.04)=0.27 -> 1.12; net = -11.1200 $ = -11.12 c/contract
- F4: SPREAD-BES2 YES @0.06 (size 12149.45) + SPREAD-BES3 NO @0.99 (size 650.01). cost/contract = 0.06 + 0.99 = 1.05; payoff 1; q = 100; gross = (1 - 1.05) * 100 = -5.0000; fees = ceil_c(0.07*100*0.06*0.94)=0.4 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.47; net = -5.4700 $ = -5.47 c/contract
- F5: GAME-TIE NO @0.82 (size 2761.01) + GAME-LEV NO @0.34 (size 48598.79). cost/contract = 0.82 + 0.34 = 1.16; payoff 1; q = 100; gross = (1 - 1.16) * 100 = -16.0000; fees = ceil_c(0.07*100*0.82*0.18)=1.04 + ceil_c(0.07*100*0.34*0.66)=1.58 -> 2.62; net = -18.6200 $ = -18.62 c/contract

(Gross>0 before fees in this pass: 0)

#### LEVBES pass 2 - decided rungs excluded: 0 (none)

GAME fetched_at 2026-12-10T20:30:02.655649892Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TIE | 0.18 | 0.19 | 0.01 | 30613.52 |
| LEV | 0.67 | 0.68 | 2625.49 | 1.01 |
| BES | 0.14 | 0.15 | 0.01 | 46268.95 |

SPREAD fetched_at 2026-12-10T20:30:02.715019447Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| LEV4 | 0.11 | 0.14 | 4595.01 | 0.01 |
| LEV3 | 0.24 | 0.26 | 6599.96 | 0.01 |
| LEV2 | 0.45 | 0.47 | 71.01 | 0.01 |
| BES3 | 0.01 | 0.02 | 150.01 | 6446.32 |
| BES2 | 0.05 | 0.06 | 0.01 | 10554.45 |

TOTAL fetched_at 2026-12-10T20:30:06.869814988Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.04 | 0.07 | 1299.92 | 23 |
| 6 | 0.12 | 0.14 | 4759.34 | 0.01 |
| 5 | 0.24 | 0.25 | 6393.72 | 0.1 |
| 4 | 0.44 | 0.45 | 5688.52 | 0.1 |
| 3 | 0.66 | 0.68 | 5447.61 | 0.01 |
| 2 | 0.86 | 0.88 | 4820.42 | 0.01 |
| 1 | 0.97 | 0.98 | 15.01 | 129 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -2 | -6.95 | GAME-TIE YES @0.19 (size 30613.52) + GAME-LEV YES @0.68 (size 1.01) + GAME-BES YES @0.15 (size 46268.95) | 1.01 |
| 2 NO basket | 1 | 0 | 0 | 0 | -1 | -301.00 | GAME-TIE NO @0.82 (size 0.01) + GAME-LEV NO @0.33 (size 2625.49) + GAME-BES NO @0.86 (size 0.01) | 0.01 |
| 3 totals monotone | 21 | 0 | 0 | 0 | -10 | -12.99 | TOTAL-1 YES @0.98 (size 129) + TOTAL-2 NO @0.14 (size 4820.42) | 100 |
| 4 spread vs ML / spread ladder | 9 | 0 | 0 | 0 | -5 | -5.47 | SPREAD-BES2 YES @0.06 (size 10554.45) + SPREAD-BES3 NO @0.99 (size 150.01) | 100 |
| 5 disjoint NO+NO | 19 | 0 | 0 | 0 | -15 | -33.62 | GAME-LEV NO @0.33 (size 2625.49) + SPREAD-BES3 NO @0.99 (size 150.01) | 100 |

Best-case arithmetic per family:

- F1: GAME-TIE YES @0.19 (size 30613.52) + GAME-LEV YES @0.68 (size 1.01) + GAME-BES YES @0.15 (size 46268.95). cost/contract = 0.19 + 0.68 + 0.15 = 1.02; payoff 1; q = 1.01; gross = (1 - 1.02) * 1.01 = -0.0202; fees = ceil_c(0.07*1.01*0.19*0.81)=0.02 + ceil_c(0.07*1.01*0.68*0.32)=0.02 + ceil_c(0.07*1.01*0.15*0.85)=0.01 -> 0.05; net = -0.0702 $ = -6.95 c/contract
- F2: GAME-TIE NO @0.82 (size 0.01) + GAME-LEV NO @0.33 (size 2625.49) + GAME-BES NO @0.86 (size 0.01). cost/contract = 0.82 + 0.33 + 0.86 = 2.01; payoff 2; q = 0.01; gross = (2 - 2.01) * 0.01 = -0.0001; fees = ceil_c(0.07*0.01*0.82*0.18)=0.01 + ceil_c(0.07*0.01*0.33*0.67)=0.01 + ceil_c(0.07*0.01*0.86*0.14)=0.01 -> 0.03; net = -0.0301 $ = -301.00 c/contract
- F3: TOTAL-1 YES @0.98 (size 129) + TOTAL-2 NO @0.14 (size 4820.42). cost/contract = 0.98 + 0.14 = 1.12; payoff 1; q = 100; gross = (1 - 1.12) * 100 = -12.0000; fees = ceil_c(0.07*100*0.98*0.02)=0.14 + ceil_c(0.07*100*0.14*0.86)=0.85 -> 0.99; net = -12.9900 $ = -12.99 c/contract
- F4: SPREAD-BES2 YES @0.06 (size 10554.45) + SPREAD-BES3 NO @0.99 (size 150.01). cost/contract = 0.06 + 0.99 = 1.05; payoff 1; q = 100; gross = (1 - 1.05) * 100 = -5.0000; fees = ceil_c(0.07*100*0.06*0.94)=0.4 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 0.47; net = -5.4700 $ = -5.47 c/contract
- F5: GAME-LEV NO @0.33 (size 2625.49) + SPREAD-BES3 NO @0.99 (size 150.01). cost/contract = 0.33 + 0.99 = 1.32; payoff 1; q = 100; gross = (1 - 1.32) * 100 = -32.0000; fees = ceil_c(0.07*100*0.33*0.67)=1.55 + ceil_c(0.07*100*0.99*0.01)=0.07 -> 1.62; net = -33.6200 $ = -33.62 c/contract

(Gross>0 before fees in this pass: 0)

#### RSOTOR pass 1 - decided rungs excluded: 2 (TOR3, TOR2)

GAME fetched_at 2026-12-10T20:29:36.065980903Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TOR | 0.03 | 0.04 | 422.01 | 33809.1 |
| TIE | 0.09 | 0.1 | 1.01 | 8893.02 |
| RSO | 0.87 | 0.88 | 10168.93 | 226.28 |

SPREAD fetched_at 2026-12-10T20:29:36.025704837Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| RSO5 | 0.09 | 0.11 | 121.0 | 8.0 |
| RSO4 | 0.2 | 0.21 | 639.11 | 0.01 |
| TOR3 | null | 0.01 | 0 | 1270.0 |
| TOR2 | null | 0.01 | 0 | 1361.0 |
| RSO3 | 0.4 | 0.41 | 5132.38 | 0.01 |
| RSO2 | 0.66 | 0.67 | 11.01 | 1.01 |

TOTAL fetched_at 2026-12-10T20:29:36.079368849Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.02 | 0.04 | 542.0 | 4.0 |
| 6 | 0.07 | 0.1 | 4224.13 | 0.01 |
| 5 | 0.17 | 0.18 | 4071.32 | 0.1 |
| 4 | 0.35 | 0.36 | 14.11 | 0.11 |
| 3 | 0.59 | 0.61 | 0.3 | 0.01 |
| 2 | 0.82 | 0.84 | 1.01 | 40.01 |
| 1 | 0.96 | 0.98 | 3996.98 | 94.01 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -2 | -3.64 | GAME-TOR YES @0.04 (size 33809.1) + GAME-TIE YES @0.1 (size 8893.02) + GAME-RSO YES @0.88 (size 226.28) | 100 |
| 2 NO basket | 1 | 0 | 0 | 0 | -1 | -3.97 | GAME-TOR NO @0.97 (size 422.01) + GAME-TIE NO @0.91 (size 1.01) + GAME-RSO NO @0.13 (size 10168.93) | 1.01 |
| 3 totals monotone | 21 | 0 | 0 | 0 | -8 | -18.97 | TOTAL-1 YES @0.98 (size 94.01) + TOTAL-2 NO @0.18 (size 1.01) | 1.01 |
| 4 spread vs ML / spread ladder | 10 | 0 | 0 | 0 | -12 | -24.45 | GAME-RSO YES @0.88 (size 226.28) + SPREAD-RSO2 NO @0.34 (size 11.01) | 11.01 |
| 5 disjoint NO+NO | 11 | 0 | 0 | 0 | -4 | -5.98 | GAME-TIE NO @0.91 (size 1.01) + GAME-RSO NO @0.13 (size 10168.93) | 1.01 |

Best-case arithmetic per family:

- F1: GAME-TOR YES @0.04 (size 33809.1) + GAME-TIE YES @0.1 (size 8893.02) + GAME-RSO YES @0.88 (size 226.28). cost/contract = 0.04 + 0.1 + 0.88 = 1.02; payoff 1; q = 100; gross = (1 - 1.02) * 100 = -2.0000; fees = ceil_c(0.07*100*0.04*0.96)=0.27 + ceil_c(0.07*100*0.1*0.9)=0.63 + ceil_c(0.07*100*0.88*0.12)=0.74 -> 1.64; net = -3.6400 $ = -3.64 c/contract
- F2: GAME-TOR NO @0.97 (size 422.01) + GAME-TIE NO @0.91 (size 1.01) + GAME-RSO NO @0.13 (size 10168.93). cost/contract = 0.97 + 0.91 + 0.13 = 2.01; payoff 2; q = 1.01; gross = (2 - 2.01) * 1.01 = -0.0101; fees = ceil_c(0.07*1.01*0.97*0.03)=0.01 + ceil_c(0.07*1.01*0.91*0.09)=0.01 + ceil_c(0.07*1.01*0.13*0.87)=0.01 -> 0.03; net = -0.0401 $ = -3.97 c/contract
- F3: TOTAL-1 YES @0.98 (size 94.01) + TOTAL-2 NO @0.18 (size 1.01). cost/contract = 0.98 + 0.18 = 1.16; payoff 1; q = 1.01; gross = (1 - 1.16) * 1.01 = -0.1616; fees = ceil_c(0.07*1.01*0.98*0.02)=0.01 + ceil_c(0.07*1.01*0.18*0.82)=0.02 -> 0.03; net = -0.1916 $ = -18.97 c/contract
- F4: GAME-RSO YES @0.88 (size 226.28) + SPREAD-RSO2 NO @0.34 (size 11.01). cost/contract = 0.88 + 0.34 = 1.22; payoff 1; q = 11.01; gross = (1 - 1.22) * 11.01 = -2.4222; fees = ceil_c(0.07*11.01*0.88*0.12)=0.09 + ceil_c(0.07*11.01*0.34*0.66)=0.18 -> 0.27; net = -2.6922 $ = -24.45 c/contract
- F5: GAME-TIE NO @0.91 (size 1.01) + GAME-RSO NO @0.13 (size 10168.93). cost/contract = 0.91 + 0.13 = 1.04; payoff 1; q = 1.01; gross = (1 - 1.04) * 1.01 = -0.0404; fees = ceil_c(0.07*1.01*0.91*0.09)=0.01 + ceil_c(0.07*1.01*0.13*0.87)=0.01 -> 0.02; net = -0.0604 $ = -5.98 c/contract

(Gross>0 before fees in this pass: 0)

#### RSOTOR pass 2 - decided rungs excluded: 2 (TOR3, TOR2)

GAME fetched_at 2026-12-10T20:30:06.830557485Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| TOR | 0.03 | 0.04 | 10900.01 | 23499.55 |
| TIE | 0.09 | 0.1 | 12691.44 | 118.79 |
| RSO | 0.86 | 0.87 | 10722.04 | 16755.02 |

SPREAD fetched_at 2026-12-10T20:30:06.831966289Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| RSO5 | 0.08 | 0.12 | 1632 | 49 |
| RSO4 | 0.2 | 0.21 | 139.11 | 0.01 |
| TOR3 | null | 0.01 | 0 | 135 |
| TOR2 | null | 0.01 | 0 | 120 |
| RSO3 | 0.39 | 0.41 | 5001.89 | 4014.08 |
| RSO2 | 0.65 | 0.66 | 0.01 | 4011.08 |

TOTAL fetched_at 2026-12-10T20:30:59.624726355Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 7 | 0.02 | 0.04 | 142 | 14 |
| 6 | 0.07 | 0.08 | 114.68 | 0.01 |
| 5 | 0.16 | 0.17 | 72.12 | 0.1 |
| 4 | 0.33 | 0.34 | 0.21 | 0.1 |
| 3 | 0.57 | 0.59 | 1.01 | 1.01 |
| 2 | 0.81 | 0.82 | 0.01 | 0.01 |
| 1 | 0.96 | 0.98 | 117.11 | 53.01 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -1 | -2.70 | GAME-TOR YES @0.04 (size 23499.55) + GAME-TIE YES @0.1 (size 118.79) + GAME-RSO YES @0.87 (size 16755.02) | 100 |
| 2 NO basket | 1 | 0 | 0 | 0 | -2 | -3.64 | GAME-TOR NO @0.97 (size 10900.01) + GAME-TIE NO @0.91 (size 12691.44) + GAME-RSO NO @0.14 (size 10722.04) | 100 |
| 3 totals monotone | 21 | 0 | 0 | 0 | -6 | -30.00 | TOTAL-5 YES @0.17 (size 0.1) + TOTAL-6 NO @0.93 (size 114.68) | 0.1 |
| 4 spread vs ML / spread ladder | 10 | 0 | 0 | 0 | -13 | -23.82 | SPREAD-RSO3 YES @0.41 (size 4014.08) + SPREAD-RSO4 NO @0.8 (size 139.11) | 100 |
| 5 disjoint NO+NO | 11 | 0 | 0 | 0 | -5 | -6.43 | GAME-TIE NO @0.91 (size 12691.44) + GAME-RSO NO @0.14 (size 10722.04) | 100 |

Best-case arithmetic per family:

- F1: GAME-TOR YES @0.04 (size 23499.55) + GAME-TIE YES @0.1 (size 118.79) + GAME-RSO YES @0.87 (size 16755.02). cost/contract = 0.04 + 0.1 + 0.87 = 1.01; payoff 1; q = 100; gross = (1 - 1.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.04*0.96)=0.27 + ceil_c(0.07*100*0.1*0.9)=0.63 + ceil_c(0.07*100*0.87*0.13)=0.8 -> 1.70; net = -2.7000 $ = -2.70 c/contract
- F2: GAME-TOR NO @0.97 (size 10900.01) + GAME-TIE NO @0.91 (size 12691.44) + GAME-RSO NO @0.14 (size 10722.04). cost/contract = 0.97 + 0.91 + 0.14 = 2.02; payoff 2; q = 100; gross = (2 - 2.02) * 100 = -2.0000; fees = ceil_c(0.07*100*0.97*0.03)=0.21 + ceil_c(0.07*100*0.91*0.09)=0.58 + ceil_c(0.07*100*0.14*0.86)=0.85 -> 1.64; net = -3.6400 $ = -3.64 c/contract
- F3: TOTAL-5 YES @0.17 (size 0.1) + TOTAL-6 NO @0.93 (size 114.68). cost/contract = 0.17 + 0.93 = 1.10; payoff 1; q = 0.1; gross = (1 - 1.10) * 0.1 = -0.0100; fees = ceil_c(0.07*0.1*0.17*0.83)=0.01 + ceil_c(0.07*0.1*0.93*0.07)=0.01 -> 0.02; net = -0.0300 $ = -30.00 c/contract
- F4: SPREAD-RSO3 YES @0.41 (size 4014.08) + SPREAD-RSO4 NO @0.8 (size 139.11). cost/contract = 0.41 + 0.8 = 1.21; payoff 1; q = 100; gross = (1 - 1.21) * 100 = -21.0000; fees = ceil_c(0.07*100*0.41*0.59)=1.7 + ceil_c(0.07*100*0.8*0.2)=1.12 -> 2.82; net = -23.8200 $ = -23.82 c/contract
- F5: GAME-TIE NO @0.91 (size 12691.44) + GAME-RSO NO @0.14 (size 10722.04). cost/contract = 0.91 + 0.14 = 1.05; payoff 1; q = 100; gross = (1 - 1.05) * 100 = -5.0000; fees = ceil_c(0.07*100*0.91*0.09)=0.58 + ceil_c(0.07*100*0.14*0.86)=0.85 -> 1.43; net = -6.4300 $ = -6.43 c/contract

(Gross>0 before fees in this pass: 0)

#### LAMPORT pass 1 - decided rungs excluded: 0 (none)

GAME fetched_at 2026-12-10T20:29:36.076631811Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| PORT | 0.44 | 0.45 | 3298.92 | 53677.43 |
| LAM | 0.55 | 0.56 | 11230.27 | 1129.33 |

SPREAD fetched_at 2026-12-10T20:29:57.486676872Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| LAM27 | null | 0.06 | 0 | 46 |
| PORT26 | null | 0.06 | 0 | 27 |
| PORT24 | 0.01 | 0.03 | 1 | 20 |
| PORT6 | 0.27 | 0.28 | 567.51 | 8398.61 |
| PORT21 | 0.03 | 0.04 | 6 | 24 |
| PORT2 | 0.41 | 0.42 | 9172.11 | 1312 |
| PORT16 | 0.06 | 0.1 | 6 | 12 |
| PORT11 | 0.14 | 0.15 | 657.22 | 1507 |
| LAM9 | 0.27 | 0.28 | 1012 | 2751 |
| LAM5 | 0.39 | 0.4 | 9088.42 | 1169.71 |
| LAM24 | 0.03 | 0.05 | 1 | 20 |
| LAM2 | 0.53 | 0.54 | 5278.88 | 15005.34 |
| LAM19 | 0.05 | 0.09 | 217 | 10.56 |
| LAM14 | 0.17 | 0.18 | 508 | 3679.74 |

TOTAL fetched_at 2026-12-10T20:29:57.476136568Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 188 | 0.05 | 0.11 | 239 | 20 |
| 138 | 0.93 | 0.97 | 29 | 2084.81 |
| 184 | 0.11 | 0.13 | 30 | 40 |
| 183 | 0.12 | 0.13 | 179 | 1444 |
| 182 | 0.12 | 0.17 | 732 | 81 |
| 181 | 0.14 | 0.15 | 126 | 11 |
| 176 | 0.24 | 0.25 | 1376 | 802 |
| 172 | 0.3 | 0.31 | 6771.55 | 1719.52 |
| 168 | 0.4 | 0.41 | 4344.35 | 3618 |
| 165 | 0.47 | 0.48 | 6703 | 6617.85 |
| 162 | 0.56 | 0.57 | 520 | 10377.92 |
| 160 | 0.57 | 0.58 | 5835.28 | 1072.2 |
| 158 | 0.63 | 0.64 | 6815.98 | 3620 |
| 155 | 0.71 | 0.72 | 520 | 14050.8 |
| 152 | 0.74 | 0.75 | 4899 | 972.23 |
| 148 | 0.84 | 0.85 | 1339 | 522 |
| 144 | 0.87 | 0.9 | 37 | 693 |
| 139 | 0.94 | 0.95 | 545 | 1247 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -1 | -4.47 | GAME-PORT YES @0.45 (size 53677.43) + GAME-LAM YES @0.56 (size 1129.33) | 100 |
| 2 NO basket | n/a (2-way) | | | | | | | |
| 3 totals monotone | 153 | 0 | 0 | 0 | -2 | -3.50 | TOTAL-183 YES @0.13 (size 1444) + TOTAL-184 NO @0.89 (size 30) | 30 |
| 4 spread vs ML / spread ladder | 42 | 14 | 0 | 0 | -3 | -5.00 | SPREAD-PORT21 YES @0.04 (size 24) + SPREAD-PORT24 NO @0.99 (size 1) | 1 |
| 5 disjoint NO+NO | 49 | 15 | 0 | 0 | -1 | -4.47 | GAME-LAM NO @0.45 (size 11230.27) + GAME-PORT NO @0.56 (size 3298.92) | 100 |

Best-case arithmetic per family:

- F1: GAME-PORT YES @0.45 (size 53677.43) + GAME-LAM YES @0.56 (size 1129.33). cost/contract = 0.45 + 0.56 = 1.01; payoff 1; q = 100; gross = (1 - 1.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.45*0.55)=1.74 + ceil_c(0.07*100*0.56*0.44)=1.73 -> 3.47; net = -4.4700 $ = -4.47 c/contract
- F3: TOTAL-183 YES @0.13 (size 1444) + TOTAL-184 NO @0.89 (size 30). cost/contract = 0.13 + 0.89 = 1.02; payoff 1; q = 30; gross = (1 - 1.02) * 30 = -0.6000; fees = ceil_c(0.07*30*0.13*0.87)=0.24 + ceil_c(0.07*30*0.89*0.11)=0.21 -> 0.45; net = -1.0500 $ = -3.50 c/contract
- F4: SPREAD-PORT21 YES @0.04 (size 24) + SPREAD-PORT24 NO @0.99 (size 1). cost/contract = 0.04 + 0.99 = 1.03; payoff 1; q = 1; gross = (1 - 1.03) * 1 = -0.0300; fees = ceil_c(0.07*1*0.04*0.96)=0.01 + ceil_c(0.07*1*0.99*0.01)=0.01 -> 0.02; net = -0.0500 $ = -5.00 c/contract
- F5: GAME-LAM NO @0.45 (size 11230.27) + GAME-PORT NO @0.56 (size 3298.92). cost/contract = 0.45 + 0.56 = 1.01; payoff 1; q = 100; gross = (1 - 1.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.45*0.55)=1.74 + ceil_c(0.07*100*0.56*0.44)=1.73 -> 3.47; net = -4.4700 $ = -4.47 c/contract

(Gross>0 before fees in this pass: 0)

#### LAMPORT pass 2 - decided rungs excluded: 0 (none)

GAME fetched_at 2026-12-10T20:30:59.590810433Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| PORT | 0.44 | 0.45 | 4176.77 | 54040.99 |
| LAM | 0.55 | 0.56 | 11043.88 | 7385.79 |

SPREAD fetched_at 2026-12-10T20:31:01.726357631Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| LAM27 | null | 0.06 | 0 | 46 |
| PORT26 | null | 0.06 | 0 | 27 |
| PORT24 | 0.01 | 0.03 | 1 | 20 |
| PORT6 | 0.27 | 0.28 | 540.63 | 8402.09 |
| PORT21 | 0.03 | 0.05 | 6 | 60 |
| PORT2 | 0.41 | 0.42 | 8204.21 | 1312 |
| PORT16 | 0.06 | 0.1 | 6 | 67 |
| PORT11 | 0.15 | 0.16 | 2 | 2640 |
| LAM9 | 0.27 | 0.29 | 2949 | 6663 |
| LAM5 | 0.39 | 0.4 | 9997.42 | 1169.71 |
| LAM24 | 0.03 | 0.05 | 1 | 20 |
| LAM2 | 0.53 | 0.54 | 5291.18 | 14981.4 |
| LAM19 | 0.05 | 0.09 | 217 | 10.56 |
| LAM14 | 0.16 | 0.17 | 655 | 3509 |

TOTAL fetched_at 2026-12-10T20:31:01.767326945Z

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 188 | 0.03 | 0.11 | 564 | 20 |
| 138 | 0.93 | 0.96 | 29 | 28 |
| 184 | 0.11 | 0.13 | 30 | 40 |
| 183 | 0.12 | 0.13 | 179 | 1104 |
| 182 | 0.12 | 0.17 | 232 | 115 |
| 181 | 0.14 | 0.15 | 126 | 11 |
| 176 | 0.24 | 0.25 | 520 | 816 |
| 172 | 0.3 | 0.31 | 11896.55 | 1719.52 |
| 168 | 0.4 | 0.41 | 3637.66 | 7546 |
| 165 | 0.48 | 0.49 | 11012.75 | 16257.5 |
| 162 | 0.55 | 0.56 | 509 | 10760 |
| 160 | 0.57 | 0.58 | 11749.28 | 1072.2 |
| 158 | 0.63 | 0.64 | 11731.98 | 3620 |
| 155 | 0.71 | 0.72 | 520 | 19425.8 |
| 152 | 0.74 | 0.75 | 8167 | 1472.23 |
| 148 | 0.84 | 0.85 | 1516 | 509 |
| 144 | 0.88 | 0.9 | 15 | 683 |
| 139 | 0.94 | 0.95 | 545 | 1294 |

| family | checked | skipped (null NO ask) | net>0 | gross>=0 (cost<=payoff) | tightest pre-fee edge (payoff-cost, c) | best net (c/contract) | best-net legs | q |
|---|---|---|---|---|---|---|---|---|
| 1 YES basket | 1 | 0 | 0 | 0 | -1 | -4.47 | GAME-PORT YES @0.45 (size 54040.99) + GAME-LAM YES @0.56 (size 7385.79) | 100 |
| 2 NO basket | n/a (2-way) | | | | | | | |
| 3 totals monotone | 153 | 0 | 0 | 0 | -2 | -2.71 | TOTAL-138 YES @0.96 (size 28) + TOTAL-139 NO @0.06 (size 545) | 28 |
| 4 spread vs ML / spread ladder | 42 | 14 | 0 | 0 | -3 | -6.00 | SPREAD-PORT21 YES @0.05 (size 60) + SPREAD-PORT24 NO @0.99 (size 1) | 1 |
| 5 disjoint NO+NO | 49 | 15 | 0 | 0 | -1 | -4.47 | GAME-LAM NO @0.45 (size 11043.88) + GAME-PORT NO @0.56 (size 4176.77) | 100 |

Best-case arithmetic per family:

- F1: GAME-PORT YES @0.45 (size 54040.99) + GAME-LAM YES @0.56 (size 7385.79). cost/contract = 0.45 + 0.56 = 1.01; payoff 1; q = 100; gross = (1 - 1.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.45*0.55)=1.74 + ceil_c(0.07*100*0.56*0.44)=1.73 -> 3.47; net = -4.4700 $ = -4.47 c/contract
- F3: TOTAL-138 YES @0.96 (size 28) + TOTAL-139 NO @0.06 (size 545). cost/contract = 0.96 + 0.06 = 1.02; payoff 1; q = 28; gross = (1 - 1.02) * 28 = -0.5600; fees = ceil_c(0.07*28*0.96*0.04)=0.08 + ceil_c(0.07*28*0.06*0.94)=0.12 -> 0.20; net = -0.7600 $ = -2.71 c/contract
- F4: SPREAD-PORT21 YES @0.05 (size 60) + SPREAD-PORT24 NO @0.99 (size 1). cost/contract = 0.05 + 0.99 = 1.04; payoff 1; q = 1; gross = (1 - 1.04) * 1 = -0.0400; fees = ceil_c(0.07*1*0.05*0.95)=0.01 + ceil_c(0.07*1*0.99*0.01)=0.01 -> 0.02; net = -0.0600 $ = -6.00 c/contract
- F5: GAME-LAM NO @0.45 (size 11043.88) + GAME-PORT NO @0.56 (size 4176.77). cost/contract = 0.45 + 0.56 = 1.01; payoff 1; q = 100; gross = (1 - 1.01) * 100 = -1.0000; fees = ceil_c(0.07*100*0.45*0.55)=1.74 + ceil_c(0.07*100*0.56*0.44)=1.73 -> 3.47; net = -4.4700 $ = -4.47 c/contract

(Gross>0 before fees in this pass: 0)


## Appendix: NCAAMB 12-row default pages (pass 1, superseded by the limit=50 reads above)

SPREAD fetched_at 2026-12-10T20:29:36.058297513Z (more_available=true; cursor rejected)

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| LAM27 | null | 0.06 | 0 | 46 |
| PORT26 | null | 0.06 | 0 | 27 |
| PORT24 | 0.01 | 0.03 | 1 | 20 |
| PORT6 | 0.27 | 0.28 | 67.51 | 8398.61 |
| PORT21 | 0.03 | 0.04 | 6 | 4 |
| PORT2 | 0.41 | 0.42 | 9012.11 | 1312 |
| PORT16 | 0.06 | 0.1 | 6 | 12 |
| PORT11 | 0.14 | 0.15 | 657.22 | 1507 |
| LAM9 | 0.27 | 0.28 | 2926 | 701 |
| LAM5 | 0.39 | 0.4 | 9088.42 | 669.71 |
| LAM24 | 0.03 | 0.05 | 1 | 20 |
| LAM2 | 0.53 | 0.54 | 5330.16 | 15005.34 |

TOTAL fetched_at 2026-12-10T20:29:36.078110478Z (more_available=true; cursor rejected)

| rung | yes_bid | yes_ask | yes_bid_size | yes_ask_size |
|---|---|---|---|---|
| 188 | 0.05 | 0.11 | 239 | 20 |
| 138 | 0.93 | 0.97 | 29 | 2084.81 |
| 184 | 0.11 | 0.13 | 51 | 26 |
| 183 | 0.12 | 0.13 | 179 | 1444 |
| 182 | 0.12 | 0.17 | 732 | 81 |
| 181 | 0.14 | 0.15 | 126 | 11 |
| 176 | 0.24 | 0.25 | 1376 | 802 |
| 172 | 0.3 | 0.31 | 6771.55 | 1719.52 |
| 168 | 0.4 | 0.41 | 4344.35 | 3618 |
| 165 | 0.48 | 0.49 | 11003.49 | 7807 |
| 162 | 0.56 | 0.57 | 520 | 9101.25 |
| 160 | 0.57 | 0.58 | 7240.28 | 1072.2 |
