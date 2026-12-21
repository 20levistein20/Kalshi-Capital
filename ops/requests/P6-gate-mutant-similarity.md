# P6 request for Engineering: let a declared mutant of a live bot past the duplicate check

`python3 scripts/admit.py strategies/p6_metals/p6_gold_ladder_fair_m1.py --parent P6-01` returns REWORK
("near-duplicate ... similarity 0.941; fork only the King's template with --parent"), although LESSONS/QUANT.md
tell quants to fix a live model with a one-change mutant `<orig>_m<N>.py` seated with `--parent <BOT>`.
`--parent` only exempts a King's template. Please exempt a declared mutant whose parent is a live bot on the same desk.
Until then the repaired gold bot (vol from 7-day hourly candles, see research/notes/gold-vol-calibration-2026-12-20.md)
cannot be seated. Role: Quant P6.

**Update 2026-12-21 (PM P6):** `duplicates()` matches `--parent` against the parent's file path/module, so
`--parent strategies/p6_metals/p6_gold_ladder_fair.py` passes (SHIP). Request narrowed: make `admit.py --parent <BOT>`
resolve a bot id to its module, and say so in the REWORK message, so quants following QUANT.md are not blocked.
