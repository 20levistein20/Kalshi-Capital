# Kit notes: third-party repos read for Kalshi Capital (paper only)

Compiled 2026-12-01. Every repo was cloned with `--depth 1` into `/tmp/ext/<repo>` and treated as untrusted data.
No script from any of them was run; my own helper scripts lived in `/tmp/kitwork`. No root entries had a `:` in
their names. Vendored material is listed in `vendor/NOTICES.md`.

| # | Repo | Commit (HEAD cloned) | Commit date | License | Use |
|---|---|---|---|---|---|
| 1 | agiprolabs/claude-trading-skills | `981e1d736cdc02bdc1c55c74ec9224e956414706` | 2026-09-02 | MIT (`LICENSE.md`, (c) 2026 AGIPro) | 11 skills vendored (SKILL.md + references/ only) |
| 2 | agiprolabs/kalshi-stack | `01c9f767a576ff2d0fc38df2f074594fc23a4eb5` | 2026-09-03 | MIT ((c) 2026 agiprolabs) | notes only |
| 3 | Oddpool/PredictionMarketBench | `611d66941717310858683278940df21c33c406f2` | 2026-01-25 | MIT declared in pyproject/README; **no LICENSE file** | notes + 4 episodes converted |
| 4 | algorithmicsuperintelligence/openevolve | `d783ebb6142a11cc494d7e32bc98cd5459847f2b` | 2026-12-01 | Apache-2.0 | notes only |
| 5 | TauricResearch/TradingAgents | `121265d18d467ac717f7af99cb0d669c15d2e73c` (v1.0.1); also tag v0.7.1 = `c4544913a14ed3df5f1ed7b9e8483270ce20682a` | 2026-11-25 | Apache-2.0 | notes only |
| 6 | microsoft/RD-Agent | `484776c211e4fbbeef03e0ec00d6bbee7362a4f4` | 2026-09-23 | MIT ((c) Microsoft) | notes only |

---

## 1. claude-trading-skills (vendored)

**HEAD is `981e1d7`, the same commit the owner checked on 2026-12-01**, so the listed skills are unchanged from
what was checked. That commit only changed the README ("feature prediction-market-live-ops").

Copied to `.claude/skills/<name>/`: `SKILL.md` plus `references/*.md`, 36 files (11 SKILL.md, 25 references). I
read all of them. `prediction-market-live-ops` has no references/ folder. Nothing from `scripts/` was copied,
nothing executable was copied, and every file was checked to be a regular non-executable `.md`. The license is at
`.claude/skills/LICENSE-claude-trading-skills`.

**Paper-only note added** to 7 SKILL.md files, right after the YAML front-matter. It is not on the literal first
line because the front-matter must stay first for the skill to load.
- kalshi-api: API keys, RSA signing, the order schema, "use the helpers in scripts/".
- prediction-market-strategy: "scripts/sizing.py ... Run directly".
- prediction-market-live-ops: "Smoke-test every live order path with a real 1-lot round trip".
- kalshi-weather-markets: "See scripts/weather_brackets.py for runnable implementations".
- walk-forward-validation: Quick Start imports `scripts/walk_forward`, plus `--demo` scripts.
- risk-management: Quick Start `python scripts/risk_dashboard.py --demo`.
- market-microstructure: "Requires API key" (Birdeye) and scripts that fetch trades.

No note was needed for kalshi-crypto-index-markets, kelly-criterion, position-sizing or regime-detection. They only
list scripts as files and give no instruction to run them.

**Caution:** `kalshi-api/references/auth-and-orders.md` and `websocket.md` are documentation that contains RSA-PSS
signing and order-body snippets (markdown, not scripts). They were vendored because the task asked for
references/. Delete them if the fund wants zero signing or order material in-repo.

**Errors or stale claims in the vendored skills.** Do not trust these lines:
- kalshi-api says "there are no public/unauthenticated endpoints". **Wrong.** The docs declare `security: []` on
  GET /markets/{ticker}/orderbook, /markets/trades, /events and /series, and kalshi-stack itself fetches
  `/markets/{t}` keylessly (`backtest/results.py:77`).
- kalshi-api gives the orderbook shape as `{"orderbook": {"yes": [[price,size]]...}}` with a "cents if >1" rule. The
  current documented shape is `orderbook_fp.yes_dollars` / `no_dollars` with string pairs (section 7).
- auth-and-orders.md: "Maker (resting limit) orders pay no fee. All fees are deducted at settlement." This is stale.
  The fee schedule effective 2026-07-07 charges maker fees on series with a maker multiplier, at fill time.
- sizing-and-edge-gates.md: "maximal near $0.50 (~$1.75/contract at max)". **Wrong by 100x.** It is $0.0175 per
  contract, or $1.75 per 100 contracts.
- Base URL `api.elections.kalshi.com`. The docs now list `https://external-api.kalshi.com/trade-api/v2` as the
  production server. Keep both, as `engine/adapters/kalshi.py` already does with base/base_alt.

### 1a. Phantom-Edge Hall of Fame (prediction-market-strategy, references/backtesting-methodology.md), in substance

| Bug | Symptom | Fix |
|---|---|---|
| Wrong settlement source | Re-derived truth (floor <= round(t) < cap instead of t in {floor,cap}) flipped ~10% of outcomes, giving a fake **+18% fade edge** | Use the venue `result` only |
| Bracket off-by-one | 2°F inclusive brackets {floor,cap} treated as 1°F half-open [floor,cap), giving a **+1640%** phantom backtest | Read the contract spec; confirm with the venue |
| Phantom penny asks | ≤2¢ levels that don't persist across snapshots over-credited depth **23x** (250k vs ~9k real fills) | Count only depth that persists across snapshots AND is corroborated by trade prints |
| `strike_type` misread | Greater/less inferred from the ticker: **44%** of shadow trades in the wrong direction, ~$88/day phantom loss | Read `strike_type` from the API; never infer it from the ticker |
| Shadow/live conflation | Replaying a log that mixes shadow and live positions gave phantom **$14K/contract** wins | PnL from live fills only (a PositionStore); never replay in memory |
| Flat/uncalibrated prior | Misconfigured (flat) forecast center lost **$121.93** in one day | Every decision needs a signed, calibrated prior |
| Stale running-extreme seed | A persisted `day_max` poisoned by a bad file made every low bracket look already won | Rebuild running-extreme state on startup; never inherit it from disk |
| Clock-mismatch look-ahead | Filling at an 18:00Z snapshot with features cut at 14:00 LST used future info for non-Eastern cities | Decide and fill at each market's own local decision time |
| UTC vs local-day aggregation | Features aggregated over UTC days instead of the local settlement day misaligned labels, ~14 pp accuracy drop | Aggregate on the local settlement-day clock |
| Near-close price as decision price | Using an already-converged near-close price made trades that would never have filled look profitable | Use decision-time snapshot prices |
| Infinite liquidity / undeduped fills | Full size assumed at best price, or the same fill counted twice, inflated ROI | Cap by real top-of-book depth; dedupe across snapshots |

### 1b. Backtest method checklist (same file)

- **Settlement:** settle from the venue `result` field, never self-computed. Confirm the contract spec (inclusive vs
  half-open, which integers are covered). Read `strike_type` from the API for each contract.
- **Timestamps and clocks:** settlement date from `close_time` or the ticker, not the crawl date. Cut features at
  the market's local decision time (no UTC/LST mismatch). Entry price from a decision-time snapshot, not near-close.
- **Fills and depth:** depth-weighted entry after walking the ladder to size. Strip phantom penny levels (≤2¢,
  non-persistent, unprinted). Cap fills by real depth, with no infinite liquidity. Dedupe fills across snapshots.
- **Fees and PnL:** all PnL fee-deducted, never notional. Taker fee on taker fills, maker fee or rebate on maker
  fills. Apply the net-edge gate at decision time, not as a filter at the end.
- **Validation:** temporal holdout or expanding walk-forward, never shuffled CV. Training cutoff strictly before the
  test period. Flag synthetic or infinite-liquidity fill models as forecast-skill metrics, not profit forecasts.
- **Forward paper-trading** before any promotion: log (market_id, p_model, decision_time_ask, net_edge, action).
  After 100+ samples compare Brier and accuracy with the backtest. Red flags: Brier more than 2-3 points worse,
  maker fill rate below expectation, net edge near zero in paper. "Only promote to live after paper-trading
  confirms the edge is real at execution." For this fund there is no "live": promotion means admission to the
  paper book.

Also from the SKILL.md: select on fee-adjusted `net_edge = p_model - ask - fee(ask)`. The θ gate is 15% for
accounts under $2k and 20% above, with quarter-Kelly and a 1.5% per-contract cap, 5% per event and 20-25% total
open exposure. The claimed durable edge is a maker-side favorite-longshot fade (NO bids on $0.05-$0.20 brackets).

### 1c. Evidence-gated doctrine (prediction-market-live-ops), in substance

- **Prime directive:** every decision is evidence-gated, backtest → paper → live micro-probe → ratchet. Each stage
  has a **pre-declared kill condition** with correctly calibrated probability math, written before the data
  arrives. A miscalibrated threshold is corrected openly and re-declared, never silently moved in either direction.
  (For us: backtest → paper replay → forward paper; no live stage.)
- **Backtest hygiene:**
  - Print-replay EV of passive fills is an **upper bound**, never an estimate. Captured prints are adversely
    selected: a dust book measured +125%/$ on prints went 0-for-78 live.
  - Time-series joins use the last bar ending ≤ the decision instant.
  - Taker backtests need print-confirmed executability.
  - Every bucketed-PnL review includes a **top-N-share** column.
  - Early settlements are selection-biased toward losers.
  - Static tilts that flip sign between tape halves are regime bets: a scheme must beat baseline on both halves
    and on each day, with pre-registered rules.
  - Mirror/complement markets are the same bet; dedupe them before independence math.
- **Execution rails that carry over to paper:** truthful cancels (cancelled / already-gone / failed), post_only for
  maker strategies, cohorting of maker vs taker fills, a halt file checked before every order batch with
  cancel-all, an independent drawdown breaker with deposit-jump detection, per-order and per-market caps with
  anomaly ledger events, an equity-floor stand-down, and restarts only at activity boundaries.
- **Scaling:** a house-money ratchet (double only when realized profit at the current step covers the next step's
  incremental risk and round-count and EV-continuity gates pass); measure the capacity curve (EV/$ by per-print
  cap); fill quality at each new size gates the next.
- **Experiments:** cohort every fill at write time; change one variable at a time; run A/B in paper against a frozen
  baseline; keep append-only ledgers; reconcile to the venue's fills and settlements, never internal marks; write
  a decision record with reversal conditions for every ship, retire and kill.

---

## 2. kalshi-stack: paper exchange semantics (notes only, nothing vendored)

The paper exchange is Rust: `crates/market-mirror/src/{orderbook.rs, matching.rs, portfolio.rs, server.rs}` and
`src/bin/mirror_daemon.rs`. The repo also commits `backtest/__pycache__/*.pyc` (binary; ignore) and its own copy of
the live-ops skill at `.claude/skills/prediction-market-trading/`.

**Units.** The book holds prices in integer cents and sizes in centi-lots (contracts x100, exact for fractional
`count_fp`) (`orderbook.rs:76-83`). Orders are whole lots, cents 1..99 (`matching.rs:146-154`).

**Maker fills: only on new, deduplicated printed trades, with queue position.**
- On placement, `queue_ahead` = displayed same-side depth at the order's price (`orderbook.rs:351-365`). The same
  strategy+side replaces its older order (or only the same price for "ladder" strategies, `orderbook.rs:24-26,
  357-362`). A limit that crosses executes as a taker first, unless the book is crossed (`matching.rs:300-319`),
  and the rest rests (`matching.rs:321-351`).
- Prints are deduplicated by Kalshi `trade_id` (bounded set of 4096) and queued in `pending_prints`
  (`orderbook.rs:316-346`). Each new print triggers matching (`ws_client.rs:536-549`, `matching.rs:410-440`).
- Matching (`orderbook.rs:411-484`): orders are processed in placement-time order. Per print, `pool = count`
  (centi-lots). An order is eligible **at or through** its level: YES bid p if print yes_price ≤ p, NO bid p if
  100 - yes_price ≤ p. **taker_side is ignored here**, whereas the Python backtest requires the selling taker side
  (`backtest/firehose.py:9-12, 60-67`). Print volume first depletes `queue_ahead`; volume already charged at the
  same level by this print counts against later orders there (`level_consumed`). Only the excess fills, at the
  order's own limit price, clamped by the strategy's remaining position cap. A print's volume is spent at most once
  across all portfolios, and leftovers are discarded. Partial fills leave `remaining_qty`; fully filled orders are
  removed.
- **Cancels in the real book** shrink `queue_ahead` proportionally: `queue_ahead *= new_depth/old_depth` on
  snapshots (`orderbook.rs:143-190`) and negative deltas (`orderbook.rs:195-229`), clamped to the displayed depth.
- Resting orders expire after 930 s (the 15-minute round plus 30 s, `matching.rs:36-40, 481-501`). An order may
  auto-create an empty book at round open with `queue_ahead`=0 (`matching.rs:196-228`).
- Taker fills walk the opposite bids (`orderbook.rs:256-282`) and **deplete the virtual book**
  (`orderbook.rs:285-310`). They are refused on a crossed book (yes_bid + no_bid ≥ 100, `orderbook.rs:131-136`,
  `matching.rs:247-260`).
- Fees: taker `0.07·C·P·(1-P)` rounded **up to $0.0001**, a choice validated against 2,000 real fills (ceil-to-cent
  matched 0%; ceil-to-$0.0001 matched 94.2%) (`matching.rs:17-34`). **Maker fills are charged $0**
  (`matching.rs:460`), which is stale relative to the July 2026 schedule for maker-fee series.

**Marks: walking the printable book** (`portfolio.rs:210-284`). A YES position is valued by walking YES bids (NO
position: NO bids) best-first for its full size. Any shortfall beyond the displayed depth is valued at the lowest
level walked. A crossed book or an expired round marks at the last trade price for that side. No book or bids:
last trade; otherwise cost (zero unrealized). Realized PnL only appears at settlement or paired redemption.

**Settlement on Kalshi's official result** (`mirror_daemon.rs:120-150`). Every 10 s, positions' tickers are polled
via keyless `GET /markets/{ticker}`. When `status` ∈ {finalized, settled} and `result` ∈ {yes, no}, the position
settles at $1.00/0 with no fee (`matching.rs:547-565`, `portfolio.rs:174-208`). Fractional or scalar results are
not handled. Buying the opposite side nets immediately as a "paired spread capture" at $1.00
(`portfolio.rs:117-168`). Note that realized PnL excludes fees (entry_cost excludes the fee; cash includes it).

**HALT file convention.** Daemons must check `HALT_TRADING` (env `HALT_PATH`, default `config/HALT_TRADING`)
before every order batch and cancel-all when it appears; one `touch` stops everything (README "ops", and
`ops/circuit_breaker.py:10-11, 28`). Nothing in the Rust paper exchange itself reads the halt file: it is a
convention for the trading daemons.

**Drawdown breaker design** (`ops/circuit_breaker.py:1-84`, run by a scheduler every 30-60 s, separate from the
trading process):
- Reads the account balance. The real one is signed; ours would read the paper ledger.
- State {baseline, last_seen, tripped} is kept in `STATE_PATH`.
- A single-step balance jump above `DEPOSIT_JUMP_USD` (default 50) counts as a deposit and raises the baseline.
- When `baseline - balance ≥ MAX_LOSS_USD` (default 100) and the breaker has not tripped, it sets tripped, touches
  the HALT file and optionally posts a webhook alert.
- **It never un-trips itself.**
- Weaknesses: the baseline is set on the first run (a session baseline); it is balance-only, so open positions are
  not marked; and a withdrawal looks like a loss.

Other: the order freeze is only T-2 s, because the "T-30 s freeze" was falsified (`server.rs:64-78`). The
duplicate `"strategy-a"` match arm at `matching.rs:45-47` is unreachable (cosmetic bug).

---

## 3. PredictionMarketBench (PMB)

### 3a. Episode format (`src/oddpool_bench/data.py`, `types.py`)

`episodes/<id>/` contains:
- `metadata.json` {episode_id, event_slug, tickers[], start_ts, end_ts (ISO), initial_bankroll_cents (100000),
  fee_model_version "kalshi_oct_2025", execution_mode "maker_taker", observation_depth -1, has_trades_tape,
  description}.
- `orderbook.parquet` columns: ts (timestamp[ns, UTC]), sequence_id (int64, **not unique**), ticker, yes_bids,
  no_bids. Each bids column is a JSON string `[{"price_cents": int, "size": int}, ...]`, best first. The snapshots
  are full and event-driven (irregular). Three to five empty snapshots follow settlement.
- `trades.parquet` columns: ts, trade_id, ticker, side (always "yes"), taker_side ("yes"|"no"), price_cents, count.
  **`price_cents` is the YES price for both taker sides.** Against the prevailing book, taker=no prints equal the
  best YES bid 69-96% of the time (equal to 100 minus it ≈0-2.6%), and taker=yes prints equal 100 - best NO bid
  57-98% of the time (episode ranges; my check in `/tmp/kitwork/check_price_semantics.py`).
- `settlement.json` {ticker: {result: "YES"|"NO", settled_ts}}.

The simulator merges events sorted by (ts, books before trades, sequence) (`simulator.py:176`). The agent is called
on book updates at a cadence (default 5 s). Settlement cancels resting orders and pays out
(`simulator.py:416-426`).

### 3b. maker_queue model, exact pseudocode (`maker_queue.py`, `simulator.py`)

```
# State: queues[(ticker, side, price_c)] = LevelQueue{env_ahead:int, agent_orders: FIFO list, total_consumed}
#        orders_by_id[id] = RestingOrder{contract_side, price_c, remaining, env_ahead (informational only)}

on agent LIMIT order with tif in {GTC, POST_ONLY} (simulator._place_order, :231-273):
    result = execution.execute_order(order, book)        # taker part; POST_ONLY rejected if it would cross;
                                                         # taker fills walk asks but do NOT deplete the snapshot
    remaining = order.count - result.filled
    if not rejected and remaining > 0 and not would_cross(order, book):     # :259-268
        (side, p) = canonical_bid(order)                 # buy S@p -> S bid p ; sell S@p -> opposite bid (100-p)
        env = size of `side` bids at exactly p in the CURRENT snapshot, else 0       # maker_queue.py:171-182
        q = queues.get_or_create((ticker, side, p))
        if q.agent_orders is empty: q.env_ahead = env    # set ONLY when no agent order rests at the level (:188-189)
        order.env_ahead_info = env + sum(remaining of agent orders already at level)   # recorded, never used
        q.agent_orders.append(order) ; order.remaining = remaining               # FIFO behind own orders

on cancel(id) (:212-228):
    remove the order from its level FIFO and from orders_by_id      # q.env_ahead unchanged; queue object kept

on book snapshot (simulator :399-409 -> update_env_from_snapshot, :283-320):
    mode "trade_only" (DEFAULT, used in the paper's runs): do nothing
    mode "reconciled": for each queue of this ticker: q.env_ahead = min(q.env_ahead, displayed size at p)

on trade print (ticker, taker_side, price_cents, count) (simulator :308-325 -> process_trade, :230-271):
    passive_side  = NO if taker_side == YES else YES
    passive_price = 100 - price_cents                    # see BUG below
    q = queues.get((ticker, passive_side, passive_price)); if none: return []
    # consume_volume (:51-98):
    rem = count ; q.total_consumed += count
    d = min(q.env_ahead, rem) ; q.env_ahead -= d ; rem -= d
    while rem > 0 and q.agent_orders:
        o = q.agent_orders[0]
        f = min(o.remaining, rem)                         # partial fills allowed
        fill o for f @ q.price_cents with maker fee ceil(0.0175*f*P*(1-P)*100) cents (all markets)
        o.remaining -= f ; rem -= f
        if o.remaining == 0: pop o (it STAYS in orders_by_id: get_resting_orders still lists it)
    if q.agent_orders empty and q.env_ahead == 0: delete q
    leftover rem is discarded

on settlement(ticker): cancel all resting orders for the ticker, then settle the position at 100/0.
```

Properties and defects, which matter if we port the idea:
- **Exact-level only.** A print fills only the queue at exactly the mapped price. Prints *through* the level (a
  YES bid at 48 when the tape prints at 45) never fill it, which is pessimistic. kalshi-stack fills at-or-through.
- **Taker-side mapping bug for the shipped data.** Because `price_cents` is the YES price, a taker=YES print at
  yes price y correctly hits NO bids at 100-y. A taker=NO print at yes price y should hit **YES bids at y**, but
  PMB sends it to YES bids at **100-y**. So the YES bids actually being sold into are never filled, and YES bids
  resting at 100-y (usually far from the market) get filled by unrelated prints at far better than market prices.
  This can create phantom maker PnL. The paper says its Bollinger baseline "primarily uses maker GTC limit orders",
  so its +$66.68 should be treated as unverified. I did not run PMB to measure the effect.
- README claims "pro-rata fill allocation"; the code is FIFO.
- `env_ahead` never refreshes for later orders at an occupied level, and in trade_only mode it never shrinks on
  cancels in the real book (pessimistic). It also persists after the last agent order leaves while env_ahead > 0,
  so a new order resets it to the then-displayed size.
- Maker fee is charged on every market (the Oct-2025 model), whereas the current schedule charges it only on
  series with a maker multiplier.
- Taker fills don't deplete the snapshot, so repeated takers within one snapshot can re-take the same liquidity.
  Marks are at best bid with no walk, and fall back to **50¢** when a side is empty (`portfolio.py:288-299`).

**Recommended fund model.** Use kalshi-stack's at-or-through eligibility. Add the taker-side filter from
kalshi-stack `firehose.py`: a YES bid fills only on taker=no prints with yp ≤ p, and a NO bid only on taker=yes
prints with 1-yp ≤ p. Add proportional queue_ahead decay on depth drops, single-spend print volume, fills at the
limit price, a maker fee only where `fee[2]==1`, and walked marks. Treat the result as an upper bound (doctrine 1c).

### 3c. Converted episodes (`episodes/pmb/`, 2.2 MB total)

Converter: `scripts/dev/convert_pmb.py`. Details are in `episodes/pmb/README.md`. Sanity check (stdlib reader
`/tmp/kitwork/check_episodes.py`): all four episodes pass. Steps are contiguous at 60 s, every ladder is sorted
best-first with prices in (0,1) and ≤ 5 levels, there are 0 crossed book rows, every trade lies in its step
window, and every market has a settlement.

| Episode | Steps | Markets | Trades | Book rows | Empty sides | YES markets |
|---|---|---|---|---|---|---|
| KXBTCD-26JAN2017 | 1276 | 23 | 6,276 | 29,348 | 10,931 | 4 (T85249.99, T88249.99, T88749.99, T89249.99) |
| KXHIGHNY-26JAN20 | 1695 | 6 | 8,019 | 10,170 | 6,569 | B26.5 |
| KXNCAAF-26 | 215 | 2 | 165,487 | 428 | 8 | IND |
| KXNFLGAME-26JAN11BUFJAC | 4046 | 2 | 110,793 | 8,090 | 6 | BUF |

### 3d. Published baselines (arXiv 2602.00133, https://arxiv.org/html/2602.00133v1; not in the repo README)

Settings: $1,000 per episode, 300 s agent cadence, maker queue mode `trade_only`; the LLM was gpt-4.1-nano at
temperature 0.

| Agent | BTCD | HIGHNY | NCAAF | NFL | Total |
|---|---|---|---|---|---|
| LLM (gpt-4.1-nano) | -64.79 (-6.48%, DD 36.0%) | +7.49 | -34.07 | -19.25 | **-110.62 (-2.77%)**, 2,077 contracts |
| Bollinger Bands (mean reversion, mostly maker GTC) | +64.10 (+6.41%) | +0.87 | 0.00 | +1.71 | **+66.68 (+1.67%)**, 714 contracts, max DD 3.18% |
| RandomAgent | -2.89 | -0.75 | +0.62 | -2.11 | -5.13 (-0.13%) |

See the maker-mapping caveat in 3b before using the Bollinger number as a target.

---

## 4. openevolve (Apache-2.0; notes only)

- **Markers:** `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END`, as comment lines (indent matches the code). If a
  file has none, `api.py:247-251` wraps the whole code. With `enforce_evolve_blocks: true` (default **false**,
  `config.py:494-495`), edits outside the blocks are reverted, and an iteration whose edits were all outside is
  rejected (`process_parallel.py:518-532`). Diffs use the pattern
  `<<<<<<< SEARCH\n(.*?)=======\n(.*?)>>>>>>> REPLACE` (`config.py:496`). Defaults: `diff_based_evolution: true`,
  `full_rewrite_probability: 0.0`, `max_code_length: 10000`.
- **Evaluator contract:** the evaluator file defines `evaluate(program_path)` returning a `dict[str, float]` or an
  `EvaluationResult(metrics: dict[str, float], artifacts: dict[str, str|bytes])` (`evaluation_result.py:11-37`,
  `evaluator.py:571-590`). Include **`combined_score`**: it is the fitness used for selection, migration, cascade
  thresholds and early stopping (`early_stopping_metric: "combined_score"`, `config.py:501`). Without it, fitness is
  the mean of numeric metrics excluding MAP-Elites feature dimensions (`utils/metrics_utils.py:87-102`). Custom
  feature dimensions must be raw continuous metric values, not bin indices. A boolean `combined_score` is treated as
  non-numeric and NaN ranks as -inf. Failures return `{"error": 0.0}`; timeouts return
  `{"error": 0.0, "timeout": True}`.
- **Cascade** (on by default, when the file defines `evaluate_stage1` plus a stage 2 or 3): thresholds
  `[0.5, 0.75, 0.9]`; stage 1 must pass `combined_score` (or the mean) ≥ 0.5 to continue (`evaluator.py:1016+`).
  Evaluator `timeout: 300` s, `max_retries: 3`, `parallel_evaluations: 1`.
- **Islands and database defaults** (`config.py:343-377`): `population_size 1000`, `archive_size 100`,
  `num_islands 5`, `elite_selection_ratio 0.1`, `exploration_ratio 0.2`, `exploitation_ratio 0.7`,
  `feature_dimensions ["complexity","diversity"]`, `feature_bins 10`, `diversity_reference_size 20`,
  `migration_interval 50` (generations), `migration_rate 0.1`, `random_seed 42`, `max_iterations 10000`.
- **Migration** (`database.py:2154-2240`): it triggers when max(island_generations) - last_migration ≥ 50. Each
  island's top max(1, ⌊0.1·n⌋) non-migrant programs by fitness are copied to both ring neighbours, (i+1) and (i-1)
  mod k. Migrant copies are never re-migrated.

## 5. TradingAgents (Apache-2.0; notes only)

**HEAD (v1.0.1) is a TypeScript rewrite with no bull/bear debate.** Its replacement is the `thesis-review` skill
(`specs/skills/thesis-review/SKILL.md`): assign one specialist as devil's advocate to build the strongest case
against the view from the same evidence ids; run a pre-mortem ("a year later the position lost a third; what most
likely happened?"); check variant perception (where the view differs from consensus and why that isn't priced);
and close with the thesis-breaking risks, their likelihood, early signals, and points conceded, answered or
unsettled.

The classic debate was read from tag v0.7.1 (`c4544913`), the last Python release:
- **Bull researcher** (`agents/researchers/bull_researcher.py`): an advocate. It builds an evidence-based case for
  growth, advantages and positive indicators. It must rebut the bear's last argument point by point with data,
  conversationally rather than as a list. Inputs: the analyst reports, the debate history and the last bear
  argument.
- **Bear researcher:** the mirror image, covering risks, weaknesses and negative indicators, and exposing
  over-optimistic assumptions in the bull's last argument.
- Rounds: `max_debate_rounds=1` gives 2 turns (bull, then bear) before the judge (`graph/conditional_logic.py:7-27`).
- **Research Manager (judge):** a 5-point rating (Buy / Overweight / Hold / Underweight / Sell). The key rule:
  "conflict alone is not a reason to Hold"; commit to the stronger case, sized by how decisively it wins. Hold is
  only for balanced or thin evidence, and speaking order must not matter. Output: Recommendation, then Rationale
  (which arguments decided it), then Strategic Actions.
- **Risk team:** Aggressive (champion upside), Conservative (protect capital, find overlooked downside) and Neutral
  (challenge both). Each rebuts the other two's last responses. `max_risk_discuss_rounds=1` gives 3 turns.
- **Portfolio Manager (final judge):** the same 5-point scale and the same anti-default-Hold rule. Every conclusion
  is grounded in specific analyst evidence. Output: Rating, then Executive Summary, then Investment Thesis
  (including what would change it).

**One-agent memo template for us** (bull and bear ≤300 words each):
1. *Bull* (≤300 words): the strongest evidence-based case that YES (or our side) is underpriced at the current ask
   after fees, with cited data ids.
2. *Bear* (≤300 words): the strongest case against it. Rebut the bull's points one by one, run a pre-mortem ("this
   settled against us; why?"), state where we differ from the market price and why that isn't priced, and name the
   settlement-rule risks.
3. *Judge*: pick the stronger side. Conflict alone is not a reason to pass, but thin or balanced evidence means
   pass. Output side, size bucket and the evidence that decided it, plus what would reverse it.

## 6. RD-Agent(Q) (MIT; notes only)

- **Loop** (`rdagent/app/qlib_rd_loop/quant.py:30-128`, `components/workflow/rd_loop.py`):
  `direct_exp_gen` (propose a hypothesis, then convert it to an experiment with sub-tasks) → `coding` (factor or
  model coder writes code) → `running` (factor or model runner, i.e. a Qlib backtest; an empty factor raises
  `FactorEmptyError`, which skips the loop) → `feedback` (an LLM summarizer compares the result with SOTA and
  returns `HypothesisFeedback{observations, hypothesis_evaluation, new_hypothesis, reason, decision}`; an exception
  gives decision=False) → `record` (append (exp, feedback) to the trace DAG).
- Factors that beat SOTA join the SOTA library, and new factors are backtested combined with it
  (`scenarios/qlib/prompts.yaml:165-179`). Model hypotheses are restricted to PyTorch architecture changes. After
  repeated failures to beat SOTA, the prompt says to switch direction and go back to simple ideas.
- **Direction choice: a bandit** (`scenarios/qlib/proposal/bandit.py`, `quant_proposal.py:50-60`; default
  `action_selection="bandit"`, `conf.py:151`; alternatives "llm" and "random"). There are two arms, `factor` and
  `model`, run as **linear Thompson sampling**. The context x is the 8-vector of the last experiment's metrics
  [IC, ICIR, RankIC, RankICIR, ARR, IR, -MDD, "sharpe"=ARR/-MDD]. Reward = weights · x with weights
  (0.1, 0.1, 0.05, 0.05, 0.25, 0.15, 0.1, 0.2). The prior variance is 10 and the noise variance 0.5. Each loop
  credits the previous arm with that reward, then samples w ~ N(mean_arm, precision_arm⁻¹) per arm and picks the
  argmax of w·x. The first iteration is always `factor`.
- Caveats:
  - The context and the reward are the same experiment's outcome, so there is no pre-decision context.
  - `update()` mutates the precision in place before computing `P @ mean`, so the posterior mean update uses the
    new precision (`bandit.py:84-88`). This is a subtle bug.
  - "sharpe" is actually a Calmar-like ratio.

---

## 7. Kalshi public REST shapes and fees (verified on the web 2026-12-01)

URLs opened:
- https://kalshi.com/docs/kalshi-fee-schedule.pdf?
- https://docs.kalshi.com/api-reference/market/get-market-orderbook
- https://docs.kalshi.com/api-reference/market/get-trades
- https://docs.kalshi.com/api-reference/events/get-events
- https://docs.kalshi.com/api-reference/market/get-series-list
- https://docs.kalshi.com/getting_started/rate_limits

Docs production server: `https://external-api.kalshi.com/trade-api/v2`.

**Fees** (PDF: "Last updated and effective: July 7, 2026", which **matches the owner**):
- Trading (taker): `fees = round up(M x 0.07 x C x P x (1-P))`.
- Maker: `fees = round up(M x 0.0175 x C x P x (1-P))`, charged only when a resting order executes. **Maker M
  defaults to 0** ("default is 0 unless otherwise indicated"). Series are listed in a "Series / Maker Multipler /
  Taker Multiplier" table: KXNFLGAME 1/1, KXNCAAF ("NCAAF Championship") 1/1, KXMVE combos maker 2 / taker 1, and a
  zero-fee list (KXBTCY, KXETHY, ...). KXBTCD and KXHIGHNY are not listed (taker 1, maker 0).
- Rounding: "round up = rounds up such that the fee + positionCost is rounded to a centicent", i.e. to $0.0001. Yet
  the PDF's own table shows $0.50: $0.02 for 1 contract and $1.75 for 100, which is cent rounding.
  **The document is internally inconsistent.** kalshi-stack's 2,000-fill forensic check supports centicent
  rounding. `engine/fees.py` rounds to the cent, which is conservative on small lots (1 contract at $0.50: $0.02 vs
  $0.0175).
- Worked example (100 @ $0.50, M=1): taker **$1.75** (in the PDF table). Maker = $0.4375 before rounding, so
  **$0.44** with cent rounding or **$0.4375** with centicent rounding. The $0.44 figure is not stated in the PDF.

**GET /markets/{ticker}/orderbook**
- `security: []`, so public, although a 401 response is listed. Query `depth` is an int 0-100, default 0, where
  0 means all levels.
- Response: `{"orderbook_fp": {"yes_dollars": [[price, count], ...], "no_dollars": [[price, count], ...]}}`. Each
  level is a 2-item array of **strings**, e.g. `["0.1500", "100.00"]` (price in dollars, fixed-point count). Both
  are resting bids. The docs don't state the sort order; kalshi-stack and the vendored skill treat them as bids, so
  sort them ourselves.
- **Confirmed: `orderbook_fp` / `yes_dollars` / `no_dollars`.**

**GET /markets/trades**
- Public. Query: `limit` (0-1000, default 100), `cursor`, `ticker`, `min_ts`, `max_ts` (unix s), `is_block_trade`.
- Response `{trades: [...], cursor}`. Each trade has `trade_id`, `ticker`, `count_fp` (string), `yes_price_dollars`
  (string), `no_price_dollars` (string), `taker_side` (yes|no, **deprecated, optional**), `taker_outcome_side`
  (yes|no, required), `taker_book_side` (bid|ask, required; bid = yes), `created_time` (date-time) and
  `is_block_trade` (bool).
- The owner's list is confirmed, plus the new required fields `taker_outcome_side`, `taker_book_side` and
  `is_block_trade`. Read `taker_outcome_side` and fall back to `taker_side`.

**GET /events**
- Public. Query: `limit` (1-200, default 200), `cursor`, `with_nested_markets` (default false; **markets settled
  before the historical cutoff are omitted**), `with_milestones`, `status` (unopened|open|closed|settled),
  `series_ticker`, `tickers` (comma-separated), `min_close_ts`, `min_updated_ts`.
- EventData: `event_ticker`, `series_ticker`, `title`, `sub_title`, `collateral_return_type` (MECNET | DIRECNET | ""),
  **`mutually_exclusive`** (bool; true only for MECNET), `settlement_sources`, `strike_date`, `strike_period`,
  `markets`, `category` (deprecated), `product_metadata`, `last_updated_ts`, **`fee_type_override`**,
  **`fee_multiplier_override`** and `exchange_index`.
- `engine/adapters/kalshi.py` ignores the event-level fee overrides today.

**GET /series**
- Public. Query: `category`, `tags`, `include_product_metadata`, `include_volume`, `min_updated_ts`.
- Response `{series: [...]}`. Series fields: `ticker`, `frequency`, `title`, `category`, `categories`, `tags`,
  `settlement_sources`, `contract_url`, `contract_terms_url`, `fee_type`, `fee_multiplier` (double),
  `additional_prohibitions`, `volume_fp`, `last_updated_ts`, `exchange_index`.
- **`fee_type` enum: `quadratic`, `quadratic_with_maker_fees`, `quadratic_with_combo_maker_fees`, `flat`.**
- The engine's `"maker" in fee_type` test also flags `quadratic_with_combo_maker_fees`, and `flat` is not modeled.

**Rate limits**
- Token buckets per second. Predictions Basic: Read 200 / Write 100; Advanced 300/300; Expert 600/600; Premier
  1,200; Paragon 2,400; Prime 4,800; Prestige 12,000 / 9,600.
- Most requests cost 10 tokens, so Basic reads are about 20 req/s. Basic and Advanced read buckets can burst to 3x.
- 429 returns `{"error": "too many requests"}` with no Retry-After header and no penalty; use exponential backoff.
- **The docs give no limit for unauthenticated reads**: the page only covers "every authenticated request". Pace
  public polling at well under 20 req/s.

**Historical markets:** the Kalshi connector returned 404 for the settled January-2026 market tickers while still
serving their events. The docs mention a "historical cutoff" and `/historical/*` endpoints
(e.g. https://docs.kalshi.com/api-reference/historical/get-historical-trades, seen in search results and not
opened). The fund's resolver should expect old settled markets to move there.
