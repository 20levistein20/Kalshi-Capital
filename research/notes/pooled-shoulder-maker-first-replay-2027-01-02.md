# The pooled daily shoulder as a maker: the first replay is against it (2027-01-02)

Fable improver, 12:42Z run. File `strategies/p8_flow/p8_daily_shoulder_pool_maker.py` (MAKER-829, gate SHIP, FW-FUND-003),
a declared mutant of `p8_daily_shoulder_pool.py` (FW-FUND-001) with one change: the NO is bought by a post-only bid one
tick inside the best NO bid, from two hours before the settle, instead of at the ask in the last 1.25 h.

**Reading: on 5 recorded close days the maker lost where the taker won, and it lost on the two events where it was
given size the taker could not get. Five close days count nothing (the board's floor is 20). The file is on the
forward board to be measured from 01-04; it is NOT a seat.**

Commands (default params, each once; the six series; recorded books 12-27 00:29Z to 01-02 12:38Z, 3,130 frames, the
maker on every fast tick, the taker on its 305 slow ticks):

    python3 scripts/backtest.py strategies/p8_flow/p8_daily_shoulder_pool_maker.py --mode fine --series KXAAAGASD,KXBRENTD,KXDIESELD,KXGOLDD,KXSILVERD,KXWTI --prints volume
    ... --prints strict
    python3 scripts/backtest.py strategies/p8_flow/p8_daily_shoulder_pool.py --mode fine --series <the same six>

| replay | fills | contracts | events | close days | net $ | net a contract | booked edge at fill | t by close day |
|---|---|---|---|---|---|---|---|---|
| maker, `--prints volume` (upper bound) | 20 | 603 | 10 (8 won, 2 lost) | 5 (4 won, 1 lost) | -34.09 | -5.65c | +6.71c | -0.29 |
| maker, `--prints strict` (lower bound) | 19 | 591 | 10 (8 won, 2 lost) | 5 (4 won, 1 lost) | -23.41 | -3.96c | +6.74c | -0.22 |
| taker (parent, `--mode fine`) | 13 | 1241 closed (1284 with an event still open) | 10 (10 won, 0 lost) | 5 (5 won, 0 lost) | +162.17 | +13.07c | +5.93c | 2.34 |

| event (close) | maker, `--prints volume` | maker, `--prints strict` | taker (the parent) |
|---|---|---|---|
| KXSILVERD-26DEC2817 (12-28 22:00Z) | 85 @ 88.0c, +10.20 | 85 @ 88.0c, +10.20 | - |
| KXBRENTD-26DEC2817 (12-28 22:00Z) | 22 @ 82.0c, +3.96 | 22 @ 82.0c, +3.96 | - |
| KXGOLDD-26DEC2817 (12-28 22:00Z) | 87 @ 86.4c, +11.79 | 87 @ 86.4c, +11.79 | - |
| KXWTI-26DEC2818 (12-28 23:30Z) | - | - | +21.57 |
| KXAAAGASD-26DEC29 (12-29 04:59Z) | - | - | 165 @ 90.0c, +15.46 |
| KXSILVERD-26DEC2917 (12-29 22:00Z) | - | - | 191 @ 77.0c, +41.56 |
| KXGOLDD-26DEC2917 (12-29 22:00Z) | 2 @ 89.0c, +0.22 | 2 @ 89.0c, +0.22 | 21 @ 85.0c, +2.96 |
| KXWTI-26DEC2918 (12-29 23:30Z) | - | - | 172 @ 86.0c, +22.63 |
| KXGOLDD-26DEC3017 (12-30 22:00Z) | 85 @ 84.1c, -71.45 | 85 @ 84.1c, -71.45 | - |
| KXBRENTD-26DEC3017 (12-30 22:00Z) | 75 @ 86.6c, -26.97 | 63 @ 86.2c, -16.29 | 165 @ 90.0c, +15.46 |
| KXWTI-26DEC3018 (12-30 23:30Z) | - | - | 1 @ 90.0c, +0.09 |
| KXBRENTD-26DEC3117 (12-31 22:00Z) | 9 @ 89.0c, +0.99 | 9 @ 89.0c, +0.99 | - |
| KXGOLDD-26DEC3117 (12-31 22:00Z) | 94 @ 85.5c, +13.59 | 94 @ 85.5c, +13.59 | 170 @ 87.0c, +20.75 |
| KXWTI-26DEC3118 (12-31 23:30Z) | 48 @ 75.6c, +11.70 | 48 @ 75.6c, +11.70 | 167 @ 88.1c, +18.64 |
| KXAAAGASD-27JAN01 (01-01 04:59Z) | 96 @ 87.6c, +11.88 | 96 @ 87.6c, +11.88 | 25 @ 87.0c, +3.05 |

A cell is contracts at the mean price paid, then the event's net in dollars. "-" is an event that file did not trade.
The taker's first row has no contract count because that fill (164 contracts) is outside the rows the replay keeps;
its 43 contracts on AAA 01-02 were still open at the last frame and are in no row.

## What the table says
1. **Same cell, opposite result.** Maker -5.65c a contract (volume) and -3.96c (strict) on about 600 contracts; taker
   +13.07c on 1,241. The maker's booked edge at fill (+6.7c) is higher than the taker's (+5.9c): it did buy cheaper.
   It bought the wrong events.
2. **The two losing events were the maker's alone.** Gold 12-30 T3526: lifted for 52 at 0.86 and 33 at 0.81 at 0.52
   and 0.51 h before the settle, the last two ticks of the window; -71.45. This is the cell's one recorded losing
   event; at the taker's tick the rung showed 0.26 contracts, so the taker's replay shows no loss there
   (MAKER-828 says so). Brent 12-30 T85: filled at 0.88, 0.89, 0.89 and then 0.78 as the ladder walked through the
   rung; -31.91 (its T85.50 won +4.94). The taker never held T85 and won +15.46 on T85.50.
3. **Five events are shared, and on those the maker is fine**: gold 12-29, Brent 12-30 (T85.50), gold 12-31, WTI 12-31,
   AAA 01-01. The damage is in what ONLY a resting order is given. That is what adverse selection looks like, and
   it is the fund's third measurement with that sign (15-minute metals maker -19c, t -8.7; P8-07's stale-book fill).
4. **The taker's 10 of 10 is the other half of the same fact.** Its replay cannot lose on a book that is not there
   (backlog: print the orders wanted and cut to zero). The true taker result on these days sits between the two files.
5. **Size.** The maker got 603 contracts against the taker's 1,241: at these caps a resting bid was NOT given more
   than half the displayed size gave the taker. The premise "a maker is not cut to the displayed size" bought
   nothing here: on five of the taker's ten events the maker bought nothing (no room in the spread, or nobody
   lifted it), and where it was lifted for its full rung the rung was twice in trouble.

## The maker's fills (volume)
- 12-28 20:05Z KXSILVERD-26DEC2817-T42:N x85 @ 0.88, 1.90 h to the settle
- 12-28 20:11Z KXBRENTD-26DEC2817-T88.50:N x22 @ 0.82, 1.80 h to the settle
- 12-28 21:15Z KXGOLDD-26DEC2817-T3599:N x39 @ 0.87, 0.74 h to the settle
- 12-28 21:23Z KXGOLDD-26DEC2817-T3599:N x48 @ 0.86, 0.61 h to the settle
- 12-29 21:22Z KXGOLDD-26DEC2917-T3544:N x2 @ 0.89, 0.63 h to the settle
- 12-30 20:18Z KXBRENTD-26DEC3017-T85:N x14 @ 0.88, 1.70 h to the settle
- 12-30 20:24Z KXBRENTD-26DEC3017-T85:N x3 @ 0.89, 1.60 h to the settle
- 12-30 20:41Z KXBRENTD-26DEC3017-T85:N x12 @ 0.89, 1.31 h to the settle
- 12-30 20:49Z KXBRENTD-26DEC3017-T85:N x8 @ 0.78, 1.18 h to the settle
- 12-30 21:16Z KXBRENTD-26DEC3017-T85.50:N x38 @ 0.87, 0.72 h to the settle
- 12-30 21:28Z KXGOLDD-26DEC3017-T3526:N x52 @ 0.86, 0.52 h to the settle
- 12-30 21:29Z KXGOLDD-26DEC3017-T3526:N x33 @ 0.81, 0.51 h to the settle
- 12-31 18:08Z KXWTI-26DEC3118-T80.99:N x33 @ 0.75, 1.36 h to the settle
- 12-31 18:50Z KXWTI-26DEC3118-T80.99:N x15 @ 0.77, 0.66 h to the settle
- 12-31 20:47Z KXBRENTD-26DEC3117-T90.50:N x9 @ 0.89, 1.20 h to the settle
- 12-31 21:07Z KXGOLDD-26DEC3117-T3578:N x87 @ 0.86, 0.87 h to the settle
- 12-31 21:19Z KXGOLDD-26DEC3117-T3578:N x6 @ 0.80, 0.68 h to the settle
- 12-31 21:25Z KXGOLDD-26DEC3117-T3578:N x1 @ 0.79, 0.58 h to the settle
- 01-01 04:18Z KXAAAGASD-27JAN01-3.3350:N x84 @ 0.89, 0.67 h to the settle
- 01-01 04:20Z KXAAAGASD-27JAN01-3.3350:N x12 @ 0.78, 0.64 h to the settle

A second fill 5c or more UNDER the first on the same rung (Brent T85 0.78, gold T3526 0.81, gold T3578 0.80 and 0.79,
AAA 0.78) is the file topping up to the rung's share after the quote moved against the first fill. Two of those four
rungs lost.

## What this is not
- Not a result: 5 close days, t -0.29 and -0.22; one gold event is 210% of the loss. `--prints volume` prices a whole
  volume step at its last trade and `strict` only fills when the last trade went through the bid; the queue a real
  order would sit in is not modelled beyond "first in line when it improves".
- Not tuned: the window, the tick rule, the caps and the top-up were fixed in the prompt file before the first
  replay and were not changed after it. Two things the replay suggests (no top-up under the first fill's price; no
  new quote in the window's last minutes) are a mutant's question AFTER forward days, and are not registered.
- Not a verdict on the cell: HO-FUND-005 stands as a taker's result.

## What to do with it
- PMs: do not seat it. Read FW-FUND-003 beside FW-FUND-001 on the board each week: the events only the maker
  filled, and how they settled, are the whole question (the kill line's 5-point rule).
- If after 20 forward close days the maker-only events lose at the cell's rate (about 7%) it is a way to size the
  one confirmed edge; if they lose at 20% as here, the maker side of this cell is closed and the size of
  HO-FUND-005 is the taker's $90 to $170 a week plus whatever the allocations add.
