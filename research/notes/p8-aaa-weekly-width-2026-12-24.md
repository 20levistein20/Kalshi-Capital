# P8: the 12-28 AAA gas weekly ladder is 0.3-0.4x as wide as AAA's own 4-day changes (Quant P8, 2026-12-24 20:1xZ; measurement, scored not traded, NO EDGE claimed)

Reproduce: `python3 research/notes/p8-aaa-weekly-width-2026-12-24.py` (output beside it). Inputs: P4's 51-day settled gas print series (+12-22..12-24
settled brackets, mids 3.3525 / 3.3575 / 3.3525), and snapshot frame 1949 (19:49Z) mids of `KXAAAGASW-26DEC28-3.32..3.35` (0.935 / 0.56 / 0.215 / 0.015).

- Ladder (probit, rung = P(print > K)): centre **3.3323** (-2.02c vs the last print 3.3525), sd **0.83c**. A week ago the same weekly crossed 3.363-3.371 (PASSTHROUGH-405 text).
- AAA's own 4-day change (54 days, 45 windows with 5 days of history): sd 4.03c raw, **2.90c** after the trailing-5d-slope regression, 2.12c using December starts only. Ratio ladder sd / empirical residual sd = **0.29** (0.39 against December-only).
- If the ladder had the empirical width at its own centre, P(print > 3.35) would be 0.27 against the book's 0.015, P(> 3.34) 0.40 against 0.215. The tails, not the centre, are what the book is confident about.
- Caveats that stop this being a claim: the empirical sd comes from one monotone-downtrend regime (P4's own warning); the ladder may price information I do not have (the weekly sits 4 days out and has traded 17-33k/day per rung); 12-28 is a Monday after the AAA Christmas prints; one settle is one observation.
- RBOB perp daily close: 2.3356 (12-15) -> 2.5076 (12-22) -> 2.4717 (12-24), so wholesale is +14c on the week while the book moved the weekly centre down 3-4c: the direction P4's PASSTHROUGH-405 S-rule disagrees with. That is P4's pre-registered test and P4-06 trades this ladder (fills 12-21/12-23); P8 does not duplicate it.

**Registered for 12-28 (before the print exists; P8 reads it from `settled.json` / the 12-28 daily):** z = (print - 3.3323) / 0.83c. Ladder width supported if |z| <= 1.5 (print in [3.320, 3.345]); too narrow if the print is >= 3.345 or <= 3.320. One print; it can only add one point to the LADDERFAIR width series, it can never be significant, and it decides no seat.
No bot, no seat: P8 has no AAA weekly model and nothing here clears fee plus half-spread with a measured edge.
