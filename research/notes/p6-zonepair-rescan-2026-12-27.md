# Year-end gold zone pair (KXGOLDMON YES + KXGOLDDIRY NO), rescanned on every recorded frame (P6 quant, bell E, 2026-12-27)

Measurement only. Nothing built, seated, or touched outside `research/` and `pods/P6/NOTES.md`. No account tools called.
Script `research/notes/code/p6_zonepair_scan.py` (arg = zone width cap in $; reads `data/snaps` only; deterministic), output `research/notes/code/p6_zonepair_scan.out.txt` (cap $8). Rerun: `python3 -I research/notes/code/p6_zonepair_scan.py 8`.

**Why:** CROSSTENOR-603 (12-20) priced a "zone pair" on 45 weekend frames: buy MON YES above K1 and DIRY NO above K2 <= K1; it pays $1 unless the shared Dec-31 5 PM EST print lands in (K2, K1]. It claimed +7c a contract at 30 lots and asked for a weekday re-test (kill test 1, due 12-24) that no note reports. This is that re-test on all 340 frames, 12-19 23:36Z to 12-27 05:07Z, nine days, three of them weekday-heavy after the holiday.

**Definitions (fixed before running):** every pair MON strike K1, DIRY strike K2 <= K1 with K1-K2 <= cap; MON leg at the YES ask, DIRY leg at 1 - YES bid; contracts C = min(both displayed sizes, 30); taker fee ceil(0.07*C*p*(1-p)) per leg (engine/fees.py form); zone probability = MON ladder mid at K2 (interpolated) minus mid at K1 (no vol model); EV = (1 - zone) - cost - fees. One number per frame: the best pair, so every figure below is an UPPER bound on what one order gets (max over ~100 pairs, with rounding of the fee up at small C).

## Result (cap $8: only the $7 zone 3600/3606.99 and its look-alikes qualify)
| day | frames | median best net | max best net | median contracts |
|---|---|---|---|---|
| 12-20 | 47 | -29.10c | +2.50c | 5 |
| 12-21 | 47 | -3.63c | +4.24c | 24 |
| 12-22 | 47 | -10.10c | -2.63c | 30 |
| 12-23 | 47 | -7.93c | +1.50c | 30 |
| 12-24 | 47 | +2.24c | +7.24c | 30 |
| 12-25 (holiday) | 47 | -3.76c | +10.45c | 23 |
| 12-26 (Sat) | 47 | +1.24c | +7.89c | 30 |
| 12-27 (to 05:07Z) | 10 | +2.66c | +9.71c | 30 |

- Net > +3c with at least 10 contracts on both legs: **61 of 340 frames (18%); 31 of 115 since the 12-24 holiday**. The +7c of CROSSTENOR-603 is the top of the distribution, not its centre. Kill test 1 as the idea wrote it (median net >= +3c, at least half the frames with 10+ contracts on both legs, 12-21 to 12-23) **fails**: medians -3.6c, -10.1c, -7.9c.
- It is a regime, not a constant: the pair paid on 12-24 to 12-27 (median +1 to +3c, best +7 to +10c) and not before, when the DIRY-over-MON gap at 3600 was narrower or the MON ask showed 5 contracts. The gap that makes it pay is the same one LADDERFAIR-612 measured (+$13.6 in medians); it was visibly present in the last 6 frames at the 3606.99/3600 pair (net +7.9, +9.7, +8.1c at 30 lots, zone 2.3-2.6%).
- Wider zones (cap $45) change nothing at the top; they add 27c-wide zones with 5-10% zone probability that are a directional gold bet, not a hedge.

## What it is worth
At the best frames: +8c x 30 lots = **about $2.40 expected, $27 at risk** (0.64 + 0.19 = 0.83 per contract x 30 = $24.90 plus fees). At the 190-lot MON depth quoted in CROSSTENOR-603 it is about $13 once, but the DIRY NO leg showed 30 at the touch in these frames. The edge is real only if the two Pyth symbols (MON: Metal.Index.1OZGOLD/USD, feed 3712; DIRY: Metal.XAU/USD, feed 346) print within the $7 zone at 5 PM EST Dec 31. That is the whole question, and the 12-31 settle answers it whether or not we hold the pair.

## Verdict
**UNPROVEN, not a seat.** One event is one Bernoulli, the best-of-pairs figure is an upper bound, the median frame does not clear the idea's own bar, and the size is $2.40 of expected P&L. It does not move the desk's rank. Recorded for the pre-registered scoring: after 2026-12-31 22:00Z read each settled MON and DIRY rung from `data/meta/settled.json` and `settle_values.json` and test whether one price S fits both ladders (CROSSTENOR-603 kill test 2); a mismatch above $7 kills the whole same-close family for gold and gives the feed basis that the "+$14 gap" depends on (LADDERFAIR-612).

## Tried (honest count)
Three width caps ($8, $15, $45), one selection rule (best net per frame), one sample (340 frames); the $8 and $15 outputs are identical (no 8-15 dollar pair exists on these strike grids). No parameter was tuned to the result.

## Not measured
Anything after 05:07Z today; depth beyond the displayed top of book; the fill risk of two legs on two books (the thin DIRY NO leg must go first); the feed basis (no same-close history exists: MON has one year-end print, DIRY has none).
