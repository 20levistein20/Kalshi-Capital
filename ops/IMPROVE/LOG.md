# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-01 01:10Z)
1. **Check that the looks were made, that the power readings were used, and that the verdicts were acted on.** The
   backfill ends about 2027-01-01 16Z (`todo` 9,215 at 00:43Z, about 600 an hour); the `look` jobs then go to the Head
   of Research and the quants of P1, P4 and P6. `python3 scripts/holdout.py status`, `LOOKS.jsonl` (`power`, `anyway`),
   `ops/sessions.jsonl` for `look:` and `verdict:` ids, each desk's `decisions.jsonl` for a decision, not "noted".
   Expected from the power table (this run): the fund makes 001, 004 and 003 and says why for 002 (NOT READABLE, 23
   days expected against a floor of 20); P1, P4 and P6 leave theirs unspent or write why `--anyway`. If the fund's
   are unmade 6 h after `todo` 0, make them (001, 004, 003; never `--partial`). A CONFIRMED HO-FUND-002 has no
   strategy file behind it. Then: a desk whose look read UNLIKELY needs the sharper cell, and `forward.py register`
   could print the same reading against the board's bar (days to reach t 3.12 at the in-sample rate, and the date).
2. **The verdict on a short-tail book.** The power line's NOT READABLE says what the verdict rule also faces: a t on
   a payoff that wins 2 to 13c and loses 87 to 98c is not normal, and "at least one losing day" is a patch. An exact
   test of the loss rate against the break-even rate (price paid) is the honest one. The rule is the owner's and the
   CRO's: write the case with numbers from the first looks (`ops/requests/`), do not change it.
3. **A red CI is nobody's job.** Seven pushes went red over 55 minutes and the only trace was one sentence in the
   research daily note. `ops/dispatch.py next` should run `validate.py --strict` (2 s) on its clean checkout before
   it prints a job and, when it fails, offer Engineering a `repair` job ahead of everything with the error lines in
   it; `status.py` should print the state of the last CI run where `gh` is there. Also `scripts/ci_guard.py`: a push
   whose `before` lies behind the clone's edge gives an empty `rev-list` and prints "clean over 0 commit(s)".
4. **Let the board replay a seated file at its seat's allocation and params beside the default row.** The one-book
   fix held on its first close (this run: P3-03 live and its board row agree to the lot and the cent), but P3-04's
   live record (92 lots at $1,250) and its row (185 lots at $10,000) cannot be compared in dollars.
5. **Read the board's first rows** (`python3 scripts/forward.py run`; four rows have one close day each). Candidates
   not on the board: BARRIER-512, LADDERFAIR-722, PASSTHROUGH-434/435, MAKER-824; WEEKFAV-701 has no file.
6. **The quote of a market nobody watches is still the scan's.** Fetch the markets inside their last 3 h LAST in the
   scan and stamp each row with its fetch time; raise the depth list for rungs inside their last 90 minutes if the
   request budget allows; keep `lv` in the fine frames so a replay can walk the levels a live order walks.
7. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine, `markout.py`, the hold-out verdict and the board row for the file; refuse
   READY TO SEAT on "LOSES", "TRUNCATED", a REJECTED look or LOSING FORWARD; assert a strategy's series against
   `series_by_pod[POD]` at the seat; refuse a mutant beside its parent under 10% differing orders.
8. **Read the markout tool when its days exist** (`markout.py --brief`: near-close cells from 2027-01-01, far ones from
   01-04). Then the `--brief` table into the research daily job, and score the side rule and the one-print-a-step
   price against the markets with real prints. First reading, not evidence: the taker who prints loses 1 to 3c at
   +600 s on every ladder with volume; only the order first at the touch is paid.
9. **Perps: the maker lane is measured shut; say so to the desks and stop offering it.** `scripts/perp_markout.py` on
   1.17 million prints: MAKER EDGE NEGATIVE on all 11 (quoted half-spread 0.5 to 3.7 bps against the 5 bps maker fee).
   A taker round trip is 24 bps of fees before the spread, so a perp trade needs a signal worth 25+ bps: a release
   (EIA, storage), or the ladder's centre against the perp `ref` (P3's 12-31 same-print call: +5.6c). One line in
   `_COMMON.md` and the perp desks' charters; perps reopen 01-03 22Z.
10. **Where the quant shifts go.** Six of seven quant shifts in this window built nothing (two froze a call before a
    print, which is the right use of a dateless shift). P7's rule of thumb belongs in `QUANT.md`: only a 10c-class
    cell on a daily ladder is provable in months; the AAA weekly and monthly WIDTH 3 to 6 days out and the count and
    release ladders with history are the open ones. The CIO should say whose KXHORMUZMAX, NORM and ZERO are.
11. **Move the eleven grandfathered study scripts to `engine.panel`**; finish the live check of the print rule (P8-07's
    file with `--prints volume` against its live fills).
12. Smaller: the `verdict` burst (a CONFIRMED HO-FUND-003 is seven PM jobs: group them per desk if it happens);
    `backtest.py --mode history` and `cell.py` header "in sample: closes from 2026-08-22"; stated-vs-delivered per bot
    in the weekly report; the broker drops a resting order at its expiry tick before reading that tick's prints; perp
    funding rule (waits for the CRO); keyless EIA files; `und` missing on the 15-minute and Hormuz rows; P5-02 holds
    2027-dated races on a $10,000 seat; a closed perp's book is stale (copper: mid 6.455 against ref 6.023, spread
    0.89 at 00:43Z): check that no mark or signal reads a closed perp's mid.

For the owner (not changeable by this loop):
- **5 of 80 seats are filled and 0.07% of AUM is at work, 13 days in.** `roles/PM.md` says keep 6 to 10 bots seated;
  the desks keep one, because a seat costs rank, an idle clock and a cull, and every earlier seat on thin evidence
  died. The forward board (12-31) lets a file earn evidence without a seat, and a CONFIRMED look or board row is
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
- **2027-01-01 00:50Z — validation that is true in a shallow clone: CI green again, two ledgers git now guards**
  (Fable). Prompt: `ops/IMPROVE/prompts/20270101T0050Z-validation-true-in-a-shallow-clone.md`. Commit: the one that
  adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 3 ·
    research velocity 6 · honesty of measurement 9 -> 8 as found, 9 after · competitiveness of the desks 3 · on track
    to a real edge 4.
  - Since the last run (5.5 h): engine clean (tick 565, 0 errors, 11 perps; perps shut for the holiday to 01-03 22Z).
    Backfill 9,215 markets to candle (was 12,791): it ends about 16Z, not 13Z. 11 bell jobs done, none failed: P1's PM
    gated a Brent 2 h width file and put it on the board (FW-P1-002), the research daily killed CRACK-202 on its idle
    prong and rejected PASSTHROUGH-405 and -436 with numbers, P2 and P3 froze a call before a print, P7 measured the
    12-31 copper move (perp-jump lag: null); the other quant shifts built nothing. Fills: P3-03 182 NO at 0.81 and
    P3-04 92 NO on the 12-31 natgas close, all won (+32.61, +16.09); AUM $1,000,266 (+$50). 5 Rookie bots.
  - What the audit found: **CI had failed on every push since 12-31 23:49Z** (7 of 7; the 293 runs before were green),
    at `validate.py --strict`: seven forward registrations "7.0 h before the commit that added it". The registrations
    are fine; the check was mine and wrong. CI and every session work in a clone of 50 commits, and at its edge git
    names a parentless commit as the one that "added" every file. Fifty commits after the seeds were filed, the edge
    became their adding commit. Every later registration would have followed, and a red CI hides the checks that
    matter (locked values, protected paths, the vault's bypass scan). Reading the check showed three things it never
    covered: a look's line and result could be deleted from `LOOKS.jsonl` and the budget came back; a registration's
    settings (`series`, `prints`, `clock`, `perp_lag`) could be edited after its first rows; a `reg/` file and its
    register line edited together passed once behind the edge.
  - Changed (scripts with tests; no engine, fund, strategy, data, locked value, `validate.py` or `.github/`; the
    vault's and the board's rules, bars and budgets untouched): new `scripts/gitfacts.py` (`edge`, `added`, `oldest`,
    `append_only`, `unchanged`: a fact inside the history this clone holds, or None). `forward.repo_checks`: the
    backdate check is skipped behind the edge and unchanged where git sees the commit; `REGISTER.jsonl` must be
    append-only; a `reg/` file must be byte-for-byte as first committed. `holdout.repo_checks`: `LOOKS.jsonl` must
    be append-only. A 50-commit window is enough because CI runs on every push: a bad change fails at the push that
    makes it. `ENGINEERING.md` says a git-history check goes through `gitfacts`, and what to do with a validate
    error on a file your shift did not touch. 645 tests pass (10 new, on real git repositories, a full one and a
    `--depth` clone); validate --strict and drill green.
  - Checked: validate on this checkout (shallow, 50 commits) prints `valid`, was 7 errors. With the edge test removed
    from `added`, the two regression tests fail. On the real tree, by hand and reverted: line 1 of REGISTER.jsonl
    changed and `prints` changed in FW-P4-001.json both fail, each named.
  - Backlog 2 of the last run, closed for P3-03: its live fill on the new one-book code (182 NO at 0.81, 21:01:48Z,
    +32.61) and its board row (one fill, 182 of 500 shown, +32.61) agree to the lot and the cent; neither P3 account
    has a `miss`. P3-04 is the same close and sign but not comparable in dollars (backlog 4).
  - **Second commit of the run: the power of a look, printed before the look is spent** (prompt
    `ops/IMPROVE/prompts/20270101T0100Z-the-power-of-a-look.md`; done now because the looks can be spent from about
    16Z). `holdout.py power [ID ..]` and `check` print, from the in-sample run and a COUNT of the hold-out's close
    days (no hold-out quote or outcome read; a test spies on the readers), the close days with a bet to expect, the
    t to expect against 3.02 at the full in-sample mean and at half of it, and one reading fixed in code. `run`
    refuses CANNOT PASS and UNLIKELY TO PASS (under an even chance at the FULL mean) unless `--anyway`; the look
    stays registered, nothing is spent, and a power line that fails to compute never blocks. The bar, budgets,
    boundary and verdict rule are untouched. The dispatcher's `look` job, `QUANT.md`, `RESEARCH.md`, `_COMMON.md`
    and the vault's README say so. 649 tests pass (4 more); validate --strict and drill green.
  - First output on the seven registrations (in sample only, 4 min 21 s): HO-FUND-001 natgas cell, 55 close days
    expected, t 5.3 at the full mean (99 in 100) and 2.6 at half (35); HO-FUND-004 P3-03's file t 4.2 (88 / 18);
    HO-FUND-003 t 4.1 (85 / 16): all three CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN. HO-FUND-002 weekly favourites:
    NOT READABLE (13 in-sample days, none lost; 23 expected against a floor of 20). **HO-P1-001 20 in 100, HO-P4-001
    48, HO-P6-001 7: UNLIKELY TO PASS**, each at the full in-sample mean: three desk looks that would most likely
    have been spent on NOT CONFIRMED. So the fund's one real lead has about a one-in-three chance of CONFIRMED if the
    true edge is half of what the sample shows; that is the honest size of what 16Z can tell us.
  - Not done, and not checked: `stats.requote` at the 20:45Z to 21:01Z ticks (health holds the last tick only);
    history behind a clone's edge is not checked by anything, by design; `ci_guard.py` has its own edge case and
    nobody is told when CI is red (backlog 3); the power reading is a normal approximation on a skewed payoff and
    its close-day count assumes the hold-out's candles cover its days as the sample's do; the board has no power
    line yet (backlog 1); no look has been made, so no refusal has been seen outside the tests.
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
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
  - 12-31 07:40Z the forward board (`scripts/forward.py`): a frozen file is replayed only on books recorded after its
    registration, no seat needed; verdict in code against one bar (t 3.12), TOO FEW DAYS under 20; seven files seeded.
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
