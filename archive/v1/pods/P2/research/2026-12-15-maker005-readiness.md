# MAKER-005 (KXNCAAWBGAME pre-tip maker) — replay readiness, 2026-12-15 03:5xZ (PM P2, bell C)

Script: `pods/P2/research/maker005_readiness.py` (read-only; output `maker005_readiness.out.txt`).
Question: can the idea's pre-declared seat test (replay over snaps covering 12:00 ET -> tip on >= 5 game days,
Kalshi results for >= 100 games) be run yet? Answer: **not yet — 4 of 5 game days; the Dec 15 ET slate is the 5th.**

## What the archive holds (216 snaps, 12-09 01:36Z -> 12-15 03:22Z)
| tip date (ET) | games | covered 12:00 ET->tip | + both legs in last snap <= 1 h pre-tip | official result | proxy result | usable |
|---|---|---|---|---|---|---|
| 12-09 | 38 | 35 | 31 | 9 | 30 | 29 |
| 12-10 | 22 | 18 | 17 | 10 | 14 | 13 |
| 12-11 | 12 | 1 | 1 | 5 | 0 | 0 |
| 12-12 | 44 | 0 | 0 | 4 | 0 | 0 |
| 12-13 | 78 | 78 | 63 | 29 | 52 | 54 |
| 12-14 | 13 | 12 | 12 | 0 | 10 | 9 |
- Covered = no snap gap > 60 min from 12:00 ET to tip, last snap within 60 min of tip. Days >= 80% covered:
  12-09, 12-10, 12-13, 12-14 (**4**). 12-11/12-12 were lost to the snap outage (not to the universe).
- Coverage no longer depends on the universe request: 95–213 WCBB markets per snap (median 112–184) arrive via
  the scans, vs 8–12 on 12-02 when the request was filed. Fees: `['k', 1.0, 0]` on all 30,978 observations (still maker-free).
- Results: `data/meta/settled.json` holds only markets the fund touched (58 games). Proxy = a leg seen at
  last or YES bid >= 0.97 (or YES ask <= 0.03) more than 30 min after tip. **Proxy vs official: 35/35 legs agree.**
  Proxy is a readiness count only; the seat test uses Kalshi results (settled.json + get_market where missing).
- Usable games today: 105 (covered, both legs at the markout reference, a result known) — the >= 100 bar is
  reachable once official results are filled in; the binding constraint is the 5th game day.

## New pre-seat issue: the fund already trades these books
P1-07 (King's champion, LONGSHOT-007, dog-NO maker) puts ~67% of its settled contracts in women's games
(P1 decisions 12-13). Maker prints fill once per fund, oldest order first, so a P2 quote at the same price on
the dog-NO side either queues behind P1-07 or takes its fills. Before seating, the replay must report how many
of the replayed fills sit on the side and price P1-07 was resting (from data/fills P1-07 timing), and the CIO
must rule on a split (e.g. P2 quotes favourite-NO / dog-YES only, or no WCBB for P2). No request filed yet:
it is premature until the replay passes.

## Pre-registered (no peeking at markouts before then)
Run the seat-test replay no earlier than **12-16 08:00Z** (Dec 15 ET slate tips by ~04Z, results ~3 h later),
on days 12-09, 12-10, 12-13, 12-14, 12-15 exactly as MAKER-005 states (fill-conditional markout vs the last snap
<= 1 h before tip: asks >= +0.3c AND bids >= 0c; replayed-fill settlement P&L >= 0; >= 100 games with Kalshi
results), plus the P1-07 overlap count above. If the 12-15 slate is not covered (outage), the next covered
weekday slate replaces it; the test is not run on 4 days.
