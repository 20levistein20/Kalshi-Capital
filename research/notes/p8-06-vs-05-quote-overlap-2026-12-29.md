# P8-06 vs P8-05: do the two bots quote the same book? (read-only, 2026-12-29 04:10Z)

Sources: the two modules, `engine/broker.py`, `engine/runner.py`, `fund/roster.json`, `data/accounts`, `data/fills/2026-12-29.jsonl`, the full frames in `data/` via
`engine.panel`, and the last 60 commits of the `data` branch (one commit about every 6 minutes, each holding `accounts/*.json` and `health.json` as of that tick),
read from a scratch bare clone (`git clone --bare --depth 60 --branch data`; `data/` was not touched). Counts below are from
`p8-06-vs-05-quote-overlap-2026-12-29.py` (output in the `.out.txt` beside it). Anything marked **(inferred)** is read from code, not seen in the ledger.

## 1. What differs between the modules

`diff strategies/p8_flow/p8_fastclock_flat_maker.py ..._m2.py` shows exactly four hunks: the docstring's first line, `SKEW_AT = 10` (line 42), a new static method
`net_event` (lines 72-83: net directional lots per event, YES +q, NO -q, over every open position), and in `on_tick` the line `net = self.net_event(...)` (125) plus the
override at lines 137-138: if the side is Y and net >= 10, or the side is N and net <= -10, the price is `bid` instead of `bid + tick`. The roster agrees
(both `cadence: fast`, both `lots 10`, `rungs 2`, same PARAMS). So yes: the only behavioural difference is the skew, and it is dead code for an account whose net per event is
under 10 lots. P8-06 holds no position (`pos {}`, `n_fills 0`, cash 1250.00), so `net = 0` on every tick since the seat. P8-05's largest net per event in any commit was 4 (Brent T89 NO, 4 lots).

## 2. Quotes since the seat (31 commits, 01:18:21Z to 04:08:33Z; roughly 85 two-minute ticks **(inferred from the clock)**, 31 of them observed)

- Orders resting: 05 had orders in 27 of 31 commits, 06 in 26 of 31. In 26 commits both rested, and **in all 26 the resting sets are identical** (same instrument, same side,
  same limit, qty 10 each). The one commit where they differ is 01:24:21Z: 05 had 4 NATGAS orders, 06 had none (06's `mem.fl` flat counters started from 0 at the seat and
  `flat_hold` needs 5 flat rows). From 01:30:21Z on there is no difference in any commit.
- Orders submitted: `oid` is 277 for P8-06 at 04:08:33Z and 3158 - 2881 = 277 for P8-05 over the same window; the counts equal each other at each of the 29 commits from 01:30:21Z.
  Both rejected once with "post_only buy would cross the ask", at the same commit (02:23:39Z).
- Prices: at the three slow ticks the recorded full frame has the same timestamp as the commit (01:45:00, 02:15:39, 03:48:50). All 48 order limits (24 per bot) there equal
  best bid + 1 tick on the recorded book (48/48), i.e. both improve the bid.
- Queue: `q_ahead` is 0 on 179 of 186 orders for 05 and 175 of 182 for 06 (7 and 7 join behind displayed size). The two bots had equal `q_ahead` on each order.
- Timestamps: in 25 of the 26 commits where both rested, the oldest-order `ts` of the two accounts is equal (tie); in the other (01:30:21Z) 05's was 240 s older.
  Never was 06's older.
- Fills in the ledger since 01:18Z by anyone on any instrument either bot rested on: one, P8-05 `K:KXBRENTD-26DEC2917-T89:N` buy 4 @ 0.52 maker, oid 3032, posted 03:09:52Z, filled 03:11:52Z.
  At the commit before it, both accounts held a resting `T89:N` buy of 10 @ 0.52 (05 oid 3032, 06 oid 151), both `ts = posted_ts = 03:09:52`, both `q_ahead 0.0`. P8-06 filled 0.

## 3. The fill rule (engine/broker.py, engine/runner.py)

- `broker.py:3-8`: a resting order "joins the queue behind the size displayed at its price ... fills ONLY when printed trades reach it", each print counting at `maker_print_fraction` (0.5 in `config/fund.json`).
- `_queue_ahead` (377-394): improving the best bid returns 0.0 ("first in line", line 393). So an order at bid + tick has no queue ahead of it, for either bot.
- `process_resting` (454-518): for each order, prints with `ts > o["ts"]` (463); `avail = pf * n` (473); a print at the order's level first eats `q_ahead` (475-479); then
  `left = self.print_left.get(key, avail)` (482), "a print fills the fund's orders once, in time priority", `share = min(left, qty - got)` (483), and the amount taken is subtracted from
  `print_left[(market, print index)]` (491). `print_left` is one dict on the broker (45), "fund-wide".
- Which account goes first: `runner.py:461-463`, "maker fills first, oldest resting order first, fund-wide": `sorted(accounts.values(), key=min order ts)`. Python's sort is stable and `accounts`
  is filled in roster order, so equal timestamps go to the roster-earlier account, P8-05 (fund/roster.json line 383) before P8-06 (453). LESSONS.md line 62 says the same ("ties by roster order").
- There is no per-price queue between two bots other than that print_left allocation: the displayed size is the venue's, neither bot's orders are in it.

So on the 03:11:52Z print **(inferred; the ledger keeps no prints)**: both orders were eligible at the same price with q_ahead 0 and equal timestamps; the tie went to P8-05, which took
min(0.5 n, 10) = 4 lots (so the print n was 8 or 9 lots, or the prints summed to that); `print_left` for that print fell to 0, and P8-06 got `share = 0`. This reproduces the ledger (05: 4, 06: 0), but I cannot see the print.

## 4. Can P8-06 get a fill that P8-05 does not also get on the same print?

From the code, **while the two rest identical orders (same price, ts, qty), P8-06 only receives what P8-05 leaves on that print. It can be filled only if 0.5 n exceeds what 05's
order takes, e.g. n > 20 against a 10-lot order, and then 05 is filled in full as well.** P8-06 can get a fill 05 does not when one of these is true (all **inferred**, none observed yet):
(a) 05 has no order on that rung and 06 does (05 skips a series when its held contracts leave room < 20 of `ladder_cap` 50; 05 holds 4 lots in total today, so it did not occur);
(b) 06's oldest resting order is older than 05's, so 06 is processed first (needs the two order histories to diverge; none seen);
(c) 05's resting qty is smaller after a partial fill (6 left of 10 on Brent T89 NO) while 06's is still 10, so a later print larger than 2 x 6 lots leaves 06 a share; 05 is still filled first.
The skew itself cannot change a price until 06 holds >= 10 net lots in one event, and 06 can only get lots by one of the routes above.

## 5. What this means for the pre-registered comparison (06 vs 05, net lots per event)

Mechanically, until P8-06 holds >= 10 net lots in some event, 06 is the same quote stream as 05, queued behind it on every shared print. The difference in net lots per event over this window
therefore measures the broker's tie-break (05 first), not the skew rule. The two accounts are not independent samples on the same book: a lot P8-05 takes is a lot P8-06 cannot take, so
their results are negatively coupled in fills and perfectly coupled in prices. The skew rule is only exercised after 06 acquires inventory. The `SKEW_AT` branch has run 0 times so far (06 net 0 on all 31 commits).
To tell the two designs apart, the book would have to be given to 06 alone (as LESSONS.md line 57 says for a mutant: seat it as a replacement, or let it hold the lock) or the comparison replayed on the same prints in `--mode fine`
(which cannot fill resting orders, per `_COMMON.md`). I draw no conclusion on whether either bot has edge; n = 1 fill.

## 6. What I could not verify

- Prints: not stored in the ledger, so the size and time of the 03:11:52Z print, and any print that hit only 06's order or neither, are unseen. I cannot count prints that 05 absorbed and 06 would otherwise have filled.
- Tick-by-tick: commits are every ~3rd tick. Orders between commits (re-posts, cancels) are known only through `oid` totals; identity of every tick's stream is inferred from 26/26 equal commits and equal oid counts.
- Processing order at the 03:11:52Z tick is not logged (inferred from timestamps and the sort rule). Whether other accounts' orders on that book took a share first: no other fill on those instruments since 01:18Z (ledger fills), but unfilled interest is invisible.
- Price at the fast ticks between slow frames: far-dated rungs are not in fine frames (only markets within 3 h of close), so I could check posted limits against the book only at the 3 slow ticks.
- The 4 commits with no orders in either bot: perps moving or flat counters below 5 (note field `q0`), not independently checked against the perp tape.
