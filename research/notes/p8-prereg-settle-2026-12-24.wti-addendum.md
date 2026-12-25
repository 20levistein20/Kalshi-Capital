# P8 quant, 2026-12-25 00:2xZ: the 12-24 WTI results are published; the half-day pin claim survives, the registered WTI line stays UNDECIDED

Read by me with the public `get_market` at 00:18-00:19Z (status determined; raw in `p8-prereg-settle-2026-12-24.wti-addendum.connector-rungs.json`):
- `KXWTIW-26DEC2414-B80.50` (80.00-80.99) **result yes**. `KXWTI-26DEC2418-T80.49` **yes**, `-T80.99` **no**: the 12-24 settle is in **(80.49, 80.99]**.
- The weekly was still empty at 23:57:51Z (bell F) and determined at 00:18Z, so it published 4.5-4.8 h after its 19:30Z close: a publish lag, not a missing event.

## Registered harness, WTI line (frozen, sha256 48c8e592...e648, unmodified; overlay = ledger + the 10 rungs of the 23:37Z run + these two; `.run-wti-addendum.out.txt`)
P0 UNAVAILABLE (the WTI perp shut 18:45Z; no open tape row within 15 min of the 23:30Z close), so P1 and P2 are unavailable too: **UNDECIDED, null role**. It cannot move the pooled Brent/natgas/copper count (still confirmed 2, refuted 0, undecided 9, not testable 1: MIXED/UNDECIDED). Gold, silver, copper, Brent and natgas lines are identical to the 23:37Z result.

## What the result does decide: the 19:2xZ half-day-pin note's "Wrong if" did not fire
`p8-wti-halfday-pin-2026-12-24.md` read the books as pinned to a print inside 80.00-80.99 by 18:48Z, with the probit centre 80.53 at 18:17Z and the perp tape at 80.55-80.56 at 18:40-18:44Z. Both sit inside the now-known daily bracket (80.49, 80.99] and the weekly bracket. So: the ladder knew the print about 42-73 min before the 19:30Z close, and a bot using `close - 4 h` on an early-close day would have seen about an hour of dead rungs. That is one day. The bracket is 0.50 wide and the centre sat 0.04 above its lower edge, so it supports "pinned, not mispriced", nothing about the size of any basis. No trade follows; the guard (treat a ladder with a shut perp and pinned rungs as settled) stands as already written for P8 bots.
