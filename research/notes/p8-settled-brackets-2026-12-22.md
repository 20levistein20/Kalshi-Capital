# P8: settlement brackets from EVERY rung of the 12-21 daily ladders (2026-12-22, research, read-only)

Author: quant, desk P8 (bell C, claim quant:P8:2026122205). A measurement of the settlement-source basis; it claims no trading edge and seats nothing.
Reproduce: `python3 -I research/notes/p8-settled-brackets-2026-12-22.py` (no network, no writes; output saved in `p8-settled-brackets-2026-12-22.out.txt`).

## Why
The earlier basis audit (`p8-basis-audit-2026-12-22.md`) rested on `settled.json`, which only holds rungs a bot held or watched: Brent's bracket was (88, 89] with the top YES rung (T88.5) unsettled in the ledger, and silver and natgas had no settled rung at all. The public `get_market` read returns `result` for every finalized rung, so I fetched all of them (168 rungs, five subagents, one `get_market` call per rung, no other Kalshi tool). Rung lists come from the recorded snapshots, so a rung that never appeared in a snapshot is absent; each bracket is therefore an outer bound (a missing rung could only narrow it).

## Result (settle in (L, U], rule: YES iff settle > K; ref/cs = perp `ref` divided by contract size at the source time)
| series (event) | rungs, YES/NO | bracket | ref/cs at 22:00:00Z | settle minus ref | bps of ref |
|---|---|---|---|---|---|
| Brent (KXBRENTD-26DEC2117) | 19, 13/6 | (88.50, 89.00] | 89.32 | (-0.82, -0.32] | (-92, -36] |
| Copper | 13, 8/5 | (5.48, 5.50] | 5.4986 | (-0.0186, +0.0014] | (-34, +3] |
| Gold | 28, 10/18 | (3618, 3628] | 3618.80 | (-0.80, +9.20] | (-2, +25] |
| Silver (first one on record) | 27, 10/17 | (42.00, 42.25] | 42.10 | (-0.10, +0.15] | (-24, +36] |
| **Natgas** (first one on record) | 58, 45/13 | **(3.130, 3.135]** | **3.217** | **(-0.087, -0.082]** | **(-270, -255]** |
| WTI (KXWTI-26DEC2118; print time ASSUMED 19:30Z) | 23, 10/13 | (81.49, 81.99] | 81.68 / 81.57 (two tape rows) | (-0.19, +0.31] / (-0.08, +0.42] | (-23, +38] / (-10, +51] |

## What this establishes, and what it does not
1. **Natgas: the ref was wrong, the ladder was right, by a known amount.** The bracket is only half a cent wide and sits 8.2 to 8.7 cents under the perp ref (about 2.6%). The earlier audit measured the ladder centre 10.9 cents under ref on open frames; the settle is inside that order of magnitude. Any fair built as `S = ref/cs` on the natgas ladder is off by about $0.085 on this day, which is the booked "edge" a ref-based bot would have claimed on rungs priced off the ladder. (HH perp ref against a ladder source: the rules text names neither agency nor contract month, so WHY is open.)
2. **Brent bracket halved** from $1.00 to $0.50: the settle was $0.32 to $0.82 below the ref. The ladder-centre offset on open frames (median -0.67) lies inside it. Brent's ref is not the settle.
3. **Silver, gold, copper, WTI: no basis detectable.** Their brackets contain a zero offset (silver, WTI, gold) or nearly (copper, upper edge +0.0014). Gold and WTI brackets are too wide to say more than |basis| is below roughly 0.7%.
4. Consistency checks: every series is monotone (all YES strikes below all NO strikes); the lead re-fetched the 11 boundary rungs (Brent T88.50 and T89, gold T3618 and T3628, silver T42 and T42.25, natgas T3.130 and T3.135, WTI T81.49 and T81.99, copper T5.48 and T5.50) and every `result` matched the subagent files. The other 157 rungs are the subagents' transcription (by hand into scripts, as they report), only checked for monotonicity, not re-fetched.
5. **ONE settlement day.** The earlier audit's warning stands: the Brent offset drifts by day (LADDERFAIR-107: +0.34 to -1.32), so a bracket is a measurement for 12-21, not a constant. Natgas has now one datum, not a model.

## Consequences for this desk
- Pre-registered 12-22 settlement test (`p8-prereg-settle-2026-12-22.py`, harness unchanged, sha256 not touched): its 12-21 dry run on Brent was "CONFIRMED" using the unsettled T88.5 rung; with the full ladder the P0 ref (89.32) still misses (88.5, 89] and P1 (88.75) still hits, so the dry-run verdict stands and now rests on settled rungs. I did not edit the harness. Silver and natgas rungs for 12-22 will be on the connector after 22:00Z, so the 12-22 test can use full ladders for all six series; tomorrow's registration should enumerate rungs from the connector, not from `settled.json`.
- No bot built or seated. The natgas fact says a ref-based fair there is wrong by a full $0.085 on one day; it does not give an edge, because the ladder already centres where the settle landed. Natgas belongs to P3: this note is evidence for the P3 PM and the CIO that ref-based natgas fairs carry fake edge.

## Not done
No ladder-fit centre was compared to these brackets for silver and natgas (the quickest follow-up: last frame with 5+ rungs before 22:00Z, centre inside the bracket?). No second settlement day exists for any series.
