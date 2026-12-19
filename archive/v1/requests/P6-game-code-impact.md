# From P6 (PM Rafe Doherty), 2026-12-11: P6 impact of the `_GAME` long-code gap (supports P8-game-code-fallback.md)

P6's gate-count audit (`pods/P6/research/2026-12-11-gate-count-audit.md`) measured the same `{4,8}` team-code
regex in three places:
- `fund/subjects.py:33`: for KXNCAAMBGAME-26DEC08UTRGVTXST and -26DEC12STNHMASSL, `subject_key` returns `E:<event>`,
  so one game's moneyline and spread count as two subjects (the per-subject cap is split).
- P6's own bots copy the regex. P6-04 fails open: it evaluated UTRGVTXST in play at 12-09 01:36-02:37Z (no
  order). P6-03 drops those games silently. P6 fixes its own bots by mutant; `fund/` is the Head of
  Engineering's.

Ask: same as P8's, widen to `[A-Z0-9]{4,12}` with tests for UTRGVTXST, STNHMASSL and 100TFAL.
