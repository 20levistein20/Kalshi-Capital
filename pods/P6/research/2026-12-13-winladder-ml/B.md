# Win-ladder vs moneyline cross-event check, share B (P6), 2026-12-13

Researcher: Opus (P6 researcher, share B). Paper-only research; no orders. Public Kalshi read tools only
(`search_markets`, `get_event_odds`). Every price below is from a `get_event_odds` read made on 2026-12-13 between
11:53:24Z and 11:54:11Z. Times are hh:mm:ss UTC (`fetched_at`).

Teams: DEN, KC, LV, LAC, DAL, NYG, PHI, WAS, CHI, DET, GB, MIN.

## Identities used

- **Ceiling (tie-robust).** K = w + n ("win every remaining game"). For each listed game G: P(K+) <= P(team wins G).
  Lock = buy NO on rung K (cost 1 - yes_bid(K)) + buy YES team-wins-G (cost yes_ask(G)). Gross = yes_bid(K) - yes_ask(G).
  Size = min(yes_bid size of rung K, yes_ask size of G).
- **Ceiling K-1 (exact, tie-robust, two-game version).** Reaching K-1 allows at most one non-win in the remaining n
  games, so if both listed games G1 and G2 are non-wins, K-1 is impossible. So K-1+ implies (win G1 or win G2), and
  P(K-1+) <= P(win G1) + P(win G2). Lock = NO rung K-1 + YES G1 + YES G2. A tie in one game still leaves the other
  game a win, so the payoff is >= 1. Gross = yes_bid(K-1) - ask(G1) - ask(G2). This is only defined where two games are
  listed. **No valid single-game identity exists for K-1:** the team can lose G and still win all the others.
- **Floor (NOT tie-robust).** P(w+1 +) >= P(team wins G). Pseudo-lock = buy YES rung w+1 (yes_ask) + buy NO on
  team-wins-G (1 - yes_bid(G)). Gross = yes_bid(G) - yes_ask(w+1). Size = min(yes_ask size of w+1, yes_bid size of G).
  **Tie flag:** if G is a tie, the NO leg pays only 0.50. If the team then also fails to reach w+1, the package pays 0.50.
- Net = gross - fee(leg1 price) - fee(leg2 price), with fee(p) = ceil(0.07 p (1-p) * 100)/100 per contract (taker
  upper bound). For the NO leg, the price is 1 - yes_bid. The fee is symmetric in p.

## Records (as of before the 2026-12-13 games)

Sources: ESPN standings (stored copy retrieved 08:47Z), ClutchPoints standings (stored copy retrieved 09:00Z) and
Pro-Football-Reference's Week 14 page (stored copy retrieved 06:06Z). ESPN and ClutchPoints agree on all 12 records.
**Ladder cross-check:** for all 12 teams, the lowest open rung equals w + 1, so the ladder and the standings agree on
wins. The ladder cannot check losses or ties, so n rests on the two standings sources.

**Week label:** today is **Week 14** Sunday, not Week 15. Kalshi's own `KXNFLWEEKHIGHSCORE-26W14` is titled
"Week 14" and closes 2026-12-22. PFR's 2026 Week 14 page lists TNF Dec 10 (MIN 10, NE 9) and the Dec 13 and Dec 14
games. DAL is on bye this week (13 games played, only its Dec 20 game is listed). MIN played the Dec 10 TNF game
(13 games played, only its Dec 20 game is listed).

| Team | W-L-T | n | w+1 | K = w+n | Open rungs listed | Lowest open = w+1? | Rung K listed? |
|---|---|---|---|---|---|---|---|
| DEN | 9-3-0 | 5 | 10 | 14 | 10-14 | yes | yes |
| KC | 9-3-0 | 5 | 10 | 14 | 10-14 | yes | yes |
| LV | 5-7-0 | 5 | 6 | 10 | 6-10 | yes | yes |
| LAC | 1-11-0 | 5 | 2 | 6 | 2-6 | yes | yes (no yes bid) |
| DAL | 5-8-0 | 4 | 6 | 9 | 6-9 | yes | yes |
| NYG | 7-4-1 | 5 | 8 | 12 | 8-12 | yes | yes |
| PHI | 4-8-0 | 5 | 5 | 9 | 5-9 | yes | yes |
| WAS | 5-6-1 | 5 | 6 | 10 | 6-10 | yes | yes |
| CHI | 10-2-0 | 5 | 11 | 15 | 11-15 | yes | yes |
| DET | 9-3-0 | 5 | 10 | 14 | 10-14 | yes | yes |
| GB | 7-5-0 | 5 | 8 | 12 | 8-12 | yes | yes |
| MIN | 10-3-0 | 4 | 11 | 14 | 11-14 | yes | yes |

In every case the ladder tops out exactly at K. No ladder lists a rung above w + n.

## Per-team tables

Prices are yes bid / yes ask with sizes (contracts) in brackets as bid size / ask size. "C" = ceiling and "F" = floor;
values are gross / net in dollars.

### DEN (9-3-0, n=5). Ladder read 11:53:24.93
- Rung 10 (w+1): 0.96 / none [56 / 0]. Rung 14 (K): 0.11 / 0.15 [3 / 20]. Rung 13 (K-1): 0.40 / 0.42 [43.22 / 20.40].

| Game (DEN wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13DENNYJ-DEN | 0.60 / 0.61 [248977.73 / 1282804.15] | 11:53:25.04 | -0.50 / -0.53 (3) | n/a: rung 10 has no yes ask |
| KXNFLGAME-26DEC20DENLV-DEN | 0.64 / 0.65 [442 / 36] | 11:53:24.95 | -0.54 / -0.57 (3) | n/a: rung 10 has no yes ask |

K-1 two-game: 0.40 - 0.61 - 0.65 = gross -0.86, net -0.92 (size 36).

### KC (9-3-0, n=5). Ladder read 11:53:24.94 (an identical earlier read at 11:52:08.60)
- Rung 10 (w+1): 0.97 / none [36 / 0]. Rung 14 (K): 0.17 / 0.18 [4969 / 1318.34]. Rung 13 (K-1): 0.55 / 0.56 [4641.57 / 2819.61].

| Game (KC wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13KCCIN-KC | 0.56 / 0.57 [255138.51 / 2694724.45] | 11:53:24.95 | -0.40 / -0.43 (4969) | n/a: rung 10 has no yes ask |
| KXNFLGAME-26DEC21NEKC-KC | 0.79 / 0.81 [210.77 / 4971.69] | 11:53:25.02 | -0.64 / -0.67 (4969) | n/a: rung 10 has no yes ask |

K-1 two-game: 0.55 - 0.57 - 0.81 = gross -0.83, net -0.89 (size 4641.57).
Note: KC 13+ (0.55/0.56) sits next to KC-wins-today (0.56/0.57), but 13 is K-1 for a 9-3 team with 5 games left, so
there is **no** single-game identity between them. KC can lose today and still finish 13-4. The binding ceiling rung
is 14.

### LV (5-7-0, n=5). Ladder read 11:53:41.57
- Rung 6 (w+1): 0.97 / 0.99 [300 / 3079.26]. Rung 10 (K): 0.03 / 0.11 [2 / 15]. Rung 9 (K-1): 0.20 / 0.21 [25.27 / 12.63].

| Game (LV wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13LACLV-LV | 0.60 / 0.61 [296227.84 / 1821046.75] | 11:53:41.57 | -0.58 / -0.61 (2) | -0.39 / -0.42 (3079.26) |
| KXNFLGAME-26DEC20DENLV-LV | 0.35 / 0.36 [569.99 / 451.39] | 11:53:41.64 | -0.33 / -0.36 (2) | -0.64 / -0.67 (569.99) |

K-1 two-game: 0.20 - 0.61 - 0.36 = gross -0.77, net -0.83 (size 25.27).

### LAC (1-11-0, n=5). Ladder read 11:53:41.63
- Rung 2 (w+1): 0.81 / 0.84 [5.77 / 16]. Rung 6 (K): **no yes bid** / 0.04 [0 / 2583.60]. Rung 5 (K-1): 0.02 / 0.06 [252 / 3.75].

| Game (LAC wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13LACLV-LAC | 0.39 / 0.40 [171030.18 / 3042014.67] | 11:53:41.57 | n/a: rung 6 has no yes bid (no NO offer) | -0.45 / -0.48 (16) |
| KXNFLGAME-26DEC17SFLAC-LAC | 0.11 / 0.12 [5896.30 / 95495.02] | 11:53:41.65 | n/a: rung 6 has no yes bid (no NO offer) | -0.73 / -0.75 (16) |

K-1 two-game: 0.02 - 0.40 - 0.12 = gross -0.50, net -0.54. Size 252, the minimum of the rung-5 yes-bid size (252) and
the two games' yes-ask sizes.

### DAL (5-8-0, n=4, bye this week). Ladder read 11:53:48.87
- Rung 6 (w+1): 0.88 / 0.89 [111.48 / 4005.62]. Rung 9 (K): 0.04 / 0.05 [379.77 / 10.15]. Rung 8 (K-1): 0.22 / 0.24 [1931 / 1614.82].

| Game (DAL wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC20DALLAR-DAL | 0.28 / 0.29 [13.34 / 15.88] | 11:53:48.88 | -0.25 / -0.28 (15.88) | -0.61 / -0.64 (13.34) |

K-1 two-game: n/a (only one DAL game is listed).

### NYG (7-4-1, n=5). Ladder read 11:53:49.25
- Rung 8 (w+1): 0.91 / 0.96 [16 / 1559.03]. Rung 12 (K): 0.02 / 0.05 [24.06 / 1608]. Rung 11 (K-1): 0.12 / 0.14 [370 / 52].

| Game (NYG wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13NYGSEA-NYG | 0.20 / 0.21 [209913.05 / 1984282.17] | 11:53:48.88 | -0.19 / -0.22 (24.06) | -0.76 / -0.79 (1559.03) |
| KXNFLGAME-26DEC20CLENYG-NYG | 0.59 / 0.60 [4.17 / 3652.58] | 11:53:48.88 | -0.58 / -0.61 (24.06) | -0.37 / -0.40 (4.17) |

K-1 two-game: 0.12 - 0.21 - 0.60 = gross -0.69, net -0.74 (size 370).

### PHI (4-8-0, n=5). Ladder read 11:53:55.73
- Rung 5 (w+1): 0.87 / 0.88 [2121.06 / 1999.35]. Rung 9 (K): 0.01 / 0.02 [167249.80 / 24591.50]. Rung 8 (K-1): 0.06 / 0.08 [39.72 / 843].

| Game (PHI wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13INDPHI-PHI | 0.59 / 0.60 [155410.78 / 1406855.83] | 11:53:55.66 | -0.59 / -0.62 (167249.80) | -0.29 / -0.32 (1999.35) |
| KXNFLGAME-26DEC19SEAPHI-PHI | 0.24 / 0.25 [490.04 / 21604.80] | 11:53:55.72 | -0.24 / -0.27 (21604.80) | -0.64 / -0.67 (490.04) |

K-1 two-game: 0.06 - 0.60 - 0.25 = gross -0.79, net -0.84 (size 39.72).

### WAS (5-6-1, n=5). Ladder read 11:53:55.72
- Rung 6 (w+1): 0.93 / 0.95 [14 / 853.95]. Rung 10 (K): 0.01 / 0.03 [2060.52 / 1100]. Rung 9 (K-1): 0.11 / 0.12 [2054.74 / 88.21].

| Game (WAS wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13HOUWAS-WAS | 0.39 / 0.40 [200684.82 / 2046960.22] | 11:53:55.72 | -0.39 / -0.42 (2060.52) | -0.56 / -0.59 (853.95) |
| KXNFLGAME-26DEC20ATLWAS-WAS | 0.66 / 0.67 [1867 / 104.83] | 11:53:55.74 | -0.66 / -0.69 (104.83) | -0.29 / -0.32 (853.95) |

K-1 two-game: 0.11 - 0.40 - 0.67 = gross -0.96, net -1.01 (size 104.83).

### CHI (10-2-0, n=5). Ladder read 11:54:01.67
- Rung 11 (w+1): 0.97 / none [1256.69 / 0]. Rung 15 (K): 0.14 / 0.15 [62.77 / 140.87]. Rung 14 (K-1): 0.41 / 0.43 [28.69 / 214.51].

| Game (CHI wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13CHIMIA-CHI | 0.92 / 0.93 [164790.24 / 2404759.15] | 11:54:01.64 | -0.79 / -0.81 (62.77) | n/a: rung 11 has no yes ask |
| KXNFLGAME-26DEC19CHIBUF-CHI | 0.46 / 0.48 [5356.96 / 21928.77] | 11:54:06.97 (first try got HTTP 429) | -0.34 / -0.37 (62.77) | n/a: rung 11 has no yes ask |

K-1 two-game: 0.41 - 0.93 - 0.48 = gross -1.00, net -1.05 (size 28.69).

### DET (9-3-0, n=5). Ladder read 11:54:06.99
- Rung 10 (w+1): 0.96 / none [1119 / 0]. Rung 14 (K): 0.05 / 0.09 [999.95 / 563.45]. Rung 13 (K-1): 0.28 / 0.30 [48.45 / 949.18].

| Game (DET wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13TENDET-DET | 0.81 / 0.82 [133243.33 / 1343990.04] | 11:54:11.45 (first try got HTTP 429) | -0.77 / -0.80 (999.95) | n/a: rung 10 has no yes ask |
| KXNFLGAME-26DEC20DETMIN-DET | 0.42 / 0.43 [34.02 / 30] | 11:54:06.97 | -0.38 / -0.41 (30) | n/a: rung 10 has no yes ask |

K-1 two-game: 0.28 - 0.82 - 0.43 = gross -0.97, net -1.03 (size 30).

### GB (7-5-0, n=5). Ladder read 11:54:01.71
- Rung 8 (w+1): 0.96 / none [750 / 0]. Rung 12 (K): 0.05 / 0.06 [14 / 8]. Rung 11 (K-1): 0.26 / 0.27 [11.07 / 7.20].

| Game (GB wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC13BUFGB-GB | 0.43 / 0.44 [1563.11 / 2859485.93] | 11:54:01.64 | -0.39 / -0.42 (14) | n/a: rung 8 has no yes ask |
| KXNFLGAME-26DEC20MIAGB-GB | 0.89 / 0.90 [3874.90 / 134.35] | 11:54:01.69 | -0.85 / -0.87 (14) | n/a: rung 8 has no yes ask |

K-1 two-game: 0.26 - 0.44 - 0.90 = gross -1.08, net -1.13 (size 11.07).

### MIN (10-3-0, n=4, played TNF Dec 10). Ladder read 11:54:06.95
- Rung 11 (w+1): 0.97 / 0.98 [15.46 / 2970.64]. Rung 14 (K): 0.13 / 0.18 [28.16 / 32.64]. Rung 13 (K-1): 0.47 / 0.49 [62.24 / 75.87].

| Game (MIN wins) | bid / ask [sizes] | read | C gross / net (size) | F gross / net (size) |
|---|---|---|---|---|
| KXNFLGAME-26DEC20DETMIN-MIN | 0.58 / 0.59 [0.02 / 4043.74] | 11:54:06.97 | -0.46 / -0.49 (28.16) | -0.40 / -0.43 (0.02) |

K-1 two-game: n/a (only one MIN game is listed).

## Summary

**Ceiling (rung K vs each listed game; tie-robust)**
- Checks: 22 (team-game pairs). Computable: 20. LAC has 2 checks that are not computable because rung 6 has no yes bid,
  so there is no NO offer to lift.
- Gross > 0: **0**. Net > 0: **0**.
- Best gross and best net: **NYG rung 12 vs KXNFLGAME-26DEC13NYGSEA-NYG**. Rung 12 yes bid is 0.02 and NYG-wins ask
  is 0.21, giving gross -0.19 and net -0.22. Size 24.06. Both read at 11:53:48–49Z.
- Three tightest:
  1. NYG rung 12 (bid 0.02 [24.06]) vs DEC13NYGSEA-NYG (ask 0.21 [1984282.17]): gross -0.19, net -0.22. Ladder read 11:53:49.25, game read 11:53:48.88.
  2. PHI rung 9 (bid 0.01 [167249.80]) vs DEC19SEAPHI-PHI (ask 0.25 [21604.80]): gross -0.24, net -0.27. Ladder read 11:53:55.73, game read 11:53:55.72.
  3. DAL rung 9 (bid 0.04 [379.77]) vs DEC20DALLAR-DAL (ask 0.29 [15.88]): gross -0.25, net -0.28. Ladder read 11:53:48.87, game read 11:53:48.88.
- Ceiling K-1 (exact two-game identity, 10 teams with two listed games): 0 of 10 gross > 0. The best is LAC rung 5 at
  gross -0.50 and net -0.54. This identity is structurally loose: the sum of two win probabilities is usually above 1.

**Floor (rung w+1 vs each listed game; NOT tie-robust, because a tie in G pays 0.50 on the NO leg)**
- Checks: 22. Computable: 12. Ten are not computable because rung w+1 shows a yes bid only (0.96–0.97) with no yes ask
  for DEN, KC, CHI, DET and GB.
- Gross > 0: **0**. Net > 0: **0**.
- Best gross and best net: **PHI rung 5 vs KXNFLGAME-26DEC13INDPHI-PHI**. Rung 5 ask is 0.88 and PHI-wins bid is 0.59,
  giving gross -0.29 and net -0.32. Size 1999.35. This ties on gross with WAS rung 6 (ask 0.95) vs DEC20ATLWAS-WAS
  (bid 0.66): gross -0.29, net -0.32, size 853.95.

**Re-reads:** no pair came within the -2c re-read threshold (the tightest is -19c), so no back-to-back re-reads were
triggered. The two legs of every pair were read within 0–5 s of each other (max gap: DET rung 14 at 11:54:06.99 vs
TEN-DET at 11:54:11.45).

**Conclusion:** at displayed top of book on 2026-12-13 around 11:54Z, neither the ceiling nor the floor identity shows
any slack for these 12 teams. With n = 4–5 games left, the gap between "win out" and "win one game" (or between "win
one more" and "win this game") is 19c or more everywhere. These single-game bounds are far from binding this early. They
could only bind near n = 1–2, in the last weeks of the season.

## Data problems / caveats
- **Week label in the brief is off by one:** 2026-12-13 is Week 14 Sunday (Kalshi's KXNFLWEEKHIGHSCORE-26W14 and PFR
  both say so). This does not change any computation, because n is taken from the records.
- The KC example in the brief (13+ at 0.55/0.56 vs KC-today at 0.56/0.57) compares K-1, not K. For a 9-3 team, K = 14.
  There is no exact single-game identity for 13+, so that near-equality is not slack.
- Standings pages were stored copies (ESPN 08:47Z, ClutchPoints 09:00Z, PFR 06:06Z), but all were taken after the Dec 10
  TNF game and before the Dec 13 games. Wins match the ladders for all 12 teams. Losses and ties come only from the two
  standings sources.
- Rate limiting: two `get_event_odds` calls returned HTTP 429 (CHI-BUF, TEN-DET). Each was retried once and succeeded
  (the retry times are shown above).
- Thin or one-sided books: LAC rung 6 has no yes bid. The w+1 rungs for DEN, KC, CHI, DET and GB have no yes ask. MIN's
  DET-MIN yes bid size is 0.02, NYG's CLE-NYG yes bid size is 4.17, and DEN rung 14's yes bid size is 3. Top-of-book
  sizes from `get_event_odds` were not cross-checked with `get_market_orderbook`, because no pair was close enough to
  matter.
- DAL and MIN each have only one listed game (Dec 20). DAL is on bye this week, and MIN played TNF on Dec 10.
