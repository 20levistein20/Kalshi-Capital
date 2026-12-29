# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-29 07:05Z)
1. **Check the tool against the ledger, and the perps-first fix on a slow tick.** (a) Seen live on four fast ticks
   (`ref_ts - ts` -0.8 s, `at.perps` 1.2 to 1.8 s); confirm the same on slow ticks and that `backtest.py --mode fine
   --days 1` shows the "perp ahead" share falling from 07:26Z on 12-29. (b) P4-07's first live taker fill (12-29 02:59Z, 110 NO at 0.90 on
   KXAAAGASD-26DEC29-3.3300) and P3-04's first window (12-29 about 20:45Z) against `--mode fine` on the same day: the
   same fills at the same minutes and prices, or find out why before any desk leans on the mode.
2. **The 15-minute platinum and palladium markets on honest clocks.** About 190 closes a day, 1c spread, up to 53,634
   contracts an event; P6 killed the perp-ref model on the old frames (it wins only with an index newer than the
   quote). From 12-29 the frames hold an index OLDER than the quotes: re-run `fine15m_perp_ref_probe.py` and P6's
   Brier script at 6+ minutes left on 500+ events, and measure with `at` how long the quote takes to follow the index
   (P6: inside about 90 s). If the answer is "under 20 s", no two-minute bot has an edge there and the family is
   closed with a number; if it is longer, a bot through `admit.py`. One cell to re-test, not to trade: mid 40-60c with
   11-15 minutes left settled YES on about 20% of 20 events.
3. **The bot's clock is the tick's start, its fill 30 to 70 s later.** `ctx.now` is stamped before the fetch, so a
   bot on a 15-minute market believes it has up to a minute more than it has, and the two-minute cadence is really
   "decide on quotes 2 to 70 s old". Give `ctx` the decision instant (or stamp fast ticks after the fetch) without
   moving the slow-tick schedule, and fetch the near-close markets last so their quotes are the freshest.
4. **Prints in the near-close frames, so a maker can be replayed.** P8-05 and P8-06 (fast makers) are the only bots
   that fill often (26 maker fills, 0 fee) and no mode can replay them. `engine/fine.py` should keep the tick's prints
   for its markets in a sidecar of their own (the panel's day encoding drops frame-level keys), then `--mode fine`
   passes them to the broker.
5. **The near-close window keyed on the settle instant** (`ops/requests/P1-fine-window-wti-settle-time.md`): KXWTI
   carries `close` 23:30Z and settles at 19:30Z, so the fine frames record only a decided ladder (0 two-sided rungs in
   49 frames) and the hour that matters is held at 30-minute frames. Per-series settle offset in config, exposed in
   the market record for `cell.py` and `--mode fine`.
6. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict, the `cell.py`
   verdict and the fine verdict, refuse READY TO SEAT on "LOSES" or "TRUNCATED", and for a file that reads the perps
   want the `--perp-lag 1` run positive too. Also the cheapest way to get the 5 pre-fix history records re-run.
7. **`cell.py` prints a p-value that fits the payoff** (the calibrated-price null times `--tried`); `--h` should take
   the frame nearest the window centre.
8. A `stale_ref` flag on a perp whose `ref` stops moving while `open == 1` (the rest of P6's request); bandit second
   step (booked against settled, a second level under `ladderfair`); replay speed (fine mode 30 ms a tick; six
   whole-universe replays at once ran this session out of memory: one at a time, with `--series`).
9. **Markouts and stated-vs-delivered per bot** in `status.py` and the weekly report (367 fills, $356 of fees), with
   `edge_n` counted in independent settled positions, not lots (CRO, LESSONS batch 11).
10. Dispatcher: measure which job kinds produced a seat, a retirement or a measured null per session since 12-28
    19:07Z. Also: the sandbox allocator still moves capital in a replay, perp funding rule (built inert), keyless EIA
    feeds, monthly power ladders, KXNATGASW reopens 2027-01-28.

For the owner (not changeable by this loop):
- **Every paper fill before this fix by a bot that reads the perps (291 of the ledger's 292 event-contract taker
  fills) was priced with an index 18 to 68 s newer than the quote it took.** How much of the booked P&L that is cannot
  be measured from the old ticks, and the ledger is not restated (only the engine writes it). The W51 and W52
  rankings and both crowns stand on fills made that way. If you want the competition restarted from the fix, that is
  yours to say.
- The session network allowlist blocks `api.elections.kalshi.com` and `external-api.kalshi.com`, so no session can run
  a public read against the venue. Allowing those two hosts (Settings > Capabilities) would let a run check an API
  shape in seconds.
- The bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a session starts on (it did again
  today). `git fetch origin main && git rebase origin/main` works; the dispatcher does it itself.
- The King's share: the queue serves every desk's due jobs first, so the King gets about 1.6x an ordinary desk's
  shifts, not the literal 4x. Say so if you want it literal.
- The bot ladder runs on bid marks, a noise trigger for a one-subject book in its last hour (LESSONS, P8-03). A locked
  value: the case is in LESSONS.md, the decision is yours. It matters for P3-03 and P3-04.
- `ops/requests/P4-broker-mark-decay.md` has waited since 12-24 for a decision only you or the CRO can make (mark a
  closed, unresolved leg at last x 0.9, or at last: `execution.closed_haircut`).

## Runs
- **2026-12-29 07:05Z — the perp index is never newer than the quote a bot is filled at** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261229T0650Z-no-signal-newer-than-the-quote.md`. Commit `616e486c`.
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 5 before this run, 6
    after · live models 3 · research velocity 6 · honesty of measurement 8 · competitiveness of the desks 3 · on track
    to a real edge 4.
  - Since the last run (5.5 h): engine clean (tick 436; 167 ticks, 0 not ok, 0 errors, longest gap 178 s). 11 bell jobs
    finished (7 quant, 2 trader, P8's evolve, the CRO's batch 11 post-mortems), none failed. Seated: P8-06 (inventory
    skew fork of P8-05). Retired: P2-04 idle. 2 new fills (a P8-05 maker fill; P4-07's first, 110 NO at 0.90 on the AAA
    gasoline ladder); 6 bots live; AUM $1,000,188; 367 fills, fees $356. Last run's mode was used within hours by P1
    (first crude closes on two-minute books), P5 and P6. Old backlog item 1 (the 15-minute metals model) was built
    by Quant P6 in one shift and **killed by its author**, who found why it won.
  - What the audit found (P6's request, reproduced here): a live tick fetched the event quotes first and the perps
    last, and stamps the frame at the tick's start. On 10,278 open perp rows `ref_ts - ts` is +26.1 s at the median
    (p10 +17.8, p90 +68.2), and `ref_ts` sits within 0.5 s of the moment the perps were fetched. So every bot that
    prices a rung from a perp saw an index up to a minute newer than the quote the paper broker filled it at: 291 of
    the ledger's 292 event-contract taker fills. Near a close it is the whole result: P6's model takes +14.5c a
    contract with the frame's own `ref` and loses 11.4c with the frame before.
  - Changed (`engine/fetch.py`, `engine/runner.py`, `engine/panel.py` docstring, `scripts/backtest.py`, two test
    files, roles/_COMMON.md, STRATEGY_GUIDE.md; no data, fund, strategy or locked value): (1) the perps (markets and
    books) are the FIRST thing a tick fetches, so every perp field is older than every event quote of the tick; a
    perps failure still never costs the tick. (2) `stats.at` and the `ticks.jsonl` row carry when each fetch stage
    ended. (3) `--mode fine` prints a `perp clock` line (how many replayed ticks hold an index newer than their
    quotes, and the median lead), takes `--perp-lag N` (each tick gets the perps of the recorded tick N before it),
    and marks the verdict of a perp-reading file on such frames `[UPPER BOUND: ...]`. 11 new tests (506 pass);
    validate --strict and drill green; fine mode at lag 0 gives the fills it gave before (natgas fast file: 3 fills,
    +$23.68).
  - First output (`research/notes/perp-clock-first-output-2026-12-29.md`), through the real engine on 12-27 to 12-29:
    the 15-minute perp-ref probe **+$77.55 at lag 0, -$529.98 at lag 1** (55 close times, t -3.27); the WTI ladder
    file's closed bets +$19.77 against -$17.55 (one close day: an example, not evidence); the natgas shoulder file,
    which reads no perp, identical in both. 572 of 574 replayed ticks held an index newer than their quotes.
  - Not done here: the frame `ts` and `ctx.now` are still the tick's start (item 3); `--mode snaps` has the same
    order in its old frames and no lag option (one frame back is 30 minutes); no ledger figure was restated; no bot
    was seated, changed or retired.
  - Seen live before this run ended: the engine loop that started 07:26Z runs the new code. Its first four ticks
    (07:26 to 07:32Z) are ok with 0 errors, 11 perps and 11 books; the perps were complete 1.2 to 1.8 s after the
    fetch began and the scan 9.7 to 11.7 s; `ref_ts - ts` is **-0.8 s on every open perp** (it was +26 s): the index
    is now older than the tick's start and than every quote beside it. CI green on both commits.
- **2026-12-29 01:15Z — a bot on the recorded two-minute books: `backtest.py --mode fine`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261229T0050Z-backtest-on-two-minute-books.md`. Commit `3c2659b5`. Scores then: engine 8 · data 8
  · realism 6 · models 3 · velocity 5 · honesty 8 · competitiveness 3 · on track 4. P3-03 (slow clock) got one tick
  inside its first window and made 0 fills on a day every band rung settled NO; no mode had a fast clock or two-minute
  frames, and three desks were replaying near-close frames by hand. `--mode fine [--series ..] [--clock fast|slow]`
  merges the 30-minute frames with the near-close frames and runs the real engine with the live loop's `fast="auto"`,
  at the recorded displayed size, results at their settle time; the verdict's unit is the close day, or the close
  time for markets that close many times a day. First output (`research/notes/fine-mode-first-output-2026-12-29.md`):
  natgas 12-28 slow file 0 fills (as live), fast file 3 fills +$23.68; the 15-minute favourite probe 65 of 69 at 94c,
  -$13.53: calibrated. Not there: prints (takers only), latency. 913 whole-universe ticks in 27.8 s.
- **2026-12-27 07:35Z — the research bandit counts close days, not bots or rungs, and reads the history** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261227T0700Z-bandit-unit-is-the-close-day.md`. Commit `799cd07`. Scores then: engine 8
  · data 8 · realism 6 · models 3 · velocity 6 · honesty 8 · competitiveness 3 · on track 4. `ladderfair` stood at
  Beta(6, 1) and took 35.7% of all Thompson picks on what was really four close days (booked -$211) while its history
  replays (WTI t 0.41, gold t -2.14) never reached the bandit. Every counted position is now filed under its settle
  day, a family's bots pooled per day as ONE observation, an arm moves only with 3 close days, and each post-fix
  history record with 20+ close days adds 2 observations at 0.5 + t/8. Result: `ladderfair` Beta(7.34, 4.66), share
  35.7% -> 2.6%; the ten families with no evidence 9 to 10% each.
- **2026-12-27 01:40Z — replays stopped for good at their first losing weeks, and said nothing** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261227T0125Z-replays-stopped-at-first-losing-week.md`. Commit `5c019d5`. Scores then: engine 8
  · data 8 · realism 6 · models 3 · velocity 6 · honesty 8 · competitiveness 3 · on track 4. In a one-bot sandbox the
  weekly cull and death by ranking always pick the bot, so every replay over 7 days was "P&L to the first losing
  Sundays". Both ranking rules are now off inside a replay (`--keep-cull`), a retirement prints "RETIRED IN THIS
  REPLAY" and "[TRUNCATED]". Re-run on the full window: the WTI lead closed (46 close days, t 0.49), gold loses (69
  days, -$1,093, t -2.14), six of nine ladder-fair files lose; the natgas shoulder unchanged (41 days, t 3.98).
- **2026-12-26 19:00Z — perp candles kept for good, and perps in `backtest.py --mode history`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T1850Z-perp-candles-for-good-and-perps-in-history.md`. Commit `870ff6bd`. Scores then:
  engine 8 · data 7 · realism 6 · models 3 · velocity 7 · honesty 9 · competitiveness 3 · on track 5. The daily
  refresh REPLACED the candle cache with the last 30 days; every candle is now filed in
  `data/meta/panel/perp_candles/` and each perp was walked back as far as the venue serves (gold and silver to 09-10,
  WTI 10-14). History frames carry each traded perp's hourly candle, so perp-priced ladder bots trade there.
  `store.write_json` 5 to 10 times faster. First output: 8 of 12 perp-priced files lose on 16 close days.
- **2026-12-26 13:30Z — near-close frames: the last three hours of every ladder, every two minutes** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T1300Z-near-close-frames.md`. Commit `5e06d65a`. Scores then: engine 8 · data 7 ·
  realism 6 · models 3 · velocity 7 · honesty 9 · competitiveness 3 · on track 5. `engine/fine.py` writes the top of
  book with displayed size of every quoted market within 3 h of its close on every live tick (no venue call), files
  finished days lossless, and `panel.frames(fine=True)` reads them; `cell.py` gained the entry-time table. Also
  measured: against a calibrated-price null the natgas cell has p 0.002 (0.02 after 12 looks), Brent 0.08, WTI 0.41,
  so the Brent "lead" was overstated. Seen live from 12-27 (874 frames by 12-29).
- **2026-12-26 07:00Z — one cell, checked properly: `scripts/cell.py`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T0650Z-cell-drilldown-and-last-hour-shoulder.md`. Commit `7ff73748`. Scores then: engine
  8 · data 7 · realism 6 · models 2 · velocity 7 · honesty 9 · competitiveness 3 · on track 5. One command scores a
  cell (series, band, side, horizon) net of the taker fee with nested rungs as one bet and close days as the unit, by
  series and half, with the mirror cell, other horizons, placebo series, recorded books and a verdict fixed in code.
  First output (`research/notes/last-hour-shoulder-2026-12-26.md`): natgas NO on 10-25c at the last hourly quote
  +12.39c, t 12.2, 35 events, 1 loss, one-sided, last quote only; Brent +9.96c (later p 0.08: not a lead); gold,
  silver, copper not told apart from luck; WTI calibrated. The bot `p3_natgas_shoulder_sell_m1` (SHIP; seated by P3's
  PM as P3-03 the same day).
- **2026-12-26 01:00Z — a bot on Kalshi's own four months: `backtest.py --mode history`** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261226T0055Z-backtest-on-kalshi-history.md`. Commit `3e2f8739`. Scores then: engine 8 · data 7
  · realism 6 · models 2 · velocity 6 · honesty 9 · competitiveness 3 · on track 4. Streams `panel.history_frames`
  through the real engine with ONE stated assumption (20 contracts displayed a side), results shown at the venue's
  settle time, taker fills only; reports P&L per event and close day, the t of the daily mean and a verdict line.
  `calibration.py --history`: two cells pass Bonferroni with losing events, both natgas NO at 10-25c (0-2 h +12.73c,
  t 11.1; 2-6 h +9.29c, t 5.1). P3's gated file: 27 close days, t 1.83, "not told apart from luck".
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
