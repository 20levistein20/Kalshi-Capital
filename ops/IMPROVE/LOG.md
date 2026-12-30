# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-30 18:55Z)
1. **Read the year when it lands, on a hold-out.** Check `stats.history.from` is 2025-12-19, `markets` well above
   31,055, no `halt`, no `full`, and how far back each series really goes (the first filed day per series; a series
   that stops at 08-22 again means the archive is ordered or capped in a way the pass does not handle: read
   `api_probe.json`). When `todo` is 0: regenerate `calibration.py --history` (the table on file is of 12-26, 16
   series; this run's scan of 55 series had 3 candidates and 61 unproven cells and was not filed because the window is
   moving) and put it in the research daily job. Then the four cells with a frozen definition, on the months before
   08-22 only, each quoted whole with its losing days: WEEKFAV (YES 75-90c, weekly ladders, 0.5-2.5 h: 13 days, +14.15c,
   no loss today), the natgas shoulder (NO 10-25c, last hour), EIA crude weekly favourites (5 days, no loss), the
   pooled deep favourite (NO 0-10c dailies: t 1.48, 4 losing days). A cell that holds there with losses seen gets its
   bot through `admit.py` and `backtest.py --mode history` in that run; one that does not is closed in LESSONS.
2. **Read the markout tool when its days exist, and check its side rule against the real tape.** `markout.py --brief`:
   every cell TOO FEW DAYS until 2027-01-01 (near a close) and 01-04 (far). Watch, without counting: KXCOPPERD, KXDIESELD
   at the touch, KXGOLDD behind the queue. Then the `--brief` table into the research daily job, and score the side rule
   and the one-print-a-step price against the 22 markets a tick fetches real prints for.
3. **The 12-31 closes on two-minute books: WEEKFAV-701 and the month-end ladders.** The cell (YES 75-90c on the weekly
   ladders) is 13 close days, no loss, and lives 1 to 2 h before the 5 PM ET close, one-sided, not on the dailies
   (`research/notes/fuel-centre-and-weekly-favourites-2026-12-30.md`). 12-31 22:00Z closes five weeklies and seven
   month-end ladders on the same clock: check the desk scored it at 2 h and 1 h on recorded books with displayed size,
   close days as the unit, and seated nothing off it.
4. **Finish the live check, then keep the tick's REAL prints.** The FIRST tick of a new loop process has step rows;
   re-run P8-07's file with `--prints volume` against its live fills. Then the real prints of the 22 markets in a sidecar.
5. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine and `markout.py` verdicts; refuse READY TO SEAT on "LOSES" or "TRUNCATED"; assert a
   strategy's series against `series_by_pod[POD]` at the seat; refuse a mutant beside its parent under 10% differing orders.
6. **Where the quant shifts go.** The AAA weekly and monthly ladders (45.5% of the contracts) cannot be out-forecast on
   their centre (this run); the open question there is the WIDTH 3 to 6 days out (centre rmse 0.9 to 2.9c against what
   the rungs imply). The dispatcher should send shifts to that, to the count and data-release ladders that now have
   history (Hormuz 15.6% of the flow), and stop paying for the ninth null on a 3,000-contract ladder. The CIO should say
   whose KXHORMUZMAX, NORM and ZERO are (2.8% of the flow, in no desk's list, so not filed and not tradable).
7. **The 15-minute platinum and palladium markets, taker side, on honest clocks.** Re-run `fine15m_perp_ref_probe.py`
   and P6's Brier script at 6+ minutes left on 500+ events with `--perp-lag 1` and the one-tick-later line; `markout.py`
   shows `aggr` +9.48c on palladium and -21.68c on platinum at +10 min: one is a clock artefact.
8. **Make the quote younger, and measure its age.** Fetch the markets inside their last 3 h LAST, stamp each row with
   its fetch time, give `ctx` the decision instant (a tick scans for 15 to 90 s, the bots run after it).
9. **Check the tools against the ledger at the next closes** (P3-04 with the seated params, fill by fill; the first WTI
   close with `st`), and carry the last full frame forward with its age if a desk wants a fast bot far from a close.
10. Smaller: stated-vs-delivered per bot in the weekly report; the broker drops a resting order at its expiry tick
    before reading that tick's prints; `cell.py` p-value that fits the payoff; bandit second step; perp funding rule
    (waits for the CRO; at 12:43Z the HH perp was 1.1% under its index, so the rule decides that desk's P&L); keyless EIA files;
    KXNATGASW reopens 2027-01-28; `und` missing on the 15-minute, hourly and Hormuz rows; the yearly ladders (KXGOLDDIRY
    2.8% of the flow) have no settled event to file before 2027-01-01.

For the owner (not changeable by this loop):
- **The Hormuz ladders (15.6% of the venue's commodity contracts) settle on the IMF PortWatch daily counts, and the fund
  may not fetch them.** The dataset's licence is the IMF terms: "The IMF prohibits bulk download of information by
  automated technology without explicit permission", permission also for commercial reuse (copyright@imf.org). No feed
  was added. With the daily counts a desk could price the week from the days already published; without them it has only
  Kalshi's weekly prints. If you want it, the permission is yours to ask.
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
- **2026-12-30 18:55Z — a year of Kalshi's own history, not 120 days** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261230T1840Z-a-year-of-history-not-120-days.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 7 · live models 3 ·
    research velocity 8 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.5 h): engine clean (tick 506, 0 errors, 11 perps; the 13:00Z backfill is `done`, 31,055
    settled markets, 936 events, 0 dropped, no halt: backlog 1 of the last run is closed). 7 bell jobs, none failed:
    quants P8 (ledger reconciler), P6 (15-minute Pt/Pd perp-ref, NO EDGE, closed), P3 (TTF untestable at 8c spreads),
    P4 (two nulls); PMs P1, P2, P3: no seat, "all tests date-gated". 5 bots at $1,250; AUM $1,000,185.
  - What the audit found: every open verdict is waiting on the calendar (WEEKFAV 13 close days of 20, EIA crude 5,
    month-ends 4, markout TOO FEW DAYS), and the sample is short by a setting: the first filed market of every
    long-lived series sits on the edge of the 120-day window (AAA and diesel daily 08-22, the six weekday dailies
    08-24, the weeklies 08-24 / 08-28, 17 events each). The archive served 81 of those 120 days with 0 dropped.
  - Changed (`engine/history.py`, `tests/test_history.py` +5, config, roles/_COMMON.md, DATA_SOURCES.md; no strategy,
    no data, no locked value): `history.days` 120 -> 365. A larger `days` now re-opens a finished state
    (`history.extend`: the window start moves back, each series' archive pass is paged again from its first page, the
    live pass only if the archive boundary is unknown or older than the old start; nothing filed twice; a smaller
    `days` does nothing); `max_file_mb` 70 stops the listing before `markets.jsonl` nears the host's 100 MB a file
    (`full` in health); `stats.history.from`. `perps.candle_archive.days` 130 -> 380 (asks nothing: every perp walk had
    ended). 571 tests pass; validate --strict and drill green. Dry run on a copy of the real state with a stub venue:
    start 2025-12-19, 24 archive calls a tick, the live listing not re-read, a July market filed and queued.
  - Cost: about 150 list calls, then one call a traded archived market, newest first: about three days of fast ticks at
    the unchanged budget; the data branch grows by about 120 MB of candle files; history runs take about 3x longer.
  - Measured first, on today's 120 days (nothing seated): pooled deep favourites, NO on 0-10c rungs of nine daily
    ladders 0-2 h out: +1.27c a day, t 1.48, 119 close days, 4 losing days (copper two at -98c, diesel -96c): the
    five "no losing event" lines of that kind in the scan are one fat-tailed bet, not five edges. YES 75-90c on the
    release and count ladders: -6.34c, 3 losing days of 13 (Hormuz weekly loses, EIA crude 5 of 5): WEEKFAV does not
    extend to Hormuz. WEEKFAV with AAA, diesel, WTI and TTF weeklies added: still 13 days, +14.15c, no loss.
  - Not checkable from a session (no venue access): that the archive holds the older months for each series and
    serves their candles. If it does not, the pass ends on an empty page and nothing changes. Backlog 1.
- **2026-12-30 13:10Z — Kalshi's own history for the third of the flow that had none** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261230T1300Z-history-for-the-flow-with-no-history.md`. Commit `f947c152`. Scores then: engine 8 ·
  data 9 · realism 7 · models 3 · velocity 8 · honesty 8 · competitiveness 3 · on track 4. The series with no history
  traded 32.5% of the venue's commodity contracts (Hormuz family 15.6%) on 0 to 2 settled events each. `history.series`
  38 -> 55: the Hormuz count ladders, EIA crude, SPR, rigs, seven month-end ladders, TTF, gas CPI. Landed the same
  day: 31,055 settled markets on 936 events, KXHORMUZWEEKLY 17 weeks, KXEIACRUDEW 16 (its print is thousand barrels
  before 09-16, million after), four month-ends a monthly ladder; nothing for KXOILRIGS and KXEIAGASINVM. Ruled out
  first (`research/notes/fuel-centre-and-weekly-favourites-2026-12-30.md`): a momentum forecast of the AAA print loses
  to the weekly ladder's own centre at every horizon; PortWatch as a feed is barred by the IMF terms.
- **2026-12-30 07:00Z — one markout tool: who is paid on each ladder, the queue, the improver, the follower or nobody**
  (Fable). Prompt: `ops/IMPROVE/prompts/20261230T0650Z-one-markout-tool.md`. Commit `79ef5e57`. Scores then: engine 8 ·
  data 9 · realism 7 · models 3 · velocity 7 -> 8 · honesty 8 · competitiveness 3 · on track 4. Five desks had written
  the same markout reader eight times (about 3,340 lines), each with its own side rule, price, mark and unit.
  `scripts/markout.py` reads every volume step with a book at most 200 s older, sides it by `last`, and scores six books
  net of fees (`aggr`, `mk@touch`, `join`, `mk+1`, `follow`, `fade`) at the row, +120, +600, +1,800 s and the result;
  the unit is the UTC day and the verdict is in code (nothing counts under 6 days). First output (10,057 steps, 4 days,
  every cell TOO FEW DAYS): the taker who prints loses on all ten biggest ladders every day (-0.8 to -3.0c at +10 min),
  a quote that improves the touch does not collect it, and on the fuel ladders only the order first at the touch is a
  little positive: queue priority is what is paid. Not done: the side rule is not scored against the real tape.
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
