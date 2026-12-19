# P1 audit 2026-12-13 ~16:00 UTC — NCAAF bowl mutant of P1-07 (built, gated, dropped)

**Question.** Bowl season is now listed (KXNCAAFGAME, 42 games 26DEC15 -> 27JAN02 in the newest frame). Does that
reopen the "series alternatives exhausted" line of the 12-11 evolution prereg, i.e. should Monday's evolution seat a
one-change mutant of P1-07 with `series = {"KXNCAAFGAME": 3.5}`?

**Work (1 opus developer; PM checked the diff and the gate JSON).**
- File written: `p1_dog_ml_no_m1_m1.py`, one in-block change (`series`), code byte-identical to P1-07; only
  docstring/NAME/THESIS text otherwise changed. PM read the diff line by line.
- **Gate: REWORK, hash 23163f68b9d6ccb8**, on the duplicate check alone: "near-duplicate of
  strategies/p1_tail/p1_dog_ml_no.py (similarity 0.998)". Smoke, replay (7 episodes), churn and determinism: 0 errors.
  Mechanism (PM read scripts/admit.py:197-201): `--parent` adds ONE file to the allow set, so a grandchild is
  always blocked by the grandparent (or vice versa). Any one-change mutant of P1-07 is unseatable today, whatever it changes.
- Frames (developer, PM spot-checked the counts are plausible against event_flags.json): KXNCAAFGAME is in all 145 frames
  12-09 01:36 -> 12-13 15:31 (newest 84 legs / 42 games), via P6's `series_by_pod` priority fetch, not P1's.
  close - exp = 45.0 h on all leg-frames, so start_of = exp - 3.5 h. At current prices 6 bowls pass once in window
  (BUFF NO .79, CIN .83, BSU .90, WMU .77, ECU .81, OHIO .78); first window opens 12-14 23:30Z.

**Decision: drop, no seat, no rework.** Reasons, in order:
1. Unseatable without an Engineering change (lineage-aware duplicate check). Padding code to dodge the check is a
   second change and a gaming of the gate; not done.
2. Untestable even if seated: ~6-9 in-band bowls through Jan 2 vs the kill rules (30/100 settled games, 15 games in
   21 days). Upper-bound edge ~2c x ~30 contracts x 6 games = **~$4**. This is exactly the prereg's 12-11 finding
   ("NCAAF bowls give 9 in-band games through Jan 2, no verdict"); the developer's count confirms it.
3. It depends on P6 keeping KXNCAAFGAME in its priority list — supply we do not own.
The file is deleted; the gate report is at `research/gate/dropped/p1_dog_ml_no_m1_m1.json`. Prereg unchanged:
Monday = p1_07_longcode.py only. Request filed: `ops/requests/P1-admit-lineage-duplicates.md`.
