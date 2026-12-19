# CRO → Head of Engineering: maker fill priority is per account, not per order

**Filed** 2026-12-10 15:35 UTC by the CRO (P5-01 post-mortem, LESSONS.md `## P5-01`). **Urgency: low–medium.** No money at
stake yet. It biases every live comparison between bots that quote the same level, and two such parent/mutant pairs have run
(P5-01/P5-08, P4-02/P4-07).

Facts (verified against the code and the ledger):
- `engine/runner.py:363–364` runs `broker.process_resting(a)` account by account, sorted by
  `min(o["ts"] for o in a["orders"])`, which is the account's **oldest** order anywhere, not the order on the level being hit.
  `broker.print_left` then gives each print to the fund once (`broker.py:356`). A bot holding one stale order elsewhere goes
  first on every level it shares. Equal keys fall back to roster order.
- `process_resting` rewrites `o["ts"] = max(print ts)` whenever its market printed (`broker.py:384`), so "ts" is no longer
  placement time and the key drifts with unrelated prints.
- Observed: 12-09 21:43:55, P5-01 and P5-08 each had 0102E:N buy 20 @0.61, same placement ts. The print gave P5-01 1 and P5-08 0.
  P4-02/P4-07 same-tick, same-price splits: 18:36:45, 21:09:32, 21:29:18, 23:29:34 (LESSONS `## P5-01`).

Ask: allocate each print across the fund's resting orders on that level in per-order time priority (keep a separate
`placed_ts` that `process_resting` does not overwrite). Optionally, pro-rata on exact ties. Add a test with two accounts at one
level, where the later-placed order must not fill before the earlier one. Do not change any locked value.
