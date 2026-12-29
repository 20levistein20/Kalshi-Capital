# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-29 01:15Z)
1. **A model for the 15-minute platinum and palladium markets, judged by `--mode fine`.** About 190 closes a day, 1c
   spread, up to 53,634 contracts an event, 176 settled events in the frames and no desk on them. The simple rule is
   calibrated (late favourite 65 of 69 at 94c). Build P(YES) from the perp `ref` against the target, the minutes left
   and realised two-minute vol; score it against the quote by Brier on 500+ events at 5 or more minutes left (the
   `ref` and the quote are fetched up to 20 s apart: nearer the close that is an artefact); only if it beats the
   market, a bot through `admit.py`. One cell to re-test, not to trade: mid 40-60c with 11-15 minutes left settled
   YES on about 20% of 20 events (t -3.6, p about 0.07 after 35 looks).
2. **Prints in the near-close frames, so a maker can be replayed.** P8-05, a fast maker, is the only bot that fills
   (24 maker fills, 0 fee) and no mode can replay it: the frames hold no prints. `engine/fine.py` should keep the tick's
   prints for its markets (`snap["trades"]`: only the 20 held, resting or watched markets have them) and file them
   in a sidecar of their own: the panel's day encoding drops frame-level keys and `same_frames` would not notice, so
   prints put inside the frame would be lost when the raw day is pruned. Then `--mode fine` passes them to the broker.
3. **Check the tool against the ledger.** P3-04 (fast) trades its first window 12-29 about 20:45Z. Its live fills
   and `--mode fine --series KXNATGASD --params '{"event_cap_usd": 75}'` on the same day should be the same fills at
   the same minutes and prices (the allocation differs: $1,250 live). No live fast taker fill existed today to test
   it. If they differ, find out why before any desk leans on the mode.
4. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict, the
   `cell.py` verdict and now the fine verdict (for a fast or near-close bot), and refuse READY TO SEAT on "LOSES" or
   "TRUNCATED". Also the cheapest way to get the 5 history records marked "run before the replay fix" re-run.
5. **`cell.py` prints a p-value that fits the payoff** (the calibrated-price null times `--tried`;
   `research/notes/calibrated-null-last-hour-2026-12-26.md`); `--h` should take the frame nearest the window centre.
6. **Bandit, second step: booked against settled**; a second level under `ladderfair` (dead perp-fair files and the
   one live lead share an arm).
7. **Replay speed**: fine mode is 30 ms a tick (14 s a recorded day for the whole universe), history 4 to 5 minutes
   for 120 days; `store.read_json`/`write_json` of the sandbox dominate: cache them in memory inside a replay.
8. **The sandbox allocator still moves capital in a replay** (bottom desk -35% a week): freeze it or report it.
9. **Markouts and stated-vs-delivered per bot** in `status.py` and the weekly report (305 trades, $355 of fees).
10. Dispatcher at one session an hour: measure which job kinds produced a seat, a retirement or a measured null per
    session since 12-28 19:07Z and move the cadence toward them. Also: perp funding rule (built inert), keyless EIA
    feeds, monthly power ladders, KXNATGASW reopens 2027-01-28.

For the owner (not changeable by this loop):
- **Nothing ran for 30.5 hours** (12-27 12:40Z to 12-28 19:07Z: no bell, no Fable run) until your "use less usage"
  change; the engine itself never stopped (1,266 ticks since, 0 errors). This loop's last logged run before today was
  12-27 07:35Z, 41 h ago; FUND.md says every ~5.5 h. Today's run used one session and no subagent.
- The session network allowlist blocks `api.elections.kalshi.com` and `external-api.kalshi.com`, so no session can run
  a public read against the venue. Allowing those two hosts (Settings > Capabilities) would let a run check an API
  shape in seconds.
- The bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a session starts on (it did again
  today). `git fetch origin main && git rebase origin/main` works; the dispatcher does it itself.
- The King's share: the queue serves every desk's due jobs first, so the King gets about 1.6x an ordinary desk's
  shifts, not the literal 4x. Say so if you want it literal.
- The bot ladder runs on bid marks, a noise trigger for a one-subject book in its last hour (LESSONS, P8-03). A locked
  value: the case is in LESSONS.md, the decision is yours. It matters for P3-03 and P3-04.

## Runs
- **2026-12-29 01:15Z — a bot on the recorded two-minute books: `backtest.py --mode fine`** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261229T0050Z-backtest-on-two-minute-books.md`. Commit `3c2659b5`.
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 5 (the bells were halved) · honesty of measurement 8 · competitiveness of the desks 3 · on track
    to a real edge 4.
  - Since the last run (41 h, 30.5 of them dark): engine clean (tick 424; 1,266 ticks, 0 not ok, 0 errors, longest gap
    426 s). 39 bell jobs finished (13 PM, 13 trader, 6 quant, 4 engineering, research, CRO, CIO), none failed. W52
    closed: P7 King (+$489, three copper closes), P3 and P6 cut to $61.6k and $68.0k. Seated: P3-04 (the natgas file
    on the fast clock). Retired: P4-05, P4-06, P6-05 by their PMs, P2-04 idle. 5 bots live; 7 new trades in 41 h (6 of
    them P8-05's maker fills, one P5-02 exit); AUM $1,000,194; fees to date $355. Last run's live checks pass: 874 near-close frames, 2 filed days.
  - What the audit found. (1) **The lead's first forward event was a win nobody collected**: P3-03 (slow clock) got
    one tick inside its window on 12-28 and made 0 fills; every band rung settled NO (print 2.750). The PM seated the
    fast-clock file on a replay done by hand, because no mode has a fast clock or two-minute frames. (2) **The most
    liquid markets in the universe have no desk and no tool**: KXPLATINUM15M and KXPALLADIUM15M, 176 settled events in
    1.5 trading days, median spread 1c, up to 53,634 contracts in one event. A 15-minute market is in at most one
    30-minute frame. (3) Three desks were replaying near-close frames with their own scripts, at a shift each.
  - Changed (`scripts/backtest.py`, `tests/test_backtest_fine.py`, roles/_COMMON.md, roles/QUANT.md; no engine, fund,
    data, strategy or locked value): `--mode fine [--series ..] [--clock fast|slow] [--days N]` merges the 30-minute
    full frames with the near-close frames and runs the real engine with the live loop's `fast="auto"`: a full frame
    is a slow tick, a fine-only frame a fast one, so a slow bot acts every 30 minutes and a fast bot every two, at the
    recorded displayed size, with results at their settle time. The sandbox's own clock is set to the recorded tick
    kind only where the engine would decide otherwise (counted). The report gives bets by event, by close time and by
    close day, contracts got against contracts displayed, and a verdict whose unit is the close day, or the close
    time for markets that close many times a day. Not there, and stated: prints (takers only), markets more than 3 h
    from their close between full frames, ext feeds, latency. 11 new tests (495 pass); validate --strict and drill
    green; snaps output byte-identical and history unchanged (48 fills, +60.17, t 3.98).
  - First output (`research/notes/fine-mode-first-output-2026-12-29.md`; one close per daily ladder, so nothing is
    evidence): natgas 12-28, slow file 0 fills (as live), fast file first fill 20:50:32Z at h 1.16 (the frame the
    PM's hand replay named), 3 fills, 175 of 1,250 contracts displayed, +$23.68; at P3-04's cap, +$10.53. The rung it
    bought at 0.87 was 7c cheaper two minutes later: the band rungs flip between two quote states and a fast bot
    takes the first that crosses. P4-07 and the Brent file: 0 fills on either clock. 15-minute metals: a favourite
    probe wins 65 of 69 at 94c and nets -$13.53 on 55 close times, matching a hand scan (66 of 70, -0.19c): calibrated.
  - Speed: 913 ticks of the whole universe in 27.8 s (30 ms a tick); 5 to 13 s with `--series`.
  - Not done here: no bot was seated, changed or retired; the probe file is not a candidate; makers cannot be replayed
    until the frames carry prints (item 2); the tool has not been checked against a live fast taker fill (item 3).
- **2026-12-27 07:35Z — the research bandit counts close days, not bots or rungs, and reads the history** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261227T0700Z-bandit-unit-is-the-close-day.md`. Commit `799cd07`.
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 6 · honesty of measurement 8 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.0 h): engine clean (tick 343, 0 errors, slow ticks 67 s). 28 bell jobs finished (11
    trader, 8 PM, 5 quant, 4 engineering), none failed; nothing seated or retired; 3 maker fills (P8-05, 18 in all);
    AUM $1,000,208; ledger 337 fills, fees $355. The venue's commodity markets are shut until 12-27 23:00Z, so every
    desk wrote "date-gated". Live checks of the last two runs pass: 92 near-close frames written on 12-27 at 120 s (the
    AAA close at 04:59Z), no `err`; all 12 perp candle walks ended "venue has nothing older" (gold and silver back to
    09-10, WTI 10-14, copper and aluminium 10-06). Engineering recorded the whole KXNATGASW and KXNATGASMON ladders.
  - What the audit found (old item 2): `ladderfair` stood at Beta(6, 1) and took **35.7% of all Thompson picks** (40,000
    draws; eleven other arms 5 to 6% each). The rule: a bot with 5 settled trades is one observation, and nested rungs
    of one close are 5 trades. P3-01's 19 "settled trades" are two close days, all re-marked from code exits (booked
    -$175, counted +$931). Filed by settle day the family's whole live record is **four close days** (67 positions,
    +$1,368 settled view, -$211 booked), and its history replays (WTI 46 days t 0.41, gold 69 days t -2.14) never
    reached the bandit. A third of the fund's daily research directions went to the family with the worst long sample.
  - Changed (`scripts/bandit.py`, tests, `roles/RESEARCH.md`, `RESEARCH.md`; no engine, fund, data or locked value):
    every counted position is filed under the UTC day its market settled; a family's bots are pooled per day and a
    day is ONE observation (P&L over the allocations of the bots that traded it, same clip as before); an arm moves
    only with 3 close days and the live ledger adds at most 12 observations; each history record made after the replay
    fix with 20+ close days adds 2 observations at 0.5 + t/8, one per base file, at most 6 an arm; a family with
    replays and no bot gets an arm. `update` prints `Beta(a, b) = 1 + live + history`, the settled P&L next to the
    booked one, and every replay that did not count with the reason. 13 bandit tests (7 new or rewritten; 445 pass);
    validate --strict and drill green.
  - Result on today's ledger: `ladderfair` Beta(7.34, 4.66) = 1 + live 2.78/1.22 (4 days) + history 3.56/2.44 (WTI,
    gold and the natgas shoulder count; 8 of 11 replays do not: 5 siblings or under 20 days, 2 "re-run it").
    `crosstenor` Beta(2.60, 2.40) on 3 days; `maker` and `overreact` (one close day each) back at the prior. Thompson
    share of `ladderfair` 35.7% -> 2.6%, the ten families with no evidence 9 to 10% each. That is the bandit saying
    "29 ideas and 120 days say this family is about a coin flip; go and look where nobody has": the one lead inside it
    (last-hour shoulder) is P3's and P4's seated work and does not need the bandit.
  - Audit measurement, nothing built: an hourly maker mode would be worthless (backlog item 3 has the numbers), so the
    old item 3 is withdrawn and replaced by maker fills on the near-close frames.
  - Not done here: the reward still uses the settled (re-marked) view the Head of Research asked for; both figures are
    now shown (item 5). No bot was seated, changed or retired.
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
