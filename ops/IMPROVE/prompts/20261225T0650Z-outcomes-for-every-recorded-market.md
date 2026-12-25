# Outcomes for every recorded market, the settlement print, and a universe calibration scanner

Run: Fable improver, 2026-12-25 06:50Z. Kind: data coverage / honesty of measurement (the last run was dispatcher
incentives; Engineering shipped perp session awareness, snaps NO-side sizes, gate lineage, recorder slots, the maker
fee and the settled-only bandit between the two runs, so backlog items 1, 3, 4, 5, 6 and 10 are closed or mostly closed).

## Goal and why (audit evidence, tick 249)
The fund records quotes for 2,799 markets (249 frames, 367 to 815 markets a frame). **948 of them have closed. The
ledger knows the result of 78 (8%)**: `engine/adapters/kalshi.py _finish` resolves only `need` (held, resting or
watched markets), and `data/meta/settled.json` is the only outcome store. Everything that tries to prove an edge
is therefore starved of labels:
- `scripts/backtest.py` reveals `settled.json` to a replayed bot, so a candidate that trades a market no live bot
  held never settles in a backtest (LADDERFAIR-717: "gated SHIP, 0 backtest fills"; P7-01's seat line: "sim proves
  plumbing only; no real-data evidence yet").
- P8's quants spent the night of 12-24 re-reading `settled.json` once a bell ("holds no KXWTI*/KXBRENT*/KXNATGAS*
  26DEC24 rung", "111 boundary rungs missing"), and used up to six subagents a night to read boundary rungs through
  the connector. P4-01 and P4-02 were "blind by construction" for the same reason (pods/P4/NOTES.md, 12-20).
  P6's open request item 4 asks for exactly this. OVERREACT-813's forward test: "settled.json held none of them".
- Quants calibrate on 3 or 4 closes ("KXNATGASD ladder calibration vs four settles") when the ledger has quotes
  for 222 closed KXNATGASD rungs, 99 KXGOLDD, 93 KXWTI, 90 KXSILVERD, 84 KXAAAGASD, 69 KXDIESELD, 63 KXBRENTD.
- The connector returns only `result`. The raw public API also returns `expiration_value`, the settlement print
  itself. Every post-mortem this week blames a level offset between the perp `ref` and the ladder's centre
  (P1-02, P6-03, P7-01, P8-02); with the print per event that offset is one subtraction instead of a bracket.
- Stated edge at fill summed over all fills is about $2,500; realised is $253, of which $489 is P7-01 (three
  outcomes). The fund needs thousands of labelled quotes, not eleven fills, to say where edge is.

## Exact behaviour
1. **`engine/outcomes.py` (new).** A queue of every market the engine has seen, `data/meta/outcomes_pending.json`
   `{"ids": {id: [close_ts, last_try_ts, tries]}, "last": ts}`. Each live tick: add the snapshot's markets; pick the
   ids whose close is at least `grace_s` old, that are not in `settled`, and whose retry wait has passed (wait =
   clamp((now - close) / 6, 300 s, 6 h)); ask `GET /markets?tickers=` (public, 100 a call, at most `max_per_tick`
   ids, oldest try first); for each returned market with a final result (`kalshi.resolution`) set
   `settled[id] = [payout, settle_ts]` with `setdefault` (a held market's own entry always wins) and drop it from
   the queue. `settle_ts` = the API's `settlement_ts`, else `updated_time`, never before the market's close and
   never after `now`; with neither, `now`. So a backtest sees a result no earlier than the venue published it.
   A failed batch does not bump `last_try`. Ids unresolved `give_up_days` after close are dropped.
   Added while building: the queue also stamps when each market was last seen open (4th element). A market that
   has been out of the open universe for `gone_s` (30 min) with its close still ahead is asked too, because touch
   and barrier markets (P5's whole mandate) resolve before their nominal close; its settle time is then the
   venue's stamp, not floored at the future close. The backfill queues those from the frames as well.
2. **First run backfill.** With no queue file, read every frame in `data/snaps` once and queue each market whose
   close has passed and that is not in `settled` (about 870 today, 9 requests over three ticks).
3. **The settlement print.** `data/meta/settle_values.json` `{event_id: {"v": float, "ts": settle_ts, "close":
   close_ts, "series": s, "n": rungs seen}}` from `expiration_value` when it parses as a number; kept
   `values_keep_days` (400).
4. **Runner.** One call after the snapshot's own `resolved` merge and before `build_view`, live data only
   (`snapshot is None`), wrapped so that any exception becomes `stats.outcomes.err` and never costs the tick. Skipped
   when the fetch already took `deadline_ms` unless nothing has run for 30 minutes. Stats in `health.json`:
   pending, due, asked, resolved, values, errors.
5. **`scripts/calibration.py` (new).** Frames x outcomes -> one observation per market and horizon bucket
   (0-2h, 2-6h, 6-24h, 24-72h, 72h+), mid-price buckets, per series and ALL: hit rate against mid, taker YES and
   taker NO held to settlement net of the real fee, event-clustered standard errors, a Bonferroni threshold over the
   cells tested, and a verdict (`candidate` / `unproven` when no event in the cell has lost / `no edge` /
   `insufficient`). Writes `research/calibration/latest.{json,md}`.
6. **Docs and roles.** `roles/_COMMON.md` and `roles/QUANT.md` name the three things; `engine/store.py` layout;
   P6's request item 4 closed; one reply line in the P4, P6 and P8 notes.

## Files and contracts
- New: `engine/outcomes.py`, `tests/test_outcomes.py`, `scripts/calibration.py`, `tests/test_calibration.py`.
- Changed: `engine/runner.py` (one guarded call), `config/fund.json` (an `outcomes` block with defaults), docs.
- `settled.json` keeps its shape `{id: [yes_payout, ts]}`; readers (`broker` settle, forecaster Brier, bandit,
  backtest, `ctx.settled`) need no change. The broker settles positions from the same map, and held markets resolve
  through the existing path first, so no position can settle differently.
- Public reads only: `engine/http.py` still refuses account and order paths; no new host. FUND.md section 1 holds.
- Never edit `data/`; only the engine writes the new files. No locked value in `fund/risk.py` is touched.

## Plan
1. `engine/outcomes.py` with pure helpers (`track`, `due`, `settle_time`, `bootstrap`) and `step`.
2. Tests with a fake `http`: backfill from frames, resolution and settle time, the held entry wins, retry wait,
   failed batch, give-up, print per event, cap per tick, deadline skip, exception safety in the runner.
3. Runner hook and config block; full suite, `validate.py --strict`, `drill.py`.
4. Calibration scanner (subagent, reviewed), then tighten: pick among two-sided frames, `unproven` verdict.
5. Docs, request, notes, log, commit, push.

## Edge cases
- A market whose close moved: `track` refreshes the close of an id already queued.
- A ticker the API no longer returns: retried on the backoff, dropped at `give_up_days`.
- `expiration_value` empty or text: no print stored, the result still is.
- Scalar or void payouts (`settlement_value_dollars` strictly between 0 and 1) are stored as the payout, as today;
  the scanner uses only 0 and 1.
- Replays, tests, the drill and backtests pass a `snapshot`, so they make no request and write no queue.
- `settled.json` is pruned at 30 days; frames at 7. The scanner sees the overlap. A permanent panel is backlog.

## Acceptance
- `python3 -m pytest -q tests` green with the new tests; `python3 scripts/validate.py --strict`;
  `python3 scripts/drill.py`.
- A simulated live tick over a copy of the real ledger with a fake public API resolves all queued ids in three
  ticks at 300 a tick and writes prints per event.
- `python3 scripts/calibration.py` runs on the real ledger in seconds and reports no `candidate` from a cell
  where no event has lost.
- After the push, within a few engine ticks `health.json stats.outcomes.resolved` is above zero and
  `settled.json` grows from 78 towards 948 (checked at the end of the run if the engine has ticked).
