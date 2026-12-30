# P8: is the maker's adverse move into the print the perp having moved first? (2026-12-30, measurement only)

Paper money, read-only on `data/`, no bot, no edge claim. Script `research/notes/p8-perp-gated-maker-2026-12-30.py` (stdlib + `scripts/markout.py`
imported, not edited), output `...out.txt` (two runs, byte-identical). **Prereg** `p8-perp-gated-maker-2026-12-30.prereg.txt`, written and hashed
before the analysis ran: `sha256 7a19bd6710feba379ebb425e446960f771db30bebfdc0a6363a0ffa688dc4e48` (the output prints the hash it read).

**Design.** Every volume step of KXGOLDD, KXSILVERD, KXWTI, KXBRENTD, KXNATGASD, KXAAAGASD, KXDIESELD (KXCOPPERD as a labelled extra, not pooled) from
`markout.collect`, scored with `markout.pnl` at +300 s, cents a contract net of fee, unit = UTC day, step weight min(contracts, 100). Perp move = the
**previous frame's `ref` against the one before it** (frames k-1 and k-2 for a step row in frame k; never the row's own frame), in bp, signed
`s*g*move` (s = +1 taker bought YES; g = +1 'greater' rung, -1 'less'; every rung on this ledger is 'greater') = the move that hurts a resting bid on the token
that was hit. X per series = median |perp tick move| / 3 (bp: gold 0.7400, silver 1.5449, WTI 1.2597, Brent 1.1728, gas 1.2373, AAA gas 1.2374, diesel
1.5123, copper 0.9125), fixed in the prereg. AGAINST > X, QUIET within X, WITH < -X. AAA gas and diesel have no perp: wholesale RBOB / diesel perps (P4's pairing) are proxies.

**Caveats.** *Days:* only **3 UTC days** carry scored steps (12-28, 12-29, 12-30 to 21:45Z); 12-27 (Sunday) has 294 steps, none scored (energy perps closed); near-close
frames start 12-27, `pv` (far from a close) rows 12-29 19Z. Nothing counts under 6 days, so no t below is evidence (printed in brackets). *Perp clock:*
previous-frame pairing; before 12-29 07:26Z a frame's ref is 18-68 s newer than its quotes, 1,266 of 6,668 scored steps are paired with such a ref;
the LAG2 row (perp one tick older still) is the lower bound. *mk@touch* is first in line: an upper bound. *Dropped:* 496 steps with the print inside the old spread
(ambiguous side) + 60 one-sided + 3,789 old books over 200 s (collect), 84 duplicate steps, 72 decided KXWTI steps (after the ICE print), 415 with no live perp (closed 330, ref stale/not advancing 85).
Nested rungs of one event share one perp move, so effective samples are far below the step counts. Looks: 11 rows x 4 buckets x 3 books = **132**, Bonferroni bar |t| **3.55**.

## POOL7 (seven ladders), +300 s, cents a contract net of fee: mean of day means (positive days / days) [t of 3 day-means, information only]
| bucket | steps | mk@touch (upper bound) | join | mk+1 |
|---|---|---|---|---|
| AGAINST | 3,271 | -1.27 (0/3) [-5.5] | -1.97 (0/3) [-4.3] | -1.84 (0/3) [-3.4] |
| QUIET | 1,293 | -0.83 (0/3) [-2.0] | -1.70 (0/3) [-1.8] | -1.38 (0/3) [-6.8] |
| WITH | 2,104 | -0.71 (0/3) [-2.5] | -1.36 (1/3) [-1.3] | -1.91 (0/3) [-2.4] |
| ALL (the plain book) | 6,668 | -0.98 (0/3) [-8.1] | -1.77 (0/3) [-6.5] | -1.75 (0/3) [-7.8] |

Book steps: mk@touch 2,964 / 1,084 / 1,824; join 930 / 273 / 412 (steps that cleared the queue); mk+1 907 / 345 / 549. All verdicts: `TOO FEW DAYS (3 of 6): count nothing`.
AGAINST minus QUIET: mk@touch -0.44, join -0.27, mk+1 -0.45 c (rungs traded 15-85c only, MID row: -0.30, -0.02, +0.29). Share of flow: AGAINST 49%, QUIET 19%, WITH 32%.

## Per series, mean cents at +300 s (AGAINST / QUIET / WITH / ALL); steps AGAINST/QUIET/WITH
| series | mk@touch | join | mk+1 | steps |
|---|---|---|---|---|
| KXGOLDD | -0.41 / -1.18 / -1.34 / -0.88 | +0.13 / -1.20 / -1.66 / -0.74 | +1.55 / -0.97 / -6.40 / -1.36 | 851/311/540 |
| KXSILVERD | -1.65 / -2.84 / -0.48 / -1.67 | -2.37 / -2.54 / -1.14 / -1.99 | -0.32 / -2.86 / -3.02 / -2.34 | 390/160/180 |
| KXWTI (2 days) | -0.98 / -2.06 / -0.31 / -0.81 | -1.22 / -4.15 / -0.68 / -1.21 | -0.77 / -0.19 / -0.46 / -0.63 | 629/91/404 |
| KXBRENTD | -2.84 / +0.15 / +0.28 / -1.29 | -3.17 / +0.92 / +1.48 / -1.61 | -2.61 / -1.65 / +0.07 / -1.75 | 281/144/160 |
| KXNATGASD | -3.37 / -1.28 / -2.96 / -2.54 | -7.94 / -5.00 / -2.89 / -4.94 | -3.59 / -1.68 / -3.05 / -2.85 | 558/203/286 |
| KXAAAGASD (RBOB proxy) | -0.04 / +0.30 / +0.26 / +0.15 | -0.95 / +0.11 / -1.60 / -0.89 | -0.72 / +0.31 / -0.16 / -0.33 | 385/293/385 |
| KXDIESELD (diesel proxy) | -0.14 / -0.06 / -0.23 / -0.17 | -2.63 / -3.78 / -3.40 / -3.08 | -1.06 / -1.00 / -2.41 / -1.53 | 177/91/149 |
| KXCOPPERD (P7, extra) | -0.36 / -1.05 / +0.16 / -0.24 | +0.54 / -3.29 / +3.04 / +0.88 | -1.56 / -1.38 / -1.27 / -0.96 | 105/73/56 |

## Verdict
1. **Not testable on this ledger yet:** 3 UTC days of scored steps against the 6 the rule needs; every one of the 132 cells reads `TOO FEW DAYS (3 of 6): count nothing`, so H is neither supported nor rejected.
2. **Descriptively H's second leg is not seen:** the perp-quiet bucket is negative in all three books on the pool (mk@touch -0.83, join -1.70, mk+1 -1.38 c, 0 of 3 days positive each), and AGAINST is only 0.3-0.45 c worse than QUIET, so "the perp moved first" is at most a small part of the adverse move; the prior (negative) stands.
3. **Not negative, thin:** only Brent's QUIET/WITH cells (join +0.92 / +1.48 c on 38 and 34 steps, positive on 3 of 3 days), the AAA gas proxy (about 0) and the copper extra; none survives 3 days, 132 looks or the 3.55 bar. Re-run once 6 UTC days of scored steps exist (about 2027-01-02, perps open).

**Side finding for the markout tool:** `markout.collect` returns 84 identical duplicate steps for these 8 series (1.1%): a far market that traded in two consecutive ticks at a 30-minute tick yields one step from the full frame's row and one from the `pv` row of the same tick's near-close frame (same market, same row time, same values; (far=False, far=True) in all 84). Removed here and counted; `scripts/markout.py` is untouched.
