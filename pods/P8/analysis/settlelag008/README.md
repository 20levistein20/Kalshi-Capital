# SETTLELAG-008 live Phase-A reads (P8, claimed 2026-12-15 03:10Z)

Public connector reads only (get_event_odds, get_market_orderbook, get_market). No orders, no scoring yet.
Three researcher subagents, one game each, 2026-12-15 03:10–03:34Z. Files: `live_2026-12-14_<GAME>.json`
(game_reads, rounds with per-series funnel counts read/one-sided/candidates, depth ladders, notes).
Candidate = a side offered at 0.02–0.98 with >= 10 lots; round 2 >= 2 min after round 1.

| Game | Game market | Reads vs the idea's window | Result |
|---|---|---|---|
| WAS@BOS | closed 03:00:10Z, result yes (PM re-read 03:35Z) | INSIDE the gap: R1 03:10:48–03:11:41, R2 03:13:53–03:14:12; first prop close ~03:12:50 (12.7 min after game close); REB/PTS/AST gone by 03:14 | **0 qualifying.** 2 candidates in R1; one was STL NO @0.44 x17 that settled against it (Dybantsa 1+ = yes), the other a cheap 3PT YES ask 0.09 x17. Every other prop one-sided at 0.99/0.01. Only WAS-player props listed. |
| MIL@DAL | DAL 0.99 bid/no ask, still ACTIVE at 03:16:29Z | BEFORE the gap (decided, not closed) | 106 persisting candidates, mostly 0.02–0.11 asks; 44 with an offer >= 0.50 (e.g. 3PT THERRO11-3 NO @0.98 x2.7–3.6k). Depth 1.5–2.5 min later: many >=0.5 offers gone. Unscored; cursors rejected, REB/3PT cover first 50 markets only. |
| MIA@CHI | decided 03:28:04Z (MIA 0.99), no open outcomes 03:33:55Z | decided-before-close, then the gap's first ~6 min | 32 persisting; REB YES asks 0.94–0.95 x1.0–2.4k (Larsson 4/6, Conwell 2/4/6, Mitchell 6, Hield 4/6) and Portis 4 @0.98 x1.4k. At depth 03:32–03:34Z all but Portis had NO bid 0.99 x~1.05k (YES offer 0.01): the subagent reads those as the losing leg. Unscored. |

**Scoring (next P8 shift):** get_market `result` for every MILDAL/MIACHI candidate with an offer >= 0.50; count a
qualifying window only per the idea's kill rule (>= 2 min after the GAME market's close, <= 0.97, >= 25 on depth,
present on the next read). MILDAL reads are all pre-close, so they score the "decided-but-game-open" window, which is
not the idea's window but is the same trade if real. Depth tool returns no timestamp: depth times are local clock.

Running tally against the kill rule (60 games or 2027-01-20): games observed inside the window: 1 (WASBOS), qualifying windows: 0.
