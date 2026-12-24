---
id: LADDERFAIR-104
title: WTI daily ladder vs perp, priced to the ICE settle (2:30 pm ET) instead of the market close - mutant m2 of P1-03
family: ladderfair
desk: P1
mandate: P1
author: "quant P1 subagent, 2026-12-22"
status: gated
claimed_by: null
created: 2026-12-22
---

## Hypothesis
The KXWTI daily resolves on the ICE front-month DAILY SETTLEMENT PRICE, which is fixed at 2:30 pm US Eastern, not on the
market's `close` field (18:30 ET, 4 hours later). P1-03 (m1) measured time to expiry to `close`, so on a 19:30Z settle
it priced 4 extra hours of variance. Measured to the settle, the same lots lose their edge: the whole logged edge of the
bot's late buys was the wrong clock. m2 changes one thing, the expiry clock (plus the no-entry guard that clock needs),
and keeps everything else of m1 (trading-time vol, sizing, hedge) as it was.

## Mechanism (why the edge exists and who is on the other side)
This idea is a repair of a model input, not a new edge. The edge it still carries is m1's: casual takers and stale quotes set
the rungs off the last print and a round-number vol while the WTI perp carries the live front-month level. What the repair
removes is a bet the bot did not know it was making: with 48 minutes to the real settle it bought a wing at 0.14
that a correct clock prices at 0.02 (live: 356 lots of the 81.99 YES at 18:42Z; the same tick in the m1 replay: 428 lots). The counterparty to such a trade is any quoter who
already knows the clock. After the settle the ladder is frozen (see Evidence), so nobody pays for variance that is gone.

## Markets and data
- Series traded: KXWTI daily, strike type `greater`. KXWTIW (weekly) is in the bot's SERIES but its rungs are `between`, so the
  `greater` filter never trades it (296 `between` market-frames in the snapshots, 0 `greater`). KXWTIDIRY is not traded.
- Data: `m.close`, `m.series`, perp ref/bid/ask and 30-min `ref` bars (all in ctx at that tick). Nothing else is read.
- Clock: slow (30 min), as m1.
- Settle time per series, from the recorded snapshots and `data/meta/rules.json` (`python3 research/notes/ladderfair104_evidence.py close-check`):

| series | `close` (UTC) | ticker code | rule text | close minus settle |
|---|---|---|---|---|
| KXWTI daily | 23:30Z (18:30 ET) | 18 | "the daily settlement price for WTI crude oil (<month> contract) on <date>" | 4 h (rests on KXWTIW/KXWTIDIRY below) |
| KXWTIW weekly | 19:30Z (14:30 ET) | 14 | same wording, "between a and b" | 0 |
| KXWTIDIRY month-end | 19:30Z | H1430 | "settlement price ... at 02:30 PM EST" | 0 |
| KXWTIMAX / KXWTIMIN | 19:30Z | none | "ICE ... WTI front-month settle prices" | 0 |

  The daily's own rule text names no time. 14:30 ET is read from KXWTIDIRY's text (02:30 PM EST) and from the weekly, whose `close`
  is 19:30Z and whose ticker carries 14. In December ET = UTC-5, so 14:30 ET = 19:30Z and the daily `close` is 4 h later. If
  `close` and the settle are both fixed in Eastern time the lag is 4 h in daylight time as well (22:30Z vs 18:30Z); the code
  assumes that and it is NOT verified (see Risks).

## Evidence that the daily freezes at the settle (one settled day: 12-21)
Commands: `python3 research/notes/ladderfair104_evidence.py centre` (output: `research/notes/ladderfair104_evidence.out.txt`).
- Ladder centre (interpolated strike where the mid crosses 0.5) vs the perp ref over the 38 frames from 00:01Z to 19:12Z that
  have a centre: mean |ref - centre| 0.066, median 0.055, max 0.211 $/bbl. So the ladder tracks the perp all day.
- From the 19:43Z frame on the centre is 81.74, 81.74, 81.74, 81.74 (19:43, 20:14, 20:44, 21:16Z) while the perp ref goes 81.48, 81.57, 81.67, 81.76.
- The 81.49 rung mid: 0.525 (18:42Z), 0.515 (19:12Z), 0.945 (19:43Z), 0.965, 0.97, 0.955 with the ref 81.49, 81.52, 81.48, 81.57, 81.67, 81.76.
- `data/meta/settled.json`: the 80.49, 80.99 and 81.49 rungs YES, 81.99 NO, i.e. the daily settled in [81.49, 81.99). Those four are the only KXWTI
  rungs in the file; the settle value itself is not in the ledger.
- Live P1-03 buys (`data/fills`): 1,557 lots in 21 fills; 681 lots at 17:10Z and 522 lots at 18:42Z (77% of lots), the latter 48 minutes before 19:30Z.
- Re-pricing with only `t` changed (`reprice live`: the vol of each fill back-solved from its logged fair, spot = the ref in the nearest
  snapshot, expiry moved from the close to the settle, one-minute floor): 18 of 21 fills (1,550 of 1,557 lots) go from a logged edge of
  +$102.91 on the close clock to -$45.02 on the settle clock. Per block: 17:10Z N 80.49 x500 +$33.30 -> -$23.47; 18:42Z Y 81.99 x356 +$20.79 -> -$41.65;
  18:42Z N 80.99 x166 +$8.13 -> -$21.15. (The desk note's -$76.81 used a 7-day vol; this one uses the bot's own vol.)
- The same on m1's replay in the sandbox (`reprice replay`): +$93.95 -> -$79.46 over 8 buys, of which 1 (428 lots) was inside the last hour and 2 (314 lots) after the settle.

## Model (what m2 changes)
`settle_ts(m) = m.close - daily_settle_lag_s` for the series KXWTI (14,400 s) and `m.close` for any other series. Time to expiry
`t = (settle_ts - now) / year`. It goes negative after the settle; pricing uses `max(t, one minute)` so a held rung is always priceable and nothing divides by zero
or prices a negative time (checked at 2 h before, 1 min before, exactly at, 1 s after, 2 h after, at the close and a day after; the delta term needs more than one hour to the settle, so
it cannot divide by zero either). Entry guard: no new entry when fewer than `no_entry_min` minutes remain to the settle (PARAMS 90, BANDS [90, 360]; 90 = the last hour
plus one 30-minute tick, so a maker bid posted at the edge of the window and filled at the next tick is still outside the last hour); after the settle there are no entries on that market, and resting buy
orders on a market inside the window are cancelled (`bids_pulled`). Exits ("edge gone") and the delta calculation keep running until the market closes.
Funnel counters go to `ctx.memory` every tick: `cum` (running totals), `last` (this tick), `tick`, `next_settle_min`; 662 bytes of JSON at most in the replay. Counters:
`ticks, lv_perp/lv_quote/lv_spread/lv_basis` (why there is no level), `vol_measured/vol_fallback`, `mkts, seen, post_settle, guard, eligible, no_quote, gap, no_edge, cand, opposite_held, no_room, maker_dup, order_taker, order_maker,
held, held_post_settle, exit_sells, exit_post_settle, hedge_orders, bids_pulled, no_fair`; one `ctx.log` line per tick. Hedge sizing is unchanged: the perp hedge is capped at `hedge_max_usd` (800 x size mult) while
the ladder delta can be larger, so the book can stay net long delta; not fixed here.

## Expected edge net of fees and spread, and capacity
Taker fee 0.07*p*(1-p) per contract: 0.5c at p = 0.92, 1.75c at p = 0.5 (ceil per order). In the replay m2's 17 buys cost $2.22 in fees and the whole round trip set $5.45; they are
all taker, YES side, mostly 0.64-0.95 asks on rungs below spot, 246 lots, qty-weighted logged edge 4.5c (a short-vol position: they sell the right tail). Capacity is the m1 sizing: $60/rung, $180/event, $450 book.
Edge is NOT demonstrated, see the vol table: on the settle clock the daily ladder implies more vol than the bot uses.

## Backtests (`python3 scripts/backtest.py <file>`; sim is plumbing only)
Data: 97 ledger frames, 2026-12-19 23:36Z to 12-22 00:52Z; ONE settled KXWTI daily (12-21); candles mode has no ladder markets, so every candles run has 0 fills. The in-sample half
(split 0.5 = 12-21 00:14Z) is a closed weekend with one fill, so the "out-of-sample half" is the whole trading day: it is not independent of the rest.

| run | snaps pnl (ret) | dd | sharpe | fills (perp) | fees | edge@fill | out-of-sample half: pnl / sharpe / fills | candles |
|---|---|---|---|---|---|---|---|---|
| m1 (parent P1-03) | +27.58 (0.00276) | 0.00411 | 5.13 | 21 (4) | 13.67 | 0.02341 | +27.58 / 7.27 / 21 | 0 fills |
| **m2 default** (no_entry_min 90, lag 14400) | +14.38 (0.00144) | 0.00145 | 12.67 | 43 (5) | 5.45 | 0.00415 | +15.12 / 18.97 / 42 | 0 fills |
| variant 1: no_entry_min 60 (below the final band floor of 90; a probe) | +45.23 (0.00452) | 0.00145 | 22.01 | 46 (5) | 7.09 | 0.00967 | +45.97 / 32.17 / 45 | 0 fills |
| variant 2: no_entry_min 180 | +14.28 (0.00143) | 0.00145 | 12.59 | 42 (5) | 5.43 | 0.00411 | +15.02 / 18.87 / 41 | 0 fills |
| variant 3: daily_settle_lag_s 0 (control: m1's clock plus a 90-min guard to the close) | +27.58 (0.00276) | 0.00411 | 5.13 | 21 (4) | 13.67 | 0.02341 | +27.58 / 7.27 / 21 | 0 fills |

Three variants were run, no more, chosen before any result was known; the numbers are the same before and after a late edit (cancel resting bids inside the window; band floor 60 -> 90). The run commands and the replay of each are in `research/notes/ladderfair104_evidence.out.txt`. "edge@fill" is weighted by contracts and is
dominated by the perp hedge lots, so it is not a ladder edge. Reading the table honestly:
- m1's +27.58 is one coin: 222 lots of 81.49 YES bought 79 minutes before the settle (the rung settled YES) offset by 742 lots of 81.99 YES (settled NO, -$76.9 of cost lost). It is the opposite of an edge proof.
- m2's +14.38 is all closed round trips (no open position at the end): YES rungs below spot bought at 0.64-0.95 and sold at 0.98-0.99 on the same day. One day.
- Variant 1 (60) makes 2 more buys inside the last 90 minutes (the latest 79 minutes before the settle) and makes more; that is one more day-sample, it sits below the guard's band floor of 90, and it is not adopted.
- Variant 3 reproduces m1 to the cent: the clock is the whole difference between 27.58 and 14.38, and between 8 buys (1,021 lots) and 17 buys (246 lots).
- Sim (plumbing only): m2 -356.73 and -5.36 vs m1 +164.92 and +13.82. `engine/sim.py` closes its KXWTI at 19.5 h UTC, i.e. the sim's close already is the settle, so m2's 4-hour lag is wrong in that world; its P&L is not read.

## Replay check (LESSONS Batch 1 rule 2: recorded live frames, the history the engine holds, count at every gate)
`python3 research/notes/ladderfair104_evidence.py replay strategies/p1_crude/p1_wti_ladder_perp_m2.py`: the real engine, $5,000 Rookie, frames added one at a time, so the bars each frame sees are the bars that existed then (100 bars on file today,
51 of them open, enough for the 12 active steps m1's vol needs; in the replay the first 12 frames of 12-21 still used the 0.32 fallback because the bars built up frame by frame).
- 12-21 funnel (47 frames): 1,328 rung evaluations -> 126 after the settle, 59 inside the 90-minute window -> 1,143 eligible -> 218 without a two-sided quote -> 0 over `max_gap` -> 517 without edge -> 408 candidates
  -> 194 no room (`event_usd`/`book_usd` used), 3 opposite side held, 4 duplicate maker bids -> 154 maker + 53 taker orders -> **17 ladder buy fills (246 lots), 21 sells, 5 perp fills**; 0 rejects.
- Of the 17 buys, 9 (155 lots) came before 06:10Z on the fallback vol, 8 (91 lots) after, on measured vol. None was within 109 minutes of the settle, none after it. 22 "edge gone" exit orders (21 sell fills), 3 of them after the settle.
- Expected entries: about 8 to 17 ladder buys per trading day (from one day), 0 on a closed-perp day (12-20, a Sunday: perp closed in 45 of 47 frames). Earliest fill if seated now: the next slow tick (the 12-22 frames
  show 2 candidates, 2 taker orders, 0 fills). Variants: 19 buys / 365 lots (60), 16 / 244 (180), 8 / 1,021 (lag 0, = m1; 1 buy of 428 lots inside the last hour and 2 of 314 lots after the settle).
- Same replay for m1 shows what the guard removes: the 18:42Z 428-lot wing buy, the 19:43Z buy after the settle and the 21:16Z buy 106 minutes after it.

## Does the entry edge survive other vols? (LESSONS Batch 1 rule 1 - it does not clear it)
`python3 research/notes/ladderfair104_evidence.py vols strategies/p1_crude/p1_wti_ladder_perp_m2.py` and `implied`: the same 17 buys, same clock, re-priced at a fixed vol:
logged (bot vol about 0.30-0.32) +$11.12; at the 7-day active-hour realised vol 0.309 +$11.70; at 14-day 0.385 +$1.79; at 30-day 0.433 -$4.03 (buy fees $2.22, all fees $5.45).
The daily ladder's own implied vol on the settle clock (rungs with mid 0.15-0.85, at least 90 minutes to settle) is median 0.395, range 0.33-0.51 over 35 frames, rising through the US session
(0.34 at 00:01Z, 0.50 at 17:40Z). So the entries that survive the guard are short-vol positions, inside the 14-30 day vol band. The clock fix is necessary; it is not evidence of edge.
Next step if this idea is pursued: a time-of-day vol profile (the lognormal treats an overnight hour and a US-session hour alike) and a vol input that matches the ladder's.

## Kill condition (pre-declared)
After 60 settled rung trades or 30 days, realised edge at settlement below +1c per contract, or net P&L < 0 after fees; fewer than 10 fills in the first 14 days; or a daily ladder that keeps moving after 14:30 ET on 3 settled days
(the lag is then wrong: kill or re-derive it). Also drop the lag assumption, not just the bot, if after the March 2027 DST change the KXWTI `close` does not read 22:30Z with the KXWTIW `close` at 18:30Z (check `close-check` that week).

## Risks and failure modes
- The settle time rests on rule text (KXWTIDIRY's 02:30 PM EST, the weekly's close and ticker) plus the ladder's behaviour on ONE settled day. The KXWTI rule text itself names no time. The settle value is not in the ledger.
- DST: the lag is a constant 14,400 s; right if close and settle are both Eastern-time events, unverified for daylight time (first test: 2027-03-14 week).
- Post-settle exits use the spot-vs-strike step at `max(t, 1 min)`: a held rung whose ref sits on the other side of the strike from the real settle can be sold at the bid instead of paid at 1.00. In the replay 3 sells of 80.49 YES (31 lots) went at 0.98.
- Positions held into the last hour are no longer in the hedge delta (it needs more than 1 hour to the settle), so the perp short unwinds before the ladder leg is paid; the hedge itself is capped at a fixed dollar amount and is not a delta hedge (unchanged).
- Exits and the hedge need the perp open: nothing runs during the 22:00Z break or at weekends (unchanged from m1; the guard alone cannot protect a maker bid placed just before it).
- Short-vol entries at a vol below the ladder's (table above): P1-01 and P6-01 died of exactly that kind of input; here it is declared, not fixed.
- Single day, single settle, the "out-of-sample half" is the whole day. The sandbox pnl (+14.38) is small and settled almost entirely by round trips, not by settlements.
- KXWTIW is in SERIES but cannot trade (`between` strikes): adding between-type pricing is a separate change.
- Lessons it could repeat: P1-01/P6-01 (vol input), P8-03 (a digital held into the last hour; this idea's guard is the answer), Batch 1 rule 3 (funnel counters: now in ctx.memory).

## Sources (each opened by the author)
- `data/meta/rules.json` (KXWTI, KXWTIW, KXWTIDIRY rule text), `data/snaps/*/*.json.gz` (`close` per series; ladder rungs; perp ref), `data/meta/settled.json` (four 12-21 rungs), `data/fills/*.jsonl` (P1-03 fills).
- `research/notes/ladderfair104_evidence.py` and `research/notes/ladderfair104_evidence.out.txt`: every number above, reproducible; `research/backtests/p1_wti_ladder_perp_m2.json` and `research/gate/p1_wti_ladder_perp_m2.json` (full SHIP, hash e001e11d485fabeb).
- `LESSONS.md` P8-03 and Batch 1 rules 1-3; `pods/P1/desk/2026-12-21.md` (the trader's finding and requests 1 and 4).

## Update 2026-12-24 (quant P1, bell B): replay on all settled dailies, nothing seated
Full note `research/notes/wti-m2-replay-2026-12-24.md`; settle-time and holiday facts `research/notes/wti-settle-holiday-2026-12-24.md`.
- Data now 215 frames (12-19 23:36Z to 12-24 13:11Z). m2 snaps: -$147.41 (out-of-sample half -$149.61), 162 fills (12 perp), fees $38.33, edge@fill 0.030. The committed +$14.38 on 97 frames reproduces exactly on those 97 frames, so the swing is data, not code. m1 on the same data: -$314.40.
- Settled subjects: 3 (12-21, 12-22, 12-23). m2's 34 settled buys (887 lots, all YES) show +15.0c/ct realised (+14.2c after fees), no losing lot: luck-compatible (P(three lossless days) about 0.46-0.58). m1 realised -1.5c/ct. The clock repair removed m1's last-hour and post-settle buys; that confirms the mechanism, not an edge.
- Variants tried (all three, `--mode snaps`): margin 0.06 -151.72; no_entry_min 240 -141.05; margin 0.015 -234.11. None better than default by more than noise.
- The -$147 is mostly unsettled positions: 12-24 round trips -$77, 12-28 wings marked at the bid -$51.
- Sample size to detect +1c realised at 5%/80%: about 7,900 subjects; the +1c kill line cannot be decided on realised edge in 30 days (about 21 subjects).
- Rule text (verbatim in the note): the KXWTI daily names a date and "daily settlement price ... (February 2027 contract)", no clock time or zone; 23:30Z is a close/expiry field. The 19:30Z settle remains an inference. Both WTI and Brent perps report `next_close_ts` 18:45Z on 12-24 (45 min before the weekly's 19:30Z close) and `next_open_ts` null.
- Verdict: do not seat m2 on this evidence. Re-run after the 12-24 daily settles (about 23:35Z).
