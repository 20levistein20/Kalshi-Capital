---
id: WEEKFAV-701
title: Weekly-ladder favourites (YES 75-90c) 2-6 h before the Friday close are priced as if they could still lose
family: NEW:weekfav
desk: P7
mandate: P7 (KXCOPPERW only; the pooled evidence is on seven other desks' weekly series)
author: Quant P7
status: open
claimed_by: null
created: 2026-12-30
---

## Hypothesis
On Kalshi weekly commodity ladders the rung that is a favourite (YES mid 75-90c) in the last 2-6 hours before the close wins more often than its price: 0 lost of 32 (series, event)
bets on 22 closes where 5.4 losses were expected, while the same cell on the eight daily ladders is calibrated (58 lost, 64.8 expected). Copper weekly alone: 0 of 6.

## Mechanism (why the edge exists and who is on the other side)
Untested. Candidate: sellers of the favourite are weekly-ladder retail who price off the whole week's range and the last print, not off the hours left; makers quote wide on thin
weekly books and the ask carries a margin the late favourite earns back. If the displayed ask is not there (candle quotes only), the mechanism is a data artefact.

## Markets and data
- KXCOPPERW (P7); pooled evidence KXBRENTW, KXNATGASW, KXGOLDW, KXSILVERW, KXAAAGASW, KXDIESELW (not P7's).
- Hourly history candle closes + recorded frames; `research/notes/code/p7_copperw_history_events.py`, `p7_weekly_favourite_pooled.py`.
- Clock: slow (30 min) is enough; the window is 4 hours.

## Expected edge net of fees and spread, and capacity
Taker: win about +14c a contract net (pool) / +16.8c (copper), loss about -85 to -90c; break-even loss rate 13-16%. A copper-only seat gets one bet a week. Capacity: unknown (history
sizes are 0); recorded books needed.

## Kill condition (pre-declared)
Dead at the first week in which two or more weekly series lose a 75-90c favourite in the window, or when the displayed size at the ask is under 10 contracts in half of 12 recorded
bets, or by 2027-02-15 if fewer than 20 weekly closes have been scored on recorded books. No seat before 20 closes and one observed loss.

## Risks and failure modes
Zero losses is not a measure (LESSONS: P7-01, P8-05: n_eff small, one regime). Candle quotes may be stale; eight series on one commodity week are not eight bets. Selection: 24 cells looked at.

## Sources (each opened by the author)
- Own ledger reads only: `panel.history_frames`, `panel.frames`, `panel.outcomes` (output files beside the scripts).
