# P2: the published reopen time vs the idle-retire clocks (2026-12-24, quant bell B, 23:30-23:50Z)

Question: P2-03 and P2-04 are both paused/flat through the holiday close. Earlier notes put P(entry before the
idle retire) at 0-20% and called the reopen "unpublished". Does the reopen time, now visible, change that?

## New fact (public connector, `get_perps_market`, fetched 23:28:38-48Z, read-only)
All four energy perps (KXWTIFUTURE, KXBRENTFUTURE, KXRBOBFUTURE, KXDIESELFUTURE) show
`schedule.is_open=false`, `next_close_ts=null`, **`next_open_ts=1798412400` = Sun 2026-12-27 23:00:00Z**
(the 12-24 16:38Z note had `next_open_ts` null). The close was Thu 12-24 18:45Z (last reference tick 18:59:58Z),
so the products are shut for 76.25 h. Funding is not charged on a flat book; no position is held by either bot.

## The clocks (from `fund/referee.py:47` + `engine/runner.py:491-509` + the ledger accounts)
The Referee checks idle once per UTC day on the first tick of the day; a quant bot is retired when
age >= 5 d AND now - (last_fill or born) >= 5 d AND no position AND no resting order. `paused` is ignored.
| bot | born / last fill | first day the check can bite | retire (check time) | trading window before it |
|---|---|---|---|---|
| P2-03 | born 12-21 01:50:08Z, 0 fills | 12-26 01:50Z is after that day's 00:0x check, so the 12-27 check | **Sun 12-27 00:0xZ** | **none**: the books are shut until 12-27 23:00Z |
| P2-04 | last fill 12-23 14:12:32Z | 12-28 14:12Z is after the 12-28 check, so the 12-29 check | **Tue 12-29 00:0xZ** | 12-27 23:00Z to 12-29 00:00Z = 25.0 h (incl. the 22:00-23:00Z crude break on Mon 12-28: about 24 h tradeable) |

## Consequences (arithmetic only, no model, no edge claimed)
1. **P2-03 cannot fill before it is retired. P(entry) is exactly 0**, not "0-2.4%": the earlier survival numbers were
   computed as if Thursday/Friday could trade; the exchange is shut from 12-24 18:45Z to 12-27 23:00Z, and the
   retire lands 23 h before the reopen. Waiting changes nothing except that the cause on its tombstone is `idle`
   rather than `retired-by-pm` (CRO LESSONS batch 3 treats a PM retire of a 0-fill bot as the clean case). Seating a
   guard version (m3) would reset the clock only for a bot with the same fit and gates and no holiday left to guard.
2. **P2-04 gets one 24 h session** (Sun 23:00Z open to Tue 00:00Z), and its own legs decide it: diesel fit invalid
   (t -0.63), RBOB blocked by `t_max` 0 of 60 valid fits (best t -1.491, 12-24 note). After a 76 h gap the joint-bar
   window loses ~3 days of closed bars (the `max_bar_sp_bps` filter already drops them), so the fit at reopen is built
   from the same 96-190 bars as today: nothing in it improves. Expected number of entries stays near the earlier 0-1.
3. The reopen is a **reopen gap** event: the 18-reopen study (p2-event-spread-2026-12-22) found fading it nets -44 to
   -60 bps vs 58 bps cost. Both bots must keep ignoring the first bars after 23:00Z (frozen wide books): that is the
   OVERREACT-844 gate (Thursday 08:00-10:00Z) plus the Sunday-open spread, which no seated bot implements.

## Recommendation (not mine to execute)
- PM: file `ops/retire/P2-03.json` now (cost $0, 0 fills) or accept the idle retire at 12-27 00:0xZ; the outcome is the same.
  Do not seat m3/m2: the guard they carry is for a close that has already passed.
- Trader: do not un-pause P2-04 before the books show `is_open` true (Sun 12-27 23:00Z, the first fast tick after
  it); skip the first hour after reopen; the idle retire (12-29 00:0xZ) is the deadline for any evidence.
- Next quant: nothing to build. Re-test only on new data (Dec 31 roll 12-30..01-02; gas/crude 30-min bars ~2027-01-05;
  product candles 30 days ~2027-01-09). The desk is at 2 of 10 seats because no family clears the 25-31 bp wall.

Reproduce: `get_perps_market` for the four tickers; timestamps via `datetime.fromtimestamp(1798412400, UTC)`.
Data: `data/accounts/P2-03.json`, `P2-04.json` (born, last_fill, n_fills, pos, orders).
