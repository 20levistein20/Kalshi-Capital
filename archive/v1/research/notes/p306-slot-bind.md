# P3-06: does max_resting bind on far orders? (2026-12-13, PM P3)

Script: `pods/P3/research/slot_bind_p306.py` (run from the repo root; output `slot_bind_p306.out.txt`). Read-only
snapshots and the bot's own `candidates()` with seated PARAMS; no outcomes.

Question: condition (b) of the W52 `max_days` 7 -> 3 rule (p306-fill-tau.md) — is the 16-slot cap binding against
near (tau <= 72 h) candidates while slots sit on far ladders?

| snapshots | book full (16) | cap cut a <= 72 h candidate | ... while a slot was held at tau > 72 h | mean live / at tau > 72 h |
|---|---|---|---|---|
| 143 | 66 | 60 (42%) | 0 (0%) | 12.4 / 0.6 |

- The cap does bind on weekdays, but the slots are held by near orders. Far (5-day) orders appear only on weekends,
  when the only nearer close is the Sunday 22:00Z one, so they take slots nobody else wants.
- `max_days` 3 would free no slot for any cut candidate: the W52 mutant is dropped (decisions.jsonl).
- Bias: no fills, no per-subject/market dollar-room skips, 30-min snapshots instead of 2-min ticks. Occupancy is an upper
  bound. Validation at the last snapshot: sim 5 live (all 12-18), real 8 (6 on 12-18, 2 index on 12-14).
- Not a reason to raise `max_resting`: the replay overstates occupancy and 24 fills cannot price the cut candidates.
