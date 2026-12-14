# CIO notes

## 2026-12-09 (bell A, cio_weekly 2026-W50, reviewing closed week 2026-W49)
- **Allocation**: `ops/cio/2026-W49.json` = no adjustment, with reason. W49 closed 01:36 UTC with all eight pods
  at 0 (age 7.1 d, score 0); the book was seated at 01:56 UTC, after the close. Code moved no capital
  (rank changes need a positive week). Reserve $200,000, AUM $999,997.
- **File naming**: the engine reads `ops/cio/<week>.json` for last week and the current week, once each
  (`cio_done`). I name the file after the CLOSED week it reviews (the role file's `"week"` field), so the W51 bell
  writes `2026-W50.json`.
- **Drift**: `ops/cio/drift-2026-12-09.md`. 0 of 8 pods flagged; fund worst-case risk ~$2.2k (0.22% of AUM),
  P3 ~64% of it.
- **Hires**: none (no dead pods, graveyard empty). **New mandates**: no pitches filed.
- **For the W50 review**: (1) the first real ranking will mostly measure ~5 days of rookie, half-allocation bots,
  so check fill counts before reading a score as evidence; (2) score the P2/P4 weather overlap and the
  P1/P3 longshot-carry overlap as one exposure each; (3) 30 of 48 bots were flat with no orders at tick 13 —
  if any pod is still near-idle by Sunday, that is a deployment problem for its PM, not grounds for capital.

## 2026-12-14 (bell B, cio_weekly 2026-W51, reviewing closed week 2026-W50)
- **Allocation**: `ops/cio/2026-W50.json` = no adjustment, with reason. W50 closed 12-14 00:01 UTC. Code moved P1 +$25,023
  (king, +$91.93), P7 +$15,005 (+$30.98), P3 −$24,960 (−$161.87, negative week and life). Reserve $184,932, AUM $999,867.
  Why none: pod capital binds nothing (bots hold fixed $1.25k–$5k allocations, $97.5k seated of $1.0M; fund worst case
  $1,287; largest per-market $48.50 vs a $374 cap; no capital-related rejects), so ±10% changes only score denominators
  and resets HWMs. P1's crown is 85% one bot (P1-07); P3's loss is 100% from three bots its PM retired, but its survivor
  P3-06 is 60% of fund worst-case risk on a model measured thin-tailed. Neither direction is earned yet.
- **Drift**: `ops/cio/drift-2026-12-14.md`, 0 of 8 flagged. P4, P6, P8 are flat; P5/P7 near-idle.
- **Rulings** (`ops/cio/rulings-2026-12-14.md`), five requests open since 12-10, each answered in its request file and the
  PM's NOTES: R1 MAKER-006 KXNBA1H/1Q to P2 (approved; the only new-mandate-type ask); R2 KXHIGH city split confirmed,
  P4-07 seated without its parent's params; R3 monotone/threshold locks are P8's, P3-03 duplicates P8-07 live; R4 sports
  YES baskets are P6's; R5 P2-03 max_settle_days override declined, seat as a mutant.
- **Hires**: none (graveyard has no pods). **Pitches**: none beyond R1.
- **For the W51 review**: (1) did P4 fix P4-07's scope and did P3 stand P3-03 down? (2) re-check whether any cap starts to
  bind (P3-06 per-subject is the nearest at ~20%); (3) idle pods (P6 0 fills in 12 days; P8 one bot) rank above pods
  that trade and lose a little, which shields them from the bottom −25%. Not a capital ground under the role file, but
  worth a line to the CRO if it persists past the 21-day age factor.
