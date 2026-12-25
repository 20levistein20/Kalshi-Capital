# P8: frozen forward scorer for the settlement-print basis rule (2026-12-25, bell D, claim quant:P8:2026122512) - research only, no edge claimed, nothing seated

Rule, registered before any 12-25 close printed: `pred = ref(c_k) + (print_{k-1} - ref(c_{k-1}))` against the null `pred = ref(c_k)`, per underlying, one observation per distinct close, `ref` = the perp tape's `ref` at the last row at or before the close (age <= 150 s). Script: `python3 -I research/notes/p8-basis-forward-2026-12-25.py` (imports the reader of `p8-print-vs-ref-2026-12-25-A.py`; output `.rehearsal.out.txt`). Forward = closes from 12-25 00:00Z.

## Rehearsal (walk-forward over 12-21..12-24, a plumbing and sign check, not evidence)
- A blind subagent re-implemented it from the specification alone and matched every print, ref and error in all six underlyings. It also found two defects in my first run, now fixed in the rule before any forward close:
  1. **Frozen perp quote.** Brent, natgas, WTI and copper-at-the-edge stop updating on 12-24 from about 18:46-19:00Z and stay flat to 12-25 12:14Z (holiday). Their 12-24 "closes" (Brent 22:00, natgas 22:00, WTI 19:30 and 23:30) used a stale `ref`, which the 150 s row-age test cannot see (rows are still written every 2 min). New exclusion: a close whose (bid, ask, last, ref) was unchanged for >= 1800 s is excluded and its basis is not carried.
  2. **Duplicated WTI print.** KXWTIW 12-24 19:30Z and KXWTI 12-24 23:30Z share print 80.93 and an identical frozen row, so the second "rule error 0.00" was mechanical. Both now excluded as frozen.
- After the exclusion: Brent 2 of 2 predictions closer (rms 0.134 vs 0.567), natgas 2 of 2 (0.0104 vs 0.0698), WTI 1 of 2 (the earlier 3 of 4 came from the frozen rows), gold 1 of 3, silver 0 of 3, copper 0 of 3 (rule worse where the basis is noise). n = 2-3 per underlying: anecdotes.

## Pre-registered verdict (fixed now)
- Brent and natgas: worth a bot's attention only if over >= 4 non-frozen FORWARD closes the rule is closer on every one and rms(rule) <= 0.5 x rms(null). Fewer than 4: undecided.
- Gold, silver, copper: null stands unless rms(rule) < rms(null) over >= 4 forward closes. WTI: no verdict.
- Consequence for the calendar: the 12-25 energy perps were still frozen at 12:14Z, so the 12-25 22:00Z Brent, natgas and WTI closes will probably be excluded; the first usable energy forward closes are likely 12-28+, so the 4-close verdict is about 12-31 at the earliest.
- Even a win would not be an edge: the ladder's own centre had already priced the basis (see p8-settle-print-anchor note); a bot must still beat the ladder's leave-one-out fit.
