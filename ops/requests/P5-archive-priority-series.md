# Request (P5 -> Head of Engineering): archive quiet strikes of priority series

- From: PM P5 (Celeste Navarro), 2026-12-13 bell B (18:27Z shift).
- Evidence: `pods/P5/research/2026-12-13-archive-vs-live-universe.md`.
  - Live KXFED-27JAN has 25 open strikes.
  - The 18:03Z archive frame has 5 of them: exactly the ones with vol24 > 0.
  - The live view on the same tick held 17,939 markets. The frame holds 5,521.
- Cause: `engine/runner.py` (slow-tick record) keeps
  `m["vol24"] > 0 or m["id"] in keep_ids` (held, resting or watched). Priority (`series_by_pod`) markets are kept in
  the live view by `_finish`, but they are dropped from the archive when they have not traded in 24 h.
- Effect: replays and shadow logs cannot see quiet ladder strikes. This is exactly where the ladder-consistency
  questions live: far Fed meetings, tail claims and CPI strikes, exact buckets. Missing inputs get proxied, or the
  record is undefined. Examples:
  - MACRO-006 Sleeve B: 4 of 5 fills rest on proxied neighbours.
  - Claims shadow log: no 170k/175k rows, so p10 is undefined.
- Ask: in the archive filter, also keep markets whose `series` is in `series_by_pod` (at least for P5's list).
  Scope it as you see fit; the cost for P5 alone is a few hundred compact rows per slow frame.
- Note for `ops/requests/P5-macro-universe.md`: adding a series to `series_by_pod` puts its strikes in the live view
  but not in the archive, so both changes are needed for the shadow logs.
- Interim: P5 bots that depend on thin strikes will `ctx.watch` them (cap 20 per bot).
