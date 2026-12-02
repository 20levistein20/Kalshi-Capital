# Strategy guide (SDK, fair, subjects, EVOLVE-BLOCKs, the gate)

Kalshi Capital trades **only Kalshi** and **only paper money**. A strategy is a Python class the engine
runs on a clock; it never touches the network, files or the ledger. Read `LESSONS.md` first.

## 1. The shape of a bot

```python
"""One paragraph: what it trades and why."""
from engine.sdk import Strategy, strike_prob, prob_above, kelly_binary  # only engine.sdk + stdlib maths


class LongshotNo(Strategy):
    NAME = "Longshot NO harvester"          # 1-40 chars, shown on the tracker
    POD = "P1"                              # the mandate it serves; file lives in strategies/p1_tail/
    CADENCE = "slow"                        # 'slow' = every 30 min; 'fast' = every 2 min (churn-tested)
    THESIS = ("Takers overpay for longshots (Burgi/Deng/Whelan 2025): YES at 3-10c wins far less often "
              "than its price. We sit on the other side as makers. Wrong if, after 60 settled trades, "
              "realised NO win rate is below the price-implied rate net of fees.")
    PARAMS = {"lo": 0.03, "hi": 0.10, "qty": 50}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        ...
    # EVOLVE-BLOCK-END
```

The gate rejects a file without: exactly one `Strategy` subclass, `POD` matching its folder, a THESIS
of 80+ characters naming the mechanism and containing **"Wrong if ..."**, JSON `PARAMS`, and balanced
`# EVOLVE-BLOCK-START` / `# EVOLVE-BLOCK-END` markers around the mutable logic and parameters.
Weekly evolution changes exactly one thing inside the block (`--parent` records the lineage).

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
| `ctx.settled` | `{id: yes_payout}` for markets that have **already** settled |
| `ctx.ext[name]["data"]` | keyless external feeds (see `DATA_SOURCES.md`): `coinbase_btc`, `coinbase_eth`, `deribit_dvol_btc/eth`, `nws_<city>` hourly forecast periods. May be missing: handle it |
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
* **Idle rule (locked)**: a quant bot with no fills for 5 days and nothing open is retired. Event-driven bots
  must keep a resting quote or earn a fill inside 5 days.
* Docstrings are scanned too: never write a dated ticker anywhere in a strategy file.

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

## 5. What works and what does not (from LESSONS.md and outside evidence)

* **No price-pattern taking** (trend, momentum, breakout, drift, reversal): full fee + spread, no
  structural reason to win. The gate will not ship it for a reason it cannot state.
* **Structural edges**: favourite–longshot bias (takers buying longshots lose most; makers earn
  more), identities across a subject's strikes, mutually exclusive buckets, settlement lag.
* **Your model usually moves to Kalshi's price**, not the other way round. Trade the gap only with a
  mechanism for why Kalshi is wrong now (stale quote after a spot jump, settlement mechanics).
* **Forecasts expire** (6 h), are capped per subject and are never added into adverse moves.
* **Hold-to-settlement books must settle inside the evaluation window** (weekly ranking, 21-day maturity).
* **Stops on one market's NO bid** fire on book gaps, not news; do not use tight stops on favourites.
* **LLM forecasters** are competitive early in a market's life and on contested markets; weak near
  resolution and on strong-consensus markets (TimeSeek).

## 6. The gate (`python3 scripts/admit.py <file>`; exit 0 = SHIP)

Policy, shape, three synthetic smoke worlds (zero exceptions, deterministic, ≤400 ms/tick), replay on
the fund's recorded episodes and the 4 PredictionMarketBench episodes, the fast-vs-slow churn test
(sets your clock), duplicate detection (>0.9 similarity rejected unless forking the King's template),
and the Phantom-Edge checks. Use `--quick` while developing; seating needs a full run, which writes
`research/gate/<stem>.json` with your file's hash. Any edit after SHIP needs a new run.

## 7. Seating (PM only)

After SHIP, the PM runs the investment committee (one subagent: strongest bull and bear case, ≤300
words each), then `python3 scripts/risk_check.py <file>`, decides, and seats atomically:

```
python3 scripts/new_bot.py strategies/p3_ranges/x.py --pod P3 --name "..." --alloc 10000 \
    --idea CRYPTOVOL-002 --decision "seat: ..." [--parent P3-04]
```

It writes the roster entry, the worker card (`pods/P3/bots/<ID>.md`), the allocation and the decision
in one step, and refuses if any part fails `scripts/validate.py`. The bot is a Rookie for 7 days at
half allocation.
