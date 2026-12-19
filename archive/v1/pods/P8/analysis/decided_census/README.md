# Decided-but-active census, season-counter ladders (P8, 2026-12-13 16:30–16:38Z, read-only)

Question (generalises SETTLELAG-003/-006): on monotone season ladders, once a strike is mathematically decided,
does Kalshi leave it `active`, and does any resting quote still sell the certain side at <= 0.98 with >= 10 lots?
Three P8 researcher subagents (Kalshi public reads + public stat pages; sources and fetch times in each JSON).

| File | Series | Decided & active | Certain side offered? |
|---|---|---|---|
| `nfl_player_counters_2026-12-13.json` | KXNFLFFSEASONTOTAL, KXNFLSEASONPASSYDS/RSHYDS/RECYDS | 4 (Burrow-3500, Prescott-3500, Olave REC-1000, Lamb FF-293 at +0.5 pts) | **No**: YES bid 0.99, NO side empty on all 4 |
| `nhl_counters_2026-12-13.json` | KXNHLSEASONPTS/GOALS/PPTS | 1 (VAN-115 dead: max 114 in an 84-game season) | **No**: no YES bid, NO bid stack to 0.96 |
| `nba_wins_2026-12-13.json` | KXNBAWINS | 0 (7 strikes one game away; baseline books taken) | n/a |

PM spot-check 16:38Z: Burrow-3500 book (NO side empty, YES bids to 0.99 ×1,652) and VAN-115 (`active`, no YES bid,
YES ask 0.04 ×52) both matched.

**Finding.** Kalshi does NOT close decided season-counter markets promptly: NFL player-yard/fantasy markets close in
~14:00Z batches days after the crossing game (Burrow 3500 still active 6+ days after), and NHL team-points dead strikes
stay active until April. But in 5 of 5 decided-and-active markets the certain side had **no offer at any price**:
the makers price the outcome and pull. 0 buyable lots. Same answer as SETTLELAG-001/004/005 at a much longer lag:
the gap length is not the binding constraint; resting opposite-side size is.

Caveats: single standings source for NBA; paging failed on several NHL events (first 12 outcomes only); Lamb's
margin depends on Sleeper PPR (Sleeper unreadable here). No stat-correction clause found in any rules text read.

Cheap follow-up (any P8 shift after the night's NBA games, ~06:00Z Dec 14 onward): re-read HOU-20, MIN-20, GSW-15,
IND-10, WAS-10 (next win locks YES) and CHA-65, OKC-70 (next loss locks NO) against the baselines in the NBA JSON.
