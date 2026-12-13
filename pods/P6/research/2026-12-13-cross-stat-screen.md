# P6 cross-series dominance screen (2026-12-13 22:4xZ, Rafe Doherty)

**Question.** Every earlier P6 screen compared rungs within one stat ladder or one score grid. Do *different* stat
series that must nest, keyed by the same game and the same player or team, leave fee-net slack? Mandate: "monotone
ladders keyed by player".

**Method.** `p6_cross_stat_screen.py` (read-only, ~8 s over 158 snaps, 12-09 01:36Z to 12-13 22:06Z). It covers 26
strict-implication families: 2-leg subset (YES sup + NO sub), 2-leg disjoint (NO + NO) and 3-leg Frechet (YES C + NO A + NO B).
- NBA: PTS/REB/AST k ⇒ PRA; 3PT k ⇒ PTS 3k; 3D ⇒ 2D; PTS(A) ⇒ PTSCOMBINED. Frechet: PTS+PTS ⇒ COMBINED, PTS/REB/AST
  pairs ⇒ PRA, 10+10 ⇒ 2D, and quarter totals ⇒ 1H/FG with 1Q+2Q ⇒ 1H.
- NFL: PASSCOMP ⇒ PASSATT; RECYDS+RSHYDS ⇒ RRYDS (Frechet only, because rushing yards can be negative, so RECYDS k ⇒ RRYDS k
  is not strict); FIRSTTD ⇒ TD1 / TEAMFIRSTTD / FIRSTTDTEAM; TEAMFIRSTTD ⇒ TD1; TIE ⇒ OT; 1HFT XY ⇒ 1H X and ⇒ GAME Y;
  WINMARGIN buckets vs SPREAD (subset, and disjoint with the same team's higher rungs and with the other team).
- NHL: GOAL ⇒ PTS; FIRSTGOAL ⇒ GOAL1; 1P total ⇒ FG total.
- Excluded: `*PROT` series (they settle under their own rules).
- Taker fee 0.07·P·(1−P) per leg. Phase is pre-game if the snapshot is before min(close) − 48 h, the start-guard convention.
- Planted control: a PTS bid forced 6c over the PRA ask on the 22:06Z snap. It fires.

**Result.** 25,149 executable checks. **Pre-game: gross>0 = 0, net>0 = 0 in every family.** The nearest misses are all ≤ 1c gross:
1HFT ⇒ 1H at +0.0 on a 0.01/0.99 tail, TEAMFIRSTTD ⇒ TD1 at +0.0, 3PT ⇒ PTS at −1c, and WINMARGIN ⇒ SPREAD at −1c. The
only gross>0 rows are 9 combos from **one in-play frame**: NBA SASMEM on 12-09 at 03:38Z, 1Q 46+ ∧ 2Q k ⇒ 1H k+46. The 1Q
leg was already decided (NO at 0.01), and the 1H ladder lagged the 2Q ladder by up to 16c. This is the same summary-vintage
in-play mechanism as the SEASJ frame in the score-grid screen. A multi-leg taker never fires in-play (LESSONS 12-11), so
I book it as no evidence. Full table: `2026-12-13-cross-stat-screen.out.txt`.

**Decision.** No idea, no bot. With this screen, every nesting P6 can write down within one game (score grid, soccer
grid, half-game, props, cross-stat, ML/spread, win margin) is measured at zero pre-game fee-net slack.
