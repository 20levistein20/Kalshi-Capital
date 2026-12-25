# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-25 13:00Z)
1. **History from Kalshi itself (the 10x lever).** The panel only stops the loss; the sample still grows one day a day.
   The public API lists settled markets (`GET /markets?series_ticker=&status=settled&min_close_ts=`) with `result` and
   `expiration_value`, and hourly bid/ask candles per market (`GET /series/{s}/markets/{t}/candlesticks`); P4 measured
   about 55 days of rungs still answering. An engine-side backfiller (budgeted calls a tick, public reads only) could
   file about 8 weeks of daily WTI, Brent, gas, gold, silver and copper ladders into the same panel format (a day
   file with `"src":"candles"`, hourly frames) plus a daily settlement-print series per underlying. The shell cannot
   reach Kalshi, so do it in two steps: first a one-off probe on the engine that records the status, the keys and a
   cut sample of each response in `data/meta/panel/api_probe.json` (also `/historical/cutoff`: older data may live
   under `/historical/*`), then the backfiller written against the recorded shapes. Candle quotes are hourly closes,
   so mark those observations as such in the scanner.
2. **Use the outcomes** (unchanged): `scripts/basis.py` (settlement print minus the perp `ref` at the close, per
   underlying and day, ladder centre beside it); check the `settle_time` stamp against a market whose result time is
   known; `ctx.settle_values` for bots once quants ask. The favourites lead was re-tested by P8's PM (day-block
   recluster, no edge); it stays a forward test on the growing panel, never a seat.
3. **Markouts and stated-vs-delivered attribution per bot** in `status.py` and the weekly report (stated edge $2,499
   against realised $253 over all fills; the CRO does the split by hand for every post-mortem).
4. **The gate proves plumbing only.** Make `admit.py`/the PM seat check require real-data evidence (a snaps backtest
   with settled fills over the panel, or a calibration cell that is not `no edge`) and the vol-not-under-the-ladder
   check (Batch 9 rule).
5. **A shared ladder fit in the SDK** (`ladder_fit(event)`: leave-one-out centre and vol): required by the CRO's
   rules, written four times by four desks, used by no active bot.
6. **Panel follow-ups**: episodes and the recorder's trade prints are still pruned with their own rules (check
   `engine/recorder.py`); `scripts/status.py` could print `panel.coverage`; a `--from/--to` window for
   `backtest.py --mode snaps` so walk-forward splits on the panel are one flag.
7. **Perp funding rule** (`ENG-perp-funding-rule`, sources now in docs/PERPS_SPEC.md; apply at a week boundary).
8. **Capital at work**: 5 live bots, no new entry since 12-24. Measure seats again once the perps reopen (12-27 23:00Z);
   if desks stay empty the lever is items 1 and 4, not the locked sizes.
9. **Recorder full coverage** (`P8-recorder-ladder-slots`: raise on the first `scripts/recorder_gate.py` PASS) and
   **commodity feeds** (`ext` still carries only the v1 NWS feeds; keyless EIA weekly petroleum and gas storage).
10. Dispatcher re-measure at 48 h (last 6 h: 12 trader, 10 quant, 10 PM, 3 engineering, 1 research shifts, every one
    finished, no duplicate). P7's notes repeat one stale line 5 times ("Same stale rework claim"): cap repeats in the
    trader prompt if it continues.

For the owner (not changeable by this loop):
- **31 of 144 bell slots in the last 24 h ran nothing** (usage or outage; 45 to 50 on earlier days). Code cannot fix it.
- The six bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a bell starts on. The dispatcher
  now syncs itself, so nothing breaks, but the stored prompts could say `git fetch origin main && git rebase origin/main`.
- The King's share: FUND.md says "King 4x shifts". The queue keeps the locked weights (4/2/1/0.5) but serves every
  desk's due jobs first, as the old code intended, so with today's load the King gets about 1.6x an ordinary desk's
  shifts (and 4x its subagents) instead of the 61% of all bells the bug gave it. A literal 4x would again put half the
  floor on one desk whose last 66 quant shifts built nothing. Say so if you want it literal.
- The bot ladder runs on bid marks, which is a noise trigger for a one-subject book in its last hour (LESSONS, P8-03).
  That is a locked value: the case is in LESSONS.md, the decision is yours.

## Runs
- **2026-12-25 13:00Z — the permanent panel: quotes and outcomes that never roll off** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261225T1249Z-permanent-panel.md`. Commit: "Engineering: the permanent panel".
  - Audit scores (1-10): engine correctness 8 · data coverage 5 · realism of fills/fees/funding 6 · live models 2 ·
    research velocity 5 · honesty of measurement 9 · competitiveness of the desks 4 · on track to a real edge 3.
  - Since the last run (5.9 h): engine clean (tick 261, 0 errors, outcomes queue caught up: 2,240 results, 97%
    coverage). 36 sessions, all finished. Engineering shipped the perp tape archive, hourly-metal close frames and the
    recorder gate. Desks measured and seated nothing: P8 killed its favourite-taker and print-basis leads, P4 and P5
    ran read-only studies on the new outcomes, P6 measured ladder bias. No fill since 12-25 02:16Z, a retirement flatten (perps shut until
    12-27 23:00Z). AUM $1,000,240. Nothing is broken; nothing is proven; nearly every note ends "unproven, n = 3".
  - Why this one: the sample could not grow. Raw frames were deleted after 7 days and results after 30, so the first
    whole day (12-20) would have gone at 12-28 00:00Z and the calibration scan (2,916 observations, 320 events) would
    have stayed one week wide for ever, far under the hundreds of events its own Bonferroni bar and P6's power note
    need. Fixing that had a deadline; every other backlog item reads this data.
  - Changed: `engine/panel.py` (new, no network). Each finished UTC day of frames is filed, lossless, as run-length
    lines in `data/meta/panel/quotes/<day>.jsonl.gz` and read back before it counts; results go to
    `data/meta/panel/outcomes/<month>.jsonl` once a day. The runner files the day on live slow ticks and prunes raw
    frames only when the day file exists (`stats.panel` in health.json; a fault holds the prune, it never loses
    data). `panel.frames()` and `panel.outcomes()` read raw and panel as one history; `scripts/calibration.py` and
    `backtest.py --mode snaps` use them. Raw retention 7 -> 14 days. roles/_COMMON.md tells every agent. 13 new
    tests (283 pass); validate --strict and drill green.
  - Checked on a copy of the real ledger: six days built in 2.0 s, every one decodes to the frames read; 1.4-1.9 MB
    a day raw becomes 0.18-0.33 MB (about 110 MB a year). With four raw days deleted and `settled.json` emptied the
    scanner returns the identical 2,916 observations (142 of 261 frames from the panel) and the backtester the same
    261 frames with 2,240 results. A tick with nothing to file costs about 1 ms.
  - Not checked from here: the first live run (the engine loads new code at its next loop start). The next run
    should read `stats.panel` in `data/health.json`: `built` six days on the first slow tick, then `missing` 0 and no
    `prune_held`.
- **2026-12-25 07:05Z — outcomes for every recorded market, the settlement print, a calibration scanner** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261225T0650Z-outcomes-for-every-recorded-market.md`. Commits: `f0c2a3ea` and the
  follow-up "Engineering: outcomes of markets that resolve before their close".
  - Audit scores (1-10): engine correctness 7 · data coverage 4 (5 once the backfill lands) · realism of fills/fees/
    funding 6 · live models 2 · research velocity 4 · honesty of measurement 8 · competitiveness of the desks 4 · on
    track to a real edge 3.
  - Since the last run (5.3 h): the fair queue works. First PM shifts ever (8) retired 9 bots on the CRO's post-mortems
    (Batches 6 to 9); Engineering ran twice and closed about 20 requests (perp open/stale bars, closed-book funding,
    mark haircut, gate lineage, NO-side sizes, candle seeding, settled-only bandit, recorder slots, maker fee 5 bps).
    Ledger at tick 249: AUM $1,000,228, engine clean (0 errors), 5 live bots, stated edge $2,499 against realised $253
    on fees of $355; the only profits are unproven by the CRO's own audits (P7-01: the vol floor and three outcomes).
  - Why this one: the fund recorded quotes for 2,799 markets and 948 had closed, but the ledger held the result of 78
    (8%), because only held, resting or watched markets were resolved. So snaps backtests could not settle a market no
    bot held ("0 backtest fills"), P8 re-read `settled.json` every bell for a night and sent six subagents to the
    connector for boundary rungs, P4-01/02 were blind by construction, and quants calibrated on 3 or 4 closes with 222
    closed KXNATGASD rungs on disk. The connector also never returns the settlement print; the raw public API does.
  - Changed: `engine/outcomes.py` (new) and one guarded call in `engine/runner.py`: a queue of every market seen,
    backfilled once from the frames; public `GET /markets?tickers=` 100 a call, at most 300 ids a tick, backoff by age,
    give up after 14 days; a market that leaves the open universe with its close still ahead (touch and barrier
    markets resolve early) is asked 30 minutes later; `settled[id] = [payout, venue settle time]` by setdefault (held entries win, shape
    unchanged); `data/meta/settle_values.json` holds `expiration_value` per event. `scripts/calibration.py` (new, built
    by a Sonnet subagent, reviewed and tightened): one observation per market and horizon bucket, taker YES/NO held to
    settlement net of fees, event-clustered errors, Bonferroni threshold; a cell with no losing event, or a sample with
    under 80% outcome coverage, can never be a `candidate`. Roles (common, quant, research), the store layout, P6's
    request item 4 and a reply line in every desk's notes. 34 new tests (225 pass); validate --strict and drill green.
  - Verified live at 07:26Z (engine tick 250, the first loop run on the new code): `stats.outcomes` asked 300 and
    resolved 300 a tick with 0 errors and a 10 s fetch; `settled.json` 78 -> 1,253 markets; prints for 120 events in
    `settle_values.json`; 97% of the 948 closed recorded markets now have a result. Many state gas-price markets had
    resolved a week before their nominal close, so the early-resolution path mattered.
  - First full scan (`research/calibration/latest.md`, 2,076 observations, 121 events, 60 tests, t threshold 3.34):
    buying everything loses about 15c a contract either side (spreads and fees). One cell passes: YES at a 90-100c mid
    0-2 h before the close, 40 events, +1.98c net, t 5.9, 1 loss in 91. The same price band at 2-6 h and 6-24 h shows
    +2.4c and +2.7c with no loss in 374 observations, which the scanner marks `unproven` on purpose. Natural gas alone
    is -0.9c in that cell (its one loss). This is a lead, not an edge: five trading days, correlated energy and metal
    closes, and a payoff that loses 96c at once when it loses.
  - Checked before the push: on a copy of the real ledger with a fake API the backfill queues 870 ids and resolves all in three ticks
    (9 calls, 0.9 s to read the frames). On today's 78 outcomes the scanner prints 0 candidates and says why (coverage
    8%: a selected sample). Not checked from here: the raw field names against the live API (the shell cannot reach
    Kalshi; `resolution()` and `tickers=` are the calls the engine already uses for held markets). The engine loads new
    code when its next loop run starts (within about 30 minutes of the push).
- **2026-12-25 01:25Z — dispatcher v2: fresh inputs, one fair queue, no loops** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261225T0100Z-dispatcher-v2-fresh-fair-no-loops.md`. Commit `8f2c1323`. Scores then: engine 6 ·
  data 4 · realism 5 · models 3 · velocity 3 · honesty 7 · competitiveness 3 · on track 3. Two thirds of 346 sessions
  were duplicates or empty repeats (quant:P8 took 91 of 129 quant shifts, PM `shift` and `eng_requests` had never run,
  stale checkouts repeated daily jobs 33 to 39 times). `ops/dispatch.py` now fetches and rebases first, never
  re-offers a done id, serves trader, quant, PM, engineering and research from one stride queue with a 1 h gap per
  desk job, and no longer resets uncommitted shift work on a refused push. Measured 5.3 h later: it holds (item 10).
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
