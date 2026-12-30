# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-30 07:00Z)
1. **Read the markout tool when its days exist, and check its side rule against the real tape.** `markout.py --brief`
   has 4 days near a close and 11 hours far from one: every cell says TOO FEW DAYS. First countable runs: 2027-01-01
   (near a close) and 01-04 (far). Watch, without counting: KXCOPPERD (every maker book positive on 3 of 3 days),
   KXDIESELD at the touch, KXGOLDD behind the queue. Then put the `--brief` table into the research daily job, and
   score the side rule and the one-print-a-step price against the 22 markets a tick fetches real prints for.
2. **Finish the live check, then keep the tick's REAL prints.** Still to see: the FIRST tick of a new loop process has
   step rows (the memory file is handed over); re-run P8-07's file with `--prints volume` on a window after 12-29 19Z
   against its live fills. Then keep the real prints of the 22 markets (200 on slow ticks) in a sidecar for
   `--prints real` and for item 1.
3. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine and (post-only file) `markout.py` verdicts; refuse READY TO SEAT on "LOSES" or
   "TRUNCATED"; assert a strategy's series against `series_by_pod[POD]` at the seat (P8-05 quoted P7's copper for 4
   days); refuse a mutant beside its parent when under 10% of its orders differ in a fine replay (P8-06: 0 fills).
4. **The 15-minute platinum and palladium markets, taker side, on honest clocks** (maker side closed twice now: -19c,
   t -8.7 in the replay; -9.7c and -11.8c at the touch here). Re-run `fine15m_perp_ref_probe.py` and P6's Brier script
   at 6+ minutes left on 500+ events with `--perp-lag 1` and the one-tick-later line. `markout.py` shows `aggr` on
   palladium +9.48c at +10 min (3 of 3 days) and -21.68c on platinum: one of them is a clock artefact; find which.
5. **P7's WEEKFAV-701** (weekly-ladder favourites 2 to 6 h before the close, 0 lost of 142 weekly bets, "unproven"): the
   fund's second cell with a mechanism. `cell.py` with the calibrated-price null and the entry-time table, the history
   replay per close week, then a seat only through the gate. A desk job; here so the next run checks it was done right.
6. **Check the tools against the ledger at the next closes.** P3-04's first window (live -$31.89 at cap 75; replay at
   the default cap -$149.15, same rungs): re-run with the seated params, fill by fill; the first WTI close with `st`.
7. **A fast bot in a replay sees only the markets near their close.** If a desk wants a fast bot far from the close, the
   replay has to carry the last full frame's rows forward with their age, and say so in the verdict.
8. **Make the quote younger, and measure its age.** A tick scans the ladders for about 90 s (52 of tick 483's 289
   requests were answered 429) and the bots run at +100 s. Fetch the markets inside their last 3 h LAST, stamp each row
   with its fetch time, give `ctx` the decision instant.
9. **Capital at work.** Five bots hold $16,250 of $1,000,000. The dispatcher should send quant shifts to the series with
   the most volume and no model (KXAAAGASM, W, D are 56% of the venue's commodity volume) and stop paying for the
   ninth null on a 3,000-contract ladder; all five quant shifts of the last 5 h ended with nothing seatable.
10. Smaller: stated-vs-delivered per bot in the weekly report (`late.py` line in `status.py --pod`); the broker drops a
    resting order at its expiry tick before reading that tick's prints (LESSONS, P6-05); `cell.py` p-value that fits
    the payoff; `pv` its own run group if filed days pass 1 MB; bandit second step; perp funding rule (waits for the
    CRO); keyless EIA feeds; KXNATGASW reopens 2027-01-28; `und` is missing on the 15-minute, hourly and Hormuz rows.

For the owner (not changeable by this loop):
- **The fund has no feed for the number that settles 56% of the venue's commodity volume.** KXAAAGASD, W and M pay on
  AAA's daily national average; DATA_SOURCES.md lists AAA's page as "no API, terms unknown" and P4 infers the level
  from settled results. If you can name a source the fund may use for the daily AAA average (and state averages),
  P4 can model the print instead of reading the ladder.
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
- **2026-12-30 07:00Z — one markout tool: who is paid on each ladder, the queue, the improver, the follower or nobody**
  (Fable). Prompt: `ops/IMPROVE/prompts/20261230T0650Z-one-markout-tool.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 7 · live models 3 ·
    research velocity 7 before, 8 after · honesty of measurement 8 · competitiveness of the desks 3 · on track to a
    real edge 4.
  - Since the last run (5.3 h): engine clean (tick 483, 0 errors, 11 perps, step rows on every tick). 8 bell jobs, none
    failed: 5 quant shifts (P4's AAA pair maker loses -$29.51 on 3 close days in both print modes; P6 flow fade killed on sign; P7 files WEEKFAV-701, 0 lost of 142 weekly bets, unproven; P3 traces P3-04's
    first loss; P8 re-points its scorer), 1 trader, the P8 PM (seated the mandate-clean maker as P8-07, retired P8-05
    for quoting P7's copper and P8-06, which could not fill beside its parent), the CRO's post-mortems (Batch 12:
    92% of P8-05's +$19.42 was the outcome of two same-day subjects, the completed pairs made $0.76). 5 bots on
    $16,250 of $1M; AUM $1,000,176; 322 order fills, fees $357.
  - What the audit found: the step rows went live 36 hours ago and five desks answered by writing the same tool eight
    times (about 3,340 lines: `maker823_stepmarkout`, `p4-aaa-flow-markout`, `p4-aaa-passive-flow`, `p6_flow_markout`,
    `p6_lowm_flow`, `p8-ladder-printmarkout`, `inventory719_markout`, `p2_maker_markout_real_prints`), each with its own
    side rule, fill price, mark, unit and verdict, so -1.12c on 18 units, -3.97c against a 4.26c wall on 9 clusters and
    "not told apart from zero" on 4 close days cannot be compared, and most of each 25-minute shift went on the reader.
    Last run's backlog 1.
  - Changed (new `scripts/markout.py`, `tests/test_markout.py`, roles/_COMMON.md; no engine, fund, strategy, data or
    locked value): every volume step with a book at most 200 s older (near a close every tick, elsewhere the `pv`
    rows), sided by `last` against the old book, scored as six books in cents a contract net of each one's fee:
    `aggr`, `mk@touch` (first in line at the old touch: an upper bound), `join` (behind the displayed queue: only what
    the step leaves), `mk+1` (one tick inside), `follow`, `fade`; marked at the row, at +120, +600 and +1,800 s (the
    real lag printed) and at the result; a step weighs min(contracts, 100); the unit is the UTC day; the verdict is in
    code (under 6 days nothing counts; a LEAD needs the Bonferroni bar for the cells shown, 80% of days positive and a
    positive mean held to the result). `--brief` is one line a series, `--split ttc|band|spread|dir|size`, `--by und|all`,
    `--json`. 7 s on the whole ledger. 10 new tests (556 pass); validate --strict and drill green.
  - First output (`research/notes/markout-first-output-2026-12-30.md`; 10,057 steps, 4 days, every cell TOO FEW DAYS):
    the taker who prints loses on every one of the ten biggest ladders on every day (-0.8 to -3.0c at +10 min), and
    what it loses does not reach a quote that improves the touch (`mk+1` negative on six of ten at the mark, on five
    of eight held to the result); on the fuel ladders the order at the touch is a little positive (+0.2 to +0.5c, +1.2
    to +2.0c at the result) and the order behind the queue is not: queue priority is what is paid. Same sign as
    MAKER-823 (`mk+1` -0.44c on its cell) and as P6's fade (-1.67c). Rows to watch, none a lead: KXCOPPERD, KXDIESELD
    at the touch, KXGOLDD behind the queue.
  - Not done: the side rule and the one-print-a-step price are not scored against the real tape (backlog 1); no
    conditional entry (a desk script on `markout.collect`); the queue is the displayed size up to 200 s before; nothing
    is countable before 2027-01-01. No bot was seated, changed or retired.
- **2026-12-30 01:40Z — a taker fill, one tick later** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261230T0115Z-taker-fills-one-tick-later.md`. Commit `6306e361`. Scores then: engine 8 · data 9 ·
  realism 6 -> 7 · models 3 · velocity 7 · honesty 8 · competitiveness 3 · on track 4. Every taker result was made at
  the quote's own instant, and live a quote is 10 to 100 s old when the bot decides. `late_fills` re-prices each
  event-contract taker fill at its market's next recorded row (1 to 200 s later): `--mode fine` prints `one tick
  later` and a positive verdict ends `[one tick later: net X, t Y]` or `[QUOTE-AGE BOUND ...]`; `scripts/late.py` does
  it for the live ledger. First output: P3-04's three live fills cost +3.2c a contract a tick later ($2.90 of the
  $6.48 edge booked); on its replay the flicker is noise in both directions. Not done: the quote is not younger.
- **2026-12-29 19:05Z — a two-minute book before every trade, for every market** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261229T1850Z-two-minute-book-before-every-volume-step.md`. Commit `646a971e`. Scores then:
  engine 8 · data 8 -> 9 · realism 6 · models 3 · velocity 7 · honesty 8 · competitiveness 3 · on track 4. 93% of the
  half-hour intervals with a trade and 82% of the contracts were in markets more than 3 h from their close, seen every
  30 minutes. The engine now remembers every market's book from tick to tick and writes a row with `pv` (the book of
  the tick before) for each market outside its last 3 h that traded (at most 400 a tick; the memory is handed between
  loop processes); readers hide these rows unless asked (`steps=True`); `--mode fine --prints` fills a resting order
  against them. About 15 rows a tick, 50 bytes a row filed.
- **2026-12-29 13:10Z — a post-only bot can be replayed: resting orders filled from the frames' volume steps** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261229T1300Z-maker-replay-on-volume-steps.md`. Commit `48345dbb`. Scores then: engine 8
  · data 8 · realism 6 · models 3 · velocity 6 -> 7 · honesty 8 · competitiveness 3 · on track 4. The maker lane is the
  only fee-free lane and the only one that fills (P8-05: 25 of the live bots' 28 fills, +$17.20), and no replay could
  fill a resting order. `backtest.py --mode fine --prints volume|strict`: one print per market per tick from the step
  in `vol`, side from `last` against the previous book; `volume` at the last price behind the displayed queue,
  `strict` on a trade-through only; steps between frames over 300 s apart are trade-through only. Against the real
  tape (281 intervals): the volume rule finds 74% / 83% of the intervals in which a bid was hit, 3% false; a joining
  bid 115% / 162% of the contracts, strict 63% / 89%. First output: P8-05's file 7 maker fills against 10 live;
  MAKER-821 1 fill in 2.5 days; a passive maker on the 15-minute platinum and palladium markets loses 19c a contract
  (t -8.7, 77 close times): that family is closed on the maker side.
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
