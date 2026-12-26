# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-26 07:00Z)
1. **Follow the natgas lead to a verdict.** `p3_natgas_shoulder_sell_m1.py` is gated and READY TO SEAT in
   pods/P3/NOTES.md (the PM's call). Next run: is it seated; from 12-28 22:00Z score every forward event on the
   recorded books (fills, size got against size shown, net by event) against the history numbers (+12.4c, 1 loss
   in 35), and say plainly if its kill rule fires. If no PM shift has ruled on it by then, see "For the owner".
2. **The last hour at one-minute resolution.** The lead lives in ONE hourly quote (+12.4c at 1 h, +1.7c at 2 h), so
   nobody knows whether to enter at 90, 60 or 20 minutes. Let `engine/history.py` also file 1-minute candles for
   the last two hours of each daily close (natgas and Brent first) and give `cell.py` a `--h` finer than an hour.
3. **Perps in history mode.** `backtest.py --mode history` has no perp quotes, so every bot that prices from a perp
   `ref` makes 0 fills there (P4-05, P4-06, P8-03 and P8's m4: 0 fills each). Merge the hourly perp candles into
   the history frames (reuse `candle_replay`'s quote and seed, cut at each step), take the perp candle cache back
   120 days, and give the sandbox the earlier frames (`ctx.history`) in replay modes.
4. **Measured depth for candle quotes.** History mode ASSUMES 20 contracts a side; `cell.py` now reads 500 displayed
   on the recorded shoulder rungs. File candles for a few RECORDED days and compare each hourly closing quote with
   the recorded book at the same minute: median displayed size by series, band and hours to close becomes the
   default depth, and the match rate says whether a closing quote is executable.
5. **The gate asks for real-data evidence**: `admit.py` / the PM seat check print the `cell.py` and history
   verdicts for a ladder bot and refuse READY TO SEAT on "LOSES"; a THESIS kill rule that already fires on the
   history (the parent shoulder bot's leave-one-out prong) is flagged at the gate.
6. **Brent's last hour** (+9.96c, t 2.76, 28 events, one loss): P1's to build; re-run `cell.py` weekly, and pool the
   four non-natgas 5 PM dailies (now t 1.20) until they clear t 2 or fade. Untested look for P3: natgas at 6 h,
   YES on 75-90c, +10.36c, t 3.45.
7. **Markouts and stated-vs-delivered attribution per bot** in `status.py` and the weekly report.
8. **A basis and ladder-bias study tool** (`scripts/basis.py`) and **a shared ladder fit in the SDK** (`ladder_fit`).
9. **Perp funding rule** (`ENG-perp-funding-rule`; Engineering has built it inert; apply at a week boundary).
   **Capital at work**: 6 live bots, ten maker fills (+$0.24) since 12-25 02:16Z; re-measure after the perps
   reopen (12-27 23:00Z).
10. Recorder full coverage, keyless EIA feeds, a `--from/--to` window for snaps, dispatcher re-measure.

For the owner (not changeable by this loop):
- **Who seats when a desk does not.** P3's standing rule is "seat nothing without an edge against the ladder's
  leave-one-out fit", a test that a claim about a whole shoulder against the print cannot pass. Its PM has not had
  a shift since the lead was built (12-25 23:26Z; the next was due 07:00Z today), so nothing has been refused yet.
  This run handed over a gated bot and the case and seated nothing, because seating is the PM's job. If you want
  this loop to seat a capped Rookie itself when a desk has not ruled on a READY TO SEAT line within a day, say so.
- **17 of 144 bell slots in the last 24 h ran nothing** (31 the day before; 45 to 50 earlier). Code cannot fix it.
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
  That is a locked value: the case is in LESSONS.md, the decision is yours. It matters more now: a NO book bought
  an hour before the close is marked at the NO bid until it settles.

## Runs
- **2026-12-26 07:00Z — one cell, checked properly: `scripts/cell.py`, the last-hour shoulder series by series,
  and a seatable natgas bot** (Fable). Prompt: `ops/IMPROVE/prompts/20261226T0650Z-cell-drilldown-and-last-hour-shoulder.md`.
  Commit: see `git log --grep "cell.py"` (the hash is not known when this line is written).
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
