# NFL season win ladder vs single-game moneyline, keyed by team (2026-12-13, PM P6)

**Question.** Do Kalshi's NFL season win ladders (`KXNFLWINS-27<TEAM>-<k>`, "at least k regular-season wins") and
the same team's listed single-game moneylines (`KXNFLGAME-…-<TEAM>`; a tie pays 0.50 per side) ever show
fee-net slack at displayed top-of-book? This is the one cross-event, team-keyed identity family P6 had not measured.
It is a live connector read (public read tools only), taken 11:52-11:54Z before the NFL Week 14 Sunday kickoffs.
The ledger cannot answer it: the engine universe holds one KXNFLWINS market (`KXNFLWINS-27NYG-10`).

**Identities** (w = current wins, n = games left, K = w + n = "win out"):
- **Ceiling (holds through ties).** P(K+) ≤ P(win G) for every remaining game G. Lock: NO rung K + YES team-wins-G.
- **K−1 (holds through ties).** K−1+ requires an outright win in at least one of two listed games G1, G2.
  Lock: NO rung K−1 + YES G1 + YES G2.
- **Floor (breaks on a tie).** P(w+1 +) ≥ P(win G). Not a lock, because a tie in G pays the NO leg only 0.50.

Fee per leg: ceil(0.07·p·(1−p)·100)/100, the taker upper bound.

## Result: 0 of 117 executable checks (50 ceiling, 40 floor, 27 K−1) gross > 0 (all 32 teams)

| File | Teams | Ceiling exec. (gross>0) | Floor exec. (gross>0) | K−1 exec. (gross>0) | Best ceiling gross / net |
|---|---|---|---|---|---|
| A.md | AFC East/North/South (12) | 17 (0) | 17 (0) | 10 (0) | −18c / −21c NE-11 vs NE @KC 12-21 |
| B.md | AFC West, NFC East/North (12) | 20 (0) | 12 (0) | 10 (0) | −19c / −22c NYG-12 vs NYG @SEA 12-13 |
| C.md | NFC South/West (8) | 13 (0) | 11 (0) | 7 (0) | −26c / −29c LAR-12 vs LAR @SF 12-13 |

- **Not executable:** a rung with an empty side (e.g. MIA-6/IND-8/TEN-7/LAC-6/ATL-8 have no YES bid; the w+1 rung of
  DEN/KC/CHI/DET/GB/CIN/HOU/JAC/SF/SEA has no YES ask).
- **Ladder cross-check:** every team's lowest open rung is w+1 and its highest listed rung is exactly K, which agrees
  with the ESPN/ClutchPoints standings on wins.
- **PM check:** I re-read NYG myself at 11:56:32Z: rung 12 bid 0.02 (size 24.06), NYG-wins-12-13 ask 0.21, so −19c
  gross. This matches B.
- **PM error, caught by researcher B:** before the fan-out I took KC 13+ (bid 0.55) vs KC-wins-today (ask 0.57) to be
  a −2c ceiling case. KC is 9-3 with 5 games left, so K = 14 (bid 0.17, −40c gross). Rung 13 is K−1, and no
  single-game bound applies to it.
- **Ticker codes:** Kalshi uses JAC (not JAX) and LAR (not LA).

**Why the slack is structural.** With 4-5 games left, "win out" is a product of four or five probabilities. It trades
at 1-17c, against single games at 20-80c. The w+1 rung ("win any one") trades at 78-98c, far above any single game.
Both bounds stay loose by tens of cents until a team has one or two games left.

**When it could bind.** Kalshi labels today Week 14, and the ladders close 2027-01-18. When n = 1 (Week 18, about
Jan 9-10, 2027), rung K and the final-game moneyline are the same event, except that a tie leaves rung K NO and
pays the moneyline 0.50. The tie-robust lock is NO K + YES G. Any slack would come from a thin ladder (top sizes of
3-30 contracts are common) lagging a liquid moneyline that moves on rest or injury news. When n = 2 (Week 17), the
ceiling and K−1 identities are the tightest available.

**Decision.** No bot and no idea filed now. Re-measure with this brief on the Week 17 and Week 18 slates. The pass
rule, set in advance: at least 3 ceiling or K−1 pairs net > 0 at displayed size ≥ 10, with both legs read within
5 s, on one slate. Only then file a Bazaar idea, with a universe request for KXNFLWINS. Post-result lag on these
ladders belongs to P8 (SETTLELAG-006), not P6.
