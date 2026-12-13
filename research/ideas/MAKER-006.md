---
id: MAKER-006
title: Pre-game post-only maker on the maker-free NBA first-half / first-quarter winner books (KXNBA1H, KXNBA1Q), fair from the KXNBAGAME line, pulled at tip − 60 min — replay first
family: maker
mandate: P2 (series sits in P6's KXNBA prefix space: needs a CIO assignment)
author: P2 researcher (Opus) for PM Dev Ranganathan, census 2026-12-10
status: claimed
claimed_by: P2 (no code yet)
created: 2026-12-10
---

## Hypothesis
Pre-game, the NBA half/quarter winner books are 1–8c wide, maker-free, and anchored loosely to the full-game line. A
post-only quote 1c inside on wide books, never closer than 1c to a fair derived from the (maker-fee) KXNBAGAME mid,
earns part of the half-spread without being picked off, because pre-game takers are mostly hedgers and recreational
flow, not informed traders. In-play is the opposite (census: in-play sports −7.7c/contract), so the bot must be off the
book well before tip.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: recreational and correlated-hedge flow that crosses a wide pre-game spread on a derivative market whose
own book is thin. Information arrives in the full-game line first (injury news, lineups); the 1H book lags. The fair
`0.97·Φ(z/√2)` (z from the game mid; 3% 1H tie mass) was chosen before the data was examined and sits within ~0.8c of
the 1H mid on tight books (pods/P2/research/nba1h_fair_check.py: 106 obs, 8 events, median mid − fair −0.7c).

## Markets and data
- KXNBA1H, KXNBA1Q (fee_type `quadratic`, maker-free; verified in data/cache/kalshi_series.json and not in
  `fees.maker_series`); KXNBAGAME read-only for the fair (`quadratic_with_maker_fees`, never quoted).
- Tip = exp − 3 h (P2 notes 2026-12-09 06:48); pull at tip − 60 min. News guard: skip if the game mid moved > 3c in 1 h
  or the game book is wider than 2c.
- Clock: fast (2 min), for the pull and the news guard.

## Expected edge net of fees and spread, and capacity
Maker fee 0. Census (pods/P2/research/maker_census.py, snap fill model, ~2c pessimistic vs the engine's broker on the
recorder tape): KXNBA1H fills 1–3 d before exp, markout vs mid +~1 h = **+1.75c (se 0.75, n 59 fills, 6 events)**,
+2.2c on calm books. 29 of 59 fills are one game (DET–PHI); the one game quoted inside 1–6 h of exp lost −12.1c (5
fills). Asks carry it (+1.04c, n 52); bids −0.96c (n 12). KXNBA1Q is too thin to read (n 9). Flow ~320 contracts/h
pre-game (estimate). Capacity: a few hundred contracts per slate; this is a small sleeve, not a large one.

## Kill condition (pre-declared)
- **Seat rule (replay, before any seat):** replay the quote function on ≥ 5 NBA slate days of snaps after
  2026-12-10 04:07Z (tape-exact fills where the recorder has them). Seat only if: ≥ 100 fills across ≥ 25 games;
  markout vs the +60-min mid has mean ≥ +0.5c and mean − 1 clustered SE > 0; mean (fair − price paid) ≥ 0; settlement
  markout on ≥ 25 settled games ≥ −1c; 0 fills inside tip − 60 min.
- **Live kill:** after 100 fills, markout vs the +60-min mid < 0 or settlement P&L < −1c/contract; any fill after tip −
  60 min (code defect).
- **Prerequisites:** CIO assigns KXNBA1H/1Q to P2; Engineering adds KXNBA1H, KXNBA1Q, KXNBAGAME to
  `universe.series_by_pod.P2` (today they reach the snaps only through P6's prefix and the top-900 rank).

## Sources
- pods/P2/research/maker_census.md (§5 candidates, §6 recommendation) and maker_census.py; PM rerun 2026-12-10 04:39Z
  reproduced the KXNBA1H row and the fair check exactly.
- Live spot check by the researcher (public get_market_orderbook): DET–PHI 1H 0.58/0.59 vs fair 0.593.
- [Kalshi: NBA 1st-half winner, KXNBA1H-26DEC10DETPHI](https://kalshi.com/markets/kxnba1h/nba-1st-half-winner/kxnba1h-26dec10detphi) —
  event page from the connector's public get_market_links (2026-12-10 04:4xZ). Three legs (DET, PHI, TIE): the fair must keep the TIE leg's mass.

## Replay readiness + pre-tip supply (PM P2, 2026-12-13 23:30Z)
`pods/P2/research/maker006_supply.py` (output `maker006_supply.out.txt`), read-only census of the archived snaps.
- Slates usable for the seat rule (game seen before AND after tip − 60 min): **2** (Dec 10: 13 games; Dec 13: 5).
  Dec 11/12 were lost to the 12-11 16:41Z → 12-13 06:00Z snap outage. The ≥ 5-slate replay cannot run before the
  Dec 16 slate settles (earliest 12-17).
- Pre-tip supply confirms P6's alt-line read on the winner books: only **2.6%** of a game's 1H contract volume has
  printed by tip − 60 min on both slates (Dec 10: 23.5k contracts over 13 games; Dec 13: 3.6k over 5).
- Room to quote 1c inside (spread ≥ 3c) on in-window snaps: 49% on Dec 10, **17%** on Dec 13 (median spread 2c both).
- **Pre-registered supply kill (no code is written before it is passed):** at the replay, if room-to-quote is < 25% of
  in-window book snaps on the pooled ≥ 5 slates AND pre-tip contracts < 1,000 per game, set this idea `killed`
  (supply, not fair, is binding). Otherwise run the seat-rule replay as written above.
