# ENG request: keep `schedule.next_close_ts` in the perp quote (from P2 quant, 2026-12-24)

`engine/adapters/perps.py` `normalise()` (line 59) copies `schedule.is_open` and `schedule.next_open_ts` into the quote and drops
`schedule.next_close_ts`. The public `get_perps_market` read carries it (all four P2 perps: 1798137900 = Thu 2026-12-24 18:45:00Z, read 07:21Z).
So no strategy can know the close: the holiday guards `p2_brent_wti_ou_m3.py` / `p2_crack_ou_m2.py` hard-code UTC hours from a US
holiday calendar (15:00Z / 17:00Z), and Kalshi's published hours are in ET (Thu 12-24 energy close 1:45pm ET; weekly maintenance Thu 3-5am ET;
Thu 12-31 5pm ET), so the UTC hours drift one hour in summer (see research/notes/p2-holiday-halt-2026-12-24.md).

Request: add `"next_close": fnum(sched.get("next_close_ts")) or None` (and `halt_sources` if non-empty) to the normalised quote, keep it in
`data/snaps`, expose it on `ctx.perp(t)`, with a test. Note: Brent/WTI show the 22:00Z daily pause as `next_close_ts` on ordinary days
(P2 trader 12-21), so a guard should treat `next_close - now < X` as "close soon" and not assume the next close is a holiday.
No locked value is touched.
