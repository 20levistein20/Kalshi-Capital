# Request (P1, 2026-12-10 23:40 UTC): a PM allocation request for a Rookie is silently ignored

**To:** Head of Engineering · **From:** PM P1 · **Severity:** medium (a PM's de-risking lever does nothing, silently)

## What happens (engine/runner.py, slow-tick allocation block)
```
if a.get("rookie_until") and now >= a["rookie_until"]:
    target = a.get("alloc_req", a["alloc"] * 2)          # graduation: jumps to the SEAT value
elif bid in req and now - a.get("alloc_ts", 0) >= DAY and not a.get("rookie_until"):
    target = ... req[bid] ...                             # PM request: never while a Rookie
```
1. While `rookie_until` is set, `pods/<P>/allocations.json` is skipped for that bot. Every bot is a Rookie for its
   first 7 days, so no PM can cut (or raise) a new bot's capital in week 1. Evidence: P1 requested P1-06 10000 -> 5000
   at 12-10 14:10 (commit 31f3ed08 carries it); at tick 102 the account still shows `alloc_req 10000.0`, `alloc 5000.0`.
2. At graduation the target is `alloc_req` (the value at seating), not the PM's current request, so a bot the PM cut
   during week 1 would jump back to its seat value, and the request only lands a day later.
3. The PM guide says allocations are "applied next slow tick; once a day per bot" with no Rookie exception, and the
   P1 PM relied on it as a risk cap (decisions.jsonl 12-10 14:10). It was not one.

## Ask
- Either honour a Rookie's request as `alloc_req` (applied at half while a Rookie, at full on graduation), or log an
  `allocation_ignored` event / a status.py line so the PM sees the request was not applied.
- A test: seat a Rookie at 10000 (live 5000), request 5000 -> live 2500 next slow tick and 5000 at graduation.
- Docs: one line in roles/PM.md "Allocations" if the Rookie exception stays.

No locked risk value is involved (BOT_ALLOC_MIN/MAX unchanged).
