# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-26 13:30Z)
1. **Follow the natgas lead to a verdict, now with the minute it bought.** P3-03 (seated 07:15Z, Rookie $5,000, slow
   clock) trades first on 12-28 about 20:45Z; settle 22:00Z. Then: score every forward event on the recorded books
   (fills, size got against size shown, net by event, P3's pre-registered scorer), read the new entry-time table of
   `cell.py` (which minute had rungs in the band, at what mid, with what size) and say plainly if a kill rule fires.
2. **`cell.py` prints a p-value that fits the payoff.** A t of the daily mean is no p-value on a short-tail cell (P3's
   quant, 12-26). Add the calibrated-price null (one uniform draw per event decides its nested rungs; statistics: the
   pooled daily mean and the losing-day count), multiply by `--tried`, and let the verdict use it. The case, measured
   this run (`research/notes/calibrated-null-last-hour-2026-12-26.md`): natgas p 0.002 (0.02 after 12 looks), Brent
   p 0.08, WTI 0.41, and the null itself sits at about -2c. Also from the desk: `--h` takes the newest frame in the
   window (so `--h 5-7` is the 5 h candle: offer the frame nearest the centre), and the mirror band is (lo, hi]
   against [lo, hi) elsewhere.
3. **A bot on the near-close frames: `backtest.py --mode snaps --fine`.** Needs real frames to test (first ones 12-27
   23:00Z on). Design worked out this run: complete each fine frame with the rows of the latest full frame that are
   still open, flagged `stale` (marks kept, offered to no bot); give fine rows their `title` from that frame; drop a
   fine frame at the time of a full one. Two costs to solve first: `ledger_snaps` builds a full `resolved` dict per
   frame (30,000 results times thousands of frames) and holds every frame in memory, so stream it and pass only new
   results, and let `--series` drop fine frames with no rung of the bot's series. Then the gate's churn test can
   compare the fast and slow clocks on real last hours instead of the sim.
4. **Perps in history mode.** `backtest.py --mode history` has no perp quotes, so every bot that prices from a perp
   `ref` makes 0 fills there (P4-05, P4-06, P8-03; P7's quant today: "3 copper bots, 0 fills, perps-dependent,
   uninformative"). Merge the hourly perp candles into the history frames, cut at each step, take the perp candle
   cache back 120 days (it starts 11-26), and give the sandbox the earlier frames in replay modes.
5. **Measured depth, from the near-close frames.** History mode ASSUMES 20 contracts a side. Within a week the fine
   frames hold the displayed size of every rung by series, band and minutes to close: make the median the default
   depth per series and report the share of quotes under 10 contracts (P3 measured a bimodal 500 or under 10).
6. **The last hour of the HISTORY at one-minute resolution** (Kalshi's 1-minute candles for the last two hours of each
   daily close, natgas and Brent first, in `engine/history.py`). Lower now that forward frames exist, but still the
   only way to see 110 days of closes finer than an hour. Needs venue calls this session cannot test.
7. **The gate asks for real-data evidence**: `admit.py` / the PM seat check print the `cell.py` and history verdicts
   for a ladder bot and refuse READY TO SEAT on "LOSES"; a THESIS kill rule that already fires on the history is
   flagged at the gate.
8. **Markouts and stated-vs-delivered attribution per bot** in `status.py` and the weekly report (ledger today: 290
   fills, $355 of fees against +$257 of fund P&L; 30 maker fills).
9. **Brent's last hour is NOT a lead yet** (p 0.08 against the calibrated null; P1 and P8 each gated a bot and
   seated neither: right). Re-run weekly; KXNATGASW (15 closes, same claim) reopens about 2027-01-28.
10. Perp funding rule (built inert; apply at a week boundary), a basis and ladder-bias tool, a shared ladder fit in
    the SDK, keyless EIA feeds, dispatcher re-measure (22 of 144 bell slots idle in the last 24 h).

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
