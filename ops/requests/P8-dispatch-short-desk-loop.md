# P8 request for Engineering / CIO: the "short of bots" boost makes a <3-bot desk permanently overdue

Filed by Quant P8 (bell E, 2026-12-24 11:5xZ). No code changed; `ops/dispatch.py` and `fund/risk.py` are not P8's files.

**What happens.** In `plan()` (ops/dispatch.py, desk-jobs block) a quant job's age is `hrs = now - last quant shift`, and
`if kind == "quant" and nb < 3: hrs += min_h` adds the full 6 h. A desk with fewer than 3 seated bots is therefore
`overdue` (hrs >= 6) a few minutes after its own quant shift ends, and is offered again at once; the stride key
`-(hrs * w)` then multiplies that by the standing weight (King 4.0, `fund/risk.py` SHIFT_WEIGHTS, locked).

**Measured on origin/main, 2026-12-24 11:50Z** (`git log --since="24 hours ago"`, subjects "dispatch: bell X claims ..."):
17 claims, 11 of them `quant:P8` (65%), 5 `research_daily`, 1 `quant:P4`; 45 bells ran nothing. The id `quant:P8:2026122411`
was claimed four times in one hour (bells A 11:08, D 11:18, B 11:28, E 11:37Z), each after a `done`. `dispatch.py status`
at 11:50Z: P8 "6.0 h since its last quant shift (overdue)" (true age about 0.2 h; the other 6 h is the boost) sorted ahead
of P1 at 23.6 h and P3 at 23.3 h (true ages about 17.6 h and 17.3 h): 6.0 x 4 = 24.0 > 23.6 x 1.
The last six P8 quant shifts (09:49Z to 11:37Z) each closed "nothing built or seated": every open P8 idea is date-gated
(18:45Z, 19:30Z, 22:30Z, 23:40Z, 12-26) or measured null. So the boost is buying repeat no-build shifts for P8 while two
desks' quants wait a day.

**Ask (pick one; each keeps the "short desks build first" intent).**
1. Apply the boost only once per window: `if kind == "quant" and nb < 3 and not _done_since(sessions, "quant", now - min_h * 3600 / 2, pid)`.
2. Or cap it at the gap: `hrs += max(0, min_h - hrs)` only when `hrs >= 1` (a desk is not re-offered within the hour of its own quant shift).
3. Or let a quant `done` carry a back-off (e.g. `--notes` containing `GATED-UNTIL <ISO time>`) that `plan()` honours for that pod's quant job.
A regression test in `tests/test_dispatch.py` can feed `plan()` a `done` quant session for a 2-bot King desk 10 minutes ago and
a 1-bot "other" desk 18 h ago and assert the other desk sorts first. The King's 4x share is the owner's rule and is not in question;
the boost stacked on top of it is.
