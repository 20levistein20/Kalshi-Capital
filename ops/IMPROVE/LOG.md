# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-26 19:00Z)
1. **Three live checks, then the natgas verdict.** (a) The candle archive works (seen live 19:20Z: WTI back to
   10-27). `python3 scripts/status.py` must show every perp `reached` or `empty` by 12-27 12:00Z; a perp on `error`
   has its reason in `data/meta/panel/perp_candles/_state.json`. Check that the hourly rescan tick is back near
   105 s (it took 162 s once, right after the first walk-back GETs). (b) After 12-27 23:00Z the near-close frames must show raw frames two minutes apart
   (still 0 rows on a Saturday). (c) P3-03 trades first on 12-28 about 20:45Z, settle 22:00Z: score every forward
   event on the recorded books and say plainly if a kill rule fires.
2. **Re-run the perp-priced files on the longer history.** Once the archive has walked back (up to 130 days), run the
   14 files of `research/notes/perps-in-history-2026-12-26.md` with `--days 120`, replace the table, and split
   `p1_wti_ladder_perp_m1` (the one lead: 12 of 16 close days, t 1.57, 51% of fills on untraded-hour quotes) by
   "rung traded that hour". If the profit sits in the untraded fills it is stale quotes; say so and close it.
3. **`cell.py` prints a p-value that fits the payoff** (the calibrated-price null, multiplied by `--tried`; the case
   and the numbers are in `research/notes/calibrated-null-last-hour-2026-12-26.md`: natgas p 0.002, Brent 0.08, WTI
   0.41). Also `--h` should take the frame nearest the centre of the window, and the mirror band's ends differ.
4. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict (now
   meaningful for perp-priced bots too) and the `cell.py` verdict, and refuse READY TO SEAT on "LOSES". Two launch
   bots that later lost would have been stopped by the table in item 2's note.
5. **History mode is slow with perps** (64 s for one series on 2,535 frames, 37 s without): `perptape.update` reads
   and writes the tape and the bars every frame. Keep them in memory across a replay (the runner holds the path, so
   it needs a cache keyed by data dir that the live engine never uses) or write every Nth frame in replays.
6. **A bot on the near-close frames: `backtest.py --mode snaps --fine`** (needs real frames, first 12-27 23:00Z on).
   Design in the 13:30Z entry: complete each fine frame with the still-open rows of the latest full frame, flagged
   `stale`; stream `ledger_snaps` and pass only new results; let `--series` drop fine frames with no rung of the bot.
7. **Measured depth, from the near-close frames**: history mode assumes 20 contracts a side; make the median
   displayed size per series, band and minutes to close the default, and report the share of quotes under 10.
8. **Markouts and stated-vs-delivered attribution per bot** in `status.py` and the weekly report (ledger: 333 fills,
   $355 of fees against +$199 of fund P&L).
9. **The last hour of the HISTORY at one-minute resolution** (Kalshi's 1-minute candles, natgas and Brent first).
10. Perp funding rule (built inert), a basis and ladder-bias tool, a shared ladder fit in the SDK, keyless EIA feeds,
    dispatcher re-measure, Brent last hour re-run weekly (p 0.08: not a lead), KXNATGASW reopens about 2027-01-28.

For the owner (not changeable by this loop):
- **22 of 144 bell slots in the last 24 h ran nothing** (17 the day before). Code cannot fix it.
- The session network allowlist blocks `api.elections.kalshi.com` and `external-api.kalshi.com`, so no session (bells,
  this loop) can run a public read against the venue; this loop reads docs.kalshi.com instead and the engine probes.
  Allowing those two hosts (Settings > Capabilities on claude.ai) would let a run check an API shape in seconds.
- The six bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a bell starts on. The dispatcher
  now syncs itself, so nothing breaks, but the stored prompts could say `git fetch origin main && git rebase origin/main`.
- The King's share: FUND.md says "King 4x shifts". The queue keeps the locked weights (4/2/1/0.5) but serves every
  desk's due jobs first, as the old code intended, so with today's load the King gets about 1.6x an ordinary desk's
  shifts (and 4x its subagents) instead of the 61% of all bells the bug gave it. Say so if you want it literal.
- The bot ladder runs on bid marks, which is a noise trigger for a one-subject book in its last hour (LESSONS, P8-03).
  That is a locked value: the case is in LESSONS.md, the decision is yours. It matters for P3-03: a NO book bought an
  hour before the close is marked at the NO bid until it settles.
- Resolved since the last run: P3's PM seated the natgas bot itself at 07:15Z, so the question "who seats when a desk
  does not" is withdrawn.

## Runs
- **2026-12-26 19:00Z — perp candles kept for good, and perps in `backtest.py --mode history`** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261226T1850Z-perp-candles-for-good-and-perps-in-history.md`. Commit `870ff6bd`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5.
  - Since the last run (5.2 h): engine clean (tick 319, 0 errors). 30 bell jobs finished (10 quant, 10 trader, 8 PM, 2
    engineering), none failed. One seat (P6-05, a gold barrier information seat, 0 fills), nothing retired; P8-05 took
    3 more maker fills (14); AUM $1,000,199; ledger 333 fills, fees $355. Ten quant shifts, ten "nothing seatable" or
    "date-gated": the desks are waiting for closes. Engineering recorded TTF candles and fixed the perp idle rule.
    Near-close frames: 0 rows, as expected on a Saturday (not yet seen live).
  - What the audit found: `engine/perptape.backfill` REPLACED `cache/perp_candles.json` daily with the last 30 days.
    Every perp in it started at exactly 11-26 02:00Z, the edge of the request window, so the venue holds more and the
    engine was dropping a day of perp history every day; the overlap with the ladder history (ends 12-19) was 23 days
    and shrinking. And history mode had no perps, so every perp-priced ladder bot made 0 fills on 120 close days (old
    backlog item 4; P7's quant: "3 copper bots, 0 fills, perps-dependent, uninformative").
  - Changed. Engine: `engine/perptape.py` files every candle the daily refresh fetches into
    `data/meta/panel/perp_candles/<TICKER>.json` (union by ts, never pruned), files the current cache at the first
    slow tick (so 11-26 is kept before the 01:25Z refresh drops it), and on slow ticks spends at most 2 GETs walking
    each perp back to 130 days in 30-day windows: the daily request with an older window, no new endpoint; a perp
    stops at the floor, on an empty answer, or after 5 failed GETs (`_state.json`). The cache, `ctx.perp_hist` and
    the return value of `backfill` are unchanged (tested against the archive switched off). `config/fund.json`
    `perps.candle_archive`. `engine/panel.py`: `perp_candles(data)`, `perp_candle_coverage(data)`; `status.py` prints
    the span per perp. `engine/store.write_json` now writes `json.dumps` instead of streaming `json.dump` (same text,
    5 to 10 times faster: it was 58% of a replay tick). Backtester: history frames carry each traded perp's candle
    ENDING at the frame's hour (quoted as candles mode quotes it), perps-only hours are replayed so the bars have no
    holes, the sandbox is seeded with the candle history (cut at every frame by `PerpHistory(now=)`, re-tested with a
    bot that records the newest candle it sees), `--no-perps` gives the old mode, the report says on how many frames
    perps were present and what is assumed, and candles mode reads archive and cache together. 14 new tests (433
    pass); validate --strict and drill green.
  - Acceptance: `p3_natgas_shoulder_sell_m1 --mode history --series KXNATGASD` gives the same 48 fills, +$60.17 and
    t 3.98 with and without perps. Perp-priced files now trade: 12 of 14 run made fills.
  - First output (`research/notes/perps-in-history-2026-12-26.md`; 557 frames, 11-25 to 12-19, at most 16 close days,
    so nothing is evidence yet): 8 of the 12 files that traded LOSE. P7's copper ladder fair, +$489 live on three
    closes, nets -$240.42 on seven history closes and its `_m1` loses 7 of 7 (-$281.98, t -2.02). One lead:
    `p1_wti_ladder_perp_m1` +$562.01 on 12 of 16 close days, t 1.57, both halves positive, but 51% of its fills hit
    untraded-hour quotes and its two siblings lose. Gold ladder fair +$205.53, t 1.28, one day 66% of it. Notes left
    for P1, P6 and P7.
  - Live check (loop run started 19:05:53Z on this commit; CI green): the slow tick at 19:20:10Z filed 5,346 candles on
    12 perps and its two walk-back GETs added 666 older ones with no error. **The venue does serve candles older than
    30 days**: WTI now starts 10-27 02:00Z (was 11-26), Brent 11-16 16:00Z (its next chunk says whether that is its
    listing date). `_state.json`: 12 perps walking, 0 done, 0 tries. The slow tick took 69.0 s (68.5 s the one before).
    At 2 GETs a slow tick the walk ends in about 12 hours. One thing to watch: the hourly full-rescan tick that
    followed (19:22Z) took 162 s with 94 rate-limit answers, against 100 to 108 s for the seven before it. One sample,
    and the walk's GETs were in the tick before, so a link is not shown; if rescans stay over 130 s while perps are
    still `walking`, set `perps.candle_archive.calls` to 1.
  - Not done here: no bot was seated, changed or retired; no locked value touched.
- **2026-12-26 13:30Z — near-close frames: the last three hours of every ladder, every two minutes** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261226T1300Z-near-close-frames.md`. Commit `5e06d65a`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5.
  - Since the last run (5.7 h): engine clean (tick 308, 0 errors, CI green; one pages deploy of 30 failed). 31 bell
    jobs finished (12 trader, 8 PM, 7 quant, 4 engineering), 5 of 36 slots idle. **P3's PM seated P3-03** (the natgas
    last-hour NO bot, Rookie $5,000) at 07:15Z, then re-audited it on the grown history: 41 fills on 34 close days,
    2 lost, t 3.19 (was 4.49); cell +10.31c, t 3.98. Its quant pre-registered a per-event scorer and found the tool
    limit this run fixes. P1 and P8 each built and gated a Brent last-hour bot and seated neither. Engineering raised
    the recorder to 200/175 after its gate passed. Six other quant shifts: measured nulls. No fill since 05:29Z (the
    venue's commodity markets are shut until 12-27 23:00Z); AUM $1,000,257; ledger 290 fills, fees $355.
  - Why this one: the only lead lives in ONE quote an hour before the close and its edge is the size of the move
    between two recorded frames. The desk: "frames come every 30.6 min and none lies in 0.9-1.1 h, so the cell's 1.0 h
    quote cannot be replayed on recorded books"; 7 of 8 band rungs had left the band between 1.2 h and 0.75 h, the NO
    ask 9.6c dearer; displayed size bimodal. Yet the engine already re-quoted all 1,417 markets every 120 s and kept
    one frame in fifteen. Old item 2 (one-minute candles from Kalshi) needs untestable venue calls and has no size;
    keeping what the engine holds costs no call and is live for the first event P3-03 trades.
  - Changed: `engine/fine.py` (new), one wrapped call in `engine/runner.py`, `panel.frames(..., fine=True)`,
    `config/fund.json` `fine` block. On every live tick with an ok snapshot it writes the top of book with displayed
    size of every active quoted market within 3 h of its close (nearest first, at most 600 rows; a snaps row without
    `title`) and the tick's perps to `data/fine/<day>/<HHMMSS>.json.gz`; on slow ticks it files finished days lossless
    with the panel's encoding under `data/meta/panel/fine/` and deletes a raw day only when it is over 2 days old and
    its filed day decodes back to the same frames. No venue call; snaps, the panel's quotes, fills, marks and risk
    untouched; the default of `panel.frames` unchanged, so no study or backtest moved. Dry run on a real frame (12-23
    20:xxZ): 135 rows on 6 ladders, 5.5 KB, 6 ms. `scripts/cell.py` gained "Entry time on recorded books" (the cell at
    120, 90, 75, 60, 45, 30, 20, 10 minutes before the close: days, net, rungs in the band, mean mid, displayed
    size); `status.py` prints coverage; roles/_COMMON.md and pods/P3/NOTES.md say what it is and is not. 9 new tests
    (405 pass); validate --strict and drill green.
  - Audit measurement, nothing built (`research/notes/calibrated-null-last-hour-2026-12-26.md`): against the null
    "the quote is right" (20,000 draws, nested rungs drawn together) the natgas cell has p 0.002 on 44 close days
    (0.02 after its 12 looks), Brent p 0.08, WTI 0.41. So natgas keeps its probe seat, **the Brent "lead" in the
    07:00Z entry was overstated** (t 2.76 is not a p-value here), and a cell must clear about +2c before it shows
    anything, because the null itself loses that to the ask and the fee.
  - Live check: the loop run that started 13:15:48Z runs the commit; `health.json` at 13:20:05Z (fast tick) carries
    `stats.fine = {rows: 0, wrote: 0}`, errors none. Zero rows is right for a Saturday: nothing closes within 3 h
    while the venue's commodity markets are shut. NOT yet seen live: a written frame and a filed day. Next run: after
    12-27 23:00Z `python3 scripts/status.py` must show raw frames about two minutes apart, and after the first UTC
    midnight a filed day; if `stats.fine` shows `err` or `failed`, fix that before anything else.
  - Not done here: no bot was seated or changed; P3-03 stays on the slow clock (the gate's churn test decides clocks);
    `backtest.py` cannot replay the fine frames yet (item 3, with the design).
- **2026-12-26 07:00Z — one cell, checked properly: `scripts/cell.py`, the last-hour shoulder series by series,
  and a seatable natgas bot** (Fable). Prompt: `ops/IMPROVE/prompts/20261226T0650Z-cell-drilldown-and-last-hour-shoulder.md`.
  Commit `7ff73748`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 2 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5.
  - Since the last run (5.7 h): engine clean (tick 296, 0 errors; history 14,110 of 19,686 rungs candled, 696,150
    candles, 5,576 queued). 30 bell jobs finished (11 trader, 9 PM, 6 quant, 4 engineering): nothing seated,
    nothing retired; P8-05 took ten maker fills (+$0.24); AUM $1,000,253. Engineering built the energy funding
    rule inert and made slow ticks re-quote instead of re-scan. Quants: six shifts, six pre-registered nulls or
    "measurement only" (P1 basis and PIT, P2 lead-lag, P5 decided barriers, P6 longshot carry, P8 scorer). P3,
    which owns the one lead, had no shift (its PM and quant were deferred to 07:00Z and 07:26Z). Nothing is broken; the bottleneck is turning a scanned cell into a
    checked claim and a seat.
  - Why this one (old item 4, and what it found): validating a cell took P3 five scripts in two days and still
    left open whether the natgas lead is natgas or everything. `scripts/cell.py` answers it in 6 s for any cell: one
    observation per rung at the last frame in the window, taker fee, nested rungs one bet, close days as the unit;
    per series with both halves; the pool by close day; the mirror cell on the other side of the ladder; the same
    pool 1, 2, 3 and 6 h out; placebo series apart; recorded books with displayed size; a verdict fixed in code
    (under 20 days, LOSES, no losing day, t under 2, one half only, or "holds on candle quotes ... not a seat on
    its own"). 8 new tests (376 pass); validate --strict and drill green. Nothing in engine/, fund/ or data/.
  - First output (`research/notes/last-hour-shoulder-2026-12-26.md`, 12 variants looked at and listed): natgas NO on
    10-25c at the last hourly quote **+12.39c, t 12.2, 35 events, 1 loss, halves alike**; +1.69c two hours out and
    negative at 3 h and 6 h, so it is the last quote only; the mirror is +1.58c (t 0.30), so it is one-sided, not a
    width error; one event on a 5-8c spread loses 84c and takes t to 3.4. Brent +9.96c (t 2.76, 1 loss in 28).
    Gold, silver, copper: right sign, t 0.3 to 1.2. Without natgas the pool is t 1.20: **not a fund-wide edge**
    (item 4's bar was 3 series; it holds on 2). WTI, which settles at 2:30 PM ET, is calibrated in the same cell
    (-2.45c, hit 17% on a 16.6c mid), which argues against a candle artefact. Recorded books: 500 contracts shown
    at the quote on every rung the cell touched (history mode assumes 20).
  - The bot: `strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py`, P3's gated file narrowed to that (10-25c, window
    0.6-1.25 h, kill rule on realised net by event instead of a leave-one-out prong that fired before any fill).
    `admit.py --parent` SHIP. History mode: 36 fills on 29 close days, 28 won, 1 lost, t 4.49, out-of-sample half
    +19.63 (the parent: t 1.83). Snaps: 8 fills, +$89.73 on 4 events. m1 is the fourth variant on the idea and was
    chosen after seeing the others, so only forward events count. READY TO SEAT is in pods/P3/NOTES.md with the
    command; **not seated by this run** (the PM's call; no natgas daily closes before 12-28 22:00Z).
  - Also: notes for P1 (Brent lead), P6, P7 (no edge on copper; its wing cell now has losses), P8 (which side of
    a shoulder quote loses in the last hour; three orphaned merge-conflict markers removed from its NOTES).
- **2026-12-26 01:00Z — a bot on Kalshi's own four months: `backtest.py --mode history`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T0055Z-backtest-on-kalshi-history.md`. Commit `3e2f8739`. Scores then: engine 8 · data
  7 · realism 6 · models 2 · velocity 6 · honesty 9 · competitiveness 3 · on track 4. History frames carried size 0,
  so no bot could be replayed on the 60 closes on disk (9 quant shifts, 0 seats). `--mode history` streams
  `panel.history_frames` through the real engine with ONE stated assumption (20 contracts displayed a side), results
  shown at the venue's settle time, taker fills only, P&L per event and per close day, and a verdict line that can say
  LOSES, "not evidence yet", "not told apart from luck" or "quotes-only evidence". First use: P3's gated natgas file
  +$86.76 on 27 close days, t 1.83 ("not told apart from luck") where the desk's rung-weighted study said +14c; the
  10-25c variant t 3.32. `calibration.py --history` reads 27,734 observations on 773 events.
- **2026-12-25 19:10Z — history from Kalshi itself** (Fable). Prompt: `ops/IMPROVE/prompts/20261225T1850Z-history-from-kalshi.md`.
  Commits `fab3e181`, `32ae21a1`. Scores then: engine 8 · data 5 · realism 6 · models 2 · velocity 5 · honesty 9 ·
  competitiveness 3 · on track 3. Every note ended "n = 3 closes". `engine/history.py` (live fast ticks, at most 24
  public GETs and 15 s a tick, halts on a candle it cannot parse) files every settled rung of 16 daily and weekly
  series for the 120 days before the first frame, with result, settle time and print, and the hourly closing
  bid/ask of each traded rung; readers `panel.history_frames` / `history_markets` / `prints`; `calibration.py
  --history`. Verified live: 27,713 settled markets on 787 events back to 2026-08-22. A bug the tests caught: a
  local named `history` in `run_tick` shadowed the module (now `venue_history`).
- **2026-12-25 13:00Z — the permanent panel** (Fable). Prompt: `ops/IMPROVE/prompts/20261225T1249Z-permanent-panel.md`.
  Commit `3b1383bb`. Scores then: engine 8 · data 5 · realism 6 · models 2 · velocity 5 · honesty 9 ·
  competitiveness 4 · on track 3. Raw frames were deleted after 7 days and results after 30, so the sample could
  never grow. `engine/panel.py` files each finished UTC day of frames lossless (`data/meta/panel/quotes/`) and every
  result (`outcomes/`), prunes raw frames only once the day file reads back, and `panel.frames()` / `outcomes()`
  serve raw and panel as one history (about 110 MB a year). Raw retention 7 -> 14 days.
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
