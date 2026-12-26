---
id: SPREADMR-222
title: KXWTI daily ladder after the ~19:30Z ICE settle print (market stays open to 23:30Z): buy the already-decided side - REJECTED, the winning side has no seller on 626 of 636 rung-frames, 10 asks shown, 1 cell of 4 events pays 1c net with 100+ contracts, blind replication identical
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-26 bell E)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
KXWTI daily rungs settle on the ICE WTI daily settlement (public about 19:30Z, 2:30 PM ET; LESSONS P1-03) but close 23:30Z from the 12-18 event on. If the ladder is slow to reprice after the print, buying the decided side below $1 is a taker edge with event-contract fees (1c) instead of the 25-31 bp perp wall. Mechanism needed: a quoter who leaves stale offers on a decided rung. Not in P2's spread mandate strictly; measured because the note of 2026-12-26 bell B flagged it for a check and nobody had run it.

## Result (research/notes/p2-wti-postprint-2026-12-26.py, recorded 30-minute frames, 4 resolved events 12-21..12-24)
- 636 rung-frames from 19:45Z to the close. Winning-side ask present on **10** (626 have no seller on the decided side, so the ladder is repriced). First frame after the print is 19-20 min on 12-22/23/24 and 44 min on 12-21.
- Asks shown: 0.97 x2, 0.98 x4, 0.99 x4. Net of the taker fee (1c each): **+1c on three, +2c on two, 0 on five**, all 5 positive cells on one event (12-21, nested rungs T81.49/T81.99 are one bet). Displayed size at those cells: 264, 13, 10 and 25 contracts, and 0.01 on the 2c YES cell. Only one cell has >= 100 contracts shown (12-21 20:14Z, T81.49 YES 0.98, 264, net 1c = $2.64 gross edge).
- 12-22, 12-23, 12-24: nothing at or below 0.99 that clears the fee after 19:49Z.
- Blind replication by a subagent that read none of the notes (own code, own fee arithmetic): identical counts and cells. It noted the 19:43Z frame of 12-21 (13 min after the print, excluded by the 15-minute rule) shows asks of 0.95-0.96 (size 5.4 on T81.49), so any edge lives in the first 10-15 minutes after the print, which 30-minute frames cannot see.
- Not tested and not testable yet: the 19:30-19:50Z window. `data/fine/` only holds the last 3 h before a close (20:30Z for this series), so even the fine frames start 60 minutes after the print.

## Wrong if / next
Rejected: no seat, no bot. Re-open only if, on frames through 2027-01-08 (about 8 more events), at least 3 events show a decided-side ask <= 0.98 with >= 100 contracts displayed on >= 2 frames at least 30 minutes after the print (the fine frames cover 20:30Z on, from the 12-28 event). The first 15 minutes after 19:30Z is a different claim and needs 2-minute frames from 19:25Z, which is an Engineering request, not a P2 build (the ladder is P1's series).
