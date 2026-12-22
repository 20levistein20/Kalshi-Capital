# P8: did the 12-21 daily ladders centre on the settled bracket? (2026-12-22, research, read-only)

Author: quant, desk P8 (bell D, claim quant:P8:2026122206). A measurement; it claims no edge and seats nothing.
Reproduce: `python3 -I research/notes/p8-ladder-vs-settle-2026-12-22.py` (no network, no writes; output `p8-ladder-vs-settle-2026-12-22.out.txt`, two runs byte-identical).
Closes the "Not done" item of `p8-settled-brackets-2026-12-22.md`: compare ladder-fit centres with the full-ladder brackets, silver and natgas included. Uses outcomes after the fact; it is a yardstick, never a rule.

## Method (fixed before any outcome was joined; no variants run)
Six 12-21 daily events (Brent, copper, gold, silver, natgas at 22:00Z; WTI at an ASSUMED 19:30:42Z print). For cuts of 180, 60 and 15 min before the source time take the newest recorded frame at or before it with at least 4 qualifying rungs (two-sided, spread <= 10c, mid 0.02-0.98). Fit mid = Phi((c-K)/w) by least squares. Compare c with the settled bracket (L, U] and score the rung mids against outcomes. Brackets and outcomes are those of the settled-brackets note.

## Result
| series | frame lead (min) at last cut | rungs | centre c | bracket | c vs bracket | perp ref/cs | c - ref |
|---|---|---|---|---|---|---|---|
| Brent | 137 | 4 | 88.545 | (88.5, 89] | inside | 89.09 | -0.545 |
| copper | 44 | 4 | 5.4905 | (5.48, 5.5] | inside | 5.4945 | -0.004 |
| gold | 106 | 4 | 3614.7 | (3618, 3628] | BELOW by 3.3 | 3613.7 | +0.98 |
| silver | 137 | 4 | 42.084 | (42, 42.25] | inside | 42.072 | +0.012 |
| natgas | 44 | 11 | 3.1337 | (3.130, 3.135] | inside | 3.218 | -0.084 |
| WTI | 18 (assumed print) | 4 | 81.512 | (81.49, 81.99] | inside | 81.52 | -0.008 |

- **Natgas is the clean case.** 44 min out, the ladder centred at 3.1337 inside a half-cent bracket while the perp ref/cs was 3.218: the ladder was right to 0.1c, the ref wrong by 8.4c. At 75 min the centre was 3.1343, at 198 min 3.1518 (above by 1.7c). A ref-based natgas fair carries about 8c of fake edge; the ladder carries none. Same direction for Brent (centre 0.55 under ref, bracket 0.32-0.82 under ref).
- **The only misses are timing, not basis.** Gold's frame is 106 min old and the centre tracked the perp (c - ref +0.98); gold then rose into the bracket. At 180 min Brent was 9c below and natgas 1.7c above the bracket; WTI 31c below at 79 min (before the assumed print). Which of these is information that arrived later is not separable on one day.
- **Rung pricing:** pooled Brier 0.064 (61 rungs, 180 min), 0.058 (40, 60 min), 0.048 (31, 15 min) against 0.250 for a flat 0.5. The fall with the cut is partly sample composition: Brent, gold and silver have no newer frame with 4 qualifying rungs, so their 60 and 15 cuts are the same 106-137 min old frame (printed in the lead column). In-band rungs (mid 0.05-0.95) at the 60 cut: n = 24, mean mid 0.481, YES rate 0.583 (5 of 6 events above their mid; natgas -0.04). Six clusters, frames 75-137 min old: a sign, not a test, and it mostly reflects the move after the frame.
- **Verdict:** the ladder, not the perp ref, is the better centre for natgas and Brent on 12-21; no ladder-vs-fair gap appears that a taker could be paid for. This repeats the desk's finding: any fair built from ref/cs against these ladders books basis as edge; a ladder-fit fair has no edge by construction. One day, one source per series.

## Verification
- An independent subagent reimplemented the whole method without reading my script and matched every frame, lead, rung count, c, w, call and Brier (only a 0.0001 width rounding on gold; the rms, perp-ref, P(in bracket), flat-0.5 and in-band Brier columns were not re-derived).
- All 61 rung outcomes the script uses were re-fetched with the public `get_market` by four subagents: 61 of 61 match the saved transcription (Brent 5, copper 7, gold 7, silver 6, natgas 29, WTI 7). The other rungs in the settled-rungs files are still transcription only; one oddity seen by a verifier, not used here: the WTI file's T77.49 has result yes with last price 0.0000 (not fetched).

## Not done / caveats
- WTI closes at 23:30Z; I kept the 19:30:42Z print time used in the earlier notes (assumed, not confirmed), so the WTI 60/15 cuts rest on it.
- Frames hold only rungs the recorder kept (vol24 > 0), so thin-book rungs are absent; fits use 4 rungs for five of six series.
- The 12-22 settlements (22:00Z, WTI 23:30Z) give a second day: rerun with the pre-registered harness after 23:40Z.
