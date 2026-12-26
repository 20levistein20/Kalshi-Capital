---
id: LADDERFAIR-322
title: Natgas daily ladder, YES on the 75-90c rungs at the candle 6 h before the close - +11.19c t 3.74 on 36 close days but a one-clock-hour pocket not told apart from luck (best-of-12-hours p 0.23); PARKED, one forward test on recorded frames
family: ladderfair
desk: P3
mandate: P3
author: Quant P3 (bell B, 2026-12-26, helper study)
status: parked
claimed_by: null
created: 2026-12-26
---

## Hypothesis
KXNATGASD rungs priced 75-90c YES about 6 h before the close (11:00 ET, whatever the close in UTC) are underpriced:
buy YES at the ask and hold to settlement.

## Mechanism (why the edge exists and who is on the other side)
None established. Pre-registered candidates (research/notes/p3-natgas-6h-yes-2026-12-26.prereg.txt): the Thursday
EIA print (dead: Thu +9.65c n 11, non-Thu +11.86c n 25, permutation p 0.54); a stale or wide candle quote (dead:
traded and untraded rungs both ~+10.9c); a ladder centre biased low against the print (partly: print minus the
ladder's interpolated median at 6 h is +1.60c, t 2.05, n 38, and it explains about 0.8 of the gross gain, but it is
positive at 11 of 12 hours, absent on Thursdays, and rests on a few big up days). A diesel ladder shows a pocket of
the same shape (+11.16c, t 2.78) with no natgas mechanism. Nobody is named on the other side.

## Markets and data
- KXNATGASD (YES mid 75-90c rungs), Kalshi hourly candle closes 2026-09 to 12-17, `scripts/cell.py`; size unknown.
- Clock: slow. The close was 21:00Z through 2026-10-29 and 22:00Z from 11-02, so "6 h" is 15:00Z on 21 of the 36
  days and 16:00Z on 15; the literal 16:00Z cell on the same days is only +1.24c.

## Expected edge net of fees and spread, and capacity
+11.19c a contract net of the taker fee (candle quotes), 2 losing days of 36 (-52.6c, -69.1c), break-even loss share
20.2%, observed 5.6% (Clopper-Pearson 95% upper 16.5%). The recorded books show 500 displayed at these rungs on 4
days, which is displayed size only. 4 wins in 4 recorded days is no evidence (probability 0.80 at the observed loss rate).

## Why it is parked, not built
- Looks: 91 cells, windows, bands and pools have been read around it (14 before this study, 77 in it).
- Best of 12 hours: 6 h ranks 1 of 12 by t; a within-day permutation p for "the best of 12 reaches 3.74" is 0.225.
- Against a calibrated-ladder null the cell's p is 0.0045, which is 0.054 after the 12 hours and about 0.41 after 91 looks.
- Neighbours: 5 h +0.99c, 4 h +5.57c, 7 h +4.58c, 8 h +2.96c; the mirror (NO 10-25c) is -2.7c; no price band below 25c pays.
- The "t 0.2 at --h 5-7" the lead quoted is the 5 h candle (cell.py takes the newest frame in the window), not a
  widened 6 h cell, so it is a neighbour comparison and not a robustness test.

## Kill condition (pre-declared)
Do not seat. Forward test only: score the recorded frame 5.5-6.5 h before each KXNATGASD close from 2026-12-28 on
(`python3 scripts/cell.py --series KXNATGASD --band 75-90 --side yes --h 5.5-6.5 --tried 91`, recorded section) and
the study script unchanged. Dead if after 20 further close days the net is not above 0 or 3 of the first 10 lose;
alive enough to build a capped Rookie only with both the forward result positive AND at least 20 forward days.

## Risks and failure modes
Short-tail: 34 of 36 wins pay +11 to +21c, the 2 losses cost 53-69c. A t of 3.7 is what this looks like before its
third loss. LESSONS: a lead named by a scan and read through dozens of variants is not an edge until it has been
forward-scored.

## Sources
- research/notes/p3-natgas-6h-yes-2026-12-26.md (and .prereg.txt, .py, .out.txt): the study, byte-reproducible, 50 s.
- research/notes/last-hour-shoulder-2026-12-26.md: where the lead was first seen in passing.
