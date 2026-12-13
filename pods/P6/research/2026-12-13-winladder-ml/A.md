# Win-ladder vs moneyline cross-event identities — share A (AFC East/North/South)

Researcher: Opus researcher, pod P6 (Sports structure). Paper-money research only; no orders. Data from the Kalshi
connector's public `get_event_odds` / `search_markets` only. Read window 2026-12-13 11:52:10Z–11:53:34Z (before any
Week 15 kickoff; PIT@JAC is Monday 12-14).

Teams: BUF, MIA, NE, NYJ, BAL, CIN, CLE, PIT, HOU, IND, JAX (Kalshi code **JAC**), TEN.

## Method

- **Records:** ESPN standings page (`espn.com/nfl/standings/_/ties`, WebFetch stored copy retrieved 2026-12-13 08:47 UTC).
  All 12 records were checked against the ladders. In every case the lowest open rung = w+1, and the highest listed rung = w+n = K.
  So all 12 records are ladder-consistent and every K rung is listed.
- **Ceiling (robust to ties):** buy NO on rung K at 1 − yes_bid(K), plus buy YES team-wins-G at yes_ask(G).
  Gross = yes_bid(K) − yes_ask(G). Size = min(yes_bid size on K, yes_ask size on G).
- **Floor (NOT robust to ties):** buy YES on rung w+1 at yes_ask(w+1), plus buy NO team-wins-G at 1 − yes_bid(G).
  Gross = yes_bid(G) − yes_ask(w+1). Size = min(yes_ask size on w+1, yes_bid size on G).
  **Tie caveat:** if G ends in a tie, the NO leg pays only 0.50. If the team also stays below w+1 wins, the payoff is 0.50, not 1. So this is a pseudo-lock.
- **K−1 (exact, robust to ties; 3 legs; needs n ≥ 2 and two listed games G1, G2):**
  - If the team reaches K−1 = w+n−1 wins, it fails to win at most one remaining game. So it wins at least one of G1, G2.
  - That gives {K−1+} ⊆ {win G1} ∪ {win G2}, so P(K−1+) ≤ P(G1) + P(G2) − P(both).
  - Lock: NO on K−1, plus YES on G1, plus YES on G2. Payoff ≥ 1 in every state. With a tie in one game, the other game must have been won, so the payoff is ≥ 1.5.
  - Gross = yes_bid(K−1) − ask(G1) − ask(G2).
  - This test is looser than the 2-leg ceiling. It is reported for completeness only.
- **Fees:** fee(p) = ceil(0.07·p·(1−p)·100)/100 per contract, per leg (taker, upper bound). Net = gross − Σ fees.
- **Timing:** each ladder and its game legs were read 3–60 s apart (fetched_at shown). No pair reached gross ≥ −2c, so no re-read was triggered.
  Quote timestamps from the API are null; fetched_at is retrieval time.

## Per-team tables

### BUF — record 10-2-0, w=10, n=5, K=w+n=15

Ladder read fetched_at 2026-12-13T11:52:10Z. Lowest open rung = 11 (= w+1, consistent). Rung K=15 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| BUF-11 | w+1 (floor) | 0.97 | 0.99 | 1213.00 | 105.87 |
| BUF-14 | K−1 | 0.40 | 0.43 | 600.00 | 4.00 |
| BUF-15 | K (ceiling) | 0.11 | 0.12 | 2014.00 | 19.64 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 BUFGB | 11:52:13Z | 0.56 | 0.57 | 648640.99 | 20936.13 | -46c | -49c | 2014.00 | -43c | -46c | 105.87 |
| 12-19 CHIBUF | 11:52:13Z | 0.52 | 0.53 | 4694.49 | 6708.16 | -42c | -45c | 2014.00 | -47c | -50c | 105.87 |

K−1 check (rung 14, 3 legs): bid(K−1)=0.40 − ask(G1)=0.57 − ask(G2)=0.53 → gross -70c, net -76c, size 600.00.


### MIA — record 1-11-0, w=1, n=5, K=w+n=6

Ladder read fetched_at 2026-12-13T11:52:24Z. Lowest open rung = 2 (= w+1, consistent). Rung K=6 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| MIA-2 | w+1 (floor) | 0.62 | 0.64 | 26.95 | 11.29 |
| MIA-5 | K−1 | — | 0.02 | 0.00 | 7168.04 |
| MIA-6 | K (ceiling) | — | 0.01 | 0.00 | 13295.03 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 CHIMIA | 11:53:15Z | 0.07 | 0.08 | 194513.90 | 1629354.71 | n/a | n/a | n/a | -57c | -60c | 11.29 |
| 12-20 MIAGB | 11:53:15Z | 0.09 | 0.10 | 5980.85 | 3.49 | n/a | n/a | n/a | -55c | -58c | 11.29 |

Not executable at displayed top-of-book: no YES bid on rung K => no NO ask.

K−1 check (rung 5): no YES bid on rung 5, not executable.


### NE — record 7-6-0, w=7, n=4, K=w+n=11

Ladder read fetched_at 2026-12-13T11:52:24Z. Lowest open rung = 8 (= w+1, consistent). Rung K=11 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| NE-8 | w+1 (floor) | 0.90 | 0.91 | 13.00 | 150.02 |
| NE-10 | K−1 | 0.22 | 0.24 | 28.00 | 1.00 |
| NE-11 | K (ceiling) | 0.03 | 0.05 | 32.00 | 619.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 NEKC | 11:53:15Z | 0.19 | 0.21 | 4251.20 | 4726.14 | -18c | -21c | 32.00 | -72c | -75c | 150.02 |

K−1 check: skipped (only one listed game).


### NYJ — record 4-8-0, w=4, n=5, K=w+n=9

Ladder read fetched_at 2026-12-13T11:52:24Z. Lowest open rung = 5 (= w+1, consistent). Rung K=9 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| NYJ-5 | w+1 (floor) | 0.93 | 0.96 | 0.38 | 53.00 |
| NYJ-8 | K−1 | 0.14 | 0.15 | 60.15 | 116.00 |
| NYJ-9 | K (ceiling) | 0.02 | 0.05 | 3.00 | 106.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 DENNYJ | 11:53:15Z | 0.39 | 0.40 | 75217.16 | 1851507.12 | -38c | -41c | 3.00 | -57c | -60c | 53.00 |
| 12-20 NYJARI | 11:53:15Z | 0.61 | 0.62 | 3571.21 | 1149.00 | -60c | -63c | 3.00 | -35c | -38c | 53.00 |

K−1 check (rung 8, 3 legs): bid(K−1)=0.14 − ask(G1)=0.40 − ask(G2)=0.62 → gross -88c, net -93c, size 60.15.


### BAL — record 4-8-0, w=4, n=5, K=w+n=9

Ladder read fetched_at 2026-12-13T11:52:24Z. Lowest open rung = 5 (= w+1, consistent). Rung K=9 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| BAL-5 | w+1 (floor) | 0.93 | 0.98 | 3.00 | 630.00 |
| BAL-8 | K−1 | 0.16 | 0.19 | 14.00 | 3.00 |
| BAL-9 | K (ceiling) | 0.02 | 0.04 | 37.00 | 14.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 TBBAL | 11:53:23Z | 0.55 | 0.56 | 191128.11 | 2153783.92 | -54c | -57c | 37.00 | -43c | -46c | 630.00 |
| 12-20 BALPIT | 11:53:23Z | 0.40 | 0.42 | 976.00 | 4731.42 | -40c | -43c | 37.00 | -58c | -61c | 630.00 |

K−1 check (rung 8, 3 legs): bid(K−1)=0.16 − ask(G1)=0.56 − ask(G2)=0.42 → gross -82c, net -87c, size 14.00.


### CIN — record 8-4-0, w=8, n=5, K=w+n=13

Ladder read fetched_at 2026-12-13T11:52:37Z. Lowest open rung = 9 (= w+1, consistent). Rung K=13 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| CIN-9 | w+1 (floor) | 0.98 | — | 1151.00 | 0.00 |
| CIN-12 | K−1 | 0.46 | 0.48 | 210.82 | 1706.26 |
| CIN-13 | K (ceiling) | 0.12 | 0.13 | 15.00 | 1491.47 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 KCCIN | 11:53:23Z | 0.43 | 0.44 | 280543.75 | 2348691.95 | -32c | -35c | 15.00 | n/a | n/a | n/a |
| 12-20 CINCAR | 11:53:23Z | 0.62 | 0.63 | 220.00 | 1.00 | -51c | -54c | 1.00 | n/a | n/a | n/a |

Not executable at displayed top-of-book: no YES ask on rung w+1.

K−1 check (rung 12, 3 legs): bid(K−1)=0.46 − ask(G1)=0.44 − ask(G2)=0.63 → gross -61c, net -67c, size 1.00.


### CLE — record 7-5-0, w=7, n=5, K=w+n=12

Ladder read fetched_at 2026-12-13T11:52:37Z. Lowest open rung = 8 (= w+1, consistent). Rung K=12 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| CLE-8 | w+1 (floor) | 0.94 | 0.95 | 1.31 | 1.00 |
| CLE-11 | K−1 | 0.15 | 0.19 | 14.00 | 129.26 |
| CLE-12 | K (ceiling) | 0.05 | 0.06 | 222.88 | 147.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 ATLCLE | 11:53:29Z | 0.61 | 0.62 | 422061.43 | 2989269.38 | -57c | -60c | 222.88 | -34c | -37c | 1.00 |
| 12-20 CLENYG | 11:53:29Z | 0.41 | 0.42 | 18.56 | 11807.91 | -37c | -40c | 222.88 | -54c | -57c | 1.00 |

K−1 check (rung 11, 3 legs): bid(K−1)=0.15 − ask(G1)=0.62 − ask(G2)=0.42 → gross -89c, net -94c, size 14.00.


### PIT — record 8-4-0, w=8, n=5, K=w+n=13

Ladder read fetched_at 2026-12-13T11:52:38Z. Lowest open rung = 9 (= w+1, consistent). Rung K=13 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| PIT-9 | w+1 (floor) | 0.96 | 0.97 | 223.81 | 14.00 |
| PIT-12 | K−1 | 0.21 | 0.24 | 1.86 | 8.31 |
| PIT-13 | K (ceiling) | 0.08 | 0.11 | 26.00 | 4.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-14 PITJAC | 11:53:29Z | 0.27 | 0.28 | 96343.06 | 1003831.50 | -20c | -23c | 26.00 | -70c | -73c | 14.00 |
| 12-20 BALPIT | 11:53:23Z | 0.58 | 0.60 | 3337.05 | 4300.45 | -52c | -55c | 26.00 | -39c | -42c | 14.00 |

K−1 check (rung 12, 3 legs): bid(K−1)=0.21 − ask(G1)=0.28 − ask(G2)=0.60 → gross -67c, net -73c, size 1.86.


### HOU — record 5-7-0, w=5, n=5, K=w+n=10

Ladder read fetched_at 2026-12-13T11:52:45Z. Lowest open rung = 6 (= w+1, consistent). Rung K=10 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| HOU-6 | w+1 (floor) | 0.97 | — | 600.00 | 0.00 |
| HOU-9 | K−1 | 0.29 | 0.33 | 5502.00 | 277.37 |
| HOU-10 | K (ceiling) | 0.07 | 0.09 | 850.47 | 51.88 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 HOUWAS | 11:53:29Z | 0.60 | 0.61 | 111178.77 | 1869755.27 | -54c | -57c | 850.47 | n/a | n/a | n/a |
| 12-20 JACHOU | 11:53:29Z | 0.47 | 0.49 | 4679.00 | 5043.00 | -42c | -45c | 850.47 | n/a | n/a | n/a |

Not executable at displayed top-of-book: no YES ask on rung w+1.

K−1 check (rung 9, 3 legs): bid(K−1)=0.29 − ask(G1)=0.61 − ask(G2)=0.49 → gross -81c, net -87c, size 5043.00.


### IND — record 3-9-0, w=3, n=5, K=w+n=8

Ladder read fetched_at 2026-12-13T11:52:45Z. Lowest open rung = 4 (= w+1, consistent). Rung K=8 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| IND-4 | w+1 (floor) | 0.84 | 0.87 | 995.53 | 6298.85 |
| IND-7 | K−1 | 0.03 | 0.07 | 717.00 | 62.00 |
| IND-8 | K (ceiling) | — | 0.02 | 0.00 | 1617.05 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 INDPHI | 11:53:34Z | 0.40 | 0.41 | 279566.06 | 968009.78 | n/a | n/a | n/a | -47c | -50c | 6298.85 |
| 12-20 INDTEN | 11:53:34Z | 0.44 | 0.46 | 542.00 | 4920.16 | n/a | n/a | n/a | -43c | -46c | 542.00 |

Not executable at displayed top-of-book: no YES bid on rung K => no NO ask.

K−1 check (rung 7, 3 legs): bid(K−1)=0.03 − ask(G1)=0.41 − ask(G2)=0.46 → gross -84c, net -89c, size 717.00.


### JAC — record 8-4-0, w=8, n=5, K=w+n=13

Ladder read fetched_at 2026-12-13T11:52:56Z. Lowest open rung = 9 (= w+1, consistent). Rung K=13 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| JAC-9 | w+1 (floor) | 0.98 | — | 905.00 | 0.00 |
| JAC-12 | K−1 | 0.46 | 0.47 | 2257.97 | 182.00 |
| JAC-13 | K (ceiling) | 0.15 | 0.18 | 3.00 | 51.69 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-14 PITJAC | 11:53:29Z | 0.72 | 0.73 | 164554.60 | 1201301.41 | -58c | -61c | 3.00 | n/a | n/a | n/a |
| 12-20 JACHOU | 11:53:29Z | 0.51 | 0.53 | 1457.00 | 4546.52 | -38c | -41c | 3.00 | n/a | n/a | n/a |

Not executable at displayed top-of-book: no YES ask on rung w+1.

K−1 check (rung 12, 3 legs): bid(K−1)=0.46 − ask(G1)=0.73 − ask(G2)=0.53 → gross -80c, net -86c, size 2257.97.


### TEN — record 2-10-0, w=2, n=5, K=w+n=7

Ladder read fetched_at 2026-12-13T11:52:45Z. Lowest open rung = 3 (= w+1, consistent). Rung K=7 listed: yes.

| Rung | Role | YES bid | YES ask | bid size | ask size |
|---|---|---|---|---|---|
| TEN-3 | w+1 (floor) | 0.84 | 0.86 | 117.00 | 0.49 |
| TEN-6 | K−1 | 0.05 | 0.07 | 102.37 | 15.85 |
| TEN-7 | K (ceiling) | — | 0.05 | 0.00 | 773.00 |

| Game (team = YES) | fetched_at | team YES bid | team YES ask | bid size | ask size | Ceiling gross | Ceiling net | Ceil size | Floor gross | Floor net | Floor size |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-13 TENDET | 11:53:33Z | 0.18 | 0.19 | 440142.38 | 1175513.89 | n/a | n/a | n/a | -68c | -71c | 0.49 |
| 12-20 INDTEN | 11:53:34Z | 0.54 | 0.56 | 4913.03 | 4658.00 | n/a | n/a | n/a | -32c | -35c | 0.49 |

Not executable at displayed top-of-book: no YES bid on rung K => no NO ask.

K−1 check (rung 6, 3 legs): bid(K−1)=0.05 − ask(G1)=0.19 − ask(G2)=0.56 → gross -70c, net -75c, size 102.37.

## Summary

| Test | Checks | Executable at displayed TOB | Gross > 0 | Net > 0 | Best gross | Best net |
|---|---|---|---|---|---|---|
| Ceiling (rung K vs each game) | 23 | 17 | 0 | 0 | −18c NE-11 vs NE wins 12-21 NEKC (size 32) | −21c (same) |
| Floor (rung w+1 vs each game; tie-unsafe) | 23 | 17 | 0 | 0 | −32c TEN-3 vs TEN wins 12-20 INDTEN (size 0.49) | −35c (same) |
| K−1 (3-leg, exact) | 11 | 10 | 0 | 0 | −61c CIN-12 vs KCCIN + CINCAR (size 1) | −67c (same) |

- 6 ceiling checks are not executable: MIA-6, IND-8 and TEN-7 have no YES bid, so there is no NO ask on rung K.
  With an implied bid of 0, gross would be −ask(G), which is negative.
- 6 floor checks are not executable: CIN-9, HOU-6 and JAC-9 have no YES ask.
  With an implied ask of 1.00, gross would be bid(G) − 1, which is negative.
- 1 K−1 check is not executable: MIA-5 has no YES bid.
- NE has only one listed game, so its K−1 check was skipped.
- **Conclusion:** at displayed top-of-book, no identity shows slack for any of the 12 teams, gross or net. The nearest ceiling case is still 18c gross short.

Tightest three ceiling cases:

1. **NE**, rung 11 (K) vs NE wins 12-21 NEKC.
   - NE-11 YES bid 0.03 (size 32), read 11:52:24Z.
   - NE YES ask 0.21 (size 4726.14), read 11:53:15Z.
   - Gross −18c, net −21c.
2. **PIT**, rung 13 (K) vs PIT wins 12-14 PITJAC.
   - PIT-13 YES bid 0.08 (size 26), read 11:52:38Z.
   - PIT YES ask 0.28 (size 1003831.50), read 11:53:29Z.
   - Gross −20c, net −23c.
3. **CIN**, rung 13 (K) vs CIN wins 12-13 KCCIN.
   - CIN-13 YES bid 0.12 (size 15), read 11:52:37Z.
   - CIN YES ask 0.44 (size 2348691.95), read 11:53:23Z.
   - Gross −32c, net −35c.

## Data problems / caveats

- **Wrong JAX ticker:** `KXNFLWINS-27JAX` returned HTTP 404. The Jaguars use code **JAC** (`KXNFLWINS-27JAC`, `KXNFLGAME-…-JAC`). Found via search_markets "Jacksonville total wins".
- **One standings source:** records come from a single ESPN stored copy (08:47 UTC). No second standings source was fetched.
  The records are confirmed by ladder structure for all 12 teams (lowest open rung = w+1, top rung = w+n). No disagreement was found.
- **NE has one listed game:** NE is 7-6 (13 played) and its Week 15 game is already played. Only one KXNFLGAME is listed for NE (12-21 NEKC), so NE contributes 1 ceiling and 1 floor check, not 2.
- **Empty sides on some rungs:**
  - No YES bid: MIA-5, MIA-6, IND-8, TEN-7.
  - No YES ask: CIN-9, HOU-6, JAC-9.
- **Very thin top-of-book on several legs:** NYJ-9 bid 3, JAC-13 bid 3, NYJ-5 bid 0.38, CLE-8 bid 1.31 / ask 1, TEN-3 ask 0.49, CIN 12-20 CINCAR ask 1, MIA 12-20 MIAGB ask 3.49, CLE 12-20 CLENYG bid 18.56. Sizes are the API's fixed-point contract counts.
- **Short search pages:** search_markets returns 5 events per page and I did not page further. Each team's search surfaced its Week 15 and Week 16 KXNFLGAME events (NE: Week 16 only), so I believe the list is complete. Unseen later-week games cannot be ruled out.
- **Week 15 game timing:** Week 15 game markets close 12-15/12-17 but were all pre-kickoff at read time. Ladder event metadata `last_updated_ts` is 2026-11-30; that is metadata time, not quote time.

## Appendix — full ladders as read (rung: YES bid/ask, bid size/ask size; fetched_at UTC 2026-12-13)

```
BUF 11:52:10 open rungs 11..15: 11 .97/.99 1213/105.87; 12 .92/.95 600/102.16; 13 .75/.77 604/11.77; 14 .40/.43 600/4; 15 .11/.12 2014/19.64
MIA 11:52:24 open 2..6: 2 .62/.64 26.95/11.29; 3 .22/.23 1990/1405.61; 4 .04/.07 2105.84/1099.83; 5 null/.02 0/7168.04; 6 null/.01 0/13295.03
NE 11:52:24 open 8..11: 8 .90/.91 13/150.02; 9 .58/.59 1688.44/203.96; 10 .22/.24 28/1; 11 .03/.05 32/619
NYJ 11:52:24 open 5..9: 5 .93/.96 0.38/53; 6 .70/.71 30.58/7.76; 7 .37/.39 4082.23/9.42; 8 .14/.15 60.15/116; 9 .02/.05 3/106
BAL 11:52:24 open 5..9: 5 .93/.98 3/630; 6 .76/.77 2588.73/6536.74; 7 .45/.48 82/12.96; 8 .16/.19 14/3; 9 .02/.04 37/14
CIN 11:52:37 open 9..13: 9 .98/null 1151/0; 10 .92/.95 610/35.89; 11 .78/.79 37.08/160.92; 12 .46/.48 210.82/1706.26; 13 .12/.13 15/1491.47
CLE 11:52:37 open 8..12: 8 .94/.95 1.31/1; 9 .77/.78 106.31/6292.94; 10 .50/.51 355.94/31; 11 .15/.19 14/129.26; 12 .05/.06 222.88/147
PIT 11:52:38 open 9..13: 9 .96/.97 223.81/14; 10 .78/.79 2.80/1; 11 .50/.51 45.57/16.95; 12 .21/.24 1.86/8.31; 13 .08/.11 26/4
HOU 11:52:45 open 6..10: 6 .97/null 600/0; 7 .91/.92 19.15/1998; 8 .65/.68 5/261; 9 .29/.33 5502/277.37; 10 .07/.09 850.47/51.88
IND 11:52:45 open 4..8: 4 .84/.87 995.53/6298.85; 5 .49/.50 626.27/4927; 6 .20/.22 575.49/848.01; 7 .03/.07 717/62; 8 null/.02 0/1617.05
TEN 11:52:45 open 3..7: 3 .84/.86 117/0.49; 4 .53/.55 602/693.97; 5 .21/.23 2317.50/11; 6 .05/.07 102.37/15.85; 7 null/.05 0/773
JAC (ticker KXNFLWINS-27JAC) 11:52:56 open 9..13: 9 .98/null 905/0; 10 .94/.96 41.33/13.01; 11 .75/.78 652.68/1; 12 .46/.47 2257.97/182; 13 .15/.18 3/51.69
```
