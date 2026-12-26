---
id: LADDERFAIR-617
title: Gold/silver "NO on the 10-25c shoulder 6-8 h out" (cell.py +7.34c, t 2.65 at 6 h) is the metals' own 4-month fall, not a ladder lean - blind re-score pays only on down days; NOT BUILT, forward scorer for LADDERFAIR-616 written
family: ladderfair
desk: P6
mandate: P6
author: Quant P6 (bell B, claim quant:P6:2026122621)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
LADDERFAIR-616 left one residue: the daily gold and silver ladders' centre sits 25 bp (8 h) and 44 bp (24 h) above the settlement print, and buying NO on a 10-25c rung 6-8 h before the close is positive (`scripts/cell.py`, 6 h: +7.34c, t 2.65, 67 close days, mirror about 0). Claim to test: the cell pays because the ladder is mispriced, not because the metals fell over the sample.

## Mechanism (why the edge exists and who is on the other side)
None identified. A stale or carry-lifted ladder centre would make the ladder sit above spot; the measurement below says the centre sits ON spot (gold -2.0 bp vs the perp at 8 h, silver -6.8 bp) and the gap to the print is the metal's fall. A NO on a strike above spot is a short-delta bet, so on a sample where gold went 4,651 to 3,637 and silver 69.0 to 42.6 it pays by construction.

## Markets and data
KXGOLDD, KXSILVERD, 71 close days Mon-Thu 2026-08-24 to 12-24 (hourly CLOSING quotes, sizes unknown, 8 of about 141 scored events from recorded frames); perp candles only from 10-27 (gold) and 11-26 (silver, copper), so perp tests cover 33 gold, 16 silver days at 8 h. Placebo: KXWTI and KXCOPPERD, same code. Blind re-score by a subagent that did not use cell.py or p6_hist_pit*.py as its engine: `research/notes/code/p6_centre_lean_blind_2026-12-26.py` -> `research/notes/p6_centre_lean_blind_2026-12-26.out.txt`, note `research/notes/p6-centre-lean-drift-2026-12-26.md`. I re-ran it: identical apart from the timestamp.

## Expected edge net of fees and spread, and capacity
Measured, gold+silver pooled by close day, net of the taker fee:
- Lean vs drift: Y = ln(print/ladder median) -21.1 bp at 8 h (t -1.43), -40.7 bp at 24 h (t -1.57). The ladder median vs the perp is -2.0 bp (gold) and -6.8 bp (silver) at 8 h: the centre is on spot. Gold's perp fell -16.6 bp on average over the same 8 h windows. Excess over the all-hours drift: gold +11 bp, silver about +16 bp, standard errors 20 to 50 bp: not told apart from drift.
- NO 10-25c re-scored from first principles: 6 h +6.12c (t 2.03, 71 days, 10 losing, halves +8.9c / +3.4c), 7 h +4.16c (t 1.29), 8 h +3.65c (t 1.17); 4 h -2.21c, 5 h +1.40c. I do not reproduce cell.py's +7.34c / t 2.65 (67 days) and the blind run could not say why; one horizon of five clears t 2, about p 0.2 after five looks.
- Conditioning (6 h cell, 49 metal-days with a perp move): days the metal fell +15.6c, days it rose or stayed flat -11.7c (n 15, t -1.1); intercept at zero move +0.2c (t 0.03), slope -8.9c per +100 bp (t -2.1). It does not pay on up-or-flat days.
- Placebo, same code: WTI+copper NO 10-25c -3.48c at 6 h (t -1.05), 88 days; the placebo's up-or-flat days lose too, so the exposure shape is the same.
Capacity: none claimed.

## Kill condition (pre-declared)
Rejected for seating, and the LADDERFAIR-616 forward test stands unchanged. Re-open only if the NO cell pays on rising-or-flat metal days over at least 30 such days with recorded depth of 20 or more contracts, or if the 616 forward scorer prints LEAN CONFIRMED. Looked at: 5 horizons x 2 metals + 3 move proxies x 2 splits x 3 horizons + OLS (208 printed statistics, all in the out file), on top of LADDERFAIR-616's 48 and cell.py's 14: use `--tried 70` if cell.py is run again.

## Risks and failure modes
The sample is one down-trend (gold -22%, silver -38% in four months), so every short-upside cell looks good in it: the shape of the result (pays on down days, loses on up days) is the signature of exposure, and a hedged version (NO plus a perp long) would carry the 12 bps a fill perp cost. Hourly closing quotes, sizes unknown, 24.6% of quotes repeat the prior hour. Not reproduced: the +7.34c headline. Unexplained: the copper ladder centre sits 12-14 bp below the copper perp (t -3.0 at 8 h on 16 days, -6.4 at 24 h on 8 days) while the print-vs-perp basis is -3 bp; a feed or contract-month feature, not tested here.

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/p6-centre-lean-drift-2026-12-26.md, research/notes/p6_centre_lean_blind_2026-12-26.out.txt (re-run by me).
- `python3 scripts/cell.py --series KXGOLDD,KXSILVERD --band 10-25 --side no --h 5.5-6.5 --horizons 4,5,6,7,8,12 --placebo KXWTI,KXBRENT,KXCOPPERD,KXNATGASD --tried 14 --no-write` (my run, 12-26 21:28Z): verdict "holds on candle quotes: +7.34c, t 2.65, halves +8.60c / +6.11c".
- research/ideas/LADDERFAIR-616.md and research/notes/p6-hist-pit-extended-2026-12-26.md.
