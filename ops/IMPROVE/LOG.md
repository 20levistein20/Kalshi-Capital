# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-31 01:10Z)
1. **Make the four registered looks the hour the backfill ends** (`data/health.json` `stats.history.todo` 0, about
   2027-01-01 10Z at 24 calls a fast tick; `python3 scripts/holdout.py status`). First check how far back each series
   really goes (status prints the first close per series; a series that stops at 08-22 has no hold-out and its look
   would be TOO FEW DAYS: do not spend it). Then `holdout.py run HO-FUND-001` (natgas shoulder cell), `-004` (the
   seated P3-03 file), `-002` (weekly favourites), `-003` (pooled deep favourite), commit each result with its look,
   and do what each registration's `kill` line says, whichever way it went: a CONFIRMED natgas look is the first
   out-of-sample evidence in this fund and the PM's reason to size P3-03 to the displayed book; a REJECTED one closes
   the fund's best lead and is worth as much. Never `--partial`.
2. **The desks' own looks, and a dispatcher job for them.** In sample the scanner now names three candidates on the
   fixed window (`research/calibration/history.md`, 55 series, m 1,140, bar 4.09): NO KXNATGASD 0-2 h 10-25c
   (registered), YES KXAAAGASD 2-6 h 90-100c (118 events, +1.85c, t 4.16; the hold-out has 149 events: P4's to
   register) and NO KXBRENTD 72 h+ 25-50c (15 events: thin; P1's call). Add a `holdout` job kind to `ops/dispatch.py`:
   a quant shift with nothing date-ready is offered "register one question", and a registered, unlooked ID becomes a
   due job when the backfill is complete. Put `calibration.py --history` in the research daily job (safe now).
3. **Read the markout tool when its days exist, and check its side rule against the real tape.** `markout.py --brief`:
   every cell TOO FEW DAYS until 2027-01-01 (near a close) and 01-04 (far). Then the `--brief` table into the research
   daily job, and score the side rule and the one-print-a-step price against the 22 markets with real prints.
4. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine, `markout.py` and now the hold-out verdict for the file or its cell; refuse READY
   TO SEAT on "LOSES", "TRUNCATED" or a REJECTED look; assert a strategy's series against `series_by_pod[POD]` at the
   seat; refuse a mutant beside its parent under 10% differing orders.
5. **The 12-31 closes on two-minute books: WEEKFAV-701 and the month-end ladders** (five weeklies and seven month-end
   ladders at 22:00Z): check the desk scored them at 2 h and 1 h on recorded books with displayed size, close days as
   the unit, and seated nothing off it. HO-FUND-002 is the out-of-sample half of the same question.
6. **Move the eleven grandfathered study scripts to `engine.panel`** (`research/holdout/legacy_direct_readers.txt`):
   each opens `data/meta/panel/history/` itself and would read the hold-out on a re-run. Engineering job, one commit
   a desk, outputs must be byte-identical in sample.
7. **Finish the live check, then keep the tick's REAL prints** (the first tick of a new loop process has step rows;
   re-run P8-07's file with `--prints volume` against its live fills; then the 22 markets' real prints in a sidecar).
8. **Where the quant shifts go.** The AAA weekly and monthly centre cannot be out-forecast; the open question is the
   WIDTH 3 to 6 days out. Send shifts there and to the count and release ladders with history; the CIO should say whose
   KXHORMUZMAX, NORM and ZERO are (2.8% of the flow, in no desk's list).
9. **The 15-minute platinum and palladium markets, taker side, on honest clocks** (`--perp-lag 1`, one tick later,
   500+ events), and **make the quote younger** (fetch the markets inside their last 3 h LAST, stamp each row with its
   fetch time, give `ctx` the decision instant).
10. Smaller: `backtest.py --mode history` and `cell.py` should print "in sample: closes from 2026-08-22" in their
    header; stated-vs-delivered per bot in the weekly report; the broker drops a resting order at its expiry tick before
    reading that tick's prints; `cell.py` p-value that fits the payoff; perp funding rule (waits for the CRO; the HH
    legacy rule overstates the charge about 5x); keyless EIA files; `und` missing on the 15-minute, hourly and Hormuz
    rows; the yearly ladders have no settled event before 2027-01-01.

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
- **The hold-out's rules are config, and yours to change** (`history.holdout_before` 2026-08-22, 4 looks a desk, 8
  for the fund, one bar t 3.02 for all 40). Fewer looks lower the bar (16 looks: 2.73), more raise it. The loop will
  not move the boundary or the budgets once a look has been made.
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
- **2026-12-31 01:10Z — the hold-out vault: the months before 2026-08-22 are read once, by registration** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261231T0050Z-the-hold-out-vault.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 7 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.8 h): engine clean (tick 518, 0 errors, 11 perps). The year's listing is done: 63,650 settled
    markets on 1,901 events (was 31,055 / 936), no halt, 0 dropped; candles `todo` 24,191 (about 34 h), candle days back
    to 08-04. 8 bell jobs, none failed, and five of them ended "nothing date-ready" (velocity 8 -> 7: the desks are
    waiting, not testing). Live: P3-03 +33.57 after the 12-30 natgas close (2 fills, both won), P3-04 -12.88 on 2
    events, P4-07 +10.30, P8-07 -0.19; AUM $1,000,233. Five Rookie bots; nothing has size.
  - What the audit found: the months before 08-22 hold as many settled rungs as the months every lead was found on
    (KXNATGASD 7,012 on 81 events against 5,680; gold 3,423 / 2,700; copper 3,820 / 3,178; WTI 2,601 / 2,615), they
    are the fund's only out-of-sample evidence, and the only thing protecting them was one sentence in
    `roles/_COMMON.md`. Every reader returned the whole window, so the first `cell.py` re-run or the backlog's own
    "regenerate `calibration.py --history`" would have pooled or scanned them (1,140 tests) and left nothing unseen;
    and every in-sample number was moving as the candles filled.
  - Changed (no strategy, no data, no locked value; the engine's filing is unchanged: `engine/history.py` reads
    `holdout="all"`): `config` `history.holdout_before` "2026-08-22". `engine/panel.py`: `history_markets`,
    `history_days`, `history_frames`, `outcomes`, `prints` leave markets that close before it out by default
    (`holdout=None|"exclude"|"only"|"all"`, `panel.set_holdout`). New `scripts/holdout.py` (`status`, `check`, `run`):
    a look needs a registration committed first (`research/holdout/prereg/<ID>.json`, tool `cell` or `backtest`, the
    strategy file's sha256 frozen), is made once per ID, 4 a desk and 8 for the fund, waits for the backfill, files
    `results/<ID>.md` and a line in `LOOKS.jsonl`, and is judged in code against one bar for all 40 looks (t 3.02,
    20+ close days, a positive mean, a losing day). `validate.py --strict` fails on an edited registration, a look
    without one, a study that asks a reader for the hold-out, and a new script that opens the history files itself
    (eleven old ones grandfathered by name). `status.py` prints the vault's three lines; `_COMMON.md` rewritten.
    604 tests pass (31 new); validate --strict and drill green.
  - Checked on the real ledger: in sample is exactly the 31,055 markets of the finished 120-day backfill (120 candle
    days from 08-22), the hold-out 32,595 on 967 events (18 candle days so far), `all` 63,650. `check` reproduces the
    desks' lines to the cent: natgas cell 49 close days, +10.85c, t 4.98, 2 losing (P3's 12-29 line); the P3-03 file
    41 close days, t 3.98; the nine-weekly favourites 13 days, +14.15c, no loss. `run` refuses (backfill).
  - Registered, not run: HO-FUND-001 natgas shoulder cell, 002 weekly favourites, 003 pooled deep favourite (the cell
    tool reads it +1.68c, t 3.64, 5 losing of 120 days, worst -47.2c; the last run's own pooling +1.27c, t 1.48:
    two rules, one look), 004 the seated P3-03 file. EIA crude has no hold-out rung. Also filed: the in-sample
    `research/calibration/history.md` on the fixed window (55 series, 1,707 events, 3 candidates, 60 unproven).
  - A decision made while building: the first draft's bar rose with the number of looks made (1.64 at the first).
    That pays whoever looks first and its error rates sum without bound; the bar is now set by the budget alone.
  - Not done, and not checked: 18 hold-out candle days (08-04 to 08-21) were readable by every tool for the 6 h before
    this commit and 8 bell jobs ran; I did not audit their scripts for it. A study script can still open the files
    itself; validate catches it only at the next commit. The dispatcher does not yet offer registration as a job.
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
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
  - 12-27 07:35Z `799cd07` the research bandit counts close days, a family's bots pooled per day, and reads the history
    replays (`ladderfair` share of picks 35.7% -> 2.6%).
  - 12-27 01:40Z `5c019d5` replays no longer stop for good at their first losing week (`--keep-cull`, "[TRUNCATED]"):
    WTI lead closed (46 days, t 0.49), gold loses (t -2.14), the natgas shoulder unchanged (41 days, t 3.98).
  - 12-26 19:00Z `870ff6bd` perp candles kept for good and perps in `--mode history` (8 of 12 perp-priced files lose).
  - 12-26 13:30Z `5e06d65a` near-close frames: the last 3 h of every ladder every two minutes (`engine/fine.py`); the
    Brent "lead" was overstated (p 0.08 against a calibrated null, natgas 0.002).
  - 12-26 07:00Z `7ff73748` `scripts/cell.py`: one cell, by close day, with its mirror, horizons, placebo and a verdict
    in code; first output the natgas last-hour shoulder (+12.39c, t 12.2 on 35 events), seated as P3-03.
  - 12-26 01:00Z `3e2f8739` `backtest.py --mode history` (20 contracts assumed displayed) and `calibration.py --history`.
  - 12-25 19:10Z `fab3e181` history from Kalshi itself (`engine/history.py`): 27,713 settled markets back to 08-22.
  - 12-25 13:00Z `3b1383bb` the permanent panel: frames and results filed for good (`engine/panel.py`).
  - 12-25 07:05Z `f0c2a3ea` outcomes for every recorded market (78 -> 1,253 results) and `scripts/calibration.py`.
  - 12-25 01:25Z `8f2c1323` dispatcher v2: fresh inputs, one fair queue, no repeats (two thirds of 346 sessions had
    been duplicates or empty).
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
