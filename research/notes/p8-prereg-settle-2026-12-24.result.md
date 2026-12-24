# P8 pre-registered settle test, day 4 (event day 26DEC24): result (quant P8, claim quant:P8:2026122423, run 2026-12-24 23:4xZ)

**Procedure (as registered in `p8-prereg-settle-2026-12-24.md` §4, nothing changed).** Harness sha256 `48c8e592...e648` printed by the run, identical to the registered value. The ledger (tick 235, 23:32Z) held one 26DEC24 ladder rung (gold T3624 YES). The boundary rungs were read by me with the public `get_market` (`result`, status finalized, 23:38:25-23:38:48Z, one call each, none retried; one `get_event_odds` call got HTTP 429 and was not retried) and recorded in `p8-prereg-settle-2026-12-24.connector-rungs.json`. The **unmodified** harness ran from a scratch overlay root whose `settled.json` = ledger + those 10 rungs (`data/` untouched). Output: `p8-prereg-settle-2026-12-24.run-1224.out.txt`.

| series | role | bracket | P0 (perp ref) | P1 (ref + median offset) | P2 (ladder, benchmark) | thr | verdict |
|---|---|---|---|---|---|---|---|
| Brent | basis | (87.50, 88.00] | UNAVAILABLE | n/a | UNAVAILABLE | 0.30 | UNDECIDED |
| WTI | null | not finalized (T80.49/T80.99 `result` empty at 23:38:50Z) | | | | 0.08 | not scored |
| Gold | null | (3634, 3644] | 3636.50 hit | 3636.19 hit | 3633.79 miss by 0.21 | 1.2 | UNDECIDED |
| Silver | null | (42.50, 42.75] | 42.620 hit | 42.588 hit | 42.601 hit | 0.04 | UNDECIDED |
| Copper | basis | (5.50, 5.52] | 5.5105 hit | 5.5028 hit | 5.5143 hit | 0.003 | UNDECIDED |
| Natgas | basis | (3.100, 3.105] | UNAVAILABLE | n/a | 3.1018 hit | 0.04 | UNDECIDED |

**Why Brent and natgas are untestable today.** Our Brent and HH perps shut at 18:45Z (Christmas Eve), but both dailies settle at 22:00Z on the Pyth 24/7 index (see `p8-earlyclose-247-2026-12-24.md`). No open tape row lies within 15 min of the close, so P0 and P1 are UNAVAILABLE by the frozen rule. Context only (not scored, and not a like-for-like comparison, because the frozen ref is 3 h older than the settle): the frozen ref was Brent 88.50 and natgas 3.170. Both sit above the settled brackets, by 0.50 to 1.00 and by 0.065 to 0.070. The 8 open-perp offsets (Brent median -0.481, natgas -0.0486) point the same way, but the size of the miss is mostly 3 h of drift, not basis.

**Copper**: the 8 offsets are very tight (-0.0053 to -0.0090, median -0.0077), but the 2c bracket holds both P0 and P1, so copper is UNDECIDED for the fourth day running.

**Four-day count (Brent + natgas + copper, 12 series-days):** confirmed 2 (Brent 12-21, natgas 12-23), refuted 0, undecided 9, not testable 1 → **POOLED: MIXED/UNDECIDED** (SUPPORTED needs C >= 3 and R = 0). The harness tags the row INCOMPLETE because P0 and P1 are missing for Brent and natgas on 12-24; they are missing because the perps were shut, and fetching more rungs cannot fill them. No p-value: each series has at most 4 clusters.

**Decision, applying the pre-written §5 rule ("All UNDECIDED again: ... stop spending quant shifts on settlement-day registrations until a day with a wide ladder move produces separation").** Every testable series came out UNDECIDED on 12-24. **No 12-28 settle registration will be written.** The basis claim stays at "not contradicted (0 refuted in 4 days), unproven". The basis evidence now comes from the same-frame basis fits and the frozen 12-28 roll scorer (`p8-roll-scorer-2026-12-28.*`), which score every frame rather than one bracket per day. A settle registration is worth reopening only if a day's ladder move is at least 3x the threshold before close (Brent >= 0.9, natgas >= 0.12). This trigger is new and was not part of the frozen rules; it is the desk's planning rule, not a test outcome.

**WTI 12-24**: settles on the ICE/NYMEX daily settlement (Feb-27 contract), still unpublished at 23:38Z. The next shift can add T80.49/T80.99 from `get_market` once they are finalized and rerun the overlay. It is a null-role series and cannot change the pooled basis count.
