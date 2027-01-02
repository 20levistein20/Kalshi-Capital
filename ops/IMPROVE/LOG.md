# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-02 13:20Z)
1. **A fine replay spends about nine tenths of its time re-reading and re-cleaning the perp history, every tick.**
   Sampled on this run's replays (py-spy, 12 samples): 7 in `clean_candles` under `PerpHistory.__init__`
   (`engine/runner.py` 283), 3 in `json.load` of `perp_tape` / `perp_bars` / `perp_candles`, 1 in `perptape.update`
   writing. One replay of 3,130 frames takes 8 to 10 CPU minutes (four at once on a 2-core session all died at a
   500 s timeout); a bot that reads no perp pays the same. Build the history once per replay and cut it by `now`,
   or memoise the clean by the candle file's identity; the test is a perp-priced file's replay identical to the
   cent before and after. A quant shift is 25 minutes and `forward.py run` takes 5 for 15 files.
2. **Read FW-FUND-003 beside FW-FUND-001 after the closes of 01-04 to 01-08** (this run's note): the events only
   the maker filled and how they settled are the whole question. `forward.py` could print, for a `--prints` file,
   a "beside" line against a named taker file on the same close days (shared events, maker-only events, lost of
   each), so the kill line's 5-point rule is read from the board and not by hand.
3. **A replay cannot lose on a book that is not there** (now with a measured case: gold 12-30 T3526 cost the maker
   -71.45 on 85 lots where the taker's tick showed 0.26 contracts and its replay shows 10 of 10). `backtest.py
   --mode fine` and the board print, per file, the orders WANTED and cut to zero by size with what each would have
   paid at one lot.
4. **`markout.py` cannot ask a cell's question**: one split at a time and both sides of the maker pooled, so "a NO
   bid, 10-25c, last two hours" is not in it. A `--where band=..,ttc=..,dir=..` filter (declared, counted in the
   looks) would have answered this run's question in one command before a file was written.
5. **The width table as a tool, with the vault behind it** (`research/notes/ladder-width-in-sample-2027-01-02.md`):
   `scripts/width.py` by close day with a bootstrap, both shoulders apart, and a `width` tool in `holdout.py`, so ONE
   registered look says whether AAA, Brent, diesel and natgas are too wide late and gold and silver off-centre.
6. **The verdict on a short-tail book**: HO-FUND-003 is t 7.72 by close day and 10 lost of 532 events against 13.3
   at break-even. Write the case in `ops/requests/` for the CRO and the owner; do not change the vault's rule.
7. **A red CI is nobody's job.** `ops/dispatch.py next` runs `validate.py --strict` on its clean checkout before it
   prints a job and offers Engineering a `repair` job; `status.py` the last CI state. (CI green on every finished run of the last 12.)
8. **The board replays a seated file at its seat's allocation and params beside the default row**, caches finished
   close days by sha (with 1, the board's run drops from minutes to seconds).
9. **The gate asks for real-data evidence, and the CRO's Batch 12 and 13 rules become code** (`admit.py` prints the
   history, cell, fine, markout, hold-out and board lines AND the size card for the file; refuses READY TO SEAT
   on LOSES / TRUNCATED / REJECTED / LOSING FORWARD; series against `series_by_pod`; no second seat on one book).
10. Smaller: a done size job is not checked for its line in `decisions.jsonl` (both of today's left one); the size
    card takes a strategy file instead of a look's cell and writes a `card.json`; a paused seat still gets a size
    job; the scan's 429s (56 in one tick on 01-02); `legs_by_pod`; the eleven grandfathered study scripts;
    stated-vs-delivered per bot in the weekly report; perp funding (CRO, parked to 01-04); keyless EIA files. Done
    by others since the last run: the deep-favourite pool file (Engineering, FW-FUND-002, for the CIO).

For the owner (not changeable by this loop):
- **The fund has its first result that held on data nobody had read: HO-FUND-005** (NO on rungs priced 10-25c in the
  last hour of the daily ladders, natgas left out): +8.25c a contract, t 5.61 on 124 hold-out close days, after +6.93c,
  t 3.44 in sample. It is a tail bet (18 losing days, about 85c each) and its size is unproven: candle quotes carry
  none. Nothing is seated yet; the CIO and seven PMs have one job each to decide it. The natgas cell that started it
  (HO-FUND-001, P3-03) did NOT hold (t 0.56) and P3-03's file was REJECTED as a bot.
- **The first try at making the one confirmed edge bigger went the wrong way** (this run, 5 recorded close days, not
  evidence): the same cell bought by a resting bid instead of at the ask lost 4c to 6c a contract where the taker
  made 13c, and both of its losing events were ones only a resting order was filled on. The file is on the forward
  board (FW-FUND-003), seated by nobody. Until it says otherwise, HO-FUND-005's size is the taker's.
- **The one confirmed edge is small: about $90 to $170 a week for the whole fund at the locked limits** (the size
  card of HO-FUND-005's pool, 01-02: $326 an event at a $30,000 bot, about 200 contracts an event on recorded
  books). That is 0.5% to 0.9% a year on $1,000,000, as a taker. It is seated at $10 to $100 an event today. The
  limit that binds every seat is the bot ladder (-10% halves a bot), so the lever is the allocation, which the
  PMs have not used; the limit that binds the pool is the locked 0.30 x room per subject. Both are yours.
- **HO-FUND-003 (the deep favourite) reads CONFIRMED by the vault's t (7.72) and PROBE ONLY by the size card**: 10
  events lost of 532 out of sample, 13.3 at break-even for a file that loses its stake. Three seats were made on
  it at $20 to $75. The vault's verdict rule (a t by close day on a short-tail payoff) is yours and the CRO's.
- **9 of 80 seats are filled and under 0.1% of AUM is at work, 14 days in.** Four seats followed the two CONFIRMED
  looks within six hours (P1-04, P3-05, P4-08, P6-06), all at probe size.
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
- **2027-01-02 12:42Z — a maker for the pooled shoulder: one file, gated, replayed both ways, on the board; the
  first replay is against it** (Fable). Prompt: `ops/IMPROVE/prompts/20270102T1250Z-a-maker-for-the-pooled-shoulder.md`.
  Commit: the one that adds this entry. Kind: a strategy mutant for the forward board (backlog 2 of the run before).
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 4 ·
    research velocity 6 (was 7: see backlog 1) · honesty of measurement 9 · competitiveness of the desks 5 (was 4:
    two PMs acted on a card within 2.5 h) · on track to a real edge 5.
  - Since the last run (6 h): engine clean (tick 635, 0 errors, AUM $1,000,258); CI green on every finished run of the last 12; 11
    bell jobs done, none failed. **Old backlog 1 closed: both size jobs were worked.** The P4 PM cut P4-07 to its
    card ($100 -> $37) and P4-08 to the probe ($75 -> $20); the P6 PM held P6-06 at $10 in writing with a numeric
    review trigger. Engineering built the CIO's deep-favourite pool file (FW-FUND-002). P5's quant split the shoulder
    cell by path state: not told apart. P7's: the EIA ladder closes a minute before its print. Markets shut to 01-04.
  - What the audit found: the one confirmed edge (HO-FUND-005) is capped as a taker at $90 to $170 a week, and the
    only untested way to make it bigger inside the locked limits was the other side of the same trade. `markout.py`
    could not answer it (backlog 4): its band table pools both sides and all hours (`mk+1` -1.56c at +600 s in
    15-85c, t -1.8, 7 days).
  - Changed (no engine, fund, scripts, data, roster, allocation or locked value; nothing seated):
    `strategies/p8_flow/p8_daily_shoulder_pool_maker.py` (MAKER-829; a declared mutant of the pool file with ONE
    change: a post-only NO bid one tick inside the best NO bid where the spread is 2+ ticks, from 2 h before the
    settle; the parent's cell, caps and fair; resting counted against every cap as filled; pulled the tick its rung
    leaves the cell; `ttl` 2). Gate SHIP (hash f17336b60df01e80). `tests/test_pooled_shoulder_maker.py` (7 tests):
    709 pass; validate --strict valid; drill passed. Registered **FW-FUND-003** (fast clock, `--prints volume`).
    Note `research/notes/pooled-shoulder-maker-first-replay-2027-01-02.md`.
  - Measured (recorded books 12-27 to 01-02, default params, each replay once): **maker `--prints volume` 603
    contracts, 10 events on 5 close days, 8 won 2 lost, -34.09, -5.65c a contract; `strict` 591, -23.41, -3.96c;
    the taker parent on the same frames 1,241 contracts, 10 of 10 won, +162.17, +13.07c.** The maker bought cheaper
    (booked edge +6.7c against +5.9c) and bought the wrong events: gold 12-30 T3526 (85 lots lifted in the last two
    minutes of its window, -71.45; the taker's tick found 0.26 contracts there) and Brent 12-30 T85 (filled from
    0.89 down to 0.78, -31.91). On the five shared events it is fine. It was not given more size than the taker.
  - Not done, and not checked: five close days count nothing (t -0.29; one event is 210% of the loss); the queue a
    real order sits in is "first when it improves" and no more; no parameter was changed after a replay, so the two
    things it suggests (no top-up under the first fill's price, no new quote in the window's last minutes) are
    untested; the board has not run since the registration (FW-FUND-003 and FW-FUND-002 read "not run yet"); the
    parent's saved backtest was re-run and left as committed (one more close day, same reading).
- **2027-01-02 06:45Z — a seat far from its size card is one PM job, and every desk job prints the card** (Fable).
  Prompt: `ops/IMPROVE/prompts/20270102T0650Z-a-seat-far-from-its-card-is-a-job.md`. Commit: the one that adds this
  entry. Kind: the dispatcher (backlog 1 of the run before, on its own condition "if not by the next run").
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 4 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 4 · on track to a real edge 5.
  - Since the last run (6 h): engine clean (tick 623, 0 errors, AUM $1,000,259; 56 429s in one scan phase, was 8);
    CI green on the last 8 runs; 10 bell jobs done, none failed. The Head of Research registered and looked at
    HO-FUND-006 (the metals overnight plateau): **REJECTED, -1.53c a close day on 76 hold-out days**; three PMs
    closed it with no seat, each quoting its PROBE ONLY card. 7 of 40 looks used. Markets are shut to Mon 01-04.
  - What the audit found: the cards are read when a job puts one in front of a PM, and nothing put the three that
    matter in front of one. No allocation has moved. P4-07 stakes $100 against a card of $37 (270%; 54% of paths
    halve the bot in 20 bet days though the cell pays), P4-08 $75 on a PROBE ONLY card of $20, P6-06 $10 against
    $33 with BANDS that stop at $12.
  - Changed (`ops/dispatch.py`, `tests/test_dispatch.py`, `roles/PM.md`; no engine, fund, scripts, strategy, data,
    roster, allocation or locked value; nothing seated, no size written): the dispatcher reads the TEXT of
    `research/size/*.md` (`parse_size_card`) and the seat as it stands (`read_size_cards`: roster params, the
    trader's overrides, the account's capital; a card printed for another cap or capital is OLD, and a CONFIRMED
    card's stake is then scaled by the capital and marked "about"); `size_jobs`: ONE `size` job a desk (PM,
    priority 1, after the verdicts) for seats over 150% of any card or under 50% of a CONFIRMED one, keyed by the
    seat's state so a PM who holds in writing is asked again only when the cap or the capital moves;
    `desk_size_lines`: a SIZE line per card under every PM, quant and trader job. 5 new tests: 702 pass; validate
    --strict valid; drill passed.
  - Measured on the live repo (`dispatch.py status --no-push`): the queue now starts with two size jobs, P4 (two
    seats) and P6 (one); P1-04 and P3-05 (100% of their probe cards) are lines, not jobs.
  - Also measured, in sample, and recorded as a null (old backlog 6; `research/notes/ladder-width-in-sample-2027-01-
    02.md`): one hour out the AAA, Brent, diesel and natgas ladders are 1.5 to 1.9 times too wide against the
    published settlement value (rms z 0.53 to 0.66 on 30 to 54 events); **gold and silver are not** (1.08, 1.02):
    their shoulder is an off-centre ladder (mean z -0.4), not a quiet hour. A walk-forward rule that shrinks the
    width and buys any rung with 3c of edge makes nothing at quoted prices (1 h pool -2.22c, t -0.82, 50 days).
  - Not done, and not checked: whether a PM acts on the job (backlog 1); the job does not check that a done size
    job left a line in `decisions.jsonl`; the share after a capital change is an approximation (exact only while
    the ladder binds); a seat whose file has no `event_cap_usd` has no seat sentence on its card and gets no job;
    the width table was one grid of 48 rows read once, with a probit fit that ignores the tick floor.
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
  - 01-02 00:45Z the size card (`scripts/size.py`, `research/size/`): a look of tool `cell` becomes dollars by rules in
    code (plan rate = the pool's 90% Wilson bound in its weaker sample; a quarter of Kelly, the bot ladder over 4,000
    paths, the locked limits). The bot ladder binds every seat ($33 to $37 on a $1,250 Rookie, $301 on $10,000); the
    HO-FUND-005 pool is $326 an event at a $30,000 bot, $91 to $169 a week; HO-FUND-003 is PROBE ONLY on every card.
  - 01-01 18:45Z one verdict shift a desk (`ops/dispatch.py`: `parse_series_table`, `group_verdicts`): 15 verdict jobs
    became 8, the CIO first, each desk with its own rows out of sample AND in sample; the hold-out's gold row (0 YES
    in 37 rungs) checked as real quotes; note `holdout-005-samples-disagree-and-the-last-hour-2027-01-01.md`.
  - 01-01 12:45Z one file for the pooled daily shoulder (`strategies/p8_flow/p8_daily_shoulder_pool.py`, MAKER-828,
    FW-FUND-001; six ladders, caps $150 an event, $200 a group, $450 open; gate SHIP; history replay +130.65 at 20
    lots assumed, t 3.02 on 86 close days; recorded replay 9 of 9 events, flattered: the one losing event showed
    0.26 contracts). On the board, seated by no desk (CIO, 01-01).
  - 01-01 06:45Z `f811a1ca` the lead table (`scripts/leads.py`): one declared grid of 3,360 cells (798 counted, bar t
    3.84) by close day, ranked by the date the board could prove a cell; every desk job prints its LEADS rows. First
    table: the daily NO 10-25c 1 h cell on all nine ladders +7.85c, t 4.54; without natgas +6.93c, t 3.44, which
    became HO-FUND-005 (registered that run, CONFIRMED 15:56Z).
  - 01-01 00:50Z validation true in a shallow clone (`scripts/gitfacts.py`): CI had failed on 7 of 7 pushes since
    12-31 23:49Z because git names the clone's edge as the commit that "added" every file; the backdate check now
    skips behind the edge, and `REGISTER.jsonl`, `LOOKS.jsonl` and every `reg/` file are append-only or frozen.
    P3-03's live fill and its board row agree to the lot and the cent (182 NO at 0.81, +32.61).
  - 01-01 01:00Z the power of a look (`holdout.py power`, `check`): expected close days and t at the full and half
    in-sample mean before a look is spent; `run` refuses CANNOT PASS and UNLIKELY TO PASS unless `--anyway`.
    HO-FUND-001 99 / 35 in 100, 004 88 / 18, 003 85 / 16, 002 NOT READABLE, HO-P1-001 20, HO-P4-001 48, HO-P6-001 7.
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
