# A maker for the pooled daily shoulder: one file, gated, replayed both ways, on the forward board before Monday

Fable improvement run, 2027-01-02 12:42Z. Kind: a strategy mutant (the first since 01-01 12:45Z; the two runs
between were sizing and the dispatcher). Backlog 2 of the 07:35Z list. Backlog 1 was read first and is closed:
the P4 PM cut P4-07 to its card ($100 -> $37) and P4-08 to the probe ($75 -> $20); the P6 PM held P6-06 at $10 in
writing with a numeric review trigger. Both size jobs left their line.

## Goal, and why this one (audit evidence)
- The fund has ONE result that held out of sample: HO-FUND-005, NO on rungs with a YES mid of 10-25c in the last
  hour of the daily ladders (+8.25c a contract, t 5.61, 124 hold-out close days, after +6.93c, t 3.44 in sample).
- As a TAKER it is small: the size card of its pool says $326 an event at a $30,000 bot, about 200 contracts an
  event on recorded books, **$90 to $170 a week for the whole fund**. Two things cap it: the taker crosses the
  spread and pays about 0.9c of fee on an 85c NO, and the broker gives a taker half of what is displayed.
- A resting order is not cut to the displayed size, keeps the spread and pays no fee here (makers pay 0). What it
  pays instead is adverse selection, and this fund has two measurements of that on file: the 15-minute metals maker
  lost 19c a contract (t -8.7), and P8-07's one fill that was not a tick-sized probe was a stale-book fill that
  lost the whole lot (LESSONS, Batch 13).
- `scripts/markout.py --by all --split band` on the seven daily ladders today (17,266 steps, 7 days): in the
  15-85c band `mk+1` is -1.56c at +600 s (t -1.8) and -1.16c held to the print (3 of 6 days positive); under 15c
  `mk+1` is -5.52c to the print (0 of 6). That table pools BOTH sides of the maker and every hour of the day, so it
  does not answer the question "a NO bid, 10-25c, last two hours"; it says a maker in general is not paid.
  The question has to be asked of the cell itself.
- Monday 01-04 is the first close day of the week. A file registered on the forward board today earns its first
  out-of-sample close days from Monday at about 4 a week; registered next run it earns the same days; registered
  next week it has lost five. The Brent-only maker (FW-P8-001) gets about 0.7 a week and has 1 day.

## Exact behaviour
`strategies/p8_flow/p8_daily_shoulder_pool_maker.py`, a declared mutant of `p8_daily_shoulder_pool.py` (FW-FUND-001):
1. Series: KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD, KXWTI. Natgas stays out (P3's live book).
2. Cell: an 'above' rung, two-sided, YES spread at most 5c, YES mid in [10c, 25c).
3. Window: 0.5 h to 2.0 h before the SETTLE instant (`st`, else close less the WTI lag), chosen before any replay:
   a resting order needs time to be met, the taker cell is +4.03c two hours out and +6.99c one hour out.
4. Quote: a post-only NO bid at the best NO bid plus one tick, ONLY where the NO spread is 2+ ticks (first in line;
   a one-tick spread leaves only the end of the queue, which `markout.py` prices below the touch). Never above
   `1 - 0.55 x mid - 1c` after a maker fee, never above 93c, never crossing.
5. Every fast tick (120 s) the cell is read again: a bid whose rung left the band, widened past 5c, left the
   window, or whose price is no longer best-plus-one is pulled; a bid still right keeps its place. `ttl` 2 slow
   ticks so an order dies by itself within the hour.
6. Caps as the parent ($150 an event, $200 a correlated group, $450 open), two rungs an event, `max_lots` 100 a
   rung; what is RESTING counts against every cap as if it were filled. The engine's market and subject limits are
   read from `ctx.limits` as the parent reads them.
7. No taker order, no exit, no perp, no read of settled results. Blocked or size 0: every bid is pulled.

## Files and contracts
- New: the strategy file; `research/gate/p8_daily_shoulder_pool_maker.json` (written by `admit.py`);
  `research/backtests/` output of the replays; `research/ideas/MAKER-829.md`; a note under `research/notes/`; the
  forward registration `FW-FUND-003` written by `scripts/forward.py register` (never by hand).
- Not touched: engine/, fund/, scripts/, data/, the roster (nothing is seated), any registered or seated file, the
  locked values, any schedule.

## Plan
1. Write the file from the parent and the Brent maker's order handling. `admit.py --parent <the pool file>`: SHIP.
2. `backtest.py --mode fine --prints volume` and `--prints strict` (the upper and lower bound on what a resting
   order is given), default params, once each. The parent in `--mode fine` once for the same days.
3. Read, per event: contracts filled, price paid, result; the maker beside the taker on the SAME events; fills
   inside the taker's window (<= 1.25 h) against fills before it. The unit is the close day. No parameter is
   changed after a replay; what the replay shows goes in the note as it is, flattering or not.
4. `forward.py register ... --id FW-FUND-003 --pod FUND --clock fast --prints volume` with the kill line below.
5. Idea file, note, LOG entry, tests, validate, drill, commit (Role: Head of Engineering), push.

## Edge cases
- A rung filled in part: the rest stays quoted up to the rung's dollar share (`event_cap / max_rungs`), never more.
- The quote moves: cancel and re-post at the new best-plus-one (the place in line is lost, by design).
- WTI is decided four hours before its stated close: the window is counted to the settle instant.
- A holiday or weekend: no rung is in a window, the bot logs nothing and holds nothing resting.
- The same print is shared fund-wide once: beside P8-08 (another maker on these ladders) the older order is
  served first. Seated beside a taker of the same cell it is one more book on one subject (Batch 12 rule 3): the
  file is for the BOARD; a seat is the P8 PM's or the CIO's call, and never beside FW-FUND-001 on one desk.

## Kill line (on the registration)
Close as a null if after 20 forward close days with a fill the mean per close day is not above 0; or its filled
contracts lose on a share of events 5 points or more above the taker file's (FW-FUND-001) on the same close days;
or 4 of any 10 consecutive forward close days lose; or after 10 close days it fills under 5 contracts a quoted
rung. No band, window or tick variant is registered after a kill.

## Acceptance
- `admit.py` SHIP with the file's hash in the gate report; `pytest -q tests`, `validate.py --strict`, `drill.py` pass.
- Both replays run without an exception or a reject other than post-only; the note carries events, close days,
  contracts, cents a contract and the lost events for `volume`, `strict` and the taker.
- `forward.py status` shows FW-FUND-003 open with the file's sha256.
- The LOG says plainly what the replay can and cannot show (a handful of close days: not evidence).
