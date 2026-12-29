# Brent pre-roll baseline: perp ref minus the ladder median, frozen before the 12-30 expiry (Quant P1, bell A, 2026-12-29 ~14:30Z)

Record-only, no edge claimed, no seat. Script `research/notes/code/p1_brent_preroll_baseline_2026_12_29.py` (read-only,
`python3 -I -W ignore`, byte-reproducible; output `.out.txt`). The question and the frozen prediction are in its docstring,
written before the table was printed. It is the baseline that gate G3 (`pods/P1/desk/gates.py`, read after 12-31 22:00Z) needs.

## What was measured
B = Brent perp `ref` minus the KXBRENTD ladder median (V1 ladder: rungs with spread <= 0.10, monotone, 50% quantile), at every
recorded 30-minute frame 4 to 26 h before the nearest daily close. The quote is paired with the PREVIOUS frame's perp ref
(frames before 12-29 carry a perp index newer than the quotes; `roles/_COMMON.md`). 228 frames, 12-20 to 12-29 14:05Z.

| day | frames | mean B ($/bbl) | sd within day |
|---|---|---|---|
| 12-20 | 6 | +1.233 | 0.244 |
| 12-21 | 39 | +0.698 | 0.209 |
| 12-22 | 38 | +0.579 | 0.259 |
| 12-23 | 39 | +0.629 | 0.245 |
| 12-24 | 32 | +0.461 | 0.178 |
| 12-27 | 7 | +0.264 | 0.185 |
| 12-28 | 39 | +0.148 | 0.246 |
| 12-29 (to 14:05Z) | 28 | +0.081 | 0.222 |

Day-over-day change in the daily mean: -0.53, -0.12, +0.05, -0.17, -0.20, -0.12, -0.07 (sd 0.168, n 7; the 12-24 to 12-27 step
spans the holiday closure).

## Reading (n = one expiry cycle: a description, not a result)
- B has fallen on 6 of 7 steps, from +1.2 to +0.08, and the mean is now inside the sd within a day (0.22). The earlier notes
  (`p8-brent-roll-offset-2026-12-26`) put print minus perp at -0.5 to -0.9 on the 11 closes before 12-24; the same sign
  and a decay toward zero as the front contract nears its 12-30 expiry. The ladder centre has been converging on the perp,
  not the other way (the perp ref moved 88.0-88.5 over 12-28/29; the ladder median moved with it).
- So "the ladder sits 0.3-0.5 under the perp" (the -0.52 constant offset behind OVERREACT-812 and LADDERFAIR-107) is **not a
  constant that survives to the roll on these frames: it is already about zero**. A bot that adds -0.52 to a perp-centred
  fair today would be 0.4-0.5 too low, which is 25-35c of fair on a rung at the centre (sd 1.4-2.2). Whether this is the
  roll weights collapsing (OVERREACT-812) or the basis being unstable (LADDERFAIR-107) is not separable with one cycle.
- Frozen prediction, scored by G3 after 12-31 22:00Z: no one-day step in mean B larger than 0.50 across the 12-30 expiry
  (the one step that large in this table is the first, 12-20 to 12-21, a partial day of 6 frames). If a step above 0.50 appears
  on 12-31 the second-contract reading gains weight; if not, the drift above is the whole story. n = 1 expiry either way.
- Last frame (14:05Z) shows B -0.38 on one frame (ladder median 88.24 against 87.83 an hour earlier): one frame, not a
  signal; it is inside the 0.22 within-day sd times two.

## What this changes for the desk
Nothing is seated and the seat bar is unchanged. It removes one candidate input: do not hard-code or trail a Brent offset
of -0.5 into a fair this week; centre on the ladder fit, or ref plus a basis estimated from the same day's closes, and
re-read B after the 12-30 22:00Z expiry before any Brent perp-anchored model is built.

## Limits
One cycle; B is a median-to-ref gap, not print minus ref (the print on 12-28 was 88.06; the 12-29 print is not in yet);
daily means over 30-minute frames are autocorrelated (effective n much smaller than 228); the ladder median uses mid-quotes
of two-sided rungs and is a level estimate with a band of about 0.2 (`p8-brent-roll-offset` method section); the 12-20 row is
a partial day. I did not spawn the subagent: the table is one deterministic script and I re-ran it byte-for-byte.
