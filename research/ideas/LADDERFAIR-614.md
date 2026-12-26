---
id: LADDERFAIR-614
title: Longshot-NO carry on gold/silver ladders (YES priced 0-10c, last 2 h) - the one "unproven" cell on the fund scan is one sign of a pattern that flips across horizons - NOT BUILT, dated re-test
family: ladderfair
desk: P6
mandate: P6
author: Quant P6 (bell A, claim quant:P6:2026122605)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
Sell the tails (buy NO) on KXGOLDD/KXSILVERD/KXGOLDW/KXSILVERW rungs priced 0-10c in the last two hours before the close: retail pays for lottery strikes and the hourly vol the ladder implies exceeds what the metal does in the last 2 h.

## Mechanism (who is on the other side)
Retail lottery buyers of upside strikes (KXGOLDDIRY T4000-T4200 traded 107k/27k/20k contracts at 1-3c per the 12-25 year-end note). Not measured on the daily/weekly rungs.

## Evidence (research/calibration/history.json, `python3 scripts/calibration.py --history --series KXGOLD`, run 2026-12-26 05:2xZ; 1 scan, nothing re-fitted)
Cell price 0-10, NO side, net of the taker fee, per contract, by horizon to close (hit = share of observations that resolved YES, mid = mean YES mid):
- KXGOLDD: 0-2h +2.34c (mid 3.1, hit 0.000) | 2-6h -1.70c (hit 0.043) | 6-24h +1.39c (hit 0.010) | 24-72h -1.62c | 72h+ -2.70c.
- KXSILVERD: 0-2h +2.12c (hit 0.000) | 2-6h -1.61c (hit 0.040) | 6-24h +1.65c | 24-72h -0.26c | 72h+ +3.11c.
- KXGOLDW: 0-2h -4.21c (hit 0.0625) | 2-6h +2.40c | 6-24h -4.81c. KXSILVERW: 0-2h +1.28c | 2-6h +2.45c | 6-24h -4.43c.
- Fund scan verdict: `NO KXGOLDD 0-2h 0-10: 48 events, +2.40c, t 9.13` is listed as **unproven** (no event in the cell has lost yet), 0 candidates; 180 tests, threshold t 3.64.

## Why it is not built
The sign flips between neighbouring horizons of the same series (gold daily +2.3c at 0-2h, -1.7c at 2-6h, +1.4c at 6-24h, -1.6c at 24-72h): a carry with a real mechanism would not alternate by horizon. The 0-2h cell is the one with no loser yet, among 20 gold/silver cells I looked at, and its mid is 3.1c, so zero YES hits in a few dozen events is within chance at that price (P(no hit) per event about 0.97, over 48 events about 0.23). The gold weekly 0-2h cell lost -4.21c on 1 hit in 16. Carry on 1-3c of premium against a 97c loss on each tail event, in nested rungs (one bet per close), cannot show an edge until it has lost once.
Spread and fee: the NO fee on a 97c fill is 1c (ceil); the cell's +2.3c is already net of it.

## Kill condition (pre-declared)
Re-open only on RECORDED frames (depth known): >= 30 daily closes with the 0-2h 0-10 cell, at least one YES hit inside it, same-sign NO net >= +1c in BOTH halves of the dates, and the neighbouring 2-6h cell not negative at t < -2. Dated re-test: first week of 2027-02 (the same date as LADDERFAIR-613). Any bot from it would carry a Wrong-if: "after 20 closes the NO side nets <= 0 after fees or one tail loss exceeds the cumulative premium".

## Risks and failure modes
Selected sample (one-sided quotes dropped, and rungs with no bid are exactly the lottery strikes), closing-hour candle quotes (history frames carry no sizes), correlated gold/silver closes, and 20-cell looking: nothing here is a seat.

## Sources (each opened by the author; the reviewer opens them again)
research/calibration/history.json and history.md (generated 2026-12-26 00:43Z), `scripts/calibration.py --history --series KXGOLD / KXSILVER` (run today), research/notes/p6-hist-pit-2026-12-25.md, research/notes/p6-yearend-median-gap-2026-12-25.md.
