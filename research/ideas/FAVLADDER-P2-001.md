---
id: FAVLADDER-P2-001
title: KXDIESELD mid-priced rung YES three hours before the AAA close (a lead, board only)
family: favladder
desk: P2
mandate: P2
author: Quant P2
status: gated
claimed_by: P2
created: 2027-01-01
---

## Hypothesis
Three hours before a KXDIESELD daily closes, the rung priced 50-75c for YES wins more often than its price (in sample 0.88 hit against a 65.4c mean mid).

## Mechanism (why the edge exists and who is on the other side)
A claim, not proven. The AAA national average moves a fraction of a cent a day, so by three hours out the print is mostly known, but takers still price the mid rung as if the last hours could carry the level across the strike. The bot is the other side of those takers: one YES buy at the ask per event, held to the print. The mirror (NO on 25-50c) is negative (-4.99c, t -0.51), so this is a one-sided favourite premium and not a width error.

## Markets and data
- KXDIESELD (daily AAA diesel ladder). Hourly candle closes from Kalshi history (size unknown) and recorded books.
- Clock: slow (30 min); the window is 2.5-3.5 h before close.

## Expected edge net of fees and spread, and capacity
cell.py 2027-01-01 (`--tried 798`, placebo KXAAAGASD): +18.62c a contract after the taker fee, t 2.75, 3 losing of 23 close days, worst -69.5c, halves +12.54 / +24.21. A blind replication from the cell definition alone: +18.39c, t 2.73. Fee at 67c is about 1.5c. History replay of the gated file: 23 bets, 20 won, t 2.72, with 20 contracts ASSUMED per quote. Recorded books: 0 qualifying rungs on 6 events, so no size has been seen. Capacity is unknown.

## Kill condition (pre-declared)
Board unit is the forward close day. Drop the file and never re-register this cell if, after 20 forward close days with a bet, the mean is not above 0 after fees, or 3 of any 10 consecutive bets lose. A board t under 3.12 at 60 close days with a mean under half of 18.6c also closes it. No seat before the board reads it.

## Risks and failure modes
- One horizon only: 1 h t 0.47, 2 h t 1.21, 6 h t 0.44. One series only: KXAAAGASD placebo -2.60c.
- The scan looked at 798 cells and its own bar is t 3.84, so this is a lead under the bar (t 2.75). Eight cells in the blind replication's own family of 4 horizons x 2 sides also put it near p 0.05 after correction.
- Short tail: a win pays 24-44c, a loss costs 55-70c, so the 3 losses matter more than the t.
- The hold-out cannot test it: 19 diesel close days, about 3 with a bet (CANNOT PASS). No look was registered or spent.
- Candle-only evidence: no recorded two-sided book has had a qualifying rung, so the quote and its size may not exist (same trap as LESSONS on candle quotes).
- Overlaps the P4 (FW-P4-002, gasoline 3 h favourite) and P8 (FW-P8-002, diesel 2 h shoulder NO) cells in family, not in rung or side.

## Sources
- research/notes/p2-dieseld-yes-50-75-3h-cell-2027-01-01.md (cell.py output)
- research/notes/p2-dieseld-3h-blind-replication-2027-01-01.md (blind replication)
- research/leads/latest.md (row 9 of LEAD UNDER THE SCAN'S BAR, generated 2027-01-01 06:55Z)
