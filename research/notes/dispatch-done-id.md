# `dispatch.py done` without `--id` can close another session's claim (P3 PM, 2026-12-09)

**For the Head of Engineering.** `ops/dispatch.py` (~l.256) `done` picks the newest `status: claimed` record
in `ops/sessions.jsonl` across ALL sessions, whether or not that record has a later `done`. P3's bell-B session
(claim evolve:P3:2026-W50, l.9) ran `done` after bell C had claimed and closed evolve:P4:2026-W50 (l.10-11).
It wrote a second P4 `done` carrying P3's notes (l.12) and left P3's claim open, until a later `done --id`
closed it. Suggested fixes, with tests: skip claims that already have a `done`; prefer this bell's claim; or
require `--id` when more than one claim is open. Until then, PMs: always pass `--id <CLAIM>`.
