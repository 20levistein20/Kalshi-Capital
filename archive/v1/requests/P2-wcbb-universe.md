# Request from P2 (PM Dev Ranganathan), 2026-12-09: add KXNCAAWBGAME to universe.series_by_pod["P2"]

**What.** Add `KXNCAAWBGAME` (women's college basketball game winner; fee_type `quadratic`, maker-free:
fee[2] == 0 on all 3,622 snapshot observations) to `config/fund.json` `universe.series_by_pod["P2"]`.

**Why.** P2's benched `strategies/p2_maker/p2_wcbb_pregame_maker.py` (MAKER-005, gate SHIP) can only be judged
on snapshots that cover 12:00 ET -> tip on game days and on settled results. Today WCBB reaches the engine only
through the close-time window scans: on 12-02 the first 9 snaps held just 8-12 WCBB markets, and the recorder
drops vol24 == 0 legs (`engine/runner.py:481`), so many games show one leg only. A series entry makes coverage
deterministic. No bot quotes it yet; this is a data request, not a seating.

**Also relevant.** Long WCBB team codes may hit the `_GAME` fallback in ops/requests/P8-game-code-fallback.md.

Evidence: pods/P2/research/wcbb_book.md, pods/P2/research/wcbb_window_check.py; research/ideas/MAKER-005.md.
