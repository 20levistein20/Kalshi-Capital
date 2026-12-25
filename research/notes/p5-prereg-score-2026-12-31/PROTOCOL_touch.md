# PROTOCOL_touch: pre-registered scoring of the P5 touch families and the touch-vs-terminal package

Desk P5 (Path and barrier). Paper money only. Written 2026-12-25 ~21:05Z, BEFORE `score_touch.py` existed and before any touch outcome other than the already-known KXWTIHIT 73V81 (yes_payout 0) was seen. Every number below is fixed. `score_touch.py` implements exactly this text; if the code and this file disagree, the file wins and the code is a bug. Any change after today is an entry in section 12 (Amendments) with its date; an amendment made after any 12-31 / 01-01 outcome exists is void for that scoring.

## 0. Scope

Scored here: touch and first-passage markets of two shapes, and one package.
- **WHEN** (single barrier, up-touch): series `KXWHENWTIHIT`, `KXWHENGOLDHIT`, `KXWHENSILVERHIT`, `KXWHENBRENTHIT` (if listed). YES = a one-minute close at or above B before the deadline.
- **RACE** (A before B): `KXWTIHIT`, `KXGOLDHIT`, `KXSILVERHIT`, `KXBRENTHIT` (if listed). Id `K:<SERIES>-<expiry>-<A>V<B>-YES`; YES = the FIRST number (A) is hit first (title: "[$3,500 first]").
- **PACKAGE**: YES of a WHEN rung (barrier B, close C_w) plus NO of a terminal-ladder rung of the same underlying with strike floor == B and close C_t, where `C_w - 24 h <= C_t <= C_w` ("same barrier and close"). Terminal series searched: WTI `KXWTIDIRY, KXWTIW, KXWTI`; GOLD `KXGOLDDIRY, KXGOLDW, KXGOLDD, KXGOLDMON`; SILVER `KXSILVERW, KXSILVERD, KXSILVERMON`; BRENT `KXBRENTW, KXBRENTD, KXBRENTMON`. A WHEN rung whose deadline is more than 24 h after the terminal close (Feb, Mar, Apr rungs against the 12-31 ladder) is NOT a package; it is listed as "excluded" and never scored.
- Not scored here: running max/min families (KXWTIMAX/MIN, HIGHM/LOWM, ...): another desk helper.

Perp map: WTI `KXWTIFUTURE`, GOLD `KXGOLDPERP`, SILVER `KXSILVERPERP`, BRENT `KXBRENTFUTURE`. Level S = frame perp `ref / cs`.

## 1. Data and no look-ahead

Frames: `engine.panel.frames`. A frame is used only if `ok` is true. Every model input at a row's frame time t is stamped <= t: the frame's own perp `ref`, hourly candles with period-END stamp <= t, 30-min bars whose end (start + 1800 s) <= t, other frames with ts <= t. Outcomes (`panel.outcomes`) and settlement prints (`panel.prints`) are read only to score and to classify an event as settled; they never enter a model value, a flag or a horizon choice (the one use of an outcome time is the anchor class in section 2).

## 2. Horizons and frame choice

- Horizons h in {48 h, 24 h, 6 h, 1 h} before the anchor. Anchor = the market's scheduled `close`. For the PACKAGE the anchor is the TERMINAL rung's close C_t (the earlier of the two; the terminal ladder is shut at the touch rung's own T-6h and T-1h), and the touch leg is read in the same frame.
- Target time = anchor - h. The frame used is the latest `ok` frame with ts <= target that carries a row for the market. **Skip the (market, horizon) if target - frame.ts > 90 min** (or no such frame exists). No interpolation, no later frame.
- **Anchor class.** If the event settled more than 7 days before its scheduled close (outcome settle ts < close - 7 d; the race that is decided by a barrier print a year before its nominal expiry), it is `early`: the anchor is the outcome's settle ts (engine detection time, a 0-60 min lag after the venue's close_time) and every row of it goes to the **early stratum**, never the headline (the horizon is then conditional on the hit time). Everything else is `close` class. Events with scheduled close more than 7 days after the last frame and no outcome are `future` (dry-run counts only).
  Consequence, stated now: KXGOLDHIT, KXSILVERHIT and KXWTIHIT carry `close` 2027-12-31 04:59Z in the frames. They have no pre-close horizon on 12-31-2026 and can only reach the scorer through a barrier print (early stratum).

## 3. Model value (one number per row, no tuning)

- **Vol.** sigma = annualised realised vol of the perp's hourly candle closes (`data/cache/perp_candles.json`, price/cs, stamp = period END) with stamp in (t - 14 d, t]; frozen candles (o = h = l = c = previous close, i.e. perp closed) are dropped; after the last cached candle, 30-min bars from `data/meta/perp_bars.json` that END on the hour with `open == 1` and not frozen are appended (end <= t). sigma = sqrt( sum r_i^2 / sum dt_i * 365 d ) over consecutive kept points (a return across a closed period counts once, over its true elapsed span: calendar-time annualisation, as `wlib.py` and `realized_vol_bars(gap='time')`). Needs >= 100 kept points else no model value. The trading-hours-only variant (returns across gaps excluded) is also stored as a diagnostic and never used. No shrinkage toward a prior, no floor.
- **Bracket.** The model is evaluated at 0.75 sigma, 1.00 sigma, 1.25 sigma. Centre value P_c is at 1.00 sigma; P_lo and P_hi are the minimum and maximum of the three values for P(YES).
- **WHEN**, S < B: `B_eff = B exp(0.5826 sigma sqrt(60 s / 365 d))` (one-minute monitoring shift, `p5_when_touch.py`), T = (close - t)/365 d, s = sigma sqrt(T), b = ln(B_eff/S), h = s^2/2: `P = N((h-b)/s) (S/B_eff) + N(-(b+h)/s)` (martingale reflection, identical to `WhenTouch.p_touch`). Barrier B is the 2nd segment of the id split on `:` and `-` (`K`, series, **barrier**, window, deadline) and must equal the same segment of the event ticker, else no value. S >= B or T <= 0 gives no model value ("beyond").
- **RACE**: the price-martingale ruin with a deadline (`TouchRaceM1.race`, drift nu = -1/2 up, +1/2 mirrored) with both barriers shifted outward by the same one-minute factor (U exp(+c), L exp(-c), c = 0.5826 sigma sqrt(60 s / 365 d)). S outside (L, U) gives no model value. P(YES) = P(A first).
- Documented simplification: calendar-time T and calendar-time sigma; the venue's trading-hours clauses are not modelled.

## 4. Market price

`yb`, `ya` are the YES bid and ask in the frame row (a missing key is no order). Two-sided (both present): price = mid = (yb + ya)/2. Only an ask: price = ya (upper bound of P(YES)); only a bid: price = yb (lower bound). Neither: the row has no price and is dropped. Each row carries `sided` in {two, ask_only, bid_only}; all three sit in the headline; the two-sided subset is also reported and must agree in sign for the decision rule (section 9).

## 5. Flags and strata

Every row is assigned to exactly one stratum; **only `headline` rows enter the headline numbers and the decision rule.**
1. **already-seen** (`seen`): since the contract's `open` stamp and up to t, the perp's own hourly candle `high` (for a down barrier `low`) crossed the barrier: WHEN `high >= B`; RACE `high >= max(A,B)` or `low <= min(A,B)`. A candle counts if its end stamp is > `open` and <= t. After the last cached candle the 30-min bar refs and the refs of the recorded frames (ts <= t) are used instead (they can miss wicks; `seen_src` says which). Reason for the flag: the venue feed (Pyth) is not the perp (the one settled race had it at least $0.87 below), so a row where the perp has crossed is not a test of a model that uses the perp as the touch process.
2. **stale_ref**: perp `open == 1` and frame ts - `ref_ts` > 3600 s (a frozen index against a live market; silver today). Rows from frames with no `ref_ts` (before 2026-12-25 01:58Z) are `ref_age_unknown` and are NOT excluded.
3. **early**: anchor class `early` (section 2).
4. **no_model**: model undefined (beyond a barrier, no vol, parse failure).
5. **headline**: none of the above.
Precedence for reporting: early, then seen, then stale_ref, then no_model, then headline. seen / stale_ref / early rows are reported in their own tables, with the same metrics, and are never summed into the headline. `perp_closed` (perp `open == 0`) is a flag, not an exclusion; its count is shown.

## 6. Independence unit

One **cluster** = one event ticker (WHEN: `K:KXWHEN<X>HIT-<barrier>-<open window>`, which holds the Jan/Feb/Mar/Apr deadlines; RACE: the race's event). Nested barriers and nested deadlines of one underlying path count once. Package cluster = underlying + touch event. No pooling across underlyings is claimed to be independent either (gold and silver move together); clusters are counted, and the report also names them.
Cluster score: average the rows of the cluster within a horizon, then average over the horizons that have rows. Per-cluster Brier difference d_c = mean over horizons of [mean_rows (P_c - y)^2 - mean_rows (price - y)^2]; the model "beats the market on the event" iff d_c < 0.

## 7. Metrics (per horizon, and pooled across horizons by the cluster rule)

1. Brier of the model (P_c) and of the market price against y (yes payout 0/1), mean of d_c, **cluster bootstrap 95% CI** (resample clusters with replacement, 10,000 draws, seed 20261231, percentile). With fewer than 2 clusters the CI is "n/a".
2. Bias = mean(P_c - y) for the model and mean(price - y) for the market, cluster-weighted the same way; and the model-minus-market gap mean(P_c - price) (needs no outcome).
3. **Clearing rows** (taker buys, one contract, ask in [0.03, 0.97]): fee per contract = ceil_to_cent(0.07 * 100 * p (1-p)) / 100 (7% x p x (1-p), 100-lot average, the engine rule `ceil(0.07 C p (1-p))`), cost = ask + fee. YES edge = P_lo - (ya + fee(ya)); NO edge = (1 - P_hi) - (na + fee(na)) where na = 1 - yb (only if a bid exists). A row **clears** if the edge is >= 0.06. For each clearing row: side, ask paid, fee, cost, realised net = payout - cost (payout YES = y, NO = 1 - y). Reported: count, rows per cluster, mean net per contract (cluster-weighted), total net, the cluster-bootstrap CI. Counts at the 4c and 8c hurdles are also shown. Centre-vol clearing (P_c in place of P_lo/P_hi) is shown as information only.
4. Per-cluster table (event, horizons present, outcome, mean model, mean price, d_c).

## 8. Package metrics

At each horizon (anchor = terminal close) and for each pair found: gross cost at the asks = ya(WHEN) + na(terminal) where na = 1 - yb(terminal) (needs a terminal bid); fees = fee100(ya) + fee100(na), and the exact 1-lot fee as a second column; net cost = gross + fees; payout at settlement = y_WHEN + (1 - y_terminal); net = payout - net cost. Counts: packages with a computable cost; packages with BOTH legs two-sided (bid and ask on WHEN and on the terminal rung); packages with gross cost < 1; packages with net cost < 1. Cluster = underlying + touch event.

## 9. Decision rules (fixed in advance)

**Touch bot.** Seat a touch bot only if, on **at least 6 independent events** (clusters with >= 1 headline row and an outcome; headline stratum only), the model beats the market price on Brier (d_c < 0 on >= 6 clusters, and the pooled mean d_c < 0 on the two-sided subset too), AND the clearing rows (headline, section 7.3) exist and are net positive (cluster-weighted mean realised net > 0). Fewer than 6 clusters = `INSUFFICIENT` (not a negative result). Early-stratum and flagged rows cannot supply events. A pass only licenses a bot for review, not a size.

**Package lock.** The package is a lock only if both hold, per underlying: (i) the source basis (settlement print minus the perp's hourly candle close nearest the print time, section 10) is measured on **>= 5 prior settles** (print time < the package's terminal close); (ii) the worst basis never flips the package payout. (ii) is operationalised, in advance, as follows. The package pays [touch] + [terminal NO]; it pays 0 only in a state where the terminal print is above B while the touch source never printed B. If the venue print can sit above the touch source by g+ = max(print - perp) (and the touch source can sit below the perp by an unmeasured amount), such a state exists whenever g+ > 0: **the package is a lock only if the measured g+ over those settles is <= 0**, and even then only "lock-eligible", because the touch feed (Pyth) basis is not in the repo. If g+ > 0 the verdict is `NOT A LOCK`, and the scorer prints g+ in dollars and bp, the width of the flip band (perp running max within g+ below B), and the Monte Carlo flip probability from section 10. A realised package payout of >= 1 on 12-31 is not evidence of a lock (it is one draw of a state where the flip did not occur). The package is never scored as an edge on a single settle.

## 10. Feed-gap measurement (used by the lock rule and the validation)

For every event in `panel.prints` of a series mapped to a perp (WTI: `KXWTI, KXWTIW, KXWTIDIRY`; GOLD: `KXGOLDD, KXGOLDW, KXGOLDDIRY, KXGOLDMON`; SILVER: `KXSILVERD, KXSILVERW, KXSILVERMON`; BRENT: `KXBRENTD, KXBRENTW, KXBRENTMON`): observation time = the print's `close`; gap = print - (candle close / cs of the hourly candle whose END stamp is nearest that time), in dollars and in bp of the perp. Pairs are dropped when the nearest candle is frozen or more than 35 min away. The nearest-candle method has up to +-30 min of timing error (about $0.1-0.2 of WTI noise); a second column interpolates the two neighbouring candle closes linearly to the observation time (diagnostic only; the registered figures are nearest-candle).

## 11. Outputs and what is silent

`--dry-run`: no outcomes read; prints and writes `dryrun_touch.md/json`. `--score`: reads outcomes, scores the settled events only, silently skips unsettled, writes `results_touch.json` and `results_touch.md` (headline, flagged strata, early stratum, package table, decision lines). It prints this file's SHA-256 inside the results so a changed protocol is visible. An unsettled event is not an error and is not a result.

## 12. Amendments

- 2026-12-25 ~22:00Z (before any outcome of the scored families exists; the validation runs were made on today's frames only): clarifications that change no registered number. (i) `score_touch.py` carries a module hook `ANCHOR_HOOK` used only by `selftest_touch.py` (synthetic outcomes, scratch output) to exercise the headline / clearing / package paths; it is `None` in `--dry-run` and `--score`. (ii) `--dry-run` also prints a latest-frame preview (horizon 0) that is never scored. (iii) Validation (b) tests the shifted formula against an exact one-minute-step Monte Carlo; the registered model is unchanged. (iv) The package lock rule reads the basis from the nightly / weekly ladder prints of the same underlying, because no `KXWTIDIRY` / `KXGOLDDIRY` print exists before the first 12-31 settle. (v) Gross and net package costs and the 6c hurdle comparison are rounded to 1e-6 / compared with a 1e-9 tolerance, so that a cost of exactly 1.00 (e.g. 0.07 + 0.93) is not counted as below 1 by floating-point error; this removed 3 false "gross < 1" frames in the dry-run (11 -> 8).
