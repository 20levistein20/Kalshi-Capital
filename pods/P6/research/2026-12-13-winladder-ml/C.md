# Win-ladder vs moneyline cross-event slack — share C (ATL, CAR, NO, TB, ARI, LAR, SF, SEA)

Researcher: Opus researcher, pod P6 (Sports structure). Paper only; public Kalshi read tools only.
Date: 2026-12-13, read before the Sunday early kickoffs (all Kalshi reads 11:52–11:54 UTC).

## Method and definitions

- Ladder: `get_event_odds("KXNFLWINS-27<TEAM>")` (Rams ladder is `KXNFLWINS-27LAR`; `-27LA` returns 404).
- Games: `KXNFLGAME-<date><away><home>-<TEAM>` via `get_event_odds`. This week's game and next week's game
  were found listed for every team (ARI is on bye this week, so it has only next week's game). Week-16 events
  (tried `26DEC27TBATL`, `26DEC25LARSEA`, `26DEC27ARILV`, `26DEC27SFKC`) returned 404: not listed yet.
- w = current wins, n = 17 − W − L − T, K = w + n.
- CEILING (tie-robust): buy NO rung K at (1 − yes_bid(K)) + buy YES team-wins-G at yes_ask(G).
  Gross = yes_bid(K) − yes_ask(G).
- FLOOR (NOT tie-robust: a tie in G pays the NO leg only 0.50): buy YES rung w+1 at yes_ask(w+1) + buy NO
  team-wins-G at (1 − yes_bid(G)). Gross = yes_bid(G) − yes_ask(w+1).
- K−1 (supplementary, exact and tie-robust): for two distinct listed games G1, G2 of the team,
  {wins ≥ K−1} means at most one non-win in the remaining n games, so at least one of G1, G2 is an outright win.
  Hence YES(G1) + YES(G2) pays ≥ 1 whenever rung K−1 resolves YES (a tie in the other game only adds 0.50), and
  NO(K−1) pays 1 otherwise. Lock: NO(K−1) + YES(G1) + YES(G2); gross = yes_bid(K−1) − ask(G1) − ask(G2).
  Needs two listed games, so ARI is skipped.
- Fee per leg: fee(p) = ceil(0.07·p·(1−p)·100)/100 (taker, upper bound). Net = gross − fees of all legs.
- Size = min of the legs' displayed top-of-book sizes (contracts).
- All prices in cents. fetched_at times are UTC on 2026-12-13.

## Records (data check)

| Team | W-L-T | GP | n | Lowest open rung | w+1 | K = w+n | K listed? | Week 14 (Dec 13) | Next listed game |
|---|---|---|---|---|---|---|---|---|---|
| ATL | 3-9-0 | 12 | 5 | 4 | 4 | 8 | yes (top rung) | @CLE | @WAS Dec 20 |
| CAR | 6-6-0 | 12 | 5 | 7 | 7 | 11 | yes (top rung) | vs NO | vs CIN Dec 20 |
| NO | 3-9-0 | 12 | 5 | 4 | 4 | 8 | yes (top rung) | @CAR | @TB Dec 20 |
| TB | 4-8-0 | 12 | 5 | 5 | 5 | 9 | yes (top rung) | @BAL | vs NO Dec 20 |
| ARI | 4-9-0 | 13 | 4 | 5 | 5 | 8 | yes (top rung) | bye | vs NYJ Dec 20 |
| LAR | 7-5-0 | 12 | 5 | 8 | 8 | 12 | yes (top rung) | @SF | vs DAL Dec 20 |
| SF | 11-1-0 | 12 | 5 | 12 | 12 | 16 | yes (top rung; no 17 rung listed) | vs LAR | @LAC Dec 17 (Thu) |
| SEA | 7-5-0 | 12 | 5 | 8 | 8 | 12 | yes (top rung) | vs NYG | @PHI Dec 19 (Sat) |

Sources: ESPN standings (espn.com/nfl/standings, stored copy retrieved 2026-12-13 08:47 UTC) and ClutchPoints
standings (stored copy 09:00 UTC) agree on all eight records. For every team the lowest open ladder rung equals
w+1, so wins are ladder-consistent. Losses cannot be checked against the ladder; games played (12, ARI 13) match
the CBS schedule page, which lists Dec 13 as **Week 14** (not Week 15) with ARI and DAL on bye. In every case
K = w+n is the highest listed rung.

## Per-team tables

Ladder legs (yes bid / ask, with sizes) and game legs. "—" = no quote on that side.

### ATL (3-9-0, n=5, K=8) — ladder fetched 11:52:08.82

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 4 (w+1) | 89 (6.10) | 91 (3.00) |
| 7 (K−1) | 11 (2000) | 13 (1500) |
| 8 (K) | — (0) | 4 (10) |

| Game (ATL wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 ATL@CLE `KXNFLGAME-26DEC13ATLCLE-ATL` | 38 (192,492) | 39 (4,249,377) | 11:53:34.90 | n/a: rung 8 has no YES bid (orderbook confirms empty YES side, so no NO offer) | −53 / −56 (3) |
| Dec 20 ATL@WAS `KXNFLGAME-26DEC20ATLWAS-ATL` | 33 (441.56) | 34 (4,267) | 11:53:39.31 | n/a (same) | −58 / −61 (3) |

K−1 (rung 7, both games): 11 − 39 − 34 = gross −62, net −67 (size 2000 = rung-7 bid size; game ask sizes are larger).

### CAR (6-6-0, n=5, K=11) — ladder fetched 11:52:12.89

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 7 (w+1) | 97 (28) | 98 (26.45) |
| 10 (K−1) | 21 (342.96) | 23 (3221.30) |
| 11 (K) | 2 (4) | 6 (4) |

| Game (CAR wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 NO@CAR `KXNFLGAME-26DEC13NOCAR-CAR` | 70 (274,459) | 71 (1,255,941) | 11:53:34.91 | −69 / −72 (4) | −28 / −31 (26.45) |
| Dec 20 CIN@CAR `KXNFLGAME-26DEC20CINCAR-CAR` | 36 (12) | 38 (3,259) | 11:53:39.27 | −36 / −39 (4) | −62 / −65 (12) |

K−1 (rung 10): 21 − 71 − 38 = gross −88, net −94 (size 342.96).

### NO (3-9-0, n=5, K=8) — ladder fetched 11:52:12.92

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 4 (w+1) | 88 (0.05) | 93 (2.00) |
| 7 (K−1) | 12 (14) | 14 (55.88) |
| 8 (K) | 2 (4540.27) | 3 (1500) |

| Game (NO wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 NO@CAR `KXNFLGAME-26DEC13NOCAR-NO` | 29 (133,979) | 30 (2,041,570) | 11:53:34.91 | −28 / −31 (4540.27) | −64 / −67 (2) |
| Dec 20 NO@TB `KXNFLGAME-26DEC20NOTB-NO` | 29 (890) | 30 (3,542.29) | 11:53:39.22 | −28 / −31 (3542.29) | −64 / −67 (2) |

K−1 (rung 7): 12 − 30 − 30 = gross −48, net −53 (size 14).

### TB (4-8-0, n=5, K=9) — ladder fetched 11:52:12.92

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 5 (w+1) | 94 (4) | 98 (5) |
| 8 (K−1) | 23 (525) | 25 (1071.11) |
| 9 (K) | 4 (125) | 6 (43.83) |

| Game (TB wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 TB@BAL `KXNFLGAME-26DEC13TBBAL-TB` | 44 (301,580) | 45 (1,721,101) | 11:53:34.93 | −41 / −44 (125) | −54 / −57 (5) |
| Dec 20 NO@TB `KXNFLGAME-26DEC20NOTB-TB` | 69 (4,701) | 71 (906) | 11:53:39.22 | −67 / −70 (125) | −29 / −32 (5) |

K−1 (rung 8): 23 − 45 − 71 = gross −93, net −99 (size 525).

### ARI (4-9-0, n=4, K=8; on bye Dec 13) — ladder fetched 11:52:24.87

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 5 (w+1) | 78 (1) | 80 (14) |
| 7 (K−1) | 13 (20.06) | 14 (2) |
| 8 (K) | 3 (39.55) | 5 (1696.88) |

| Game (ARI wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 20 NYJ@ARI `KXNFLGAME-26DEC20NYJARI-ARI` | 38 (431.17) | 40 (5,241.86) | 11:53:44.09 | −37 / −40 (39.55) | −42 / −46 (14) |

K−1: skipped (only one listed game).

### LAR (7-5-0, n=5, K=12) — ladder `KXNFLWINS-27LAR` fetched 11:52:29.94

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 8 (w+1) | 95 (104) | 98 (3) |
| 11 (K−1) | 24 (2685.53) | 25 (61.32) |
| 12 (K) | 5 (2974.80) | 6 (138.16) |

| Game (LAR wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 LAR@SF `KXNFLGAME-26DEC13LARSF-LAR` | 30 (331,109) | 31 (2,624,055) | 11:53:34.82 | −26 / −29 (2974.80) | −68 / −71 (3) |
| Dec 20 DAL@LAR `KXNFLGAME-26DEC20DALLAR-LAR` | 71 (2,620.97) | 73 (154.19) | 11:53:39.30 | −68 / −71 (154.19) | −27 / −30 (3) |

K−1 (rung 11): 24 − 31 − 73 = gross −80, net −86 (size 154.19).

### SF (11-1-0, n=5, K=16) — ladder fetched 11:52:24.97

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 12 (w+1) | 99 (962.49) | — (0) |
| 15 (K−1) | 64 (86.80) | 67 (29) |
| 16 (K) | 23 (35.19) | 26 (1443) |

| Game (SF wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 LAR@SF `KXNFLGAME-26DEC13LARSF-SF` | 69 (184,520) | 70 (1,844,310) | 11:53:34.82 | −47 / −51 (35.19) | n/a: rung 12 has no YES ask (orderbook NO side empty) |
| Dec 17 SF@LAC `KXNFLGAME-26DEC17SFLAC-SF` | 88 (256.67) | 89 (13,052.70) | 11:53:39.26 | −66 / −69 (35.19) | n/a (same) |

K−1 (rung 15): 64 − 70 − 89 = gross −95, net −100 (size 86.80).

### SEA (7-5-0, n=5, K=12) — ladder fetched 11:52:24.97

| Rung | yes bid (size) | yes ask (size) |
|---|---|---|
| 8 (w+1) | 96 (750) | — (0) |
| 11 (K−1) | 43 (600) | 44 (829) |
| 12 (K) | 13 (50.43) | 15 (87) |

| Game (SEA wins) | bid (size) | ask (size) | fetched_at | Ceiling gross / net (size) | Floor gross / net (size) |
|---|---|---|---|---|---|
| Dec 13 NYG@SEA `KXNFLGAME-26DEC13NYGSEA-SEA` | 79 (107,285) | 80 (1,922,275) | 11:53:34.91 | −67 / −70 (50.43) | n/a: rung 8 has no YES ask (orderbook NO side empty) |
| Dec 19 SEA@PHI `KXNFLGAME-26DEC19SEAPHI-SEA` | 76 (1,282.77) | 77 (5,400.27) | 11:53:39.26 | −64 / −67 (50.43) | n/a (same) |

K−1 (rung 11): 43 − 80 − 77 = gross −114, net −120 (size 600).

## Summary

Leg timing: every ladder was read 11:52:08–11:52:30 and every game 11:53:34–11:53:44, so each pair is within
about 1.6 minutes. No pair came within −2c gross, so no back-to-back re-reads were triggered.

**CEILING (tie-robust).** 15 team×game pairs; 13 executable (the 2 ATL pairs have no bid on rung 8, so no NO
offer). Gross > 0: **0**. Net > 0: **0**. Best gross −26c, best net −29c: LAR rung 12 (5c bid) vs LAR wins
Dec 13 @SF (31c ask).

**FLOOR (NOT tie-robust).** 15 pairs; 11 executable (SF rung 12 and SEA rung 8 have no YES ask). Gross > 0:
**0**. Net > 0: **0**. Best gross −27c, best net −30c: LAR rung 8 (98c ask) vs LAR wins Dec 20 vs DAL (71c bid).
Even a positive floor gross would not be a lock, because a tie in G pays the NO leg only 0.50.

**K−1 (exact, tie-robust, three legs).** 7 checks (ARI skipped). Gross > 0: 0. Net > 0: 0. Best gross −48c,
best net −53c: NO rung 7 vs NO wins Dec 13 and Dec 20.

Three tightest ceiling cases:
1. LAR: rung 12 bid 5c (2974.80) at 11:52:29.94 vs `KXNFLGAME-26DEC13LARSF-LAR` ask 31c (2,624,055) at 11:53:34.82. Gross −26c, net −29c.
2. NO: rung 8 bid 2c (4540.27) at 11:52:12.92 vs `KXNFLGAME-26DEC13NOCAR-NO` ask 30c (2,041,570) at 11:53:34.91. Gross −28c, net −31c.
3. NO: rung 8 bid 2c at 11:52:12.92 vs `KXNFLGAME-26DEC20NOTB-NO` ask 30c (3,542.29) at 11:53:39.22. Gross −28c, net −31c.

The structure is far from binding. P(win all n) is priced near the product of the games, which is well below any
single game's price, so the ceiling gap is roughly a 25–70c cushion. Likewise, the w+1 rung sits at 78–98c,
far above any single game. These identities never bind at displayed top-of-book for this share today.

## Data problems / caveats

- Week label: the brief calls Dec 13 "Week 15", but the CBS 2026 schedule page lists Dec 13 as Week 14 (Week 15 is
  Dec 17–21). This does not affect n, which comes from W-L-T.
- Standings came from stored copies of ESPN (08:47 UTC) and ClutchPoints (09:00 UTC). They agree, and wins are
  ladder-consistent for all 8 teams. Losses and ties are not independently checkable from Kalshi.
- `KXNFLWINS-27LA` returns 404, so the Rams ladder is `KXNFLWINS-27LAR`.
- Missing quotes, confirmed with `get_market_orderbook` at about 11:54 UTC (no fetched_at in the orderbook
  response): ATL-8 has an empty YES-bid side, and SF-12 and SEA-8 have empty NO-bid sides (no YES ask). The
  corresponding legs are not executable and are counted as "n/a", not as slack.
- Several ladder top-of-book sizes are tiny (for example NO-4 bid 0.05, LAR-9 ask 0.94, NO-4 ask 2, ARI-5 bid 1), so
  displayed size would cap any pair at single-digit contracts even if slack existed.
- Week-16 game events were not found under the guessed tickers (404). They are presumably not listed yet, since
  the Week-15 events show event metadata from 2026-12-08, about a week before.
- One `get_event_odds` call (NYJARI) returned HTTP 429 and was retried successfully about 5 s later.
