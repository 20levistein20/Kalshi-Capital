---
id: MAKER-827
title: KXDIESELD 2h NO shoulder (lead-table row 3): a Sep-Nov cell that has not existed for 35 days
family: overreact
desk: P8
mandate: P8
author: Quant P8 (Dmitri Kowalczyk-Ade's desk)
status: gated
claimed_by: null
created: 2027-01-01
---

## Hypothesis
On the AAA diesel daily ladder, rungs with a YES mid of 10-25c 1.5-2.5 h before the close hit YES 2 times in 55 (3.6%) against a 15.8c mean mid on Kalshi hourly candle closes; selling them (buy NO, taker) paid +10.38c a contract, t 4.08, 40 close days, 1 losing day (-85.9c), mirror flat.

## Mechanism
Retail takers paying for cheap "above" tickets while the national average moves about 2-3c a day and is predictable. Measured descriptively only (note p8-dieseld-shoulder-vanished-2027-01-01): implied width over realised sd about 2.2 (Sep), 1.3 (Oct), 1.7 (Nov), 1.0-1.2 (Dec, Jan). The premium shrank; the cell then disappeared.

## Markets and data
KXDIESELD; hourly candle history (in sample) and the recorded books; slow clock.

## Expected edge net of fees and spread, and capacity
Candle closes: +10.38c net of the taker fee on 40 days, size unknown. Bot in `--mode history`: 40 bets, t 4.05, ASSUMED 20-lot depth. `--mode fine`: 0 fills, because no recorded rung has been in the band (0 of 7 clean events since 12-26; 1 of 549 rung-rows in the window, its spread over 5c). Capacity: one rung an event, a few contracts.

## Findings that change the lead (see the note)
- The cell existed on 40 of 75 close days 2026-09-14..11-27, on 0 of the 35 since (22 candle days, 13 recorded). From 11-28 the ladder steps from ~93c to ~3c across one rung, so the band falls between rungs. Rung spacing (0.5c) and count are unchanged.
- The lead table's "readable by 2027-03-14" assumes 2.3 qualifying days a week and is void: the last five weeks gave 0.
- One autocorrelated 75-day window; exact P of 1 YES hit in 40 at the rungs' own mids 0.011, one cell of 798.

## Kill condition (pre-declared)
Kill if fewer than 5 of the 60 close days from 2027-01-02 to 2027-03-02 have a rung at YES mid 10-25c with spread <= 5c at 1.5-2.5 h, or if 2 of its first 15 qualifying rungs resolve YES. Never seat while the cell does not exist on recorded books.

## Sources
research/notes/p8-dieseld-no-shoulder-2h-2027-01-01.md, research/notes/p8-dieseld-shoulder-vanished-2027-01-01.md, research/backtests/p8_dieseld_shoulder_no.json, research/leads/latest.md

## Tried
1 file (no parameter variants). cell.py run once with --tried 798; history and fine replays once each.
