# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-29 13:10Z)
1. **A row for every market whose volume moved, on every tick.** The maker replay (`--prints`) sees a market more than
   3 h from its close only every 30 minutes and counts only trade-throughs there, and that is where the live maker
   fills (all 10 of P8-05's fills in the last window; the replay found 7, two of them identical). The tick already
   re-quotes the whole universe: `engine/fine.py` should also keep the top of book, `vol` and `last` of any market
   whose `vol` changed since the last tick (about 5,000 rows a day), so every volume step has a two-minute book before
   it. Then keep the tick's REAL prints (22 markets are fetched every tick, 200 on slow ticks) in a sidecar and let
   `--prints real` use them where the tape is complete; the volume rule stays for the rest.
2. **The 15-minute platinum and palladium markets, taker side, on honest clocks.** The maker side is closed (this run:
   -19c a contract, t -8.7 on 77 close times) and P6 killed the perp-ref model on the old frames. From 12-29 07:26Z
   the frames hold an index OLDER than the quotes: re-run `fine15m_perp_ref_probe.py` and P6's Brier script at 6+
   minutes left on 500+ events (about 12-31), and measure with `at` how long the quote takes to follow the index. If
   the answer is "under 20 s" the family is closed on both sides with a number.
3. **Check the tool against the ledger at the next closes.** Done for P4-07 (its one live fill, 110 NO at 0.90, is the
   one fill of `--mode fine`, with or without `--prints`). Still open: P3-04's first window (12-29 about 20:45Z)
   against `--mode fine`; the perps-first fix on a slow tick and the "perp ahead" share falling from 07:26Z; the first
   WTI close recorded with Engineering's `st` (12-29 19:30Z: two-sided rungs in the fine frames of 18:30 to 19:30Z).
4. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict, the `cell.py`
   verdict and the fine verdict, refuse READY TO SEAT on "LOSES" or "TRUNCATED", want the `--perp-lag 1` run positive
   for a file that reads the perps, and for a post-only file both `--prints` runs (MAKER-821 was READY TO SEAT on a
   book the replay fills once in 2.5 days).
5. **The bot's clock is the tick's start, its fill 30 to 70 s later.** `ctx.now` is stamped before the fetch; give
   `ctx` the decision instant and fetch the near-close markets last so their quotes are the freshest.
6. **Capital at work.** Six bots hold $17.5k of $1,000,000 and five of them made 3 fills in three days. Measure per
   desk the capacity of what it has proven (displayed size x fill share x closes a day) and let the dispatcher send
   quant shifts to the series with the most volume and no model (KXAAAGASM 212k contracts a day at a 1c spread,
   KXAAAGASW 104k, KXDIESELW 70k, KXGOLDW 38k) before another null on a 3,000-contract ladder.
7. **`cell.py` prints a p-value that fits the payoff** (the calibrated-price null times `--tried`); `--h` should take
   the frame nearest the window centre.
8. **Markouts and stated-vs-delivered per bot** in `status.py` and the weekly report (367 fills, $356 of fees), with
   `edge_n` counted in independent settled positions, not lots (CRO, LESSONS batch 11); the broker drops a resting
   order at its expiry tick before reading that tick's prints (LESSONS, P6-05).
9. Bandit second step (booked against settled, a second level under `ladderfair`); replay speed (a whole-universe fine
   replay is 60 s for a maker file: run one at a time, with `--series`).
10. Dispatcher: which job kinds produced a seat, a retirement or a measured null per session since 12-28 19:07Z. Also:
    the sandbox allocator still moves capital in a replay, perp funding rule (built inert, waits for the CRO), keyless
    EIA feeds, monthly power ladders, KXNATGASW reopens 2027-01-28.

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
- **2026-12-29 13:10Z — a post-only bot can be replayed: resting orders filled from the frames' volume steps** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261229T1300Z-maker-replay-on-volume-steps.md`. Commit: see `git log` ("Fable
  improvement: maker replay").
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 6 before this run, 7 after · honesty of measurement 8 · competitiveness of the desks 3 · on track
    to a real edge 4.
  - Since the last run (5.9 h): engine clean (tick 448; 184 ticks, 0 not ok, 0 errors, longest gap 149 s; the perps are
    fetched first on every tick). 9 bell jobs finished, none failed: 4 quant shifts (measured nulls and freezes before
    the 12-30/12-31 prints; one mutant gated, MAKER-821), 3 trader, P7's PM letter ("the crown went to a flat desk"),
    Engineering's WTI settle-instant window. No seat, no retirement, 0 new fills; 6 bots live on $17.5k of the
    $1M; AUM $1,000,189; 367 fills, fees $356. Backlog item 1b checked in the audit: P4-07's one live fill (110 NO at
    0.90) is exactly the one fill `--mode fine` makes on that day.
  - What the audit found: the only fee-free lane is the maker lane and it is the only one that fills (P8-05: 25 of
    the 28 fills the six live bots have made, +$17.20, $0 fees), yet no replay mode could fill a resting order: `--mode fine` gave the broker
    no prints. P8 wrote three times that "the only test is live fills", seated P8-06 blind (a clone by the broker's
    tie-break), and holds MAKER-821 READY TO SEAT with no replay. The frames already keep `vol` and `last` per row:
    14,017 volume steps in three days.
  - Changed (`scripts/backtest.py`, `tests/test_backtest_fine.py`, roles/_COMMON.md, roles/QUANT.md, STRATEGY_GUIDE.md;
    no engine, fund, data, strategy or locked value): `--mode fine --prints volume|strict` (default off: unchanged).
    One print per market per tick from the step in `vol`, side from `last` against the PREVIOUS book; `volume` at the
    last trade's price behind the displayed queue, `strict` only on a trade through the order's price (half a tick
    against the maker); steps between frames more than 300 s apart are trade-through only. A `prints` line with the
    measured error, the maker fills listed in the JSON, a verdict suffix. 5 new tests (529 pass); validate --strict and
    drill green.
  - Measured against the ledger's real print tape (`research/notes/code/synthetic_prints_vs_tape.py`, 281 complete
    intervals): the volume rule finds 74% (YES) and 83% (NO) of the intervals in which a bid really was hit, 3% false;
    for a joining bid it counts 115% / 162% of the contracts and strict 63% / 89% (a bracket); for an improving bid the
    two are one rule (112% / 148%). 45% of intervals trade at several prices or on both sides.
  - First output (`research/notes/maker-replay-first-output-2026-12-29.md`): (1) P8-05's file 7 maker fills / 36
    contracts against 10 / 50 live in the same window, two fills identical to the lot and the cent; (2) P8's mutants:
    m2 6 fills, **m3 (MAKER-821) 1 fill of 1 contract in 2.5 days**; (3) a passive joining maker on the 15-minute
    platinum and palladium markets **loses 19c a contract at a zero fee: -$466 (volume) and -$473 (strict) on 247 and
    237 fills, 77 close times, t -8.7 and -9.0**, both metals, both halves. That family is closed for a two-minute
    engine on the maker side with a number, before anyone seated it. Notes left for P8 and P6.
  - Not done here: real prints in the frames and two-minute rows for markets far from their close (backlog 1: the
    replay misses the live fills made there); no bot was seated, changed or retired; no ledger figure restated.
- **2026-12-29 07:05Z — the perp index is never newer than the quote a bot is filled at** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261229T0650Z-no-signal-newer-than-the-quote.md`. Commit `616e486c`. Scores then: engine 8 ·
  data 8 · realism 5 -> 6 · models 3 · velocity 6 · honesty 8 · competitiveness 3 · on track 4. A live tick fetched the
  event quotes first and the perps last and stamps the frame at its start: on 10,278 open perp rows `ref_ts - ts` was
  +26.1 s at the median, so every bot that prices a rung from a perp saw an index up to a minute newer than the quote
  it was filled at (291 of the ledger's 292 event-contract taker fills; found by Quant P6). The perps are now the
  FIRST thing a tick fetches; `ticks.jsonl` carries `at` (when each fetch stage ended); `--mode fine` prints a `perp
  clock` line, takes `--perp-lag N` and marks a perp-reading verdict on old frames `[UPPER BOUND]`. First output: the
  15-minute perp-ref probe +$77.55 at lag 0, -$529.98 at lag 1 (55 close times, t -3.27). Seen live the same hour:
  `ref_ts - ts` -0.8 s on every open perp. Not done: `ctx.now` is still the tick's start; `--mode snaps` has no lag.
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
