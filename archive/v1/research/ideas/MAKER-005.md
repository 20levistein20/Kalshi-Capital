---
id: MAKER-005
title: Pre-tip post-only maker on the maker-free women's college basketball game-winner books (KXNCAAWBGAME) — gated SHIP, benched until the closing-line window and settlements are measured
family: maker
mandate: P2
author: P2 PM (Dev Ranganathan) with a P2 researcher and developer, bell A 2026-12-09
status: claimed
claimed_by: P2 (strategies/p2_maker/p2_wcbb_pregame_maker.py, bench)
created: 2026-12-09
---

## Hypothesis
MAKER-001 (pre-game men's CBB/NBA/NHL maker) was killed because those series charge makers. The women's
series KXNCAAWBGAME does not: fee `['k', 1.0, 0]` on all 3,622 snapshot observations (12-02 and 12-09),
fee_type `quadratic` in the engine's GET /series cache. It lists ~80–115 games a day with real two-sided
books, so a post-only quote at or 1c inside the touch, pulled before the scheduled tip, should earn part of
the 1–6c spread from recreational takers who want team exposure now.

## Mechanism (why the edge exists and who is on the other side)
Recreational takers pay the spread for immediacy (fills: takers lifted asks 399 times vs hit bids 71 times in
the replay). No incumbent maker is visible: touch sizes are odd lots, not round blocks at both touches across
games. The risk is the other side: closing-line information (injuries, line moves) arriving in the last hours
before tip.

## Markets and data (measured, pods/P2/research/wcbb_book.py, wcbb_book.md)
- 35 snaps; pre-tip books n = 2,979: spread p10/p50/p90 = 1/3/6c, 71% of books ≥ 2c, median vol24 39.5 per
  market; not template books (no size pair in > 10 events per snap).
- Flow by hours to tip (share of 30-min windows with a print): > 24 h 2–4%, 6–24 h 35%, 1–6 h 76%, < 1 h 80%,
  post-tip 88%. About 51% of all volume trades after tip (we never quote then).
- Scheduled tip = close − 48 h, from Kalshi's rules text (48 h postponement clause, read live on CONNND,
  ISUIOWA, AMERUVA); close − exp = 45 h on every market. exp − 3 h is a consistency check only (LESSONS 12-09:
  primary if known else skip, never min/max of the two).
- Clock: slow; depth via ctx.watch.

## Expected edge net of fees and spread, and capacity
Maker fee 0. Touch-join markout vs the two-leg no-vig value: +1.4c unconditional, but fill-conditional
asks +0.65c (next snap) / +0.79c (last pre-tip snap), bids −0.06c / −0.21c (n = 71). Those markouts are near
circular: the last pre-tip snap was a median 26 h before tip. Honest current estimate: ~0.5c per filled
contract, unproven. Capacity: max_events 6 games × 25/side; ~100s of contracts a day.

## Kill condition (pre-declared)
Seat only if ALL hold, measured by a replay over snaps that cover 12:00 ET → tip on at least 5 game days and
Kalshi results for ≥ 100 games:
1. Fill-conditional markout vs the last snap ≤ 1 h before tip is ≥ +0.3c on asks AND ≥ 0c on bids.
2. Settlement P&L of the replayed fills is ≥ 0.
3. KXNCAAWBGAME is in `universe.series_by_pod["P2"]` (request filed: ops/requests/P2-wcbb-universe.md).
Once seated: kill if after 300 filled contracts the 30-min markout is below 0, or net P&L < 0 after 21 days.

## Risks and failure modes
- Fair is the market's own consensus: fair − own mid p50 0.0c, exactly 0 in 31% (developer's check). edge@fill
  will be uninformative (same flaw flagged on P2-04/P2-06). Only markouts and settlement can judge it.
- Closing-line pick-off in the 1–6 h window is untested (LESSONS 12-09: pull on reveal, replay vs independent value).
- The 12:00 ET stop gives up ~tip − 7 h to tip − 1 h, probably the busiest pre-tip hours; unmeasured.
- Gate saw no WCBB market (0 synthetic fills); admitted with `--parent p2_cbb_pregame_maker.py` (own bench
  file, similarity 0.91; see ops/requests/P8-admit-parent-lineage.md).
- Long team codes may fall back to an `E:` subject (ops/requests/P8-game-code-fallback.md).

## Replay readiness (2026-12-15, pods/P2/research/2026-12-15-maker005-readiness.md)
- 4 of the 5 required game days are covered 12:00 ET -> tip (12-09, 12-10, 12-13, 12-14); 12-11/12-12 lost to the
  snap outage. 105 games usable (covered, both legs at the markout reference, result known); 58 have official
  results in data/meta/settled.json, the rest a price proxy that matched official on 35/35 legs.
- Coverage now arrives via the scans (95–213 WCBB markets per snap), so the universe request is no longer binding.
- New pre-seat item: P1-07 already makes dog-NO in these books (~67% of its contracts). The replay must count
  fills on P1-07's side/price; a CIO split ruling is needed before any seat.
- Seat-test replay pre-registered for no earlier than 12-16 08:00Z on 12-09/10/13/14/15 (or the next covered
  slate); never run on 4 days.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi: UConn vs Notre Dame, KXNCAAWBGAME-26DEC09CONNND](https://kalshi.com/markets/kxncaawbgame/womens-college-basketball-game/kxncaawbgame-26dec09connnd) — event page from the connector's search_markets (12-09 14:18Z); both legs close 2026-12-12T00:00Z, i.e. tip 12-10 00:00Z = close − 48 h.
- Kalshi market rules, live `get_market` on the KXNCAAWBGAME games CONNND (leg CONN), ISUIOWA (IOWA), AMERUVA (UVA)
  (12-09 14:10Z): 48 h postponement clause, "both markets will resolve to a fair price" if not started in 48 h.
- Engine snapshots data/snaps/2026-12-02, 2026-12-09 via pods/P2/research/wcbb_book.py and wcbb_window_check.py.
