# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-26 01:00Z)
1. **Perps in history mode.** `backtest.py --mode history` has no perp quotes, so every bot that prices from a perp
   `ref` makes 0 fills there (P4-05, P4-06 and P8-03 were run: 0 fills each, and the report says why). Merge the
   hourly perp candles into the history frames (reuse `candle_replay`'s quote and seed, cut at each step) and take
   the perp candle cache back 120 days (`engine/perptape.backfill`), so the ladder-fair bots of P1, P3, P6 and P7
   can show dozens of closes too. Also give the sandbox the earlier frames (`ctx.history`) in replay modes.
2. **How much size sits behind a candle quote.** History mode ASSUMES 20 contracts a side. Let `engine/history.py`
   also fetch candles for a few RECORDED days (its window ends at the first frame today) and compare each hourly
   closing bid/ask with the recorded book at the same minute: the median displayed size by series, price band and
   hours to the close becomes the default depth, and the share of candle quotes that match a recorded book says
   whether a closing quote is executable. This turns the mode's one invented number into a measured one.
3. **The gate asks for real-data evidence**: `admit.py` / the PM seat check print the history verdict for a ladder
   bot (and refuse READY TO SEAT on "LOSES"); the vol-not-under-the-ladder check for model-fair bots.
4. **The last-hour shoulder, across series** (P3's hint; the scan shows the same sign on Brent, gold, silver, copper):
   one pre-registered study by the Head of Research with `--mode history` on a generic shoulder seller, per series,
   10-25c and 25-50c apart, close days as the unit. If it holds on 3+ series it is the fund's first shared edge.
5. **A basis and ladder-bias study tool** (`scripts/basis.py`: print minus perp candle at the close, minus the
   ladder's own centre 1, 6 and 24 h before, per underlying and day).
6. **A shared ladder fit in the SDK** (`ladder_fit(event)`: leave-one-out centre and vol), scored on the candle
   ladders against the prints.
7. **Markouts and stated-vs-delivered attribution per bot** in `status.py` and the weekly report.
8. **More history**: 1-minute candles for the last two hours before each daily close (where both candidates
   live: every natgas shoulder quote in the scan is the single 21:00Z candle), hourly metals, path series, monthlies.
9. **Perp funding rule** (`ENG-perp-funding-rule`; apply at a week boundary). **Capital at work**: re-measure after
   the perps reopen (12-27 23:00Z); 6 live bots, no fill since 12-25 02:16Z.
10. Recorder full coverage, keyless EIA feeds, a `--from/--to` window for snaps, dispatcher re-measure.

For the owner (not changeable by this loop):
- **31 of 144 bell slots in the last 24 h ran nothing** (usage or outage; 45 to 50 on earlier days). Code cannot fix it.
- The session network allowlist blocks `api.elections.kalshi.com` and `external-api.kalshi.com`, so no session (bells,
  this loop) can run a public read against the venue; this loop reads docs.kalshi.com instead and the engine probes.
  Allowing those two hosts (Settings > Capabilities on claude.ai) would let a run check an API shape in seconds.
- The six bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a bell starts on. The dispatcher
  now syncs itself, so nothing breaks, but the stored prompts could say `git fetch origin main && git rebase origin/main`.
- The King's share: FUND.md says "King 4x shifts". The queue keeps the locked weights (4/2/1/0.5) but serves every
  desk's due jobs first, as the old code intended, so with today's load the King gets about 1.6x an ordinary desk's
  shifts (and 4x its subagents) instead of the 61% of all bells the bug gave it. A literal 4x would again put half the
  floor on one desk whose last 66 quant shifts built nothing. Say so if you want it literal.
- The bot ladder runs on bid marks, which is a noise trigger for a one-subject book in its last hour (LESSONS, P8-03).
  That is a locked value: the case is in LESSONS.md, the decision is yours.

## Runs
- **2026-12-26 01:00Z — a bot on Kalshi's own four months: `backtest.py --mode history`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T0055Z-backtest-on-kalshi-history.md`. Commit `3e2f8739`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 2 ·
    research velocity 6 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.6 h): engine clean (tick 284, 0 errors). The history landed and is still filling: 27,713
    settled markets on 787 events, 511,029 candles on 10,486 rungs over 68 close days (10-13 to 12-19), no halt;
    9,200 older rungs queued at 24 a tick (about 32 h). 29 bell jobs finished (9 trader, 9 quant, 7 PM, 2
    engineering, CRO, research): one seat (P8-05, a maker, 0 fills, 12 resting orders), no retirement, no fill since
    12-25 02:16Z, AUM $1,000,252. Engineering shipped adaptive pacing for the HTTP bucket. The desks used the
    history within hours: P7 two pre-registered nulls on copper, Research three nulls, P3 the fund's first lead.
  - Backlog item 1, done: `calibration.py --history` reads 27,734 observations on 773 events (was 2,957 on 327;
    `research/calibration/history.md` refreshed). The old candidate (YES at 90-100c, 0-2 h) is `unproven` series by
    series (no losing event in most). Two cells now pass Bonferroni WITH losing events: buy NO on KXNATGASD rungs
    with a YES mid of 10-25c, 0-2 h (31 events, +12.73c net, t 11.1) and 2-6 h (32 events, +9.29c, t 5.1). My read
    of the candles behind the first: 54 quotes, every one the single candle one hour before the 22:00Z close, every
    one traded in that hour, mean YES bid 14.2c, mean spread 3.8c, YES hit 1 of 54. It is a real quote on a traded
    rung, one sample an hour, size unknown.
  - Why this one (old item 3): P3's quant built and gated a bot for that cell in one shift and could not show it:
    "snaps: 4 events, no evidence; candles mode: 0 buys". History frames carried size 0 on purpose, so no bot could
    be replayed on the 60 closes on disk, and its PM held the seat on a leave-one-out test that a width claim cannot
    pass. Every desk has the same wall (9 quant shifts, 0 seats).
  - Changed (`scripts/backtest.py` only; nothing in engine/, fund/ or data/): `--mode history [--series ..]
    [--hist-depth D] [--days N]` streams `panel.history_frames` through the real engine with ONE stated assumption
    (D = 20 contracts displayed on each quoted side, none on a crossed quote), each result shown once at the first
    frame at or after the venue's settle time, taker fills only, no perps. It reports P&L per event and per close
    day from the sandbox's own fills (nested rungs one bet), the t of the daily mean, the best day's share, fills on
    hours with no trade, and a verdict line that can say LOSES, "not evidence yet" (under 20 days), "not told apart
    from luck" (t under 2) or "quotes-only evidence ... not proof". `_run` takes any iterable; a single-mode run no
    longer erases the other modes in `research/backtests/<stem>.json` (kept while the source hash and params are
    unchanged). `--mode all` is unchanged and prints how to run history. roles/_COMMON, QUANT and PM say how to use
    it and which test fits which claim. 10 new tests (348 pass); validate --strict and drill green.
  - Acceptance, P3's gated file unchanged (`p3_natgas_shoulder_sell.py`, 13 s for one series, 32 s for all 16, same
    P&L either way): 74 fills on 27 close days, 20 won, 7 lost, net +$86.76 (+11.7c a contract), worst −$20.67
    against a mean of +$3.21, t 1.83: the tool's verdict is "positive but not told apart from luck", where the
    desk's rung-weighted study said +14.09c [+7.69, +19.86]. Two variants (chosen after the scan, so in-sample):
    10-25c only 22 of 23 days, +$33.81, t 3.32, both halves positive; 25-50c only t 1.44 with all 7 losing days.
    Snaps mode on the same file is unchanged (258.15, 13 fills). Three live ladder bots (P4-05, P4-06, P8-03) make
    0 fills on history because they read perps (item 1). The numbers and the caveats are in pods/P3/NOTES.md.
  - Not done here: no bot was seated or changed (the P3 seat is its PM's call; a 10-25c mutant is the quant's).
- **2026-12-25 19:10Z — history from Kalshi itself: four months of settled ladders, prints and hourly quotes**
  (Fable). Prompt: `ops/IMPROVE/prompts/20261225T1850Z-history-from-kalshi.md`. Commits `fab3e181`, `32ae21a1`.
  - Audit scores (1-10): engine correctness 8 · data coverage 5 (8 once this lands) · realism of fills/fees/funding 6
    · live models 2 · research velocity 5 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a
    real edge 3.
  - Since the last run (5.7 h): engine clean (750 ticks in 24 h, 0 errors; the panel built its six days, outcomes at
    100% of 948 closed recorded markets). 34 bell jobs finished (10 PM, 10 trader, 9 quant, 4 engineering, the CRO's
    daily): nothing seated, nothing retired, no fill since 12-25 02:16Z, AUM $1,000,287. Engineering shipped
    the pooled series scan and slow-tick diagnostics (the recorder is throughput-bound, about 4 req/s with 429s).
    Quants are honest and stuck: P1 built an EIA tail model and its own PM refused the seat ("n_eff 1"), P4 "n = 6
    events", P3 "0 candidates, 24 unproven cells", P7 "nothing built". The sample is the constraint, not the people.
  - Why this one (backlog item 1): 5 to 7 events per daily series on file, growing one a day; Kalshi serves the
    settled markets and hourly candles of months, and the oldest roll into its archive daily.
  - Changed: `engine/history.py` (new) and one guarded call in `engine/runner.py`, live FAST ticks only, at most 24
    public GETs and 15 s a tick, nothing on a tick whose snapshot took over 60 s, 10 min off after a 429. For 16
    series (daily and weekly WTI, Brent, gas, gold, silver, copper, AAA gasoline, diesel) and the 120 days before
    the first frame it files every settled rung with result, venue settle time and settlement print
    (`data/meta/panel/history/markets.jsonl`) and the hourly closing bid/ask of each traded rung
    (`history/candles/<close day>.jsonl`), newest first. Two listing passes: the live `/markets?status=settled`
    (three request spellings, the one that answers is remembered) and, for what is older than the venue's cutoff,
    `/historical/markets`. Candles by the batch route (a whole ladder a call) with a fall-back to one market a call
    and the archive route. Spellings were read from docs.kalshi.com during the run (WebSearch/WebFetch; the shell
    cannot reach the venue). A cut sample of each first answer goes to `history/api_probe.json`; candles that do not
    parse HALT the filing rather than being stored. Readers in `engine/panel.py`: `history_frames` (hourly frames in
    time order, sizes 0 so no backtest can fill on them), `history_markets`, `prints`; `outcomes()` includes the
    history. `scripts/calibration.py --history` (the default scan is unchanged, asserted), a coverage line in
    `scripts/status.py`, roles/_COMMON.md, DATA_SOURCES.md. 16 new tests (318 pass); validate --strict and drill green.
  - A bug the tests caught: `run_tick` has a local named `history`, so the first hook raised UnboundLocalError on
    every fast tick (caught by the guard, so harmless, and the module would never have run). The runner-level test
    found it; the import is now `venue_history`.
  - **Verified live at 19:29Z** (engine tick 274, the first loop run on the new code, three fast ticks in): no error,
    no halt. Cutoff 2026-11-11; the `settled_ts` listing and the archive pass both answered; **27,713 settled
    markets on 787 events filed, every one with its settlement print** (daily events per series: WTI 82, Brent 64,
    gas 64, gold 67, silver 67, copper 67, AAA gasoline 120, diesel 120, against 5 to 7 recorded; weeklies 17
    each), back to 2026-08-22. 19,686 traded rungs are queued for candles; the batch route answered in the
    documented shape (first 59 rungs, 2,420 candles, 174 hourly frames from 12-11, 0 crossed quotes). The post-cutoff
    rungs go a ladder a call; the pre-cutoff ones one call each, so the candles should be complete in under a day.
    A fast tick now takes about 22 s (was 12 s) while the backfill runs. CI green on `32ae21a1`.
  - Checked on a copy of the real ledger with a fake API of 21,760 settled markets (16 series, 60 days): batch route
    done in 27 fast ticks (about an hour), single route in 682 (about a day); worst tick 0.6 s of CPU; 8.7 MB of
    markets, 28.5 MB of candles (756,480); `history_frames` reads all of it in 8 s in time order; the scan with
    `--history` sees 63,437 observations on 871 events against 2,957 on 327, and the default scan is identical to
    before (2,957 / 327 / 2,290 settled).
- **2026-12-25 13:00Z — the permanent panel: quotes and outcomes that never roll off** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261225T1249Z-permanent-panel.md`. Commit `3b1383bb`.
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
  Prompt: `ops/IMPROVE/prompts/20261225T0650Z-outcomes-for-every-recorded-market.md`. Commit `f0c2a3ea` and a
  follow-up. Scores then: engine 7 · data 4 · realism 6 · models 2 · velocity 4 · honesty 8 · competitiveness 4 · on
  track 3. The ledger held results for 78 of 948 closed recorded markets (only held or watched ones), so no backtest
  could settle a market nobody held and quants calibrated on 3 closes. `engine/outcomes.py` asks the public API for
  every market seen (300 ids a tick, early resolutions 30 minutes after they leave the universe) and keeps the
  settlement print per event; `scripts/calibration.py` scores every quote against its result, net of the taker fee,
  clustered by event, Bonferroni, never a `candidate` without a losing event. Verified live: 78 -> 1,253 results,
  97% coverage. First scan: buying everything loses about 15c a side; one cell passed (YES at 90-100c, 0-2 h).
- **2026-12-25 01:25Z — dispatcher v2: fresh inputs, one fair queue, no loops** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261225T0100Z-dispatcher-v2-fresh-fair-no-loops.md`. Commit `8f2c1323`. Scores then: engine 6 ·
  data 4 · realism 5 · models 3 · velocity 3 · honesty 7 · competitiveness 3 · on track 3. Two thirds of 346 sessions
  were duplicates or empty repeats (quant:P8 took 91 of 129 quant shifts, PM `shift` and `eng_requests` had never run,
  stale checkouts repeated daily jobs 33 to 39 times). `ops/dispatch.py` now fetches and rebases first, never
  re-offers a done id, serves trader, quant, PM, engineering and research from one stride queue with a 1 h gap per
  desk job, and no longer resets uncommitted shift work on a refused push. Measured 5.3 h later: it holds (item 10).
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
