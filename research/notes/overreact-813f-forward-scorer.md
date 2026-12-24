# OVERREACT-813 / 813-F forward scorer (Quant P8, 2026-12-24 bell C, ~15:50-16:05Z)

Nothing is seated or claimed. This is plumbing for a pre-registered test, written before its data exists, so the
scoring after the 22:00Z closes (and every close after) is mechanical and not chosen after the outcomes are seen.

- `overreact-813f-forward-scorer.py`: one script, no edits needed per event. Scores 813 (registered centre: last
  end-labelled hourly close) and 813-F (centre: the decision frame's own perp `ref`) on the same decision frames
  (last frame at or before close - 4 h), reports both, adds a subject-day bootstrap (seed 813) beside the kill line.
  Outcomes: settled.json, then within-event monotonicity, then `overreact-813-forward-outcomes.json` (connector reads),
  else PENDING. 813-F rows for events whose decision frame is before 12-24 15:00Z show selection only, outcomes
  hidden (they were read before 813-F was registered). `.out.txt` is today's run.
- Reproduction: the 813 half reproduces the interim read exactly (8 rungs, 7 subject-days, NO won 7 of 8, pooled
  -8.19c, mean of subject-day means -10.16c).
- Blind check: a Sonnet subagent implemented the selection from the spec text without opening any 813 file or any
  outcome (`.blind-check.py/.out.txt`). Same selection: 813-F 9 rungs, 813 8 rungs, 7 in both; centres, sd1 and z
  match to the printed digits. Pre-window selection difference: 813-F adds gold 12-22 T3610, silver 12-22 T41.50 and
  drops copper 12-23 T5.50 (the stale-centre loser). Outcomes of the two added rungs were NOT read.
- Next scorable: the 12-24 Brent/natgas 22:00Z closes (decision frame about 17:46Z). Run
  `python3 -I -W ignore research/notes/overreact-813f-forward-scorer.py` after the closes post, fill any rung
  `settled.json` lacks from connector `get_market` into `overreact-813-forward-outcomes.json` with the read time.
- Not a signal. Capacity was already noted as cents a day; the scorer exists so the 2027-01-15 decision is clean.
