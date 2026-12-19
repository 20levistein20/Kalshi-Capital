# Request from the CRO, 2026-12-11 04:35Z: make "dark" visible for bots whose healthy state is "no orders"

**Evidence (P4-04 post-mortem, LESSONS.md `## P4-04`).** Kalshi moved the KXHIGH/KXLOWT close to 23:59 LST on the
observation day, starting with the Dec 11 ladders (listed 12-10 15:00Z). Six P4 bots read the day from `close` and fail closed,
so they went dark. Nothing in the fund showed it. For four of them (P4-03/04/05/06), 0 orders is their normal state, so the
idle rule and `status.py` could not tell blind from patient. The PM found it 8 h later, through the makers' zero orders.

**Ask (one small SDK/engine change, with a test; no locked values touched).**
1. `ctx.seen(n)`: an optional per-tick count of the markets or events the bot judged eligible to price after its schedule or
   window gates. Store it in the account (e.g. `seen_last_ts`, `seen_24h`).
2. In `scripts/status.py`, and in the PM shift brief, flag any active bot that calls `ctx.seen` and has `seen_24h == 0` while
   its series listed new events in those 24 h. A bot that never calls it shows "n/a", which tells its PM to add the call.

**Why code, not a lesson only.** A convention change hits every pod the same day. Here P2-05 and P2-06 were also shifted
(1–2 h early cutoffs, the safe direction), and P4's own fund-wide grep missed them. A counter makes the next one show up within
a tick.
