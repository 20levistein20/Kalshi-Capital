# PROTOCOL_extrema — pre-registered scoring of the P5 running-max/min model on the 2026-12-31 / 2027-01-01 closes

Desk P5, written 2026-12-25 (before any outcome of these families exists; the panel holds none, see REPORT_extrema.md §2).
Paper only. Nothing here touches `data/`, engine, fund, config, scripts, tests or strategies. The scorer is
`score_extrema.py` in this folder; every number below is also a constant in that file (`PROTOCOL` dict), and the scorer
prints the sha256 of this file with its results so a later edit is visible.

**Freeze rule.** After the first `--score` run that can see any outcome of these families, nothing in this file or in the
model/metric code of the scorer changes. A change after that point is a new protocol with a new name and the old
result stays published. Bug fixes that change a number must be listed in an `ERRATA` section appended below, with the
before/after, never silently.

## 0. One deviation from the brief, fixed before any outcome

The brief said "window start for monthly series = the first instant of the contract month". The venue's own rule text
says otherwise. For every HIGHM/LOWM series (WTI, Brent, gold, silver, copper, natural gas, platinum, palladium) the rule
reads "after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027" (`data/meta/rules.json`; the market `open`
field is 2026-12-09T22:20:00Z, equal to the rule text to the second). The AAA monthly series read "from December 1, 2026
through December 31, 2026". So the window start is **parsed from each market's rule text** (section 2), never taken from
the contract month. This is also the answer to bug B1 in the notes: the strategy's `month_start_day` returns Jan 1 /
Dec 1, both wrong for these contracts (the right start is Dec 9 22:20Z).

## 1. Unit of analysis

- A **row** is one rung (market id) in one sampled frame. An **event** is the frame field `event` (for example
  `K:KXWTIHIGHM-31DEC26`); all rungs of one event close together and share one price path, so **one event = one
  cluster**, nested strikes count once. Metrics are pooled over rows; every confidence interval resamples events.
- Two events on the same underlying (HIGHM and LOWM of WTI) are **separate events** for the decision rule (as the brief
  fixed) but the report also prints the number of distinct underlyings, because they share a path.
- An event is **scored only when every rung that appears in any of its sampled horizon frames has a venue outcome**
  in `panel.outcomes` stamped (settle time) at or before the scoring time. Rungs that settle YES early (a touched barrier)
  therefore never make a half-settled event count, and a rung that was never framed (or never gets a result) cannot
  block an event it was not sampled in. Unsettled events are skipped silently (the scorer prints one line with the
  counts). `panel.outcomes` values are `[yes_payout, settle_ts]`; a value outside {0, 1} drops the event and is counted.

## 2. Window start and the extreme so far (no look-ahead)

For each market, `ws` (window start, unix s) is the first of:
1. rule text `after H:MM AM/PM ET on Mon D, YYYY` (America/New_York);
2. rule text `from Month D, YYYY` (00:00 ET);
3. rule text containing `Issuance` -> the market's `open` field (issuance time);
4. if `rules.json` has no text for the id -> the market's `open` field, flagged `ws_src=open`.
If none exists the row is `window_unseeded` (reason `no_window_start`).

At frame time `t` (the frame's own `ts`; nothing stamped after `t` is read):
- **Candle seed.** Hourly candles of the matching perp (`data/cache/perp_candles.json`, ts = period END, values / `cs`
  of the frame's perp row). Candle `[end-3600, end]` counts iff `end-3600 >= ws` (fully inside the window; a candle that
  straddles `ws` is excluded, so up to 59 minutes at the start are not covered, a known and declared gap) and `end <= t`.
  `hi` = max of the candle highs, `lo` = min of the candle lows.
- **Tail.** The cache is refreshed once a day, so the candles stop before `t`. From the end of the last candle used up to
  `t`, the extreme also takes every 2-minute `ref` tick of the perp tape (`meta/perp_tape.json` and
  `meta/perp_tape_archive/*`) stamped in `(last candle end, t]` and every frame `ref` in the same interval. If the largest
  gap between consecutive points of {last candle end, tape ticks, frame refs, t} exceeds 3 h the tail is incomplete and the
  row is `window_unseeded` (reason `tail_gap`). The tail is a different series from the candles (index ticks vs candle
  highs/lows); both are the perp's own record, neither is the venue's Pyth/ICE/EIA print.
- **Reach.** The row is `window_unseeded` (reason `candles_start`) if the first candle's period start is later than
  `ceil_to_hour(ws)`, i.e. the data do not reach the window start; also if the perp has no candles, or no candle lies in
  the window (reason `no_candle`).
- **Touched.** If the extreme so far has crossed the barrier (`hi >= B` for an "above" rung, `lo <= B` for "below") the
  row is `touched`: the model value is 1.0 (the barrier is already decided on the perp record). Touched rows are **not
  in the headline** and are reported on their own (section 5), because they measure the perp-vs-venue basis, not the
  model: the one settled race in the ledger (KXWTIHIT 73V81) was not hit at the venue though the perp's hourly candles had
  printed the level four days earlier.
- **Unseeded rows** get a forward-only value (extreme ignored, `touched` never set) and live in a secondary table only.

## 3. Model, volatility, market price

**Model (continuous monitoring, martingale price, no drift):** with `S` the perp level, `B` the barrier, `T` the
time to the event `close` in years of 365 days, `s = vol*sqrt(T)`, `b = ln(B/S)`:
`P(hit above) = N((-b - s^2/2)/s) + (S/B) N((-b + s^2/2)/s)`, and the mirror image for below. This is the strategy's
`reflect` with `shift = 0`. **No discrete-monitoring shift** for the 1-minute-close families (it is below 0.03 of a
percent of the barrier). For the families settled on one daily print (`KXWTIMAX/MIN`, `KXNGASMAX/MIN`) the barrier is
shifted by `exp(+-0.5826*vol*sqrt(1/365))` (daily observation) as in the strategy.
- `S` = frame perp `ref / cs` (the index the strategy uses). No fall-back to mid.
- **Vol.** Hourly candles of the same perp, period end in `(t-14d, t]`. A candle with `o == h == l == c ==` the previous
  candle's close is frozen (no trading) and dropped. Vol = `sqrt(sum r^2 / sum dt * 365*86400)`, `r` the log return and
  `dt` the elapsed seconds between consecutive kept closes (calendar-time annualisation, so a closed weekend counts as
  elapsed time: this is the variance the same perp showed per calendar year, the T above is calendar time too). **No floor,
  no multiplier.** Fewer than 100 kept points -> `no_vol`, no model value.
- **Bracket.** The row also carries the model at `0.75*vol` and `1.25*vol`. The Brier headline uses `1.00*vol`; the
  bracket is used for the robust-clearing subset (section 4) and a sensitivity table.
- **Market price.** Two-sided (`yb` and `ya` both present, `yb <= ya`): `mid = (yb+ya)/2`. One-sided: the quoted side is
  the bound (`ya` when only the ask exists, `yb` when only the bid exists), flagged `one_sided`, **not in the headline**,
  shown in a secondary table. Crossed books (`yb > ya`) are `crossed`, excluded everywhere.
- **Series with no model.** `KXAAAGASMAXM/MINM`, `KXAAAGASMAX/MIN`, `KXDIESELMAXY/MINY` have no perp (national retail
  average); the running-extremum model does not price them. They appear in the dry run as `no_model` and in the score
  as a market-only Brier table (the market mid against the outcome), never in the model metrics or the decision rule.

## 4. Sampling, eligibility and metrics

- **Horizons** before an event's close (max `close` over its rungs): T-48h, T-24h, T-6h, T-1h. The frame is the latest
  recorded frame with `ts <= close - h`; if it is more than 90 minutes older than that time the horizon is `stale` and
  skipped; if there is none it is `missing`; a horizon after the last recorded frame is `future`. Only frames with
  `ok = true` count.
- **Headline row** = mapped series, `window_seeded`, model value present (`vol` ok), market two-sided, not `touched`,
  not `stale_ref`. **stale_ref** = the perp reports `open = 1` and its `ref` is older than 3 h at `t` (a frozen index on an
  open market); the age is `t - ref_ts`, or for frames that carry no `ref_ts` the upper bound `t - (time of the previous
  frame with a different ref)` (flagged `age_derived`). A perp with `open = 0` is `closed_perp`: kept (the underlying
  does not trade either) and counted separately.
- **Metrics, per horizon and pooled, per series and per underlying** (rows of the headline only):
  1. Brier of the model (`vol*1.0`) and Brier of the market mid, their difference `d = Brier_model - Brier_mid` (negative =
     the model is better), with a **cluster bootstrap by event** (4000 resamples, seed 20261231, percentile 90% interval);
  2. signed bias: mean(model - outcome), mean(mid - outcome), mean(model - mid);
  3. the **clearing rows**: `model - mid > +0.06` (buy YES at the ask) or `< -0.06` (buy NO at `1 - yb`). Reported: the
     fraction of headline rows in each direction, and the net P&L of one contract per clearing row after the taker fee
     `0.07*p*(1-p)` per contract at the execution price `p` (unrounded; the engine rounds up per order, which is worse for
     one-lot orders), payoff `y - ya - fee` for YES and `(1-y) - (1-yb) - fee` for NO; mean per row and sum, with an
     event-cluster bootstrap CI. **Robust clearing** is the subset that also clears across the bracket (YES: `p(0.75vol) - mid >
     0.06`; NO: `mid - p(1.25vol) > 0.06`); reported alongside, not used in the decision;
  4. sensitivity (not in the decision): Brier at 0.75*vol and 1.25*vol, and the headline split into rows whose perp was
     open at `t` and rows whose perp was closed at `t` (a closed perp makes the calendar-time `T` overstate the trading time
     left, notably at T-6h / T-1h before the 2027-01-01 closes).
- Rows with outcomes outside {0,1} are dropped and counted.
- **Pseudo-replication is declared**: the four horizons of one rung are not independent and are all pooled; the bootstrap
  resamples whole events, so the intervals are honest about it, the point P&L is not a count of independent trades.

## 5. Strata that never enter the headline (all printed)

`touched` (hit rate = share that resolved YES; any value other than ~1 is a perp-vs-venue basis event), `one_sided`
(bound used), `window_unseeded` (forward-only value), `stale_ref`, `no_vol`, `crossed`, `no_model`, and rows where the
horizon is `future` / `stale` / `missing`.

## 6. Decision rule, stated in advance (verbatim from the brief)

**A P5 seat is justified only if on >= 6 independent events the model's Brier beats the market mid's AND the clearing
rows' net P&L is positive; otherwise the model is not seated.**

Operational definition (fixed now):
- An event "beats" iff the mean over all of its headline rows (all four horizons, one row = one rung-frame) of
  `Brier_model - Brier_mid` is negative.
- "independent events" = events counted once each, as in section 1.
- "the clearing rows' net P&L is positive" = the sum over all clearing rows of every scored event (point-estimate
  clearing, section 4.3) is strictly greater than zero **and** there is at least one clearing row.
- If fewer than 6 events have headline rows, the verdict is `NOT SEATED (insufficient events, N < 6)`.
- The scorer prints `VERDICT: SEAT` or `VERDICT: NOT SEATED (<reason>)`, plus the binomial chance that a coin-flip model
  reaches the same `wins >= 6` count on the same N, as context.

**Known weakness of the rule, written down before the result:** with N scorable events the first clause is a sign test
on events, and a model with no skill passes it with the probability the scorer prints (about 50% at N = 12, because 6 of
12 is the median). The second clause, one-lot P&L pooled across four correlated horizons, is also weak. Passing the rule
would therefore be necessary, not sufficient evidence; the scorer prints the pooled `d` with its 90% interval and the
P&L interval next to the verdict so the owner can see how much a "SEAT" is worth. The rule is not changed; failing it
is conclusive for "not seated", passing it is not an edge claim.

## 7. What the 12-31 scoring cannot answer (declared in advance; details in REPORT_extrema.md)

- `KXWTIMAX/MIN`, `KXNGASMAX/MIN` (open since March) and any rung whose window starts before the candle cache (Nov 25):
  `window_unseeded`, secondary only. The WTI MAX/MIN are decided on ICE daily settle prints, not on the perp.
- Perp vs venue source basis (Pyth / ICE / EIA vs the perp's own candles) is not separable from model error.
- Rung-level and horizon-level independence: at most about 12-16 events, 6-8 underlyings; a Brier gap of a few points
  cannot be told from zero.
- Series the recorder did not frame in the last 48h (see REPORT) have no rows and no score.

## 8. Row labels, tooling and revision log

- **Label priority** (first match): `no_model`, `crossed`/no market, `no_vol` (also no reference), `window_unseeded`,
  `stale_ref`, `touched`, `one_sided`, `headline`. A row has exactly one label; every table counts rows by label.
- **Modes of the scorer** (`score_extrema.py`): `--dry-run` (no outcome read), `--score` (venue outcomes, writes
  `results_extrema.json/.md`), `--rehearsal-score` (pseudo outcomes from the perp's own candles at a pseudo close; plumbing
  only, prints "NO VERDICT", writes `results_rehearsal.*`). `--candles PATH` reads a frozen copy of the candle cache
  (the cache is a rolling 30 days: freeze it with `cp data/cache/perp_candles.json <path>` on 2027-01-01 before it rolls).
  `validate_extrema.py` re-runs the validation (`validation_extrema.out.txt`).
- **Revision 1, 2026-12-25 (written before any outcome exists; the panel holds none):** (i) section 1 completeness rule moved
  from "every rung ever framed" to "every rung in the sampled frames", because the engine never queues no-quote rungs for
  results and such a rung would otherwise block its whole event; (ii) section 2 tail gap rule replaced "tape must start at
  or before the last candle + 10 min" (which would have declared every closed-perp frame unseeded) by the 3 h gap test over
  tape and frame refs; (iii) outcome value shape recorded; (iv) open/closed-perp split added as a sensitivity. No numbers had been seen.
