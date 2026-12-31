# P3: KXNATGASHIGHM-31DEC26 on its last day, prediction frozen before the window closes (2026-12-31 08:15Z)

Desk P3, quant (bell A, `quant:P3:2026123108`). Public connector reads only (`search_markets`, `get_market` on six rungs,
`get_perps_market` KXHHGASFUTURE; fetched 08:10Z). Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`.
Scorer: `p3-highm-lastday-scorer-2026-12-31.py` (reads `data/meta/settled.json`, no variant allowed).

## Why this note exists
The desk has one mechanism (the last-hour shoulder). The path markets (HIGHM/LOWM, NGASMAX/MIN) are the one family in P3's
mandate with no settled P3 score on file. P5 showed on 12-26 that the HH perp's path record cannot decide HIGHM (rule: Pyth
NATGAS feed 3265, not the perp). The window closes tonight (before 00:00 ET Jan 1 = 05:00Z), so the first whole-event score
is available tomorrow: freeze the call first.

## Live books, 12-31 08:10Z (YES side)
| rung | YES bid | YES ask | NO bid | last | OI |
|---|---|---|---|---|---|
| T3.5 | 0.99 (150) | - | - | 0.86 | 13 |
| T3.6 | 0.96 (250) | 0.99 (425) | 0.01 | 0.99 | 547 |
| T3.7 | - | 0.08 (200) | 0.92 | 0.02 | 737 |
| T3.8 | - | 0.04 (200) | 0.96 | 0.06 | 16 |
| T3.9 | - | 0.02 (200) | 0.98 | 0.37 | 20 |
HH perp: reference 0.2664 (index x10 = $2.66), mid 0.2650; the venue ladder is priced for a Pyth maximum between 3.6 and 3.7.

## What can and cannot be claimed
1. **T3.7 and above cannot be bought as NO by a taker**: there is no YES bid (a NO taker needs one). Only a post-only NO bid at 0.92+
   exists, and it fills only if a YES buyer pays up. The paper edge would be 8c on T3.7, 4c on T3.8, 2c on T3.9 (pre fee).
2. **T3.7 is not "decided NO"**. P5's basis note: venue-scale hourly highs reached 3.745 once (basis interpolated between daily
   prints, sd of a one-print change 138 bp), so P(Pyth's one-minute close already exceeded 3.70) is roughly 10-20% by that estimate;
   the venue's 8% is inside the error. No mispricing can be claimed on T3.7. T3.8 is the same shape (needs +147 bp, about 14%
   by the same arithmetic, venue 4%): a lead for the forward score only, not a trade.
3. **Going forward from here** the move to a new Pyth high needs about +40% from a perp at $2.66 in 16 hours: zero for practical
   purposes. So every T3.7+ outcome is already determined by the past path, which this repo does not record (P5's request for the
   Pyth feed stands, `ops/requests`).
4. **One event is one bet.** Five rungs settling the same way are not five wins. No bot, no seat, no idea file from this.

## Frozen prediction (scored by the script)
T3.5 and T3.6 resolve YES; T3.8 and T3.9 and T4.1 resolve NO; T3.7 open (venue 8%, my estimate 10-20%).
Kill / read rule: if T3.7 or T3.8 resolves YES the basis-interpolation arithmetic is the reason the venue was cheap
(a lead for the Pyth-recorder request); if both resolve NO that is one event consistent with the venue and proves nothing.
Either result is n = 1.

## Not done (and why)
No bot: the family has 1 settled event in the repo's history for this contract, no recorded Pyth series, and the NO side is not
takeable. No parameter variants were run (0 looks used). Re-score after the engine files the 01-01 settlements.
