# P6 score-grid lock screen: every 2- and 3-leg same-game lock over spread / total / team-total (2026-12-13 15:30Z)

**Question.** Earlier P6 screens each measured one named identity: ladder monotone, ML vs spread, baskets, half-game
subsets, futures chains, win ladders. None measured the 3-leg Frechet bounds that tie the families together, such as
`H > a and A > b => H + A > t` (YES total, NO both team totals) or `H - A > s and H + A > t => H > (s+t)/2`. This screen
removes the "named identity" limit. It enumerates every combination of 2 or 3 legs (YES or NO) drawn from one game's
spread, total and team-total rungs within one scope (full game, or 1H). It keeps a combination only if it is a true lock,
meaning at least one leg pays in every final score (H, A) on an integer grid. The check is exact, using bitsets over
0..MAX per team. A 3-leg lock that already contains a 2-leg lock counts as non-minimal and is dropped.

**Script.** `pods/P6/research/p6_score_grid_lock_screen.py` (read-only, ~90 s over 144 snaps). It enumerates combos
with total ask <= 1.05, so near-misses are visible. Net subtracts the taker fee 0.07·P·(1−P) per leg (upper bound).
Phase: "pre" when the snap is earlier than the scheduled start of every leg (close − 48 h, the same convention as
`p6_start_guard_check.py`). Otherwise "inplay?". Moneylines are left out because tie rules differ by series.

**Control.** A planted NBA triple (YES T>220.5 @0.85, NO AAA>109.5 @0.07, NO BBB>110.5 @0.05) is found as a
T+TT+TT lock at gross +3c, net > 0. With the total at 0.90 the same lock reads −2c. The lock detection and the cost
arithmetic both work.

## Result (144 snaps, 12-09 01:36Z .. 12-13 15:01Z, 32.3 M combos enumerated)

| family (legs) | locks with ask sum <= 1.05 | gross > 0 | best gross | pre-game locks | best pre-game gross |
|---|---|---|---|---|---|
| D+D (2) — P6-02's ladder | 25,387 | 1 | +3c | 23,049 | +3c (size 0.01, dust) |
| T+T (2) — total ladder | 13,296 | 1 | +1c | 11,115 | −1c |
| TT+TT (2) | 162 | 0 | 0c | 31 | −3c |
| D+T, D+TT, T+TT (2) | 37 | 0 | 0c | 0 | none <= 1.05 |
| **D+T+TT (3)** | 398 | 4 | +17c | **0** | none <= 1.05 |
| **D+TT+TT (3)** | 106 | 1 | +4c | **0** | none <= 1.05 |
| **T+TT+TT (3)** | 20 | 1 | +1c | **0** | none <= 1.05 |

- **Pre-game, no cross-family lock (2 or 3 legs) comes within 5c of $1.** The Frechet locks only get close in-play,
  when the score pins the tails to 1-2c. Pre-game the relevant legs sit near the middle of their ladders, and the
  bound is slack by construction (P(A∧B) ≥ P(A)+P(B)−1 binds only when both legs are near-certain).
- The only pre-game gross > 0 is a 1H NCAAMB spread pair (UCLAWASH WASH6/WASH10, 12-13 14:01Z) at size 0.01. It is
  dust, and it falls in P6-02's family, which the gate audit already scores.
- In-play gross > 0: 7 cases. Two are net > 0 at size 16 (NHL SEA@SJ 12-09 05:10Z, +17c / +11c gross; YES SEA by >2.5
  @0.21 + YES total >7.5 @0.31 + NO SEA >4.5 @0.31). The SEA>4.5 team total had listed 30 min earlier and quoted
  0.69/0.78 while the total said P(another goal) ≈ 0.31. Those prices are inconsistent with any single score, which is
  the summary-quotes-of-different-vintages mechanism (P8-10 / LESSONS 12-11). It is one frame, in-play, and a ~6-min
  fast tick could not reach it. **No evidence**, and it is consistent with the in-game closure of 12-10/12-11.

**Decision.** No idea, no bot. The pod's last structural family (cross-family 3-leg bounds) is measured, and pre-game
it is slack by at least 5c. Re-run this script whenever a new same-game series appears (for example full-game NBA
team totals, which are listed only sporadically: 1 KXNHLTEAMTOTAL and 3 KXNFLTEAMTOTAL in the 15:01Z snap).
