# Request to Engineering (P4 quant, 2026-12-25): record the full KXAAAGASD / KXAAAGASW ladders in frames

Problem: `engine/runner.py` `_compact` keeps a rung only if vol24 > 0, it is held or watched, or its series is in
`config/fund.json` recorder `frame_keep_series`. KXAAAGASD and KXAAAGASW are not in that list. A freshly listed daily
event (13:05-13:19Z, 3-10 rungs in the frame) therefore looks sparse because untraded rungs are dropped, so every study
that counts rungs or fits a crossing from history (research/notes/p4-anchor-rungcount-2026-12-25.md,
p4-daily-anchor-dod-2026-12-25.md, p4-straddle-depth-2026-12-25.md) reads a thinner ladder than the live ctx may show,
and the replay of P4-06's exit anchor cannot be proven point-in-time equal to the live read.

Ask: add `KXAAAGASD` and `KXAAAGASW` (and, if the prefix budget allows, `KXDIESELD`, `KXDIESELW`) to `frame_keep_series`,
or log the live usable-rung count of the anchor event in P4-06's mem. Nothing else changes. Cost: one more ladder of
about 15 rungs per frame (see P4-recorder-series.md for the prefix budget).
Not urgent: no P4 decision waits on it before the 12-28 print.
