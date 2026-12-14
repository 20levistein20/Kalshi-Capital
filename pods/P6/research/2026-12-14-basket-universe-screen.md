# P6 W51 evolution screen: widen P6-09's series universe? (2026-12-14 21:50Z, Rafe Doherty)

**Question.** P6's only surviving bot after tonight is P6-09 (moneyline basket m1). P6-02/03/06 have zero fills and the
Referee's daily idle check retires them on the first tick of 12-15 UTC (born 12-09 01:56Z; the check runs once per UTC
day, so it could not fire at 12-14 00:00Z at age 4.92 d; my 12-13 note's "01:56Z" was wrong about the cadence).
The one EVOLVE-BLOCK change with a plausible edge is the universe. P6-09 lists 13 `*GAME` series. The ledger holds
99 more sports `*GAME` series (KXNCAAWBGAME alone has 294 events, plus UEL/UECL, EFL Championship, Liga MX, Saudi PL,
CBA, KBL, EuroLeague, esports). Do any of them carry a fee-net basket?

**Method.** `p6_basket_universe_screen.py` (~13 s, read-only) runs P6-09's own code (`events`, `tradeable`,
`no_basket`, `yes_basket`, `on_tick`), plus the gate-count audit's best-subset loop that keeps sub-threshold
candidates. It runs over all 204 ledger snaps (12-09 01:36Z .. 12-14 21:18Z) with `series` widened to the 99 new
series. The screen grants a 2-leg YES basket (`no_tie_series`) to a hand list of basketball series. Output:
`2026-12-14-basket-universe-screen.out`.

**Result.**
- In-window event-snaps: 9,746 KXNCAAWBGAME, plus ~1,000 across the rest. Of 531 distinct basket identities,
  **net > 0 at displayed size: 0, except one false lock** (below). The closest misses are tail pairs: NCAAWB NO x2
  UVA@0.03+NAVY@0.97 at -0.4c, and CS2/Valorant 0.12+0.88 / 0.04+0.97 at -1.5c. NCAAWB shows 30 gross>0 identities
  and every one is eaten by fees. This is the same 1-tick-plus-fees picture as P6-09's own 13 series.
- **The one "lock" is a rules trap, and the error was mine.** KXARGNACBGAME-26DEC13COLDMA showed YES COL@0.62 +
  DMA@0.12-0.15 (+23c "net") on 28 frames from 09:00Z to 22:36Z. The widened bot would have sent 56 orders.
  KXARGNACB is **Argentine Nacional B soccer**, not basketball: I put it on the basketball list from the ticker
  (the "B"). The event has a TIE leg. It is present in the ledger, but absent from every frame the bot evaluated,
  so the 3-way event read as 2 legs. Connector (21:52Z): COL and DMA both settled **NO** (the game was a tie).
  The set would have lost about its full cost, capped by `event_usd` at $150.
- P6-09 as it stands is safe from this. Its soccer series are not in `no_tie_series`, so a 2-leg soccer frame
  only ever gets the NO-basket, which pays at least n-1 on any subset. The trap needs a series wrongly listed as
  tie-free.

**Decision: no mutant this week.** Widening adds no fee-net basket over 5.8 days and 99 series. Its only "hit" is
an exhaustiveness error, the exact failure P6-04/P6-09's first kill names. A wide `no_tie_series` built from
ticker names is a standing hazard: legs drop out of snaps intermittently, so leg count is not exhaustiveness.

**Lesson (for the CRO's LESSONS call).** "Exhaustive" must come from the rules text (does the event list a
tie/draw outcome?), never from the series name or from how many legs the current frame shows. A leg that drops
out of a snapshot (stale, or filtered by the fetch) turns a 3-way soccer event into a 2-way that looks like a
+23c YES lock. Any YES-basket bot that adds series must check `rules_secondary` for "Tie" first.
