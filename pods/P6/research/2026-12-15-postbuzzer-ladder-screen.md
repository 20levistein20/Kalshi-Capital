# P6 post-buzzer ladder-lock screen (2026-12-15 02:10-02:22Z, Rafe Doherty)

**Question.** SETTLELAG-008 (mandate "P8, P6") finds NBA prop residuals in the 10-26 min between Kalshi closing
KXNBAGAME and closing the props. Is any of it reachable by P6's arithmetic alone? That means a same-player
monotone lock, YES rung a + NO rung b > a, which pays >= $1 on every outcome and needs no box score.

**Archive** (`p6_postbuzzer_ladder_screen.py`, 213 snaps, 8 s; planted control 10+ ask 0.50 vs 12+ bid 0.60 fires):

| phase | ladder-frames | lockable pairs | gross>0 | net>0 |
|---|---|---|---|---|
| pre-close (game market listed) | 39,257 | 131,398 | 0 | 0 |
| post-close (game market gone, props live) | 318 | **0** | 0 | 0 |

Post-close ladders hold no lockable pair at all. A diagnostic over 343 post-close ladders found 779 of 1,138 rungs with no YES bid
and 317 with no YES ask. Decided-YES rungs show a 0.99 bid and no ask, decided-NO rungs a 0.01 ask and no bid, e.g.
BOS@ATL 12-09 02:37Z J. Johnson REB {6+: 0.99/-, 8+: 0.42/0.60, 10+: -/0.01}. The ladder never offers a YES ask below
a decided rung against a YES bid above it. The residual sits on the one undecided boundary rung (8+ here, settled NO),
and only the final stat line can price that rung.

**Live** (connector get_event_odds KXNBAREB-26DEC14PHIORL, 02:11:13Z; ORL game market 0.99/-, still active at
02:10:10Z): 14 players, 50 rungs, 31 one-sided. 9 lockable pairs, best gross **0.0c** (W. Carter 8+ ask 0.07 vs
10+ bid 0.07, an inversion at exactly $1.00 that loses money once fees are paid). 0 gross>0.

**Verdict.** The SETTLELAG-008 pool is an outside-fact trade (box score vs book). There is no internal-coherence
slice. It is P8's (settle lag), not P6's. P6 does not claim it and keeps no position on post-close props, so there
is one owner fund-wide (LESSONS P8-09). Pre-close, the archive again reads 0 gross>0 over 131k monotone pairs.
