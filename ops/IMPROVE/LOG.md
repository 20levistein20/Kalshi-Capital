# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-31 19:10Z)
1. **Check that the looks were made and acted on** (the backfill ends about 2027-01-01 13Z: `todo` 12,791 at 18:40Z,
   about 690 an hour). The dispatcher now offers `look` jobs (Head of Research for HO-FUND-001 to 004, the quants of
   P1, P4, P6 for theirs) and a `verdict` job to the PMs for each CONFIRMED or REJECTED result. Next run: `python3
   scripts/holdout.py status`, `ops/sessions.jsonl` for `look:` and `verdict:` ids, and each desk's `decisions.jsonl`
   for a decision, not "noted". If the fund's four are still unmade 6 h after `todo` 0, make them (001, 004, 002, 003;
   never `--partial`). A CONFIRMED HO-FUND-002 has no strategy file behind it: the weekly desks need one built.
2. **Check the one-book fix on tonight's close, tick for tick.** After the 12-31 22:00Z natgas close: `stats.requote`
   (6 of 22 watched books moved inside the 18:40Z tick), `took nothing` on P3-03 and P3-04 (`status.py --pod P3`), and
   replay both files with `since` = commit `e3938f22`'s instant beside their live fills
   (`research/notes/live-vs-replay-one-book-2026-12-31.md`). Same ticks, prices and lots up to the seat's size, or name
   the next cause. Then let the board replay a seated file at its seat's allocation and params beside the default row.
3. **Read the board's first rows** (`python3 scripts/forward.py run` after the 22:00Z closes; the research daily job
   runs it once a day, so a `verdict` job is at most a day behind the books: run it from the trader shift of a desk
   with an open row if that matters). Candidates not on the board: BARRIER-512, LADDERFAIR-722, PASSTHROUGH-434/435,
   MAKER-824; WEEKFAV-701 has no file.
4. **Print the power of a registration before it is made** (Quant P7, `research/notes/p7-favourite-power-2026-12-31.md`:
   a 2c favourite cell needs 229 close days with one loss to reach t 3.02, so FW-P7-001 and -002 can only ever be
   killed; HO-P6-001 was registered on an in-sample t of 1.46, which needs about 4.3x its in-sample days).
   `holdout.py check` and `forward.py register` should print the days needed at the in-sample mean and sd, and the
   date the board reaches them. The verdict rule itself (a t on a skewed payoff; "at least one losing day") is the
   owner's and the CRO's: an exact test of the loss rate against the break-even rate is the honest one for a
   short-tail cell, and it also needs hundreds of days for a 2c win.
5. **The quote of a market nobody watches is still the scan's.** Fetch the markets inside their last 3 h LAST in the
   scan and stamp each row with its fetch time; raise the depth list for rungs inside their last 90 minutes if the
   request budget allows (93 requests a tick, 12 rate-limit replies in the scan phase at 18:40Z); keep `lv` in the
   fine frames so a replay can walk the levels a live order walks.
6. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine, `markout.py`, the hold-out verdict and the board row for the file; refuse
   READY TO SEAT on "LOSES", "TRUNCATED", a REJECTED look or LOSING FORWARD; assert a strategy's series against
   `series_by_pod[POD]` at the seat; refuse a mutant beside its parent under 10% differing orders.
7. **Read the markout tool when its days exist** (`markout.py --brief`: 3 to 5 days of 6 at 18:45Z, so near-close cells
   from 2027-01-01 and far ones from 01-04). Then the `--brief` table into the research daily job, and score the side
   rule and the one-print-a-step price against the 22 markets with real prints. First reading, not evidence: the
   taker who prints loses 1 to 3c at +600 s on every ladder with volume; only the order first at the touch is paid.
8. **Perps: the maker lane is measured shut; say so to the desks and stop offering it.** `scripts/perp_markout.py` on
   1.17 million prints, 5 days, 168 to 207 half-hour slots a perp: MAKER EDGE NEGATIVE on all 11 (quoted half-spread
   0.5 to 3.7 bps against the 5 bps maker fee; ex-spread net -2.9 to -26.0 bps at 15 minutes, t -3.4 to -20.1; all-in
   negative on 8 and not told apart from zero on diesel, HH gas and RBOB). A taker round trip is 24 bps of fees
   before the spread, so a perp trade needs a signal worth 25+ bps: a release (EIA, storage), or the ladder's centre against the perp `ref`
   (P3's 12-31 same-print call: +5.6c). One line in `_COMMON.md` and the perp desks' charters; perps reopen 01-03 22Z.
9. **Move the eleven grandfathered study scripts to `engine.panel`**; finish the live check of the print rule (P8-07's
   file with `--prints volume` against its live fills).
10. **Where the quant shifts go.** Three of four quant shifts in the last window built nothing. P7's rule of thumb is
    right and belongs in `QUANT.md`: only a 10c-class cell on a daily ladder is provable in months; the AAA weekly and
    monthly WIDTH 3 to 6 days out and the count and release ladders with history are the open ones. The CIO should
    say whose KXHORMUZMAX, NORM and ZERO are.
11. Smaller: watch the `verdict` burst (a CONFIRMED HO-FUND-003 is seven PM jobs at one bell an hour: group them per
    desk if it happens); `backtest.py --mode history` and `cell.py` header "in sample: closes from 2026-08-22";
    stated-vs-delivered per bot in the weekly report; the broker drops a resting order at its expiry tick before
    reading that tick's prints; perp funding rule (waits for the CRO); keyless EIA files; `und` missing on the
    15-minute and Hormuz rows; P5-02 holds 2027-dated races on a $10,000 seat.

For the owner (not changeable by this loop):
- **5 of 80 seats are filled and 0.07% of AUM is at work, 12 days in.** `roles/PM.md` says keep 6 to 10 bots seated;
  the desks keep one, because a seat costs rank, an idle clock and a cull, and every earlier seat on thin evidence
  died. The forward board (this run) lets a file earn evidence without a seat, and a CONFIRMED look or board row is
  then the PM's reason to seat with size. If you want capital at work sooner than that evidence arrives, that is a
  rule only you or the CIO can make (for example: a CONFIRMED file must be seated at a stated size within a day).
- **The Hormuz ladders (15.6% of the venue's commodity contracts) settle on the IMF PortWatch daily counts, and the fund
  may not fetch them.** The dataset's licence is the IMF terms: "The IMF prohibits bulk download of information by
  automated technology without explicit permission", permission also for commercial reuse (copyright@imf.org). No feed
  was added. With the daily counts a desk could price the week from the days already published; without them it has only
  Kalshi's weekly prints. If you want it, the permission is yours to ask.
- **The fund has no feed for the number that settles 56% of the venue's commodity volume.** KXAAAGASD, W and M pay on
  AAA's daily national average; DATA_SOURCES.md lists AAA's page as "no API, terms unknown" and P4 infers the level
  from settled results. If you can name a source the fund may use for the daily AAA average (and state averages),
  P4 can model the print instead of reading the ladder.
- **Every live taker fill before 2026-12-31 13:15Z on a watched market was made on a book about 6 s newer than the
  quote the bot read** (this run). The bot was filled only when the newer ask was at or below the older one, at the
  newer price, and missed otherwise without a record. P3-03's +$33.57 contains a missed losing fill of about -$149
  on 12-29 that a bot deciding on the same book would have taken. The ledger is not restated.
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
- **2026-12-31 19:10Z — evidence becomes work: a look that can be made and a verdict that came in are dispatcher jobs**
  (Fable). Prompt: `ops/IMPROVE/prompts/20261231T1905Z-evidence-becomes-work.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 3 ·
    research velocity 7 -> 6 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.5 h): engine clean (tick 553, 175 ticks, none failed, 11 perps, 22 depth books,
    `stats.requote` {22, moved 6}, 12 rate-limit replies in the scan phase). Backfill 12,791 markets to candle (was
    16,511). No fill (the day's two are 04:00Z and 10:00Z); 5 Rookie bots, AUM $1,000,216. 7 bell jobs done, none
    failed: three trader shifts "no control change", quants P6, P4 and P3 "nothing built", and Quant P7's power note
    (a 2c favourite cannot reach the bar in under 229 close days; not registered, no look spent): the one finding of
    the window, and it says two of the eight board rows can only ever be killed.
  - What the audit found: the vault and the board print verdicts to nobody. Seven looks are registered and become
    runnable at about 2027-01-01 13Z with no job that says so; the registrations' own CONFIRMED lines ("the PM may
    raise the allocation", "a capped Rookie seat is justified") reach a PM at its next routine shift, up to 24 h on,
    and a weekly ladder closes once a week. Also read: `perp_markout.py` on 1.17 million prints says MAKER EDGE
    NEGATIVE on all 11 perps (backlog 8: the lane nobody had read is shut at a 5 bps fee).
  - Changed (`ops/dispatch.py`, tests, role files; no engine, strategy, data or locked value; the vault's and the
    board's rules, bars and budgets untouched): `read_evidence` (registrations, LOOKS.jsonl, board.json, the backfill
    state; never raises), `evidence_jobs` (pure) and `plan(evidence=)`: at prio 1, after the CRO and CIO rituals,
    **`look`** when the backfill is complete and a registration has no look (one job an owner: the desk's quant, the
    Head of Research for HO-FUND-...; keyed by the set of unmade IDs, so a look left unspent on purpose costs no
    bell a day; the job states the power question, N x (3.02 / t)^2 close days) and **`verdict`** for the PM, once per
    ID and class: a look that reads CONFIRMED or REJECTED (not partial), an open board row that reads CONFIRMED
    FORWARD, LOSING FORWARD or REJECTED FORWARD. A FUND registration goes to the desk whose folder holds the file,
    else to every live desk that holds one of its series, else to the CIO. Every desk job prints EVIDENCE lines
    (its looks, its board rows, open board slots). `PM.md`, `QUANT.md`, `RESEARCH.md`, `_COMMON.md` say what each
    job is and that "noted" is not a decision. 635 tests pass (11 new); validate --strict and drill green.
  - Checked on the real tree: today's queue is unchanged (no evidence job: backfill incomplete, no decisive row).
    With `todo` set to 0 on a copy of health: `look:-:HO-FUND-001+...+004` (RESEARCH) and `look:P1`, `P4`, `P6`
    (QUANT) lead the queue; a simulated CONFIRMED HO-FUND-004 is one job, P3's PM; a simulated CONFIRMED HO-FUND-003
    is seven. An offline claim printed P8's evidence lines.
  - Not done, and not checked: no look exists yet, so no real `verdict` job has been seen; the board is as fresh as
    its last `forward.py run` (once a day); a `look` job tells the desk to ask whether the look can pass but the
    tools do not print the answer (backlog 4); whether a PM decides or writes "noted" is the next run's check.
- **2026-12-31 13:15Z — one book per market per tick: a bot decides on the book it is filled on** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261231T1300Z-one-book-per-market-per-tick.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 7 -> 8 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5 h): engine clean (tick 541, 0 errors, 11 perps, 22 depth books, 8 rate-limit replies in the
    scan phase). Backfill 16,511 markets to candle (was 20,399), candle days back to 06-26. 8 bell jobs done, none
    failed: P7 put the copper last-hour favourite on the board (FW-P7-002), P8's trader paused P8-07 for the perp
    holiday shut (12-31 20:00Z to 01-03 22:00Z), Engineering parked two decision requests, and the other five froze a
    prediction for tonight's closes or found nothing date-ready. One live fill (P8-07, one Brent T86 NO lot, maker).
    5 Rookie bots, AUM $1,000,218; no board row has a closed bet yet (first after tonight's 22:00Z closes).
  - What the audit found (backlog 2 of the last run, closed): the live tick was the one that was wrong. The scan reads
    every top of book, the depth books of the held and watched markets arrive about 6 s later, the strategy read the
    first, the broker filled on the second, and the frame recorded the first. A taker whose limit was the scan ask
    took nothing when the book had moved a cent, with no reject and no record, and took a better price when it had
    moved the other way. Five of the nine P3 orders since 12-28 met a different book (all four slow-tick ones):
    P3-03 took nothing on 12-29 at 20:45:58Z and 21:16:46Z (`rej` 0, an order's fair on the account), its replay buys
    182 lots at the first and loses $149.39; on 12-30 it filled at 0.76 and 0.85 against recorded 0.77 and 0.87. The
    same gap is P8-05's 28 and P8-06's 10 post-only rejects. Not checkable: the depth books were never recorded; the
    reading rests on the one code path with no fill and no reject and on the neighbouring frames.
  - Changed (engine with tests; no strategy, no data, no locked value, no replay code, perps untouched):
    `engine/fetch.py::requote`: a fetched depth book's top becomes the market's quote (yb/ybs, ya/yas, the NO side
    mirrored); a side the book does not show keeps its scan quote, a mix that would cross leaves the market as
    scanned; `stats.requote = {n, moved, kept}` in health. `engine/broker.py`: a taker that takes nothing without a
    reject is counted (`acct.miss`, `last_miss`); shown by `status.py --pod` ("took nothing xN"), the site record,
    `engine/stats.py` and a backtest's `misses`. `roles/_COMMON.md` says what changes for a desk;
    `research/notes/live-vs-replay-one-book-2026-12-31.md` has the table. 624 tests pass (11 new in
    `tests/test_requote.py`); validate --strict and drill green; the replay of P3-03's file from its seat is
    unchanged to the cent (old frames carry no depth book).
  - Live on the new code (commit `e3938f22`, CI green; the loop that started 13:07Z runs it): first tick read
    13:13:16Z, ok, 0 errors, `stats.requote` {n 22, moved 5, kept 0}: 5 of the 22 watched books had moved between
    the scan and the depth fetch inside one tick.
  - Not done, and not checked: no fill has been made on the new code yet (backlog 2 is the check, after tonight's
    22:00Z natgas close). An unwatched market's quote is still the scan's (backlog 4). A replay still fills
    one level; a live order with a limit through the touch walks five. Live records from before the commit are not
    restated and are not comparable with replays of the same ticks.
- **2026-12-31 07:40Z — the forward board: a frozen file earns out-of-sample close days without a seat** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261231T0705Z-the-forward-board.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 7 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.5 h): engine clean (tick 530, 0 errors, 11 perps, 22 depth books, 8 rate-limit replies in
    the scan phase, none fatal). Backfill 20,399 markets to candle (was 24,191), candle days back to 07-16. 8 bell
    jobs claimed, 7 done, none failed: P1, P4 and P6 each registered a hold-out look of their own (the vault is being used), P7 gated
    HORMUZ-701 and did not seat it, P5's trader found its three races close in December 2027, not tonight. No fill in
    the window. P3-03 +33.57, P3-04 -12.88, P4-07 +10.30, P8-07 -0.19, P5-02 -10.60; AUM $1,000,218. The ledger's 30 perp
    fills end on 12-25 02:16Z: no desk has traded a perp for six days.
  - What the audit found: every verdict waits for the calendar, and only seated files collect close days. A gated,
    unseated file collects nothing while it waits, a seat costs a desk its rank, and a hold-out look is 4 a desk on
    hourly candles with an assumed size. `backtest.py --mode fine` already replays any file on the real two-minute
    books, but by hand, over a window the author picks, on a file that may have changed since.
  - Changed (no engine code, no strategy, no data, no locked value): new `scripts/forward.py` (`register`, `run`,
    `status`, `close`). A registration freezes a strategy file's sha256 and the instant; `run` replays it through the
    real engine only on frames recorded after that instant (the bot starts flat and cold, as at a seat), reads close
    days, the one-tick-later net and contracts got against displayed, and files `research/forward/BOARD.md`. The
    record turns VOID when the file changes. Verdict in code against one bar (56 open slots: t 3.12): TOO FEW DAYS
    under 20, LOSING FORWARD at 10+ days and t <= -2, REJECTED, NOT CONFIRMED, CONFIRMED FORWARD. 6 open a desk, 8
    for FUND. `validate.py --strict` fails a registration that was edited, written by hand, dated in the future or
    dated before the commit that added it; `status.py` prints the board; `_COMMON.md`, `QUANT.md`, `PM.md` and
    `RESEARCH.md` (daily job step 1a) say when to register and how to read it. 613 tests pass (9 new); validate
    --strict and drill green.
  - Seeded, seven files, registered 06:53Z by the session clock: FW-P3-001 and -002 (the seated natgas shoulder
    files), FW-P4-001 (the seated AAA shoulder), FW-P1-001 (Brent shoulder, unseated), FW-P6-001 (gold and silver
    shoulder, unseated), FW-P7-001 (HORMUZ-701, unseated), FW-P8-001 (Brent last-hour maker, `--prints volume`,
    unseated). All read "nothing yet": no frame is newer than the registration. First rows after tonight's 22:00Z
    closes.
  - Checked on the real ledger (not on the board: `since` set to each seat instant, 35 to 40 s a file with a series
    filter): P3-04's file takes the same two natgas closes its live record did with the same signs (12-29 lost,
    12-30 won; -126.07 at the sandbox's size against the live -12.88 at a $75 cap). P3-03's file does NOT match its
    live record: the replay loses $148.94 on 12-29, live made no fill that day. Not explained: backlog 2.
  - Not done, and not checked: the dispatcher does not offer registration as a job; the seeds' `--why` and `--kill`
    lines are mine, not the desks'; a board row is default params at $10,000, so its dollars are not a Rookie's;
    the registration instant is the session's clock, which I saw run behind the scheduler's by tens of minutes
    (harmless here: no frame lies between them). The bar bounds the files open together, not the board over years.
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
  - 12-31 01:10Z the hold-out vault: history markets closing before 2026-08-22 (32,595 rungs, 967 events) are left out
    by every `engine.panel` reader and read once, by a committed registration (`scripts/holdout.py`; 4 looks a desk,
    8 for FUND, one bar t 3.02 for all 40; `validate.py --strict` enforces it). In sample is exactly the old 120-day
    window (natgas cell 49 close days, +10.85c, t 4.98). HO-FUND-001 to 004 registered, not run.
  - 12-30 18:55Z a year of Kalshi's own history, not 120 days (`history.days` 365, re-opening a finished state; perp
    candle archive 380 days). Measured: pooled deep favourites +1.27c a day, t 1.48, 4 losing days of 119 (one
    fat-tailed bet, not five edges); WEEKFAV does not extend to Hormuz or EIA crude.
  - 12-30 13:10Z `f947c152` Kalshi's own history for the count, release and month-end ladders (`history.series` 38 ->
    55: 31,055 settled markets on 936 events; a third of the flow had 0 to 2 settled events). PortWatch barred by the
    IMF terms; a momentum forecast of the AAA print loses to the weekly ladder's centre.
  - 12-30 07:00Z `79ef5e57` one markout tool (`scripts/markout.py`, six books net of fees, UTC day the unit): the taker
    who prints loses on all ten biggest ladders; only the order first at the touch is paid on the fuel ladders.
  - 12-30 01:40Z `6306e361` a taker fill, one tick later (`late_fills`, `scripts/late.py`): P3-04's three live fills
    cost +3.2c a contract a tick later.
  - 12-29 19:05Z `646a971e` a two-minute book before every trade for every market (volume-step rows with `pv`).
  - 12-29 13:10Z `48345dbb` a post-only bot can be replayed (`--prints volume|strict`); a passive maker on the
    15-minute platinum and palladium markets loses 19c a contract (t -8.7): closed on the maker side.
  - 12-29 07:05Z `616e486c` the perp index is never newer than the quote a bot is filled at (perps fetched first;
    `--perp-lag`; the 15-minute perp-ref probe +$77.55 at lag 0, -$529.98 at lag 1).
  - 12-29 01:15Z `3c2659b5` `backtest.py --mode fine`: a bot on the recorded two-minute books at displayed size, the
    live clocks, close days as the unit.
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
