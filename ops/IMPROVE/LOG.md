# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-01 07:00Z)
1. **Check that the looks were made and acted on, HO-FUND-005 among them.** The backfill ends about 15Z (`todo` 5,471
   at 06:42Z, about 620 an hour); the `look` job then goes to the Head of Research (001, 003, 004 and now 005; 002
   reads NOT READABLE) and to the quants of P1, P4 and P6, whose three registrations are PARTS of 005 and read
   UNLIKELY TO PASS alone: expected is that they leave theirs unspent. `holdout.py status`, `LOOKS.jsonl`,
   `ops/sessions.jsonl` for `look:` and `verdict:` ids, each desk's `decisions.jsonl`. If the fund's are unmade 6 h
   after `todo` 0, make them (never `--partial`). Power, in sample: 001 99 in 100 at the full mean and 35 at half,
   005 79 and 14, 004 88 and 18, 003 85 and 16.
2. **The pooled daily shoulder has no strategy file.** The table's second row (NO at YES 10-25c one hour before the
   settle on the daily ladders) holds without natgas (+6.93c, t 3.44, 88 close days) and is traded only on natgas
   (P3-03, P3-04) and in part on AAA (P4-07). Whatever HO-FUND-005 reads, the forward board needs no look: write the
   cell once per desk's own series as a mutant of `p3_natgas_shoulder_sell_m1.py` (declared fork; series and the
   settle offset for KXWTI are the only changes), through `admit.py`, `--mode history` and `--mode fine`, and register
   each (5.2 pooled close days a week against natgas's 3.0). The CIO says who runs a pooled file; P8 holds most of
   the series. Also the new single-ladder rows: KXDIESELD NO 10-25c at 2 h (no recorded rung yet: check the book
   exists at all), KXCOPPERD NO 2-10c at 12 h.
3. **Did the lead table change what a quant shift does?** Count, over the next 12 quant shifts, how many end with a
   `cell.py` note or a file on the board for a LEADS row, against "nothing built" (7 of the last 7 before it). If
   it did not, the line must move from the job's printout into the job itself (a `lead` job an unbuilt SURVIVES row).
   Then: the recorded books in the table (size at the quote, per row), a maker column (NO bid + 1 tick filled from
   the volume steps) for the rows where the taker pays, `forward.py register` printing the same `need` and date.
4. **The verdict on a short-tail book.** A t on a payoff that wins 2 to 13c and loses 87 to 98c is not normal, and
   "at least one losing day" is a patch. An exact test of the loss rate against the break-even rate (price paid) is
   the honest one, for the vault, the board and the lead table alike. The rule is the owner's and the CRO's: write
   the case with numbers from the first looks (`ops/requests/`), do not change it.
5. **A red CI is nobody's job.** `ops/dispatch.py next` should run `validate.py --strict` (2 s) on its clean checkout
   before it prints a job and, when it fails, offer Engineering a `repair` job ahead of everything with the error
   lines in it; `status.py` should print the state of the last CI run where `gh` is there. Also `scripts/ci_guard.py`:
   a push whose `before` lies behind the clone's edge gives an empty `rev-list` and prints "clean over 0 commit(s)".
6. **Let the board replay a seated file at its seat's allocation and params beside the default row** (P3-04's live
   record, 92 lots at $1,250, and its row, 185 lots at $10,000, cannot be compared in dollars), and read the board's
   first rows after Monday's closes. Not on the board: BARRIER-512, LADDERFAIR-722, PASSTHROUGH-434/435, MAKER-824.
7. **The quote of a market nobody watches is still the scan's.** Fetch the markets inside their last 3 h LAST in the
   scan and stamp each row with its fetch time; raise the depth list for rungs inside their last 90 minutes if the
   request budget allows; keep `lv` in the fine frames so a replay can walk the levels a live order walks.
8. **The gate asks for real-data evidence, and the CRO's Batch 12 rules become code.** `admit.py` and the PM seat check:
   print the history, `cell.py`, fine, `markout.py`, the hold-out verdict and the board row for the file; refuse
   READY TO SEAT on "LOSES", "TRUNCATED", a REJECTED look or LOSING FORWARD; assert a strategy's series against
   `series_by_pod[POD]` at the seat; refuse a mutant beside its parent under 10% differing orders.
9. **Read the markout tool when its days exist** (`markout.py --brief`: near-close cells from 2027-01-01, far ones from
   01-04), the `--brief` table into the research daily job. First reading, not evidence: the taker who prints loses
   1 to 3c at +600 s on every ladder with volume; only the order first at the touch is paid.
10. **Perps: the maker lane is measured shut; say so to the desks and stop offering it** (`perp_markout.py`: MAKER EDGE
    NEGATIVE on all 11; a taker round trip is 24 bps of fees, so a perp trade needs a signal worth 25+ bps). One line
    in `_COMMON.md` and the perp desks' charters; perps reopen 01-03 22Z. A closed perp's book is stale (copper: mid
    6.455 against ref 6.023 at 06:42Z): check that no mark or signal reads a closed perp's mid.
11. Smaller: move the eleven grandfathered study scripts to `engine.panel`; the live check of the print rule; the
    `verdict` burst (group per desk); `backtest.py --mode history` and `cell.py` header "in sample: closes from
    2026-08-22"; stated-vs-delivered per bot in the weekly report; the broker drops a resting order at its expiry
    tick before reading that tick's prints; perp funding rule (waits for the CRO); keyless EIA files; `und` missing
    on the 15-minute and Hormuz rows; P5-02 holds 2027-dated races on a $10,000 seat; the CIO should say whose
    KXHORMUZMAX, NORM and ZERO are; KXTTFD has no rung in the shoulder band in sample (is its ladder quoted at all?).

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
- **2027-01-01 06:45Z — the lead table: one declared grid by close day, ranked by the date a cell could be proven**
  (Fable). Prompt: `ops/IMPROVE/prompts/20270101T0650Z-the-lead-table.md`. Commit: the one that adds this entry.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 3 ·
    research velocity 6 -> 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (6 h): engine clean (tick 576, 0 errors, 11 perps, 7 of them shut to 01-03), CI green on
    every finished run of the last 25. Backfill 5,471 markets to candle (was 9,215): it ends about 15Z. 10 bell jobs
    done, none failed, no quant shift built a bot: P4 killed a pair maker (MAKER-825), P8 closed OVERREACT-824 and its PM swapped the paused P8-07
    for a guarded m6 (P8-08, no edge claimed), P7 took a first census of KXHORMUZMAX and NORM (no lead), P3 scored its
    same-print call, three trader shifts changed nothing. One fill (P4-07, 20 NO at 0.87 on the AAA daily; its
    result is not on the ledger yet).
    AUM $1,000,263. No look made (none can be until `todo` 0). Nothing closes until Mon 01-04 04:59Z.
  - What the audit found: the fund reads its own history one cell at a time. `cell.py` answers a cell somebody thought
    of; `calibration.py` scans by event in five coarse horizons (its 0-2 h bucket hides that the shoulder lives at one
    hour). Nobody pools a cell across ladders by close day, so three desks each registered a PART of one effect
    (HO-P1-001 Brent, HO-P4-001 AAA and diesel, HO-P6-001 gold and silver: the same NO 10-25c last-hour cell), each
    UNLIKELY TO PASS alone (20, 48, 7 in 100), and seven quant shifts in a row ended with nothing to build.
  - Changed (scripts, the dispatcher's printout, role files, tests; no engine, fund, strategy, data or locked value;
    `cell.py`, the vault's and the board's rules, bars and budgets untouched): new `scripts/leads.py` (8 s): one pass
    over the in-sample history through `cell.collect`; a grid fixed in code (each ladder alone, DAILY, WEEKLY, MONTHLY,
    ALL x 1, 2, 3, 6, 12, 24, 48 h before the settle x six bands x both sides = 3,360 cells, 798 with 20+ close days
    counted); the scan's own Bonferroni bar (t 3.84); a reading fixed in code from `cell.verdict`; for each positive
    cell the close days the forward board needs at the in-sample mean and at half of it, the cell's close days a
    week, and the date that makes; a group row's weakest leave-one-out reading; the pooled grids printed whole; the
    exact next `cell.py` command with `--tried 798`. `research/leads/latest.{md,json}`. `ops/dispatch.py`: every desk
    job prints up to three LEADS rows on its own series with the vault and board records already there (the queue is
    unchanged). `RESEARCH.md` 1c (run it daily; group rows are the Head of Research's), `QUANT.md`, `_COMMON.md`.
    664 tests pass (15 new); validate --strict and drill green.
  - First table: 6 cells survive the scan, 24 are leads under its bar, 8 unproven, 417 measured nulls (100 places
    where both sides lose). (1) KXNATGASD NO 10-25c 1 h: +10.85c, t 4.98, 49 days, to the cent as `cell.py` has it.
    **(2) The same cell on all nine daily ladders: +7.85c, t 4.54, 12 losing of 90 close days, halves +8.26 / +7.43;
    weakest leave-one-out +5.92c, t 2.52 (without AAA, not without natgas).** Drilled with `cell.py` WITHOUT natgas
    (`research/notes/leads-daily-shoulder-without-natgas-2027-01-01.md`): holds, +6.93c, t 3.44, 12 losing of 88 close
    days, halves +7.96 / +5.90, all seven quoted ladders positive alone (WTI +2.09c to diesel +9.16c), mirror not
    (+1.80c, t 0.62), fading with the horizon (2 h +3.84c, 3 h +2.74c); recorded books: 15 events on 8 close days,
    +6.29c a day, displayed size median 431. The fund's one lead is a daily-ladder effect, not a natgas one, at 5.2
    close days a week instead of 3.0. (3) KXDIESELD NO 10-25c 2 h: +10.38c, t 4.08, 1 losing of 40 (no recorded rung
    yet). (4, 6) NO 2-10c 1 h pooled: +1.9 to +2.1c, t 4.0 (HO-FUND-003's family). (5) KXCOPPERD NO 2-10c 12 h:
    +2.11c, t 3.93. Flat: no pooled daily cell 6 h or further out reaches t 2 (best 1.55 of 48); no pooled weekly
    cell under 25c at any horizon (best 0.47 of 28).
  - **Registered, not run: HO-FUND-005**, the cell on the eight daily ladders other than natgas (no market shared
    with HO-FUND-001: a replication on other series). `holdout.py check`: in sample as above; power CAN PASS ONLY AT
    THE FULL IN-SAMPLE MEAN, about 110 hold-out close days with a bet, t about 3.8 expected (79 in 100; 14 in 100 at
    half the mean). It is the fund's fifth of eight looks registered; its kill line leaves the three desk part-looks
    unspent either way.
  - Checked: the natgas row equals `cell.py` to the cent; the pooled row without natgas was run by `cell.py` itself,
    not by the new code; an offline claim in a copy of the tree printed LEADS for P2 (three rows, with HO-FUND-003,
    005 and HO-P4-001 named) and none for P5, which has no row; `dispatch.py status` queue unchanged.
  - Not done, and not checked: no strategy file trades the pooled cell (backlog 2); the table reads hourly closing
    quotes with no size and assumes the ask can be taken; its t is a normal reading of a short-tail payoff (backlog
    4) and `readable by` assumes the in-sample mean and spread hold forward; t 3.44 without natgas is under the
    scan's own 3.84, and I chose to drop natgas after seeing the pooled row (one look, stated in the registration);
    neighbouring windows and nested pools are correlated, so 798 is not 798 independent tests; whether a quant acts
    on a LEADS line is the next run's check (backlog 3).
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
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
  - 12-31 19:10Z evidence becomes work (`ops/dispatch.py`): `look` when the backfill is complete and a registration has
    no look, `verdict` for the PM once per ID and class; every desk job prints EVIDENCE lines. Also read: MAKER EDGE
    NEGATIVE on all 11 perps at a 5 bps maker fee (1.17 million prints).
  - 12-31 13:15Z `e3938f22` one book per market per tick (`engine/fetch.py::requote`): a watched market's depth book is
    the quote the bot reads, is filled on and the frame records; `acct.miss` counts a taker that took nothing. Before
    it, five of nine P3 orders met a book 1 to 5c from the quote they were sized on (P3-03's missed -$149 fill, 12-29).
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
