# Strategy guide (SDK, perps, fair, subjects, EVOLVE-BLOCKs, the gate, the backtester)

Kalshi Capital trades **only Kalshi commodities** (oil, products, gas, retail fuel, metals) with **only paper
money**, on two instrument types: **event contracts** (YES/NO ladders such as KXWTI, KXAAAGASW, KXGOLDD) and
**perps** (linear perpetual futures such as KXWTIFUTURE, KXBRENTFUTURE, KXHHGASFUTURE, KXRBOBFUTURE,
KXDIESELFUTURE, KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP). A strategy is a Python class the engine runs on a
clock; it never touches the network, files or the ledger. Read `LESSONS.md` and
`research/notes/commodity-universe-2026-12-19.md` first.

## 1. The shape of a bot

```python
"""One paragraph: what it trades and why."""
from engine.sdk import Strategy, strike_prob, prob_above, kelly_binary  # only engine.sdk + stdlib maths


class BrentWtiSpread(Strategy):
    NAME = "Brent-WTI spread reversion"     # 1-40 chars, shown on the tracker
    POD = "P2"                              # the mandate it serves; file lives in strategies/p2_spreads/
    CADENCE = "slow"                        # 'slow' = every 30 min; 'fast' = every 2 min (churn-tested)
    THESIS = ("Brent-WTI dislocates on flows and rolls and reverts within days; the other side is "
              "outright directional flow that does not care about the spread. Wrong if, after 40 round "
              "trips, the spread trades are net negative after fees and funding.")
    PARAMS = {"n": 96, "z_in": 2.0, "z_out": 0.3, "notional": 2000.0}
    BANDS = {"z_in": [1.2, 3.5], "notional": [0.0, 4000.0]}   # what a desk trader may tune (optional)

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        ...
    # EVOLVE-BLOCK-END
```

The gate rejects a file without: exactly one `Strategy` subclass, `POD` matching its folder, a THESIS
of 80+ characters naming the mechanism and containing **"Wrong if ..."**, JSON `PARAMS`, and balanced
`# EVOLVE-BLOCK-START` / `# EVOLVE-BLOCK-END` markers around the mutable logic and parameters.
Weekly evolution changes exactly one thing inside the block (`--parent` records the lineage).
Pass `--parent <bot id | file | module>` to `admit.py` and `new_bot.py`: the gate then exempts the parent's roster lineage on your desk from the duplicate check (see roles/QUANT.md).

## 2. What `ctx` gives you (and nothing else)

| | |
|---|---|
| `ctx.now`, `ctx.tick` | the only clock. `datetime.now()` is rejected |
| `ctx.markets` | open Kalshi markets this tick (`Market`: `id, title, event, series, cat, open, close, yb, ya, ybs, yas, nb, na, last, vol, vol24, oi, strike{type,floor,cap}, und, mx, new, fee, tick`) |
| `ctx.get(id)`, `ctx.series("KXBTC", ...)` | lookups |
| `ctx.book(id)` | `{'yes': [[px,sz]..], 'no': [[px,sz]..]}` resting bids best first; top-5 depth for held, resting and watched markets |
| `ctx.trades(id)` | prints since the previous tick (`ts, yp, n, side`) for held/resting/watched markets |
| `ctx.watch(*ids)` | ask for depth and prints from the next tick (max 20 per bot) |
| `ctx.hist(id, field, n)` | your recorded past frames (slow ticks) |
| `ctx.rules(id)` | Kalshi's rules text (first 500 chars) when known: station, window, source |
| `ctx.settled` | `{id: yes_payout}` for markets that have **already** settled: every market the engine has seen, not only held ones (since 2026-12-25) |
| `ctx.ext[name]["data"]` | keyless external feeds (see `DATA_SOURCES.md` and `config/fund.json` ext.feeds): `nws_nyc`, `nws_chi` hourly forecast periods (heating degree days), plus whatever Engineering adds. May be missing: handle it |
| `ctx.perps` / `ctx.perp(ticker)` | perp quotes: `bid, ask, bs, as, last, ref` (the underlying index), `mark`, `cs` (contract size), `open` (1 while trading), `lv{'bids','asks'}` (top 5), `grp`, `und`, `fr` (funding rate when published), plus the schedule: `next_open` (unix s, set while closed), `next_close` (the next scheduled close: it is ALSO the daily 22:00Z pause on ordinary days, so a guard reads "close within X seconds", never "a holiday is coming"; None when none is scheduled), `halt_sources` (a short list, only when non-empty) and `ref_ts` (unix s Kalshi stamped on the `ref` index price; while the perp is closed it is the last REAL index quote, e.g. Thu 18:44:59Z for a 18:45Z holiday close). Fields missing from older snapshots read `None`. **Dollars per contract**: underlying = price / cs (WTI 0.8116 / 0.01 = $81.16/bbl; gold 3.6596 / 0.001 = $3,659.6/oz; HH gas 0.3247 / 0.1 = $3.247/MMBtu; RBOB and diesel cs 1 = $/gal) |
| `ctx.perp_mid(t, und=False)` | mid per contract (or in underlying units) |
| the perp clock | the perps are the FIRST thing a live tick fetches (since 2026-12-29), the event quotes come 2 to 70 s later: `ref` is never newer than a quote you take. Frames recorded before that have it the other way round (`backtest.py --mode fine --perp-lag 1`) |
| replaying a post-only bot | `python3 scripts/backtest.py <file> --mode fine --prints volume` and again with `--prints strict`: resting orders are filled from the volume steps between the recorded two-minute frames (one print per market per tick; `volume` at the last trade's price behind the displayed queue, `strict` only on a trade through your price). Count a result only when both agree; limits and the measured error are in roles/_COMMON.md. From 2026-12-29 19Z the frames also hold, for every market that traded outside its last 3 h, its row with the book of the tick before (`pv`), so far-from-close resting orders are filled on a two-minute book too. The other modes never fill a resting order |
| studying trades on any market (side, size, the quote before and after) | `panel.frames(DATA, fine=True, steps=True)`, rows that carry `pv` = [ts, vol, yb, ya, ybs, yas, last] of the tick before the trade; recorded from 2026-12-29 19Z |
| `ctx.perp_ref_age(t)` | seconds since `ref_ts` (None without it): the age of the last real index quote, not of the book |
| `ctx.perp_hist(t, field, res, n, und, open_only=False)` | `res='tape'` every 2-min tick for 24 h (`mid, bid, ask, last, ref, basis, open, stale`); `'bars'` 30-min bars for 30 days (`mid, ref, basis, spread, open, stale`); `'hourly'` Kalshi hourly candles (30 days) stitched to the bars (`mid` = the close (default), `high`, `low`, `open`). The whole history the engine has seen: nothing after now. **`open`** is the bar's open flag (1/0); **`stale`** is 1 for a bar flagged open whose quote (mid, ref, spread) is identical to the previous bar's (frozen book); `open_only=True` drops closed and stale bars before the last `n` are taken (details in section 3, Perps). Defaults return everything, as before. `und=True` divides prices by the contract size, never the `basis`/`open`/`stale` flags |
| `ctx.perp_realized_vol(t, n=96, und=False, field='mid', gap='time')` | annualised vol from the last `n` usable (open, not stale) 30-min bars; the reopen gap is priced once as a gap, never as a 30-min move (section 3). `None` below 3 returns |
| `ctx.perp_positions`, `ctx.perp_pos(t)`, `ctx.free_cash` | your perp book (signed contracts) and cash free for new risk |
| `ctx.positions`, `ctx.pos(tok)`, `ctx.resting`, `ctx.cash`, `ctx.equity` | your book |
| `ctx.limits` | `market_loss`, `subject_loss`, `fund_subject_loss`, `room`, `size_mult`, `state`, `blocked` |
| `ctx.memory` | a small JSON dict persisted for you between ticks |
| `ctx.fee(id, px, qty, maker)`, `ctx.cost_per(id, px, maker)` | Kalshi fee with the series' multiplier |
| `ctx.subject(m)` | the subject key the risk gate uses |
| `ctx.log(msg)` | up to 6 short notes per tick, shown on the tracker |

Tokens are `K:<ticker>:Y` and `K:<ticker>:N` (`m.token("N")`). A YES ask at p is a NO bid at 1−p.

## 3. Orders

```python
ctx.buy(tok, qty, fair, limit=None)                    # taker: walks displayed asks up to limit
ctx.buy(tok, qty, fair, limit=px, post_only=True, ttl=8)   # maker: rests, rejected if it would cross
ctx.sell(tok, qty, limit=None)                         # sells only what you hold (no naked shorts)
ctx.close(tok); ctx.cancel(order_id); ctx.cancel_all(id)
```

* **`fair` is required on every buy**: your P(YES) for that market. The engine logs edge at fill
  (`fair_side − price`) against the outcome, and the tracker shows whether your fair was right.
* **Taker fills**: only displayed quotes, at most 50% of each level's displayed size.
* **Maker fills**: you join the queue behind the size displayed at your price; prints at your price
  first consume the queue ahead, prints through it fill you; each print counts at 50%. No print, no
  fill. Maker fees are charged only on series that charge them (`m.fee[2] == 1`).
* Marks are the **bid**, never the mid. Settlement pays Kalshi's `result`.
* `ttl` on a resting order counts **slow ticks (30 min)**, whatever your clock: re-post before it lapses.
* `ctx.series("KXCPI")` matches by PREFIX (it also returns KXCPICORE...): compare `m.series` exactly when it matters.
* **Idle rule (locked)**: a quant bot with no fills for 5 days and nothing open is retired (an open perp position or a resting perp quote is open). Event-driven bots
  must keep a resting quote or earn a fill inside 5 days.
* Docstrings are scanned too: never write a dated ticker anywhere in a strategy file.

### Perps

```python
ctx.perp_order("KXBRENTFUTURE", -qty, fair=fair_px, limit=None, tag="short rich")  # qty<0 sells, >0 buys
ctx.perp_quote("KXBRENTFUTURE", qty, fair=fair_px, limit=bid_px, ttl=6)  # MAKER: post-only, fills only on public prints
#   (through the price, or at it after the displayed queue; 50% of a print; maker fee 5 bps; docs/PERPS_SPEC.md)
ctx.perp_target("KXWTIFUTURE", target_q, fair=fair_px)    # trade to a signed target position
ctx.perp_close("KXWTIFUTURE")                              # flatten one perp (reduce-only)
```

* **Taker** (`perp_order`): fills against displayed levels, at most 50% of each, shared fund-wide; `limit` caps your
  buy price / floors your sell price. **Maker** (`perp_quote`, 5 bps): rests post-only and fills only when the public
  perp tape prints through your price or at it behind the displayed queue; no print, no fill. An order that never
  fills earns nothing, so a maker bot must show fills in the ledger before it can claim edge.
* **Fee** 12 bps of notional per fill (conservative paper schedule; `config perps.fees`); `ctx.perp_fee(t, px, qty)` and
  `ctx.perp_cost_bps(t)` (round trip: 2 fees + the spread) are the honest hurdle. A round trip costs
  ~24 bps + the spread: a mean-reversion signal must expect more than that.
* **No leverage**: opening or growing a position locks |q| × price of your free cash; closing is always
  allowed. **Funding** is charged at 12 AM, 8 AM and 4 PM US Eastern on open positions (longs pay when the perp trades rich to
  its index).
* **Closed markets**: energy and most metal perps close at weekends (Fri ~22:00 to Sun 23:00 UTC) and for a
  daily break. `q.open == 0` → orders are rejected; positions are marked at the exchange mark less half the
  last open spread. Do not build a model that needs to trade on Saturday.
* **Every perp order carries `fair`** (your fair price per contract); edge at fill = sign × (fair − px).
* Perps and event contracts can hedge each other: a ladder book's delta can be offset in the perp.

**History, closed bars and stale quotes** (ops/requests P2/P3/P4 bars-open-flag, P5 hourly hi/lo)

* A bar is `[ts, mid, ref, spread, open]`; `ts` is the slot START and the value is the slot's last tick. The engine
  keeps writing a bar every 30 minutes while a perp is closed, with the frozen (often wide-book) quote. Nothing in
  the ledger is rewritten: `open` and `stale` are computed when you read, identically for old and new rows.
* `stale = 1` marks a bar with `open == 1` whose (mid, ref, spread) equal the previous stored bar's: the quote did
  not move across the slot (Henry Hub showed three such bars on 12-21 22:00-23:00Z). The first bar carrying a quote
  is never stale, so a frozen run is stale from its second bar. A genuinely quiet perp can trip it on a lone bar
  (a few per cent of open bars); it then carries no information, which is why `open_only` drops it. A frozen `ref`
  with a moving `mid` (silver, aluminium off hours) is NOT stale; test `ref` yourself if you fit on it.
* `open_only=True` keeps bars with `open == 1 and stale == 0`, applied before `n`. On `res='tape'` the flags come
  from the row's 30-min slot bar (slot granularity: a perp that reopens mid-slot keeps that slot's earlier ticks;
  rows with no bar for their slot are kept). On `res='hourly'` it only filters the stitched bars: Kalshi publishes no
  candle while a perp is closed, so candles are never closed bars.
* **Vol and z-score fits: never fit on closed or stale bars.** A closed block is a flat line at a different level, so
  a fit on all bars sees a fake level shift at every close and reopen, and a flat block dilutes the window.
  Use `open_only=True` for every OU / z-score / mean fit, and `ctx.perp_realized_vol(t, n)` (or
  `realized_vol_bars(series)`) for vol. After filtering, bars on either side of a closed block are far apart in time:
  the weekend / holiday / daily-break move is ONE gap return. `gap='time'` (default) counts it over its true elapsed
  time (the result equals `realized_vol` of the open-only series, so a perfectly flat closed block changes nothing and
  a wide frozen book never leaks in); `gap='exclude'` drops gap returns for the vol of continuous trading, and
  `gap_returns(series)` lists them so the overnight risk is sized separately. A gap is a step longer than 2 bar
  widths. `n` counts usable bars, so a 96-bar window reaches back past a weekend. Never take a z-score with the
  latest closed-book quote as the current point: when `ctx.perp(t).open == 0` (or `ctx.perp_ref_age(t)` is large) the
  mid is a stale wide-book number, so do not trade it.
* **Hourly high / low** (`res='hourly'`): `field='high'`/`'low'`/`'open'` return the candle's high / low / open
  (`[ts, o, h, l, c, vol]`, ts = period end), `'mid'` the close; any other field name still returns the close. Bars the
  engine stitches after the last candle are single 30-min snapshots, not an hour's range: `high` = max(mid, ref),
  `low` = min(mid, ref), `open` = mid. They are a bound on a touch, not the hour's extreme; treat the last stitched
  points as less reliable than candles. A frame sees only rows stamped at or before its own time (`ts <= now`).

## 4. Subjects and the risk gate (locked, `fund/risk.py`)

A **subject** is one player, one city-day, one number, one game (`fund/subjects.py`). All strikes of
one subject are one bet. Worst-case loss is computed exactly across a subject's strikes, so a hedged
ladder only counts what it can really lose.

| Limit (pod-level, every buy) | |
|---|---|
| per market | worst-case loss ≤ 0.5% of pod capital |
| per subject | ≤ min(1.5% × capital, 0.30 × room before the pod's next ladder line) |
| fund-wide per subject | ≤ 3% of AUM across all pods |
| Amber pod | new orders at half size |
| no averaging down | no adding to a subject 10c+ against you unless your `fair` for it moved ≥1c since |
| frozen bot / HALT | nothing new |

The broker trims your order to what fits; check `ctx.limits` and size inside it to avoid rejects.

**Perps are sized by stress** (`engine/perps.py`, RISK.md): each perp has a group (CRUDE = WTI, Brent, RBOB,
diesel; NATGAS; PRECIOUS = gold, silver, platinum, palladium; INDMET = copper, aluminium) with a group shock
(crude 12%, gas 25%, precious 7%, industrial 9%) and its own idiosyncratic shock (2-10%). The pod's worst
loss over ±group / ±idio combinations must fit the subject limit; the pod's net position in one perp × its
idio shock must fit the market limit. So an outright $10k WTI long uses most of a $100k desk's subject room,
while a Brent-WTI spread of $15k per leg fits: **relative value is what the risk system rewards.**

## 5. The commodity cookbook (what to build; every item still has to be proven)

* **Ladder vs perp (ladderfair).** A terminal ladder (KXWTI daily, KXWTIW, KXBRENTD, KXGOLDD, KXNATGASD...)
  is a distribution; the perp gives the underlying's level (`perp_mid(t, und=True)`) and its realised vol
  (`ctx.perp_realized_vol(t, n=96)`, which skips closed and stale bars; plain `realized_vol(ctx.perp_hist(t, res='bars'))` does not). `strike_prob(m, lambda K: prob_above(S, K, T, vol))`
  prices every rung. Check the settlement source in `ctx.rules(id)` (ICE front-month settle for KXWTI;
  Pyth 1-minute closes for Brent, gold, gas; AAA for retail) and the perp's index (front-month) before
  trusting the level: basis between them is a risk, not an edge. Hedge the ladder's delta in the perp.
* **Cross-tenor (crosstenor).** Daily, weekly and monthly ladders on the same source and close time are one
  number: identities across them are arbitrage; across close times they are a term structure of vol.
* **Spread mean reversion (spreadmr, crack, ratiomr).** Brent − WTI ($/bbl), RBOB × 42 − WTI and diesel × 42 −
  WTI (cracks, $/bbl), gold / silver (ratio). Estimate the mean and half-life on 30-min bars (OU: regress
  Δs on s), enter at |z| > 2, exit near 0, stop at |z| > 4 or after 3 half-lives; size legs by dollar
  notional (or beta); never hold a leg alone through a weekend close.
* **Pass-through (passthrough).** AAA national regular follows RBOB with a lag (days to weeks; faster up than
  down). KXAAAGASD/W/M are the fund's most liquid books: a lagged-RBOB model of tomorrow's AAA print, with the
  measured lag and asymmetry, is a direct fair for every rung. Same for diesel (KXDIESELD/W/MON vs the diesel perp).
* **Barrier and path (barrier).** Max/min/touch markets from the reflection principle:
  P(max_T > B) ≈ 2 × P(S_T > B) for a driftless walk; compare with the terminal ladder on the same
  underlying (a running max market can never be cheaper than the terminal market at the same strike).
* **Basis and funding (basismr).** Perp mid vs its reference index (`field='basis'`): a premium that funding
  will pay down; trade it only if the premium exceeds fees + expected funding drift.
* **Fundamentals (storage, inventory).** EIA crude inventories (KXEIACRUDEW), gas storage, HDDs from
  `nws_nyc`/`nws_chi`: a model of the print against the ladder, traded before the release only.
* **Flow (maker, overreact).** Post-only quotes on liquid ladders around a perp-anchored fair, skewed by
  inventory; fade ladder-mid jumps that the perp did not make.
* **What does not work** (v1 lessons, archive/v1/LESSONS.md): price-pattern taking without a mechanism; edge
  that exists only in 1-2c levels; quoting into a print you cannot see; models whose "fair" is the Kalshi mid
  restated. A fair must come from something Kalshi's ladder did not set (the perp, AAA, EIA, the weather).

## 6. The gate (`python3 scripts/admit.py <file>`; exit 0 = SHIP)

Policy, shape, three synthetic smoke worlds (zero exceptions, deterministic, ≤400 ms/tick), replay on
the fund's recorded episodes and the 4 PredictionMarketBench episodes, the fast-vs-slow churn test
(sets your clock), duplicate detection (>0.9 similarity rejected unless it is a declared fork: `--parent` a bot or file of your own desk exempts that bot's roster lineage, another desk's code only the King's template),
and the Phantom-Edge checks. Use `--quick` while developing; seating needs a full run, which writes
`research/gate/<stem>.json` with your file's hash. Any edit after SHIP needs a new run.

## 7. The backtester (quant researchers)

`python3 scripts/backtest.py <file>` runs your bot through the real engine on (a) the synthetic world
(plumbing only), (b) the ledger's own 30-min snapshots with results revealed only after settlement, and
(c) 30 days of Kalshi hourly perp candles (perps strategies). It prints P&L, return, max drawdown,
Sharpe, fills, fees, edge at fill and the out-of-sample half (`--split 0.5`), and writes
`research/backtests/<stem>.json`. `--params '{...}'` tests a variant: record every variant you tried.

## 8. Seating (PM, or a quant when the desk has empty seats)

After SHIP, the PM runs the investment committee (one subagent: strongest bull and bear case, ≤300
words each), then `python3 scripts/risk_check.py <file>`, decides, and seats atomically:

```
python3 scripts/new_bot.py strategies/p3_natgas/x.py --pod P3 --name "..." --alloc 10000 \
    --idea STORAGE-002 --decision "seat: ..." [--parent P3-04]
```

It writes the roster entry, the worker card (`pods/P3/bots/<ID>.md`), the allocation and the decision
in one step, and refuses if any part fails `scripts/validate.py`. The bot is a Rookie for 7 days at
half allocation.
