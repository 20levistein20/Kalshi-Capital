# P6 soccer score-grid lock screen: exact score, BTTS, 3-way result, totals, spreads, team totals (2026-12-13 19:15Z)

**Question.** The 15:27Z score-grid screen covers spread/total/team-total in US sports only. Soccer adds same-game
families no P6 screen had measured: exact-score cells (`KX<league>SCORE`, mutually exclusive), Both Teams To Score,
the 3-way regulation result with TIE, and their 1st-half versions. Every one is a set of final scores (H, A), so
the whole family is "spread/total/moneyline arithmetic" inside one game, which is the P6 mandate.

**Script.** `pods/P6/research/p6_soccer_grid_lock_screen.py` (read-only, ~5 s over 152 snaps). It enumerates every
2- and 3-leg YES/NO combination of one game's legs within one scope (FG regulation or 1H) with total ask <= 1.05.
It keeps a combination only if it is a true lock (some leg pays on every score of a 0..9 x 0..9 grid, exact bitset
check) and drops 3-leg locks that contain a 2-leg lock. Gross = 1 - sum of asks; net subtracts 0.07·P·(1−P) per
leg. Scope guards: GAME legs are used only when the event lists a TIE leg (3-way = regulation), and "Reg Time"
legs never mix with legs without that wording (cup ties with extra time). Basketball leagues that also list
SPREAD/TOTAL (KXCBA, KXKBL) are excluded: they carry no SCORE/BTTS/TIE leg, and their scores do not fit the grid.
My first run lacked that filter and reported "locks" on CBA/KBL totals; that was a grid artefact, fixed before
the result below.

**Control.** `--plant` adds to every game an exact 1-1 leg whose YES bid sits 3c above the TIE ask. That is a
subset violation (1-1 is a tie), and the screen finds it as a GAME+SCORE lock net > 0 in 786 pre-game and 203
in-play game-frames, plus the expected trivial pairs with the real 1-1 leg. With no plant the same family has 0.

## Result (152 snaps, 12-09 01:36Z .. 12-13 19:04Z; 110 soccer games; 1.29 M combos; output in `.out.txt`)

- **net > 0: 0** in either phase. **gross > 0: 1**, in-play (BTTS + team total, +1c, size small).
- **Best pre-game gross is 0.0c.** It comes only from trivial partitions priced exactly at $1: exact 0-0 + Over 0.5
  (UECL GETESC 0.05 + 0.95), Liga MX CRACDG 0-0 + Over 0.5 (0.09 + 0.91), and 3-way baskets at 1.00. After fees
  each is -0.7c to -1.2c.
- Of the 46 families with any lock <= 1.05, the cross-family ones that only soccer has (SCORE+SPREAD,
  SCORE+TEAMTOTAL, SCORE+SPREAD+TEAMTOTAL, BTTS+SCORE+TOTAL, GAME+SCORE+TEAMTOTAL ...) sit at -1c to -4c pre-game.
  The partition structure means every exact-score cell is priced inside each superset it belongs to, to the tick.

**Live cross-series check, the Liga MX Apertura final (2nd leg CDG–CRA tonight; connector, 19:15Z).** Two series price
the same event: `KXLIGAMXADVANCE-26DEC13CDGCRA-<team>` (advances = wins the title) and `KXLIGAMX-27APER-<team>`
(wins the Apertura). Books: CDG title 0.37/0.39, CDG advance 0.38/0.39, CRA title 0.62/0.63, CRA advance 0.61/0.63.
The best cross-series lock is YES CDG title 0.39 + NO CDG advance 0.62 = 1.01, so gross -1c and net about -4.3c.
Both books are 1 tick wide around the same mid, though the title book is much thinner at the touch. Nothing to take.
A maker on the thin title book with fair from the deep advance book would earn under 1c a fill on one event, and
it settles on the same whistle, so no seat.

**Decision.** No idea, no bot. Soccer same-game books are coherent to the tick pre-game, across all 46 families the
grid can name. This matches US sports (12-10/12-11 in-game, 12-13 score-grid): Kalshi's same-game books in every
sport we can trade are priced off one score distribution, and only in-play read-vintage frames ever cross $1.
