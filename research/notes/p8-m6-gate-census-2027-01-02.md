# P8-08 (m6) gate census, last 24 h (Quant P8, 2027-01-02, trader request 13)

Measurement only: no bot built, seated or registered, no edge claimed. Script and output:
`research/notes/code/p8_m6_gate_census_2027-01-02.{py,out.txt}` (reads `data/` only; replays m6 alone through
`backtest.run_fine`, prints off, perp-lag 0, from 2027-01-01 00:00Z, ledger end pinned at 2027-01-02 15:46Z, 1,287 frames;
782 s; a shadow classifier reads the same ctx at the end of each `on_tick`, in the code's own gate order).

**Answer to "why no order on gold": the perp, not the ladder, is the first gate, then the book width.**
Series gate, KXGOLDD, 746 replayed ticks in the window (01-01 15:46Z to 01-02 15:46Z): perp `moving` 380 (51%), `flat_hold`
(flat but under 5 consecutive flat rows) 191 (26%), `reopen` pull 55 (7%), PASS 120 (16%). KXSILVERD: moving 351 (47%),
flat_hold 172 (23%), reopen 51 (7%), PASS 172 (23%). Brent, WTI, natgas: `longshut` on all 746 (shut perps, 4 h guard); copper not in the mandate.
Rung gate on the ticks that PASSED (294 gold rung rows): `spread_lt_4t` 216 (73%), `not_nearest2` 39 (13%), `no_two_sided_book` 20
(7%), `mid_outside` 6 (2%), QUOTED 13 (4%); `spread_gt_10c`, `touch` and `room_or_budget` 0. Silver (243 rows): spread_lt_4t 205 (84%),
QUOTED 20 (8%), not_nearest2, spread_gt_10c and no_two_sided 6 each. So the m6 spread cap (MAX_SPREAD) was never the gate on gold in this window;
the min-4-tick book is.
Gold by 2 h bucket: quotes only at 01-01 14:00-20:00Z (12 rows) and one at 01-02 08:00Z; every bucket from 01-01 20:00Z to 01-02 08:00Z is
`moving`/`reopen`/`flat_hold` with no rung read at all.

**Caveats that matter.**
- The replay sees the 30-minute full frames for far rungs, so these are slow-tick counts, not the live 2-minute order count.
- The window starts 01-01 15:46Z, AFTER the last order (12:22Z): the "before vs after the last order" comparison in the script is empty and says nothing.
- The replay QUOTES gold on 01-01 14:00-20:00Z (13 rung rows), while the desk log says no order since 12:22Z. Either those quotes were live but unfilled (the log counts fills) or the replay differs from live; request (2), the per-order ledger log, is what would tell. Not settled here.
- Classifier check against the bot's own orders: 33 of 33 classifier-QUOTED rows had a bot order; 6 rows had a bot order the classifier did not call QUOTED (id-matching in the check is a substring match, so some may be the check, not the gate; not resolved).
- Perp state uses the recorded tape; a 'moving' call is the bot's own quantile rule (latest 10-minute move above the 0.667 quantile of the 24 h tape), not a judgement of mine.

**For the PM / trader.** A fill drought on gold is mostly the flat-perp rule (51% moving + 26% flat_hold of ticks) and 1-3 tick books, both by design of the
probe; it is not a malfunction of m6's two guards. No parameter change proposed (a swap restarts the 30-fill clock, LESSONS batch 13).
