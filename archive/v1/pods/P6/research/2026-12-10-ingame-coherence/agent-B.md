# In-game coherence check, Europa League, 2026-12-10 (agent B)

Pod P6 (Sports structure). Measurement only, paper money, public read tools only (`get_event_odds`). No orders.

Games: BENOFI (Benfica v OFI Crete), BOUVIK (Bournemouth v Plzen), LPOFTC (Lech Poznan v Ferencvaros). Kickoff 20:00Z. All 9 events were status `active` in both passes.

Method: Pass 1 = 9 `get_event_odds` calls back to back; Pass 2 = the same 9 immediately after. All legs taken as TAKER at the displayed ask. YES ask = `yes_ask`, size `yes_ask_size_fp`; NO ask = 1 - `yes_bid`, size `yes_bid_size_fp`. q = min(leg sizes, 100) (fractional sizes kept as displayed). gross = (payoff - sum asks) * q; fee per leg = ceil_to_cent(0.07 * q * p * (1-p)); net = gross - sum fees. Decided rungs (yes_bid 0.99 with no ask, or yes_ask 0.01 with no bid) excluded from every trade. Exact Decimal arithmetic, no price rounding.

Note on pass 1: the KXUELTOTAL-26DEC10LPOFTC call got HTTP 429 on the first attempt and was retried at once; its pass-1 fetched_at is ~3 s later than the other eight.

Family 5 scope: every pair of mutually exclusive outcomes among {home win, home by >k} x {away win, away by >j}, plus Tie x every team outcome (win or by >k); buy NO on both legs, payoff >= 1.

Family 4 scope: YES team-wins (GAME) + NO team-by->k (SPREAD) for each team and k; plus YES by >k_small + NO by >k_big for each team.


## Headline

- Trades checked across both passes: **212**. Trades with net > 0: **0**. Trades with gross > 0 (before fees): **0**.
- No fee-net, displayed-size arbitrage existed in any game, family or pass, so there is nothing to test for persistence.
- Closest pre-fee edge anywhere: payoff - sum(asks) = -1c (books are at least 1c over-round on every identity).


## (d) Seconds between pass 1 and pass 2

| event | pass-1 fetched_at (Z) | pass-2 fetched_at (Z) | delta s |
|---|---|---|---|
| KXUELGAME-26DEC10BENOFI | 2026-12-10T20:29:31.903740 | 2026-12-10T20:29:39.863667 | 7.960 |
| KXUELSPREAD-26DEC10BENOFI | 2026-12-10T20:29:31.902126 | 2026-12-10T20:29:39.918758 | 8.017 |
| KXUELTOTAL-26DEC10BENOFI | 2026-12-10T20:29:31.899335 | 2026-12-10T20:29:39.896071 | 7.997 |
| KXUELGAME-26DEC10BOUVIK | 2026-12-10T20:29:31.906935 | 2026-12-10T20:29:40.324622 | 8.418 |
| KXUELSPREAD-26DEC10BOUVIK | 2026-12-10T20:29:31.928590 | 2026-12-10T20:29:39.927104 | 7.999 |
| KXUELTOTAL-26DEC10BOUVIK | 2026-12-10T20:29:31.937485 | 2026-12-10T20:29:43.883440 | 11.946 |
| KXUELGAME-26DEC10LPOFTC | 2026-12-10T20:29:31.923012 | 2026-12-10T20:29:43.502012 | 11.579 |
| KXUELSPREAD-26DEC10LPOFTC | 2026-12-10T20:29:32.322539 | 2026-12-10T20:29:43.489397 | 11.167 |
| KXUELTOTAL-26DEC10LPOFTC | 2026-12-10T20:29:35.443541 | 2026-12-10T20:29:43.390194 | 7.947 |

## BENOFI

State: LIVE (~29-30 min after 20:00Z kickoff). Inferred score 3-0 Benfica: over 2.5 decided (0.99 bid / no ask), over 3.5 not decided (0.93/0.95) => exactly 3 goals; BEN by >2.5 at 0.93/0.95 and Benfica-win 0.99/no ask => all 3 goals Benfica. Moneyline fully pinned at 0.99/0.01.


### BENOFI pass 1

fetched_at: GAME 20:29:31.903740Z, SPREAD 20:29:31.902126Z, TOTAL 20:29:31.899335Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | TIE | null | 0.01 | 0 | 35727.00 | EXCLUDED |
| GAME | OFI | null | 0.01 | 0 | 175206.13 | EXCLUDED |
| GAME | BEN | 0.99 | null | 59400.66 | 0 | EXCLUDED |
| SPREAD | BEN7 | 0.12 | 0.17 | 15 | 3 |  |
| SPREAD | BEN6 | 0.26 | 0.35 | 29 | 14 |  |
| SPREAD | BEN5 | 0.50 | 0.61 | 1 | 2 |  |
| SPREAD | BEN4 | 0.74 | 0.82 | 0.01 | 3 |  |
| SPREAD | OFI3 | null | 0.01 | 0 | 15206 | EXCLUDED |
| SPREAD | OFI2 | null | 0.01 | 0 | 8155 | EXCLUDED |
| SPREAD | BEN3 | 0.93 | 0.95 | 39.01 | 21 |  |
| SPREAD | BEN2 | 0.98 | 0.99 | 0.01 | 257.27 |  |
| TOTAL | 9 | 0.05 | 0.09 | 102 | 87 |  |
| TOTAL | 8 | 0.14 | 0.19 | 4 | 67 |  |
| TOTAL | 7 | 0.31 | 0.37 | 2 | 17 |  |
| TOTAL | 6 | 0.55 | 0.59 | 23.01 | 3 |  |
| TOTAL | 5 | 0.76 | 0.81 | 118.01 | 13.10 |  |
| TOTAL | 4 | 0.93 | 0.95 | 0.11 | 10.10 |  |
| TOTAL | 3 | 0.99 | null | 1955.01 | 0 | EXCLUDED |
| TOTAL | 2 | 0.99 | null | 111616.90 | 0 | EXCLUDED |

Decided rungs excluded: 7 (GAME: TIE,OFI,BEN; SPREAD: OFI3,OFI2; TOTAL: 3,2)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |
| 2 ML NO basket | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |
| 3 Totals monotone | 15 | 0 | -15.43 | YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102) | 67 | -14 (YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102)) |
| 4 Spread vs ML / spread ladder | 15 | 0 | -6.54 | YES SPREAD-BEN2 @0.99 (sz 257.27) + NO SPREAD-BEN3 @0.07 (sz 39.01) | 39.01 | -6 (YES SPREAD-BEN2 @0.99 (sz 257.27) + NO SPREAD-BEN3 @0.07 (sz 39.01)) |
| 5 Disjoint cross-team / tie | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |

Arithmetic for the best trade per family:

- F3: legs YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102). q = min(67, 102, 100) = 67. cost = 0.19 + 0.95 = 1.14. gross = (1 - 1.14) * 67 = $-9.38. fees: ceil(0.07*67*0.19*0.81)=0.73 + ceil(0.07*67*0.95*0.05)=0.23; total $0.96. net = $-10.34 = -15.43c/contract.
- F4: legs YES SPREAD-BEN2 @0.99 (sz 257.27) + NO SPREAD-BEN3 @0.07 (sz 39.01). q = min(257.27, 39.01, 100) = 39.01. cost = 0.99 + 0.07 = 1.06. gross = (1 - 1.06) * 39.01 = $-2.3406. fees: ceil(0.07*39.01*0.99*0.01)=0.03 + ceil(0.07*39.01*0.07*0.93)=0.18; total $0.21. net = $-2.5506 = -6.54c/contract.

### BENOFI pass 2

fetched_at: GAME 20:29:39.863667Z, SPREAD 20:29:39.918758Z, TOTAL 20:29:39.896071Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | TIE | null | 0.01 | 0 | 35627.49 | EXCLUDED |
| GAME | OFI | null | 0.01 | 0 | 174789.32 | EXCLUDED |
| GAME | BEN | 0.99 | null | 69399.66 | 0 | EXCLUDED |
| SPREAD | BEN7 | 0.12 | 0.17 | 15 | 3 |  |
| SPREAD | BEN6 | 0.29 | 0.35 | 1 | 4 |  |
| SPREAD | BEN5 | 0.50 | 0.59 | 1 | 17 |  |
| SPREAD | BEN4 | 0.74 | 0.81 | 0.01 | 16 |  |
| SPREAD | OFI3 | null | 0.01 | 0 | 15206 | EXCLUDED |
| SPREAD | OFI2 | null | 0.01 | 0 | 8155 | EXCLUDED |
| SPREAD | BEN3 | 0.93 | 0.95 | 76.01 | 21 |  |
| SPREAD | BEN2 | 0.98 | 0.99 | 0.01 | 287.29 |  |
| TOTAL | 9 | 0.05 | 0.09 | 102 | 87 |  |
| TOTAL | 8 | 0.14 | 0.19 | 3 | 67 |  |
| TOTAL | 7 | 0.30 | 0.36 | 25 | 4 |  |
| TOTAL | 6 | 0.55 | 0.59 | 23.01 | 3 |  |
| TOTAL | 5 | 0.77 | 0.80 | 118.01 | 0.10 |  |
| TOTAL | 4 | 0.93 | 0.95 | 0.11 | 10.10 |  |
| TOTAL | 3 | 0.99 | null | 1955.01 | 0 | EXCLUDED |
| TOTAL | 2 | 0.99 | null | 111616.90 | 0 | EXCLUDED |

Decided rungs excluded: 7 (GAME: TIE,OFI,BEN; SPREAD: OFI3,OFI2; TOTAL: 3,2)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |
| 2 ML NO basket | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |
| 3 Totals monotone | 15 | 0 | -15.43 | YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102) | 67 | -14 (YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102)) |
| 4 Spread vs ML / spread ladder | 15 | 0 | -6.54 | YES SPREAD-BEN2 @0.99 (sz 287.29) + NO SPREAD-BEN3 @0.07 (sz 76.01) | 76.01 | -6 (YES SPREAD-BEN2 @0.99 (sz 287.29) + NO SPREAD-BEN3 @0.07 (sz 76.01)) |
| 5 Disjoint cross-team / tie | 0 | 0 | n/a | (all needed rungs decided or no ask) | | |

Arithmetic for the best trade per family:

- F3: legs YES TOTAL-8 @0.19 (sz 67) + NO TOTAL-9 @0.95 (sz 102). q = min(67, 102, 100) = 67. cost = 0.19 + 0.95 = 1.14. gross = (1 - 1.14) * 67 = $-9.38. fees: ceil(0.07*67*0.19*0.81)=0.73 + ceil(0.07*67*0.95*0.05)=0.23; total $0.96. net = $-10.34 = -15.43c/contract.
- F4: legs YES SPREAD-BEN2 @0.99 (sz 287.29) + NO SPREAD-BEN3 @0.07 (sz 76.01). q = min(287.29, 76.01, 100) = 76.01. cost = 0.99 + 0.07 = 1.06. gross = (1 - 1.06) * 76.01 = $-4.5606. fees: ceil(0.07*76.01*0.99*0.01)=0.06 + ceil(0.07*76.01*0.07*0.93)=0.35; total $0.41. net = $-4.9706 = -6.54c/contract.

## BOUVIK

State: LIVE (~29-30 min). Over 1.5 decided, over 2.5 at 0.91/0.92 => exactly 2 goals so far; BOU win 0.64/0.65, tie 0.22/0.23, BOU by >1.5 0.34/0.35 => most consistent with 1-1 (inference, not confirmed).


### BOUVIK pass 1

fetched_at: GAME 20:29:31.906935Z, SPREAD 20:29:31.928590Z, TOTAL 20:29:31.937485Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | VIK | 0.12 | 0.13 | 29213.94 | 768.68 |  |
| GAME | TIE | 0.22 | 0.23 | 26905 | 2870 |  |
| GAME | BOU | 0.64 | 0.65 | 0.01 | 27842.15 |  |
| SPREAD | BOU4 | 0.04 | 0.05 | 0.01 | 1100.89 |  |
| SPREAD | VIK3 | null | 0.02 | 0 | 100 |  |
| SPREAD | VIK2 | 0.03 | 0.05 | 61.01 | 0.01 |  |
| SPREAD | BOU3 | 0.15 | 0.16 | 0.01 | 6864.24 |  |
| SPREAD | BOU2 | 0.34 | 0.35 | 1.01 | 5301.35 |  |
| TOTAL | 8 | 0.02 | 0.08 | 200.10 | 100 |  |
| TOTAL | 7 | 0.07 | 0.16 | 542.10 | 2 |  |
| TOTAL | 6 | 0.19 | 0.20 | 0.01 | 45 |  |
| TOTAL | 5 | 0.39 | 0.41 | 6626.14 | 0.01 |  |
| TOTAL | 4 | 0.67 | 0.68 | 270.01 | 0.01 |  |
| TOTAL | 3 | 0.91 | 0.92 | 6959.41 | 130.08 |  |
| TOTAL | 2 | 0.99 | null | 60359.28 | 0 | EXCLUDED |

Decided rungs excluded: 1 (TOTAL: 2)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 1 | 0 | -4.64 | YES GAME-BOU @0.65 (sz 27842.15) + YES GAME-TIE @0.23 (sz 2870) + YES GAME-VIK @0.13 (sz 768.68) | 100 | -1 (YES GAME-BOU @0.65 (sz 27842.15) + YES GAME-TIE @0.23 (sz 2870) + YES GAME-VIK @0.13 (sz 768.68)) |
| 2 ML NO basket | 1 | 0 | -302.00 | NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 26905) + NO GAME-VIK @0.88 (sz 29213.94) | 0.01 | -2 (NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 26905) + NO GAME-VIK @0.88 (sz 29213.94)) |
| 3 Totals monotone | 15 | 0 | -14.60 | YES TOTAL-6 @0.20 (sz 45) + NO TOTAL-7 @0.93 (sz 542.10) | 45 | -13 (YES TOTAL-6 @0.20 (sz 45) + NO TOTAL-7 @0.93 (sz 542.10)) |
| 4 Spread vs ML / spread ladder | 7 | 0 | -11.02 | YES GAME-VIK @0.13 (sz 768.68) + NO SPREAD-VIK2 @0.97 (sz 61.01) | 61.01 | -10 (YES GAME-VIK @0.13 (sz 768.68) + NO SPREAD-VIK2 @0.97 (sz 61.01)) |
| 5 Disjoint cross-team / tie | 14 | 0 | -47.96 | NO GAME-TIE @0.78 (sz 26905) + NO SPREAD-BOU2 @0.66 (sz 1.01) | 1.01 | -14 (NO GAME-TIE @0.78 (sz 26905) + NO GAME-BOU @0.36 (sz 0.01)) |

Arithmetic for the best trade per family:

- F1: legs YES GAME-BOU @0.65 (sz 27842.15) + YES GAME-TIE @0.23 (sz 2870) + YES GAME-VIK @0.13 (sz 768.68). q = min(27842.15, 2870, 768.68, 100) = 100. cost = 0.65 + 0.23 + 0.13 = 1.01. gross = (1 - 1.01) * 100 = $-1.00. fees: ceil(0.07*100*0.65*0.35)=1.6 + ceil(0.07*100*0.23*0.77)=1.24 + ceil(0.07*100*0.13*0.87)=0.8; total $3.64. net = $-4.64 = -4.64c/contract.
- F2: legs NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 26905) + NO GAME-VIK @0.88 (sz 29213.94). q = min(0.01, 26905, 29213.94, 100) = 0.01. cost = 0.36 + 0.78 + 0.88 = 2.02. gross = (2 - 2.02) * 0.01 = $-0.0002. fees: ceil(0.07*0.01*0.36*0.64)=0.01 + ceil(0.07*0.01*0.78*0.22)=0.01 + ceil(0.07*0.01*0.88*0.12)=0.01; total $0.03. net = $-0.0302 = -302.00c/contract.
- F3: legs YES TOTAL-6 @0.20 (sz 45) + NO TOTAL-7 @0.93 (sz 542.10). q = min(45, 542.10, 100) = 45. cost = 0.20 + 0.93 = 1.13. gross = (1 - 1.13) * 45 = $-5.85. fees: ceil(0.07*45*0.20*0.80)=0.51 + ceil(0.07*45*0.93*0.07)=0.21; total $0.72. net = $-6.57 = -14.60c/contract.
- F4: legs YES GAME-VIK @0.13 (sz 768.68) + NO SPREAD-VIK2 @0.97 (sz 61.01). q = min(768.68, 61.01, 100) = 61.01. cost = 0.13 + 0.97 = 1.10. gross = (1 - 1.10) * 61.01 = $-6.1010. fees: ceil(0.07*61.01*0.13*0.87)=0.49 + ceil(0.07*61.01*0.97*0.03)=0.13; total $0.62. net = $-6.7210 = -11.02c/contract.
- F5: legs NO GAME-TIE @0.78 (sz 26905) + NO SPREAD-BOU2 @0.66 (sz 1.01). q = min(26905, 1.01, 100) = 1.01. cost = 0.78 + 0.66 = 1.44. gross = (1 - 1.44) * 1.01 = $-0.4444. fees: ceil(0.07*1.01*0.78*0.22)=0.02 + ceil(0.07*1.01*0.66*0.34)=0.02; total $0.04. net = $-0.4844 = -47.96c/contract.

### BOUVIK pass 2

fetched_at: GAME 20:29:40.324622Z, SPREAD 20:29:39.927104Z, TOTAL 20:29:43.883440Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | VIK | 0.12 | 0.13 | 29213.94 | 750 |  |
| GAME | TIE | 0.22 | 0.23 | 31098.15 | 2870.10 |  |
| GAME | BOU | 0.64 | 0.65 | 0.01 | 30507.16 |  |
| SPREAD | BOU4 | 0.04 | 0.05 | 0.01 | 1120.89 |  |
| SPREAD | VIK3 | null | 0.01 | 0 | 20 | EXCLUDED |
| SPREAD | VIK2 | 0.03 | 0.05 | 10.01 | 0.01 |  |
| SPREAD | BOU3 | 0.15 | 0.16 | 0.01 | 6884.24 |  |
| SPREAD | BOU2 | 0.32 | 0.34 | 0.01 | 22 |  |
| TOTAL | 8 | 0.02 | 0.06 | 200.10 | 12 |  |
| TOTAL | 7 | 0.08 | 0.16 | 0.10 | 2 |  |
| TOTAL | 6 | 0.19 | 0.20 | 48.01 | 89 |  |
| TOTAL | 5 | 0.39 | 0.41 | 6126.14 | 0.01 |  |
| TOTAL | 4 | 0.67 | 0.68 | 4458.48 | 100.70 |  |
| TOTAL | 3 | 0.91 | 0.92 | 7505.41 | 130.18 |  |
| TOTAL | 2 | 0.99 | null | 60359.28 | 0 | EXCLUDED |

Decided rungs excluded: 2 (SPREAD: VIK3; TOTAL: 2)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 1 | 0 | -4.64 | YES GAME-BOU @0.65 (sz 30507.16) + YES GAME-TIE @0.23 (sz 2870.10) + YES GAME-VIK @0.13 (sz 750) | 100 | -1 (YES GAME-BOU @0.65 (sz 30507.16) + YES GAME-TIE @0.23 (sz 2870.10) + YES GAME-VIK @0.13 (sz 750)) |
| 2 ML NO basket | 1 | 0 | -302.00 | NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-VIK @0.88 (sz 29213.94) | 0.01 | -2 (NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-VIK @0.88 (sz 29213.94)) |
| 3 Totals monotone | 15 | 0 | -15.50 | YES TOTAL-7 @0.16 (sz 2) + NO TOTAL-8 @0.98 (sz 200.10) | 2 | -12 (YES TOTAL-6 @0.20 (sz 89) + NO TOTAL-7 @0.92 (sz 0.10)) |
| 4 Spread vs ML / spread ladder | 7 | 0 | -11.10 | YES GAME-VIK @0.13 (sz 750) + NO SPREAD-VIK2 @0.97 (sz 10.01) | 10.01 | -10 (YES GAME-VIK @0.13 (sz 750) + NO SPREAD-VIK2 @0.97 (sz 10.01)) |
| 5 Disjoint cross-team / tie | 14 | 0 | -67.95 | NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-VIK @0.88 (sz 29213.94) | 100 | -14 (NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-BOU @0.36 (sz 0.01)) |

Arithmetic for the best trade per family:

- F1: legs YES GAME-BOU @0.65 (sz 30507.16) + YES GAME-TIE @0.23 (sz 2870.10) + YES GAME-VIK @0.13 (sz 750). q = min(30507.16, 2870.10, 750, 100) = 100. cost = 0.65 + 0.23 + 0.13 = 1.01. gross = (1 - 1.01) * 100 = $-1.00. fees: ceil(0.07*100*0.65*0.35)=1.6 + ceil(0.07*100*0.23*0.77)=1.24 + ceil(0.07*100*0.13*0.87)=0.8; total $3.64. net = $-4.64 = -4.64c/contract.
- F2: legs NO GAME-BOU @0.36 (sz 0.01) + NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-VIK @0.88 (sz 29213.94). q = min(0.01, 31098.15, 29213.94, 100) = 0.01. cost = 0.36 + 0.78 + 0.88 = 2.02. gross = (2 - 2.02) * 0.01 = $-0.0002. fees: ceil(0.07*0.01*0.36*0.64)=0.01 + ceil(0.07*0.01*0.78*0.22)=0.01 + ceil(0.07*0.01*0.88*0.12)=0.01; total $0.03. net = $-0.0302 = -302.00c/contract.
- F3: legs YES TOTAL-7 @0.16 (sz 2) + NO TOTAL-8 @0.98 (sz 200.10). q = min(2, 200.10, 100) = 2. cost = 0.16 + 0.98 = 1.14. gross = (1 - 1.14) * 2 = $-0.28. fees: ceil(0.07*2*0.16*0.84)=0.02 + ceil(0.07*2*0.98*0.02)=0.01; total $0.03. net = $-0.31 = -15.50c/contract.
- F4: legs YES GAME-VIK @0.13 (sz 750) + NO SPREAD-VIK2 @0.97 (sz 10.01). q = min(750, 10.01, 100) = 10.01. cost = 0.13 + 0.97 = 1.10. gross = (1 - 1.10) * 10.01 = $-1.0010. fees: ceil(0.07*10.01*0.13*0.87)=0.08 + ceil(0.07*10.01*0.97*0.03)=0.03; total $0.11. net = $-1.1110 = -11.10c/contract.
- F5: legs NO GAME-TIE @0.78 (sz 31098.15) + NO GAME-VIK @0.88 (sz 29213.94). q = min(31098.15, 29213.94, 100) = 100. cost = 0.78 + 0.88 = 1.66. gross = (1 - 1.66) * 100 = $-66.00. fees: ceil(0.07*100*0.78*0.22)=1.21 + ceil(0.07*100*0.88*0.12)=0.74; total $1.95. net = $-67.95 = -67.95c/contract.

## LPOFTC

State: LIVE (~29-30 min). Over 0.5 decided, over 1.5 at 0.91/0.93 => exactly 1 goal so far; LPO win 0.56/0.57 vs FTC 0.19/0.21 => most consistent with 1-0 Lech Poznan (inference, not confirmed).


### LPOFTC pass 1

fetched_at: GAME 20:29:31.923012Z, SPREAD 20:29:32.322539Z, TOTAL 20:29:35.443541Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | TIE | 0.23 | 0.24 | 37222.60 | 63.01 |  |
| GAME | LPO | 0.56 | 0.57 | 0.01 | 43997.61 |  |
| GAME | FTC | 0.19 | 0.21 | 46787.98 | 2094.60 |  |
| SPREAD | LPO3 | 0.11 | 0.12 | 0.01 | 4864.55 |  |
| SPREAD | LPO2 | 0.29 | 0.30 | 0.01 | 6511.48 |  |
| SPREAD | FTC3 | 0.01 | 0.03 | 5158.88 | 0.01 |  |
| SPREAD | FTC2 | 0.06 | 0.08 | 5170.24 | 0.01 |  |
| TOTAL | 7 | 0.03 | 0.07 | 300 | 14 |  |
| TOTAL | 6 | 0.08 | 0.10 | 6002.09 | 0.01 |  |
| TOTAL | 5 | 0.21 | 0.23 | 87.01 | 0.01 |  |
| TOTAL | 4 | 0.41 | 0.43 | 4051.24 | 0.01 |  |
| TOTAL | 3 | 0.70 | 0.72 | 4037.11 | 0.01 |  |
| TOTAL | 2 | 0.91 | 0.93 | 4126.82 | 1.01 |  |
| TOTAL | 1 | 0.99 | null | 76902.06 | 0 | EXCLUDED |

Decided rungs excluded: 1 (TOTAL: 1)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 1 | 0 | -6.19 | YES GAME-LPO @0.57 (sz 43997.61) + YES GAME-TIE @0.24 (sz 63.01) + YES GAME-FTC @0.21 (sz 2094.60) | 63.01 | -2 (YES GAME-LPO @0.57 (sz 43997.61) + YES GAME-TIE @0.24 (sz 63.01) + YES GAME-FTC @0.21 (sz 2094.60)) |
| 2 ML NO basket | 1 | 0 | -302.00 | NO GAME-LPO @0.44 (sz 0.01) + NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-FTC @0.81 (sz 46787.98) | 0.01 | -2 (NO GAME-LPO @0.44 (sz 0.01) + NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-FTC @0.81 (sz 46787.98)) |
| 3 Totals monotone | 15 | 0 | -25.97 | YES TOTAL-2 @0.93 (sz 1.01) + NO TOTAL-3 @0.30 (sz 4037.11) | 1.01 | -7 (YES TOTAL-6 @0.10 (sz 0.01) + NO TOTAL-7 @0.97 (sz 300)) |
| 4 Spread vs ML / spread ladder | 6 | 0 | -16.57 | YES GAME-FTC @0.21 (sz 2094.60) + NO SPREAD-FTC2 @0.94 (sz 5170.24) | 100 | -7 (YES SPREAD-FTC2 @0.08 (sz 0.01) + NO SPREAD-FTC3 @0.99 (sz 5158.88)) |
| 5 Disjoint cross-team / tie | 15 | 0 | -60.32 | NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-FTC @0.81 (sz 46787.98) | 100 | -21 (NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-LPO @0.44 (sz 0.01)) |

Arithmetic for the best trade per family:

- F1: legs YES GAME-LPO @0.57 (sz 43997.61) + YES GAME-TIE @0.24 (sz 63.01) + YES GAME-FTC @0.21 (sz 2094.60). q = min(43997.61, 63.01, 2094.60, 100) = 63.01. cost = 0.57 + 0.24 + 0.21 = 1.02. gross = (1 - 1.02) * 63.01 = $-1.2602. fees: ceil(0.07*63.01*0.57*0.43)=1.09 + ceil(0.07*63.01*0.24*0.76)=0.81 + ceil(0.07*63.01*0.21*0.79)=0.74; total $2.64. net = $-3.9002 = -6.19c/contract.
- F2: legs NO GAME-LPO @0.44 (sz 0.01) + NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-FTC @0.81 (sz 46787.98). q = min(0.01, 37222.60, 46787.98, 100) = 0.01. cost = 0.44 + 0.77 + 0.81 = 2.02. gross = (2 - 2.02) * 0.01 = $-0.0002. fees: ceil(0.07*0.01*0.44*0.56)=0.01 + ceil(0.07*0.01*0.77*0.23)=0.01 + ceil(0.07*0.01*0.81*0.19)=0.01; total $0.03. net = $-0.0302 = -302.00c/contract.
- F3: legs YES TOTAL-2 @0.93 (sz 1.01) + NO TOTAL-3 @0.30 (sz 4037.11). q = min(1.01, 4037.11, 100) = 1.01. cost = 0.93 + 0.30 = 1.23. gross = (1 - 1.23) * 1.01 = $-0.2323. fees: ceil(0.07*1.01*0.93*0.07)=0.01 + ceil(0.07*1.01*0.30*0.70)=0.02; total $0.03. net = $-0.2623 = -25.97c/contract.
- F4: legs YES GAME-FTC @0.21 (sz 2094.60) + NO SPREAD-FTC2 @0.94 (sz 5170.24). q = min(2094.60, 5170.24, 100) = 100. cost = 0.21 + 0.94 = 1.15. gross = (1 - 1.15) * 100 = $-15.00. fees: ceil(0.07*100*0.21*0.79)=1.17 + ceil(0.07*100*0.94*0.06)=0.4; total $1.57. net = $-16.57 = -16.57c/contract.
- F5: legs NO GAME-TIE @0.77 (sz 37222.60) + NO GAME-FTC @0.81 (sz 46787.98). q = min(37222.60, 46787.98, 100) = 100. cost = 0.77 + 0.81 = 1.58. gross = (1 - 1.58) * 100 = $-58.00. fees: ceil(0.07*100*0.77*0.23)=1.24 + ceil(0.07*100*0.81*0.19)=1.08; total $2.32. net = $-60.32 = -60.32c/contract.

### LPOFTC pass 2

fetched_at: GAME 20:29:43.502012Z, SPREAD 20:29:43.489397Z, TOTAL 20:29:43.390194Z

**(a) Top of book**

| event | suffix | yes_bid | yes_ask | yes_bid_size | yes_ask_size | decided? |
|---|---|---|---|---|---|---|
| GAME | TIE | 0.24 | 0.25 | 27369.83 | 4838.01 |  |
| GAME | LPO | 0.55 | 0.56 | 15.01 | 28498.58 |  |
| GAME | FTC | 0.20 | 0.21 | 5856.21 | 17.10 |  |
| SPREAD | LPO3 | 0.11 | 0.12 | 0.01 | 4136.55 |  |
| SPREAD | LPO2 | 0.28 | 0.29 | 0.01 | 4658.68 |  |
| SPREAD | FTC3 | 0.01 | 0.03 | 5158.88 | 0.01 |  |
| SPREAD | FTC2 | 0.06 | 0.08 | 4605.24 | 0.01 |  |
| TOTAL | 7 | 0.03 | 0.09 | 300 | 199 |  |
| TOTAL | 6 | 0.08 | 0.11 | 6002.09 | 0.01 |  |
| TOTAL | 5 | 0.21 | 0.22 | 0.01 | 8 |  |
| TOTAL | 4 | 0.41 | 0.43 | 4051.24 | 0.01 |  |
| TOTAL | 3 | 0.70 | 0.72 | 3038.11 | 13.11 |  |
| TOTAL | 2 | 0.91 | 0.93 | 4025.82 | 1.01 |  |
| TOTAL | 1 | 0.99 | null | 76701.06 | 0 | EXCLUDED |

Decided rungs excluded: 1 (TOTAL: 1)

**(b) Counts and best net per family**

| family | checked | net>0 | best net c/contract | best trade legs | q | best pre-fee edge c/contract |
|---|---|---|---|---|---|---|
| 1 ML YES basket | 1 | 0 | -6.27 | YES GAME-LPO @0.56 (sz 28498.58) + YES GAME-TIE @0.25 (sz 4838.01) + YES GAME-FTC @0.21 (sz 17.10) | 17.10 | -2 (YES GAME-LPO @0.56 (sz 28498.58) + YES GAME-TIE @0.25 (sz 4838.01) + YES GAME-FTC @0.21 (sz 17.10)) |
| 2 ML NO basket | 1 | 0 | -5.26 | NO GAME-LPO @0.45 (sz 15.01) + NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-FTC @0.80 (sz 5856.21) | 15.01 | -1 (NO GAME-LPO @0.45 (sz 15.01) + NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-FTC @0.80 (sz 5856.21)) |
| 3 Totals monotone | 15 | 0 | -15.88 | YES TOTAL-5 @0.22 (sz 8) + NO TOTAL-6 @0.92 (sz 6002.09) | 8 | -8 (YES TOTAL-6 @0.11 (sz 0.01) + NO TOTAL-7 @0.97 (sz 300)) |
| 4 Spread vs ML / spread ladder | 6 | 0 | -16.58 | YES GAME-FTC @0.21 (sz 17.10) + NO SPREAD-FTC2 @0.94 (sz 4605.24) | 17.10 | -7 (YES SPREAD-FTC2 @0.08 (sz 0.01) + NO SPREAD-FTC3 @0.99 (sz 5158.88)) |
| 5 Disjoint cross-team / tie | 15 | 0 | -24.13 | NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-LPO @0.45 (sz 15.01) | 15.01 | -21 (NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-LPO @0.45 (sz 15.01)) |

Arithmetic for the best trade per family:

- F1: legs YES GAME-LPO @0.56 (sz 28498.58) + YES GAME-TIE @0.25 (sz 4838.01) + YES GAME-FTC @0.21 (sz 17.10). q = min(28498.58, 4838.01, 17.10, 100) = 17.10. cost = 0.56 + 0.25 + 0.21 = 1.02. gross = (1 - 1.02) * 17.10 = $-0.3420. fees: ceil(0.07*17.10*0.56*0.44)=0.3 + ceil(0.07*17.10*0.25*0.75)=0.23 + ceil(0.07*17.10*0.21*0.79)=0.2; total $0.73. net = $-1.0720 = -6.27c/contract.
- F2: legs NO GAME-LPO @0.45 (sz 15.01) + NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-FTC @0.80 (sz 5856.21). q = min(15.01, 27369.83, 5856.21, 100) = 15.01. cost = 0.45 + 0.76 + 0.80 = 2.01. gross = (2 - 2.01) * 15.01 = $-0.1501. fees: ceil(0.07*15.01*0.45*0.55)=0.27 + ceil(0.07*15.01*0.76*0.24)=0.2 + ceil(0.07*15.01*0.80*0.20)=0.17; total $0.64. net = $-0.7901 = -5.26c/contract.
- F3: legs YES TOTAL-5 @0.22 (sz 8) + NO TOTAL-6 @0.92 (sz 6002.09). q = min(8, 6002.09, 100) = 8. cost = 0.22 + 0.92 = 1.14. gross = (1 - 1.14) * 8 = $-1.12. fees: ceil(0.07*8*0.22*0.78)=0.1 + ceil(0.07*8*0.92*0.08)=0.05; total $0.15. net = $-1.27 = -15.88c/contract.
- F4: legs YES GAME-FTC @0.21 (sz 17.10) + NO SPREAD-FTC2 @0.94 (sz 4605.24). q = min(17.10, 4605.24, 100) = 17.10. cost = 0.21 + 0.94 = 1.15. gross = (1 - 1.15) * 17.10 = $-2.5650. fees: ceil(0.07*17.10*0.21*0.79)=0.2 + ceil(0.07*17.10*0.94*0.06)=0.07; total $0.27. net = $-2.8350 = -16.58c/contract.
- F5: legs NO GAME-TIE @0.76 (sz 27369.83) + NO GAME-LPO @0.45 (sz 15.01). q = min(27369.83, 15.01, 100) = 15.01. cost = 0.76 + 0.45 = 1.21. gross = (1 - 1.21) * 15.01 = $-3.1521. fees: ceil(0.07*15.01*0.76*0.24)=0.2 + ceil(0.07*15.01*0.45*0.55)=0.27; total $0.47. net = $-3.6221 = -24.13c/contract.

## (c) Net > 0 trades

None in either pass. Nothing to carry into pass 2.


## Observations

- The moneyline YES basket was the tightest identity: BOUVIK summed to exactly 1.01 at the asks in both passes (0.65+0.23+0.13), LPOFTC to 1.02 (pass 1) / 1.02 (pass 2). The NO basket in LPOFTC pass 2 cost 2.01. A 1c over-round plus ~3-5c of taker fees per basket leaves every identity negative.
- Displayed sizes of 0.01 contracts sit at many tops of book (e.g. BOU YES bid, LPO YES bid pass 1, several spread/total asks). With q that small, the per-leg fee floor of 1c dominates and the per-contract net is hugely negative (e.g. -302c on the q=0.01 NO baskets); those are size artefacts, not near-misses.
- BENOFI: moneyline and the OFI spread rungs and over 1.5 / 2.5 were all pinned (0.99 no ask or 0.01 no bid) so families 1, 2 and 5 had no eligible trades; 7 rungs excluded each pass.
- Books changed between passes (e.g. BENOFI BEN6 bid 0.26 -> 0.29, BOU2 0.34/0.35 -> 0.32/0.34, LPOFTC tie 0.23/0.24 -> 0.24/0.25), but no change opened a monotonicity or exclusivity violation.
