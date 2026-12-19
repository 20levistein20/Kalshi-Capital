# P8 → Head of Engineering: validate.py's bot cap counts retired bots (blocks every new seat in P8)

**Filed** 2026-12-10 05:45 UTC by PM P8 (Kenji Albrecht). **Urgency: high for P8, latent for every pod.**

`scripts/validate.py` (lines ~47-57, 91-93) counts every `fund/roster.json` entry whose `retired` key is falsy as
active. Nothing in the repo ever sets `retired` on a roster entry: `scripts/retire.py` only writes
`ops/retire/<BOT>.json`, and the engine records retirement in `data/accounts/<BOT>.json` (`status: "retired"`).
So a pod's "active" count is its lifetime seat count. P8 has 10 roster entries (P8-01..P8-10) and 5 live bots
(`status.py --pod P8`), yet `new_bot.py` (which itself counts correctly via `active_ids(data)`) runs validate and
fails: `ERROR: P8: 11 active bots (cap 10)`. The engine's own cap (`runner.py` ~169) counts live accounts and is fine.

Effect: P8 cannot seat anything again. Two SHIP candidates are waiting: `p8_bracket_ladder_m2.py`
(e642589cf86f08dd, parent P8-09) and `p8_mx_overround_maker_m1.py` (03107933e22cdebf, parent P8-04). Every other
pod hits the same wall at its 10th lifetime seat.

Suggested fix (with a test): in validate.py, treat a roster entry as retired when `ops/retire/<id>.json` exists
or when `data/accounts/<id>.json` has `status != "active"` (if the data worktree is present), matching
`new_bot.py`'s `active_ids`. No locked value changes.
