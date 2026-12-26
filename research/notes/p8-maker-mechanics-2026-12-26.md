# P8 maker mechanics: what the broker actually does (review, 2026-12-26)

Reviewer note. Read-only review: no engine/, fund/, config/, scripts/, tests/, data/ or strategy file was touched, no Kalshi
account tool was called. Experiments were run with `python3 -I` from the repo root against `engine.broker.Broker`,
`fund.sizing.Gate`, `engine.sdk.Context`, `fund.referee` and `fund.ladder` on synthetic in-memory markets; nothing
wrote to `data/`. The scripts live in the session scratchpad
(`/tmp/claude-0/-home-claude-kalshi-capital/27a2ff91-3c05-5def-aa60-f8e1db391ceb/scratchpad/exp.py`, `exp2.py`).
Reads of `data/` (frames via `engine.panel`, `data/accounts`, `data/cache/kalshi_series.json`, `data/ticks.jsonl`) were read-only.

Tags: **[code]** = the line says it; **[exp]** = reproduced by experiment; **[inf]** = my inference.

---------------------------------------------------------------------------------------------------------------------

## 1. The maker path (event contracts), `engine/broker.py`

### 1.1 Placing (`execute` -> `_rest`)
- `ctx.buy(..., post_only=True)` only appends a dict (`engine/sdk.py:172-177`); the broker sees it after `on_tick` returns
  (`engine/runner.py:488-489`). `execute` rejects a non-open market (`broker.py:208`: stale, `close <= now`, status not
  active), a HALT (`:210`), a buy without a numeric `fair` in [0,1] (`:213-219`), `post_only` without `limit` (`:222-224`).
  Then `_rest` (`:381`).
- `_rest` buy path, in order **[code]**:
  1. `len(acct["orders"]) >= 30` (`config/fund.json` execution.max_resting_orders) -> reject "too many resting orders" (`:382`).
  2. limit is snapped to the tick: `round(round(limit/tick)*tick, 6)` (`:384-385`); tick = `m.tick` or 0.01. Python rounds half to even,
     and a buy can move UP: `.846 -> .85` **[exp]**, `.825 -> .82`.
  3. Cross test: best displayed ASK of the same token `<= limit + 1e-9` -> reject `"post_only buy would cross the ask"` (`:388-391`). Equal counts as crossing **[exp]**.
  4. new token while holding 60 tokens -> reject (`:392`).
  5. risk gate trim, `gate.max_buy(..., maker=True)` (`:394-397`): qty is cut to the largest size that fits, rejected only if < 1.
     **A trim is silent**: `rej` does not move and no note is written; the bot only sees it in `ctx.resting` **[exp: asked 1000, rests 588, rej=0]**.
  6. cash trim: `qty*limit + fee_est <= free_cash` (`:398-405`), same silence.
  7. `ttl = int(order.get("ttl") or 96)`, clipped to [1, 96] (`:414-415`), `exp = tick_no + ttl` (`:417`).
  8. order stored with `q_ahead = _queue_ahead(...)` and `fee_est` (`:416-422`); the order returns `[]` (no fill ever at placement).
- **NO bid at p in YES terms.** A NO bid at p is a YES offer at 1-p. The ask the code tests is the NO ask = `1 - best YES bid`
  (`Broker.levels`, `:52-68`: with depth `lv['yes']` inverted, else `m.na`, which the adapter sets to `1 - yb`, `adapters/kalshi.py:100-108`).
  So **a NO bid at p rests iff best YES bid < 1-p**, i.e. `p < 1 - yb`; it crosses (rejected) when a YES bid exists at `>= 1-p`.
  **[exp]** book YES 0.14/0.16 (NO bid .84 size 30, NO ask .86 size 40): NO bid .83 rests (q_ahead 30), .84 rests (q_ahead 30), .85 rests (improves, q_ahead 0),
  .86 and .87 rejected "would cross the ask".
- Sell path is the mirror (`:405-413`): rejected if best bid `>= limit`; qty trimmed to held minus resting sells.

### 1.2 Queue ahead (`_queue_ahead`, `:362-379`)
Size displayed at your exact price on your own side of the book (for a NO buy: the NO-bid side, `lv['no']`, else `nb/nbs` top only).
- **Join** the best bid: `q_ahead = size at that price` (30 in the example) **[exp]**.
- **Improve** the best bid (`px > best`): `0`, first in line **[exp]**.
- A price between/below the visible levels returns the size of the DEEPEST visible level (`:379`, "assume a full level ahead"):
  with `no [[.84,30],[.83,60],[.82,15]]`, .80 -> 15 and .825 (-> .82) -> 15 **[exp]**. With no depth fetched only the top level is known,
  so any price below the top returns the top size. This is a heuristic, not a measured queue.
- The queue is fixed at placement; cancellations ahead of you or new orders behind/ahead are never modelled. Two bots at the same price each assume the whole displayed queue is ahead of them.

### 1.3 Fills (`process_resting`, `:439-500`) — run on EVERY tick (fast and slow), for every bot, before the strategies (`runner.py:446-449`)
- Only **prints** fill a resting order; the quote is never consulted. Prints are the tick's NEW prints with `ts > order.ts` (`:448`).
- A print hits a BUY order iff the taker bought the other side (for a NO bid: `side == "yes"`, taker buying YES = selling NO to you) and
  the print price in your token is `<= limit` (`_hits`, `:425-437`). `at_level` = price equals your limit (to 1e-6).
- Each print is worth `maker_print_fraction = 0.5` of its size (`config/fund.json:14`; `:441`, `:458`).
- **At your price**: first consume `q_ahead` (`:459-465`): print 50 -> avail 25 < queue 30 -> no fill, queue 5; next print 40 -> avail 20, 5 eaten, **15 fill** **[exp]**.
- **Through your price** (print price strictly better for the seller than your bid): fills with no queue **[exp: print n=100 -> 50 fill]**.
- **Fill price = your limit** in both cases (`:479-488`); no price improvement is credited (conservative).
- Fill size = `floor(min(qty, sum of shares))` (`:472`); fractions are dropped (a 1-lot print is worth 0.5 -> 0 **[exp]**). One print is shared fund-wide once
  (`print_left`, `:466-477`, oldest resting order first, not price priority).
- **Partial fill**: the remainder stays resting with the same `exp`, `fee_est` re-computed (`:482-483`); a fully filled order disappears. Prints are consumed once (`:495`).
- Cash check at fill: `take*L + fee <= acct["cash"]` (`:484`) — the fill is NOT re-gated; the gate already counted the resting order as filled.
- **Fee** at fill: `calc_fee(cfg, m, L, take, True)` = 0 unless `m.fee[2] == 1` (see Q3). `maker=True` is recorded on the fill.

### 1.4 Expiry and `ttl`
- At the top of the loop: `if self.tick_no >= o["exp"]: continue` (`:444-445`), i.e. dropped **before** that tick's prints are applied; reserved cash is released by dropping it from `acct["orders"]`.
- `tick_no` increases ONLY on slow ticks (`runner.py:161-162`, stored `:609`); fast ticks keep the last slow number. So `ttl` counts **slow ticks (30 min nominal)
  whatever the cadence** — the guide (`STRATEGY_GUIDE.md:84`) is right. **[exp]** placed at tick 10 with ttl 2 (exp 12): print at tick 10 fills, at 11 fills, at 12 -> order gone, no fill.
- Consequences **[inf from code]**:
  - Because fills run every fast tick, an order lives (and can fill) between slow ticks too. Real lifetime = `ttl*30 min` minus the phase since the last slow tick when
    placed: a SLOW bot places right after a slow tick so gets ~`ttl*30` min (observed slow spacing 1785–1889 s, mean 1837 s over the last 60 slow ticks in `data/ticks.jsonl`);
    a FAST bot placing 28 min after the last slow tick with `ttl=1` lives ~2 min. In general lifetime is in `((ttl-1)*30 min, ttl*30 min]`.
  - Prints in the last <= 2 min before the expiring slow tick are lost to the order (conservative).
  - `ttl=None` -> 96 (48 h); `ttl=500` -> 96 **[exp]**; **`ttl=0` -> 96 as well** (`or`, `:414`) **[exp]**. A non-numeric ttl raises ValueError (**[exp]**) inside the runner's try block, which counts as a strategy error and drops the rest of that tick's orders.
  - Orders are not cancelled at market close; `settle()` removes them (`:540`), `execute` refuses new ones after `close` (`:208`). A resting buy ties its reserved cash up until settlement or ttl.
- When the gate blocks the bot (HALT, frozen 24 h after -10%, owes capital) all resting BUYS are cancelled every tick (`runner.py:442-443`, `cancel_buys` `:502`).

### 1.5 Rejections you will see (strings in `acct["last_reject"]`)
`post_only buy would cross the ask`, `too many resting orders`, `max positions`, `sizing: market X/Y, subject ...`, `insufficient cash`, `HALT...`, `every buy must carry fair...`, `{tok} is not open for trading`.

---------------------------------------------------------------------------------------------------------------------

## 2. Where the prints come from

- Prints are **per-market GETs** (`/markets/trades`, `adapters/kalshi.py:530-568`, 3 pages x 1000 per market), not a global tape ("A global tape truncates", `fetch.py:319-321`).
- Who gets a tape **[code]** (`fetch.py:311-338`, `runner.py:216-226`):
  1. EVERY tick (fast and slow): the union, fund-wide, of markets any bot HOLDS, has a RESTING order in, or has in its WATCH list (`ctx.watch`, max 20 per bot, kept in `acct["watch"]`, not cleared automatically).
     Order is resting, held, watch; only the first `trades_max_markets = 160` are fetched. Today's union is 62 (60 watched, 9 held, 5 resting); the 160 and the depth cap of 220 are far away but resting comes first so a resting order is the last to lose its tape.
  2. SLOW ticks only: the recorder's targets are added (`:325-329`): up to `recorder.max_markets = 180` ids = the above + the reserved ladder rungs (every active two-sided rung with mid in [0.03,0.97] of every series in `series_by_pod` of P1,P3,P4,P6,P7,P8, which includes all P8 series; cap `reserve_max=150`) + the rest by vol24.
     Recorder-only targets are cut after `trade_deadline_s = 85` s of the tick: the last slow row of `data/ticks.jsonl` shows `rs=[180,180,0,0,...]`, but tick n=297 was `[180,99,81,0,89640]` (81 markets without prints that tick). Held/resting/watched are never cut.
- So for a market the bot is not holding/watching and has no order in: `ctx.trades(mid)` returns prints **only on slow ticks, only if the market was a recorder target and not deadline-cut**, covering the span since that market's last fetch (30 min). It is `[]` on fast ticks. `ctx.trades` is just `view["trades"][mid]` (`sdk.py:134-136`); the docstring/guide say "held/resting/watched" but slow ticks return the recorder markets too, and **an unfetched market is indistinguishable from "no prints"** **[exp]**. A first fetch of a never-seen market only looks back `2 * fast_seconds = 240 s` (`fetch.py:337`).
- `ctx.watch(...)` takes effect from the NEXT tick (`runner.py:492` stores it after `on_tick`), keeps the newest 20 (`sdk.py:138-145`).
- **A resting order is self-covering**: its market enters the `resting` set on the next tick (`runner.py:220`), so it gets depth + a per-tick tape from then on; prints since the order's `ts` are retained because `tape_ts` is the last fetched print (`fetch.py:359-362`) and a failed GET does not advance it (`:349`, `:361`).
- **A resting order with no print tape** (market absent from the universe, GET error, cap): `process_resting` keeps it unchanged (`:448-451`): no fill, no early expiry, it still dies at `exp`; a tick where the GET failed AND the order expires loses that window's prints for good.
- `tape_ts`/`seen_ids` live in the loop's in-memory `carry` (`runner.py:155`); a restarted loop falls back to 240 s of look-back. I measured 0 gaps > 200 s in the last 2000 ticks of `data/ticks.jsonl`, so this has not bitten.
- Order-book depth is a separate feed: `ctx.book`/`lv` (top 5) exists only for held/resting/watched markets; elsewhere only top of book (`sdk.py:118-128`).

---------------------------------------------------------------------------------------------------------------------

## 3. Maker fees for KXBRENTD / KXNATGASD / KXGOLDD

- There is no static per-series fee table. The fee tuple is built live: `GET /series` gives `fee_type` and `fee_multiplier`, cached daily in `data/cache/kalshi_series.json`
  (`adapters/kalshi.py:170-176`), and each market gets `fee = ['k', multiplier, 1 if "maker" in fee_type else 0]` (`adapters/kalshi.py:125`). `engine/fetch.py:305-308` then forces the maker flag to 1 for the series in
  `config/fund.json` `fees.maker_series` (lines 27-44: KXCPI, KXCPIYOY, KXFED, KXFEDDECISION, KXGDP, KXPAYROLLS, KXU3, KXAAAGASM, sports and index series). Rates: taker 0.07, maker 0.0175 (`config/fund.json:23-26`; `engine/fees.py:13-14`).
- Series cache says `KXBRENTD`, `KXNATGASD`, `KXGOLDD` (also `KXWTI`, `KXSILVERD`): `fee_type = 'quadratic'`, `multiplier = 1.0`; none of them is in `maker_series`.
  Recorded frames confirm it: `K:KXBRENTD-26DEC2117-T86 fee ['k', 1.0, 0]`, `K:KXNATGASD-...-T3.140 ['k', 1.0, 0]`, `K:KXGOLDD-...-T3648 ['k', 1.0, 0]` (via `engine.panel.frames`). In contrast `KXAAAGASM` is `['k', 1.0, 1]`.
  **So `m.fee = ['k', 1.0, 0]` for all three: maker fee = 0, `m.fee[2] == 0`.**
- Formula `ceil_to_cent(rate * M * C * p*(1-p))` (`fees.py:17-28`, `:31-35`). At p = 0.85, p(1-p) = 0.1275 **[exp]**:

| qty | taker fee (what a taker pays) | maker fee on these 3 series | (if the maker flag were 1, for reference) |
|---|---|---|---|
| 10  | $0.09 (raw 0.08925) | $0.00 | $0.03 |
| 100 | $0.90 (raw 0.8925)  | $0.00 | $0.23 |

  i.e. ~0.9c per contract taker, 0 maker. The maker fee is per FILL and rounds up per fill, so a flagged series would charge at least 1c per partial fill.
- Caveat **[inf]**: the cache entry I read is 8 h old (refreshes daily). The code takes whatever `GET /series` says at the next refresh; if Kalshi added maker fees to these series the tuple would turn to `[...,1]` by itself with no config edit.
  The paper rule "Kalshi maker fee only on `quadratic_with_maker_fees`" is Kalshi's, as carried by the adapter; I did not verify it against the venue.

---------------------------------------------------------------------------------------------------------------------

## 4. Cadence, the churn test, time to close

- `CADENCE` on the class is only a REQUEST. The runner reads the roster's `cadence` (`runner.py:102-107`; forecasters default fast, everyone else slow), and `scripts/new_bot.py:76` writes `gate["clock"]` from the admit report. No engine code reads `cls.CADENCE`.
- **'fast'** = the strategy is called on every tick, one per `tick.fast_seconds = 120` (`config/fund.json:6`, `scripts/loop.py:61`); **'slow'** = only on slow ticks, `tick.slow_minutes = 30` (`runner.py:160-161`: a tick is slow once >= 1780 s have passed since the last slow tick; observed spacing 1785–1889 s, mean 1837 s).
  `data/ticks.jsonl` holds 4419 fast rows vs 298 slow rows. A fast bot's `ctx.tick` still only moves every 30 min (it is the slow counter); `ctx.hist` holds only slow-tick frames plus the current tick (`runner.py:278-292`).
  Maker FILLS, marks, ladders and settlement run every 2 min for everybody regardless of cadence (`runner.py:446-449`). A slow bot decides every 30 min but its resting quote can fill every 2 min.
- **`scripts/admit.py` churn test** (`:174-183`, called only if `CADENCE == 'fast'`, `:260-266`): the same bot on the same synthetic world, once at 120 s steps and once at 1800 s steps for 48 h (12 h with `--quick`). `churny = fast.fees > 1.5*slow.fees + 5.0 and fast.pnl <= slow.pnl`.
  Churny, or any fast-run exception -> clock `slow`; else `fast`. SHIP report -> `research/gate/<stem>.json` -> `new_bot.py` copies `clock` to the roster.
  **Observation**: it only sees fees. On a series with maker fee 0 a fast maker can never be called churny, even when it loses: the gate report for the seated `p8_fastclock_flat_maker` shows fast pnl -16.00 with 48 fills vs slow pnl 0.00 with 0 fills, fees 0 -> `churn: false, clock: fast`.
- **A slow bot and a 0.5–1.6 h window (66 min)**: at a 30.6-min mean spacing the window holds 2 slow ticks, and 3 when a tick lands in its first ~5 min (about 16% of closes by this arithmetic; 20% at exactly 30 min). So "at most 3, usually 2 decision ticks" is right **[inf]**. Fills are not limited to those ticks (see above), but `ttl` (30-min granularity) and the cancel decision are: with `ttl=2` placed at the first in-window tick the quote can outlive 0.5 h before close.
  A fast bot gets ~33 decision ticks in the window. The existing seat-able `strategies/p8_flow/p8_brent_lasthour_maker.py` uses exactly this window (`h_lo 0.5`, `h_hi 1.6`, `ttl 2`, `CADENCE='fast'`, lines 13, 24-25, 32) and is not on the roster / has no gate report yet.
- **Time to close**: `Market.close` is unix epoch seconds as a **float** (adapter `parse_iso`; e.g. 1797890400.0 = 2026-12-21 22:00:00Z, the 5 PM ET rung close). `ctx.now` is also a **float epoch-seconds** (`runner.py:154,482`; **[exp]** `type(ctx.now) is float`), NOT a datetime.
  Helper: `m.hours_left(ctx.now)` = `(close - now)/3600`, `None` if no close (`engine/model.py:68-70`; **[exp]** 1.0). The AST sandbox forbids any other clock.

---------------------------------------------------------------------------------------------------------------------

## 5. Rookie status, `ctx.limits`, sizing

- Rookie: seated at `min(30000, max(2500, alloc)) * 0.5` for 7 days (`runner.py:204-206`, `fund/risk.py:57-58`), then topped up to the requested allocation (`runner.py:345-347`). So a **$1,250 Rookie = a bot that asked for the $2,500 minimum** (the live `P8-05`: alloc 1250, alloc_req 2500, rookie_until 2027-01-01 22:02Z, cash $1,221, 7 positions, 10 resting orders, 20 watched).
- **The limits are POD-scaled, not bot-scaled** (`fund/sizing.py:202-209`, `runner.py:423-427`): `capital` = the pod's equity (pod cash + every bot's equity), `room` = dollars to the Red line (5% of HWM less loss to date).
  `ctx.limits = {market_loss = 0.005*cap, subject_loss = min(0.015*cap, 0.30*room), fund_subject_loss = 0.03*AUM, room, size_mult (0.5 in Amber else 1), state, blocked}` (`risk.py:37-40`).
  **[exp]** Nominal $100k pod: `market_loss 500, subject_loss 1500, fund_subject_loss 30000, room 5000, size_mult 1, state green, blocked None`.
  P8 today (pod equity ~ $126,387 from `data/fund/state.json` + accounts, marked at stored `mk`): `market_loss 631.94, subject_loss 1794.19, fund_subject_loss 30,007.74, room 5,980.65`. Same numbers for a Rookie and a $30k bot of the desk.
- **Worst-case loss of a buy of NO at 0.85** = what it costs if the market settles YES: `qty*0.85 + fee` (`sizing.py:121`; `subjects.py:152-165`, a single NO leg has min payout 0). Market cap binds first (the bot only has $1,250):

| pod capital | maker (post-only, fee 0) | taker (fee ~0.9c) |
|---|---|---|
| $100,000 (market_loss $500)   | **588 lots** ($499.80) | 582 lots ($499.90 incl fee) |
| ~$126,387 now (market_loss $631.94) | **743 lots** ($631.55) | 735 lots ($631.31) |

  Cash alone would allow ~1,470 lots; the subject cap ($1,500–$1,794 across all rungs of the same `U:BRENT@close`) allows ~1,760–2,100 lots of NO@0.85 summed over nested rungs. In Amber the REQUEST is halved first (`sizing.py:108`). Several rungs of one close are one subject, so the per-market cap applies per rung and the subject cap caps the sum **[exp]**: after 588 lots on rung T86, a second NO bid of 100 on rung T87 was accepted (584.8 total < 1500).
- **Does the broker trim an order that does not fit?** Yes, silently (`sizing.py:126-139` binary search, `broker.py:394-405`). Only "< 1 lot fits" rejects, with `sizing: market 500/500, subject 500/1500 (room 5000), fund subject cap 30000` **[exp]**.
- **Does a resting post-only order count while resting?** Yes. `Gate._legs` includes every resting BUY as filled (`sizing.py:65-72`, qty*limit + fee_est) and `reserved_cash` takes the same money out of `free_cash` (`broker.py:108-116`). **[exp]** 588 resting NO@.85 reserved $499.80 and a following taker buy of 200 was rejected `market 500/500`. Resting SELLS reserve nothing.
- **[inf] What actually limits a $1,250 Rookie is the bot ladder, not the gate.** The gate would let one rung take 40% of the bot's capital (588 lots = $499.80). The bot ladder halves at -10% of the bot's HWM (= $125) and retires at -15% ($187.50) (`risk.py:25-28`, `ladder.py:88-97`).
  **[exp]** a total loss on a single NO@.85 position flips to `halve` at 148 maker lots ($125.80; 147 lots = $124.95 does not) and at 146 taker lots (cost $125.41 with fee); 588 lots -> `retire`. Marks are at the bid, so the drawdown can show earlier than settlement. The gate does not know the bot's allocation; the sizing rule that protects the bot is yours.

---------------------------------------------------------------------------------------------------------------------

## 6. The idle rule

`fund/referee.py:49`, run by `daily_exits` once per UTC day change (`runner.py:539-541`):

```python
last = a.get("last_fill") or a["born"]
if age >= R.QUANT_IDLE_DAYS and now - last >= R.QUANT_IDLE_DAYS * DAY and not a.get("pos") and not a.get("orders"):
    -> retire "idle"
```
- **A resting quote counts as open**: `a["orders"]` is the resting event-contract order list; any entry (even a post-only order that never fills) blocks the idle exit **[exp]** (`resting order -> kept`). The module docstring (`:7-9`) says the same ("a bot that is holding or quoting is never idle"). RISK.md and the guide (`STRATEGY_GUIDE.md:86-87`) match.
- `last_fill` is moved by every maker/taker fill and by settlements (`broker.py:125`, `:521`), so a settled position also resets the clock.
- **Gap [exp]**: only `pos` and `orders` are looked at. Open PERP positions live in `a["perp"]` and resting PERP quotes in `a["perp_orders"]` (`perps.py:41-42`, `perpmaker.py:16`), so **a quant whose only open things are perp positions or perp maker quotes is retired as idle** after 5 days without a fill (**[exp]** both cases -> "RETIRED idle"). Whether that is intended is a question for Engineering; the docstring/guide wording ("open position", "nothing open") suggests not.
- Keeping a never-filling quote alive indefinitely only needs `ttl` renewals: expiry is silent, so a bot whose orders lapse (ttl 96 max = 48 h) and who is not re-posting is "nothing open" until it re-posts; the check happens once a day.
- Not an escape from ranking: a bot ranks only with >= 20 fills (`risk.py:67`) and the weekly cull needs >= 10 fills (`risk.py:34`), so a pure non-filling quoter is never culled by P&L but is also never ranked.

---------------------------------------------------------------------------------------------------------------------

## 7. Things that look like defects or footguns in engine/ (NOT fixed)

Ordered by what I think matters to a maker desk. Severity is mine.

1. **`ttl=0` becomes 96 (48 h)** — `broker.py:414` `int(order.get("ttl") or 96)`. A bot that means "this tick only"/"expire now" gets the longest life. A non-numeric `ttl` raises inside the runner's try and kills that tick's remaining orders (counts toward 6 consecutive errors -> retirement). [exp] Medium.
2. **Idle rule ignores perp positions and perp resting quotes** (`fund/referee.py:49`, see Q6). [exp] Medium for P8, which mixes perp makers with ladders.
3. **Silent trimming** of post-only orders by the gate and by cash (`broker.py:394-405`): no reject, no log, `rej` unchanged. A bot that sizes from its own `lots` cannot tell its quote is smaller than intended unless it reads `ctx.resting`. Low (design) but it silently invalidates fill-rate maths. [exp]
4. **`ctx.trades` cannot tell "no prints" from "market not fetched"** (`sdk.py:134-136`, `fetch.py:323-329`); recorder-only markets are cut by a deadline on busy slow ticks (tick n=297: 81 of 180 skipped). A bot that reads `ctx.trades` on an unwatched market gets a biased, sometimes empty tape. Docs say "held/resting/watched" while slow ticks include recorder markets. Medium for any study that uses `ctx.trades` outside `ctx.watch`.
5. **Expiry beats fills on the same tick** (`broker.py:444-445`) and the order lifetime depends on the phase since the last slow tick (up to a full 30-min under-delivery for a fast bot at `ttl=1`). Conservative bias, but it makes "ttl=N" mean `((N-1)*30, N*30]` min. [inf] Low.
6. **Queue-ahead heuristic** (`:377-379`): a price in a gap between displayed levels or below the displayed depth gets the size of the deepest visible level as queue. Could be too pessimistic (gap) or too optimistic (deep real queue). One-sided fill statistics at off-level prices are not evidence. [exp] Low.
7. **Maker fills do not consume the fund's displayed queue across bots, only prints** (`:466-477`): two bots at the same price each assume a full queue ahead, but the print pool is shared, oldest order first (not price priority): an older order at a worse price can take a print before a newer order at a better price. Low, matters only with several P8 bots on one rung. [inf from code, not run]
8. **Cash check at fill uses `acct["cash"]`, not `free_cash`** (`:484`): perp collateral/unrealised loss (`PERP.locked`) is not respected when a resting event order fills. [inf, not run] Low.
9. **Tick snapping can raise a buy price** (`:385`, `.846 -> .85`, banker's rounding on `.825`). [exp] Nit.
10. **Churn gate is fee-blind to maker adverse selection** (`scripts/admit.py:179-180`, not engine/): fast makers on zero-maker-fee series are never "churny" (the seated fast maker passed with fast pnl -16 vs slow 0). Nit/observation.

Not defects, but conservative choices that make paper maker results a floor: fill price = your limit with no price improvement, half-size prints, fractional remainders dropped, queue never shortens by cancellations, expiry before fill.

---------------------------------------------------------------------------------------------------------------------

## 8. One-paragraph answers

1. A post-only buy rests unless the same token's best ask is `<= limit` (NO bid p crosses when a YES bid exists at `>= 1-p`), is trimmed (silently) to the gate and cash, snaps to tick, carries `q_ahead` = displayed size at its price (0 if it improves the best bid), fills ONLY on later prints (taker on the other side, print price in your token `<= limit`), at `limit`, for 50% of each print after the queue ahead is eaten, floor to whole lots, shared once fund-wide; partial fills keep the rest; `ttl` counts slow ticks (30 min) via `tick_no`; the order is dropped at the first tick with `tick_no >= exp` before that tick's prints.
2. Prints are per-market GETs for held/resting/watched markets every tick (fund-wide union, cap 160) and, on slow ticks only, for up to 180 recorder targets (deadline-cut). Not recorded for every market. No tape => the order sits idle until `ttl`.
3. `m.fee = ['k', 1.0, 0]` for all three; maker fee $0; taker 10 lots $0.09, 100 lots $0.90 at p=0.85.
4. fast = every 120 s, slow = every 30 min (observed mean 30.6 min); the roster `cadence` (from the admit churn verdict) decides, not the class attribute; the churn test flags a fast bot only if fees > 1.5x slow + $5 AND P&L no better; a slow bot sees 2 (sometimes 3) decision ticks in a 66-minute window; `ctx.now` and `Market.close` are float epoch seconds, `m.hours_left(ctx.now)`.
5. Rookie $1,250: limits are the pod's (`market_loss` $500 at $100k, $632 now; subject $1,500–$1,794; fund $30,000); NO@.85 largest fit by the gate 588 maker / 582 taker lots at $100k (743/735 at today's pod); resting orders count and reserve cash; trims are silent; the -10% bot ladder ($125) is the real cap: <= 147 maker lots at .85 never trips the halve.
6. Yes, a resting quote counts (`referee.py:49` `not a.get("orders")`); resting perp quotes and perp positions do not.
