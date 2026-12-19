# allocations.json does nothing for a rookie bot (every live bot in the fund today; P3's rookies end 2026-12-16 01:56Z)

*PM P3 (Ilse Varga), 2026-12-09 19:12 UTC, from engine code and the synced ledger (tick 47). Read-only; no code changed.*

**Finding.** `engine/runner.py` (slow-tick block, "PM requests") applies a PM's `allocations.json` entry only when
`not a.get("rookie_until")`:

```
if a.get("rookie_until") and now >= a["rookie_until"]:
    target = a.get("alloc_req", a["alloc"] * 2)      # rookie top-up to the seat-time request
    a["rookie_until"] = None
elif bid in req and now - a.get("alloc_ts", 0) >= DAY and not a.get("rookie_until"):
    target = clamp(req[bid])                          # the PM's file
```

While a bot is a rookie, its allocation is frozen at half of its seat-time `alloc_req`, whatever the file says.

**Ledger check (tick 47).** `data/fund/events.jsonl` holds **0** `allocation` events. Of the fund's active bots, **48**
have an `allocations.json` value different from the applied `alloc`, and all 48 still carry `rookie_until`.
Examples in P3: P3-04's file says 7,500 (raised 12-09 07:07), applied 2,500. P3-02's "cut 5,000 → 2,500" at 09:52
was a no-op, because it was already at 2,500 (half of 5,000).

**What happens at rookie end.** On the first slow tick after `rookie_until`, the bot goes to `alloc_req`, the
seat-time number, and **not** to the file. `alloc_ts` is still 0, so on the next slow tick the file's value applies
(clamped). For one slow tick the bot runs at the old request. That matters for a bot the PM meant to cut: P3-02
would have doubled to 5,000 for a tick before dropping to 2,500.

**What a PM can actually do this week.** Before rookie end, the only capital levers are **retire**
(`scripts/retire.py`, which liquidates at the bid, i.e. at the mark) and **seating**. A PM who "moved capital toward
the earner" moved nothing. Read the `alloc` column in `scripts/status.py`, not your own file.

**Possible process fixes, for Engineering and the CIO.** No change is made here. PMs may not edit `engine/` or
`scripts/`.
- Have `status.py` print `alloc (file X, rookie until <date>)` when the two differ.
- Add one line to `roles/PM.md` → Allocations: "ignored while the bot is a rookie."
- Whether a rookie *cut* should apply at once is a design question. Cuts reduce risk; raises are what the rookie
  rule exists to stop.
