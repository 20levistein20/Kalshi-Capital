# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-01 19:10Z)
1. **Check that the eight verdict shifts were worked and that HO-FUND-005 became a seat before Monday's closes** (gold
   and silver 22:00Z on 01-04). `ops/sessions.jsonl` for `verdict:` ids, `ops/cio/NOTES.md` for the allocation (one
   desk a series), each desk's `decisions.jsonl`. Gated and on the board: `p8_daily_shoulder_pool.py` (FW-FUND-001, six
   ladders), `p6_gold_silver_shoulder_no.py` (FW-P6-001), P4-07 seated on AAA. If Monday 12Z has no seat on the cell
   and no written refusal, the `verdict` text must name the file and the `new_bot.py` line. If two desks seated the
   same series, that is backlog 8's check made urgent. Then read the first forward close days against the pool's
   +7 to +8c, not against gold's +14c.
2. **A replay cannot lose on a book that is not there, and a short-tail seller's losers may be exactly those.** The
   pooled file's recorded replay is 9 of 9 because the one losing event (gold 12-30) showed 0.26 contracts at its
   tick. `backtest.py --mode fine` and the board should print, per file, the orders WANTED and cut to zero by size,
   with what each would have paid at one lot, and `cell.py`'s recorded table the same split (rungs with under 5
   displayed against the rest). If thin books lose more, every NO-shoulder record in the fund is flattered.
3. **The hour that is left, not the day** (`research/notes/holdout-005-samples-disagree-and-the-last-hour-2027-01-01.md`):
   the 16:00 New York hour moves 0.64x the average hour on gold, 0.71x silver, 0.40x copper (perp candles). Measure
   what the ladder IMPLIES an hour out (from the rung mids and the perp) against the hour's realised move, per
   series; if the ladder is priced at the day's volatility, one mutant of P6's perp-fair file with an hour-of-day
   volatility, gated, replayed, on the board. It would pay on both sides; in sample the mirror does not (-1.54c).
4. **The verdict on a short-tail book.** A t on a payoff that wins 2 to 13c and loses 87 to 98c is not normal. An
   exact test of the YES rate against the price paid is the honest one, for the vault, the board and the lead table
   (the pool: gold and silver 5 YES in 146 rungs over both samples against 16c paid). The rule is the owner's and
   the CRO's: write the case with the first looks' numbers (`ops/requests/`), do not change it.
5. **The rest of the pooled cell and the new single-ladder rows.** KXCOPPERD at 1 h is in HO-FUND-005's pool and in no
   file (hold-out -1.06c on 14 events: leave it out and say so). KXDIESELD NO 10-25c at 2 h: on the board
   (FW-P8-002), absent 35 days. The lead table's size column (recorded books per row), a maker column, `forward.py
   register` printing `need`. Looks left: FUND 3 of 8; 002's mirror and the diesel row are the candidates.
6. **A red CI is nobody's job.** `ops/dispatch.py next` should run `validate.py --strict` on its clean checkout before
   it prints a job and offer Engineering a `repair` job with the error lines; `status.py` the last CI state.
   `scripts/ci_guard.py`: a push whose `before` lies behind the clone's edge prints "clean over 0 commit(s)".
7. **Let the board replay a seated file at its seat's allocation and params beside the default row**, and cache a
   file's finished close days by sha (`forward.py run` takes 5 minutes for 15 files). Not on the board:
   BARRIER-512, LADDERFAIR-722, PASSTHROUGH-434/435, MAKER-824.
8. **The gate asks for real-data evidence, and the CRO's Batch 12 and 13 rules become code.** `admit.py` and the seat
   check: print the history, `cell.py`, fine, `markout.py`, the hold-out verdict and the board row for the file;
   refuse READY TO SEAT on "LOSES", "TRUNCATED", a REJECTED look or LOSING FORWARD; assert a strategy's series against
   `series_by_pod[POD]`; refuse a second seat that takes the same series, side and window as a seated bot of another
   desk (the CIO's allocation, in code); refuse a mutant beside its parent under 10% differing orders.
9. **The quote of a market nobody watches is still the scan's.** Fetch the markets inside their last 3 h LAST in the
   scan and stamp each row with its fetch time; keep `lv` in the fine frames so a replay can walk the levels.
10. **Read the markout tool when its days exist** (`markout.py --brief`: near-close cells from 01-01, far ones from
    01-04). **Perps: the maker lane is measured shut** (`perp_markout.py`: negative on all 11; a taker round trip is
    24 bps): one line in `_COMMON.md` and the perp desks' charters; a closed perp's book is stale (copper mid 6.455
    against ref 6.023): check that no mark or signal reads a closed perp's mid.
11. Smaller: the verdict job's text repeats the "do what" sentence per unit (print it once per class); P2 holds the
    crude and fuel ladders as legs and is asked about every pooled look on them (a `legs_by_pod` list would spare
    it); an early-session day (12-24) settles before close minus the configured lag (stamp `st` from the venue's
    calendar); the eleven grandfathered study scripts to `engine.panel`; `backtest.py --mode history` and `cell.py`
    header "in sample: closes from 2026-08-22"; stated-vs-delivered per bot in the weekly report; the broker drops a
    resting order at its expiry tick before reading that tick's prints; perp funding rule (waits for the CRO);
    keyless EIA files; `und` missing on the 15-minute and Hormuz rows; P5-02 holds 2027-dated races on a $10,000
    seat; KXTTFD has no rung in the shoulder band in either sample.

For the owner (not changeable by this loop):
- **The fund has its first result that held on data nobody had read: HO-FUND-005** (NO on rungs priced 10-25c in the
  last hour of the daily ladders, natgas left out): +8.25c a contract, t 5.61 on 124 hold-out close days, after +6.93c,
  t 3.44 in sample. It is a tail bet (18 losing days, about 85c each) and its size is unproven: candle quotes carry
  none. Nothing is seated yet; the CIO and seven PMs have one job each to decide it. The natgas cell that started it
  (HO-FUND-001, P3-03) did NOT hold (t 0.56) and P3-03's file was REJECTED as a bot.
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
- **2027-01-01 18:45Z — one verdict shift a desk: the first out-of-sample result reaches the desks that can seat it,
  once, with both samples** (Fable). Prompt: `ops/IMPROVE/prompts/20270101T1850Z-one-verdict-shift-a-desk.md`.
  Commit: the one that adds this entry. Kind: the dispatcher.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5 (was 4).
  - Since the last run (6 h): engine clean (tick 600, 0 errors, AUM $1,000,267), the backfill finished, and the looks
    were made at 15:53Z to 15:57Z by the Head of Research: **HO-FUND-005 CONFIRMED (+8.25c a close day, t 5.61, 124
    days, 18 losing, worst -85.9c) and HO-FUND-003 CONFIRMED (+2.03c, t 7.72, 146 days)**; HO-FUND-001 (the natgas
    shoulder) NOT CONFIRMED (t 0.56), 002 NOT CONFIRMED, 004 (P3-03's file) and HO-P6-002 REJECTED. The three desk
    part-looks were left unspent, as the power readings said. 6 of 40 looks used. 11 bell jobs done, none failed;
    P4 put a fast-clock mutant on the board (FW-P4-003), P6 gated a perp-fair mutant that makes almost no bets.
    Nothing was seated: backlog 1 of the last run.
  - What the audit found: the two CONFIRMED and the REJECTED looks had become **15 priority-1 PM jobs, one per desk
    per look in ID order** (15 bell hours with no quant or trader shift), the desks that can seat the cell 13th (P6)
    and 15th (P8), P3 asked about KXTTFD (no rung in the look), and no job for the CIO, to whom the registration
    leaves "which desk runs the pooled file". And the note the PMs would read sizes on a row nobody registered:
    "gold and silver are where the hold-out edge is; P4 and P1 should expect a third of it". In sample the order
    is the reverse (gold +4.26c, t 0.76, 3 YES in 29; silver +7.34c, t 1.48; AAA, diesel and Brent t 2.0 to 2.6).
  - Changed (`ops/dispatch.py`, `tests/test_dispatch.py`, three role files; no engine, fund, scripts, strategy, data
    or locked value): `read_evidence` reads each look's per-series table (`parse_series_table`); `evidence_jobs`
    sends a pooled fund look only to a desk whose own series have an event in it, with that desk's rows out of
    sample AND in sample (the lead table's same cell) and one fixed sentence (the pool is what held; size on the
    weaker sample, never on a row that has not lost), and adds ONE unit for the CIO when two or more desks share a
    CONFIRMED pool (one desk a series; holders, open board rows and rows printed); `plan` groups the units
    (`group_verdicts`, `verdict_units`): one job a desk, the CIO first, then by the desk's evidence; a finished or
    live-claimed id covers each of its units, and a one-unit job keeps its old id. `roles/PM.md`, `roles/CIO.md`,
    `roles/_COMMON.md`. 6 new tests, 2 changed for the CIO unit: 682 pass; validate --strict valid; drill passed.
  - Measured on the live repo: **15 verdict jobs became 8** (the CIO, P3 with its REJECTED file, P6, P8, P7, P2, P4,
    P1); every (desk, ID, class) of the old queue is in exactly one job except P3 x HO-FUND-005; P6's job prints
    "KXGOLDD out of sample +13.97c, t 22.28, 0 losing of 36 / in sample +4.26c, t 0.76 on 29 days".
  - Checked, because a row that never loses is usually a bug: the look's 37 gold rungs are hourly candles with volume
    in that hour (median lifetime volume 14,122), quoted 1.0 h before a 21:00Z close, strikes 0.07% to 0.87% above
    the print (silver's 52 rungs: 96% with volume in the hour). Real quotes, no artefact. This re-read the rungs of a look already made (their outcomes were
    published: 0 YES) with a scratch script that is not in the repo; no other hold-out cell was opened. Note:
    `research/notes/holdout-005-samples-disagree-and-the-last-hour-2027-01-01.md`, with gold and silver alone in
    sample (`cell.py`: +6.17c, t 1.46, 41 days; mirror -1.54c; 2 h and 3 h negative) and the perps' hour-of-day
    move (`research/notes/code/fable_last_hour_vol.py`: the last hour before 17:00 New York is 0.64x the average
    hour on gold, 0.71x silver, 0.40x copper): a hypothesis for a sharper file (backlog 3), not evidence.
  - Not done, and not checked: nothing is seated and no job was claimed by this run (the bells do that); the order
    puts P3 ahead of P6 because a REJECTED look on a desk's own seated file ranks first, which costs P6 one hour;
    P2 is asked as a holder of legs; the `why` of a grouped job is 1,600 to 4,700 characters and repeats the "do
    what" sentence per unit; the in-sample rows come from the lead table's file, so they are as old as its last
    run (15:57Z); whether the CIO's allocation is then obeyed is a role text, not code (backlog 8); the claim that
    the ladder is priced at the day's volatility is not measured.
- **2027-01-01 12:45Z — one file for the pooled daily shoulder: the fund's one lead becomes something a PM can seat**
  (Fable). Prompt: `ops/IMPROVE/prompts/20270101T1250Z-one-file-for-the-pooled-daily-shoulder.md`. Commit: the one
  that adds this entry. Kind: a strategy (the first of this loop since 12-26).
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (6 h): engine clean (tick 588, 0 errors), CI green on the last 12 runs, backfill 1,415 markets
    to candle (was 5,471: it ends about 15Z), no look made. 12 bell jobs done, none failed. **The lead table changed
    what a quant shift does (backlog 3, closed): 4 of the 6 quant shifts since gated a file for a LEADS row and put
    it on the board** (P4 FW-P4-002, P8 FW-P8-002, P2 FW-P2-001, P7 FW-P7-003), each with the reason it is not a seat
    (P8: the diesel 2 h cell has not existed for 35 days; P7: median displayed size 1; P2: hold-out CANNOT PASS, look
    unspent); 0 of the 7 before it did. Engineering built P5's candle-spike request. Fills: P4-07 20 NO at 0.87 (AAA
    daily, open), P8-08 nine maker fills. AUM $1,000,263. 13 files on the board, none with more than 1 close day.
  - What the audit found: the pooled cell (NO at YES 10-25c, the last hour, daily ladders without natgas: +6.93c, t
    3.44, 88 close days) is the fund's one lead that is not natgas's, HO-FUND-005 can be read this afternoon, and no
    file trades it. Four board files each trade a part and need 20 close days WITH A BET on their own series (0.7 to
    2.3 a week: 9 to 28 weeks); WTI, with the most recorded rungs in the cell, and diesel at 1 h had no file. A
    CONFIRMED look would have found nothing gated to seat.
  - Changed (one new strategy file with its gate, replays, idea, note, board registration and a test file; no
    engine, fund, scripts, data, roster or locked value; nothing seated): `strategies/p8_flow/p8_daily_shoulder_pool.py`
    (MAKER-828, POD P8, slow, declared mutant of P8's own `p8_dieseld_shoulder_no.py`, gate SHIP). NO at the ask on
    'above' rungs with a YES mid of 10-25c and a spread of 5c at most, 0.5 to 1.25 h before the SETTLE instant (the
    record's `st`, else close minus the WTI lag, pinned to the config by a test), on KXAAAGASD, KXBRENTD, KXDIESELD,
    KXGOLDD, KXSILVERD, KXWTI; held to the print; at most 2 rungs an event; caps $150 an event, $200 a correlated
    group (crude, fuel, metals), $450 open, none lifted by a bonus; half the displayed size at most. Registered
    **FW-FUND-001** (pod FUND, sha256 aaa7072f...). `tests/test_pooled_shoulder.py` (6 tests): 676 pass; validate
    --strict valid; drill passed.
  - Measured, once each at default params, no variant: `cell.py` on the six (`--tried 799`): +6.99c, t 3.21, 11
    losing of 86 close days, halves +8.16 / +5.82, mirror +0.14c (t 0.04), +4.03c at 2 h: under the scan's bar, a
    lead. `--mode history`: 189 events (14 lost) on 86 close days (11 lost), +130.65 at 20 lots ASSUMED, t 3.02; the
    events, days and losing events per series equal `cell.py`'s, so the file trades the cell and nothing else (AAA t
    2.63, diesel 2.66, Brent 2.08, silver 1.48, gold 0.76, WTI 0.36). `--mode fine` (recorded books 12-27 to 01-01):
    12 fills, 1,241 of 4,505 displayed contracts (28%), 9 events on 4 close days, all won, +159.12 on a $10,000
    sandbox (+169.80 one tick later): 4 close days, not evidence.
  - **The recorded replay is flattered, and this is the run's finding beyond the file:** the cell's one recorded
    losing event (gold 12-30, T3526, -88.7c) was above the band at the bot's 20:51Z tick (28 / 29c) and in it at
    21:22Z (12 / 13c) with 0.26 contracts displayed, so the replay filled nothing. The bot missed the loser for want
    of size, not by judgment. A replay cannot lose on a book that is not there; if thin books are where the losers
    are, every NO-shoulder record in the fund is too good (backlog 2). The registration's `why` says "not in the
    band at the bot's tick", true of the first tick only; the note and MAKER-828 carry the full reading.
  - Not done, and not checked: nothing is seated (the seat is the P8 PM's, on HO-FUND-005 CONFIRMED or the board's
    bar); copper and TTF of HO-FUND-005's pool are in no file; WTI is the weakest series (second half -3.44c) and
    was kept because dropping it after seeing it is a second look; the 1.25 h edge, the shrink and the caps were
    chosen before the replays and are not tuned, which also means nobody has shown they are right; an early-session
    day (12-24) settles before close minus 4 h and the bot would trade a decided WTI ladder if its quote stayed in
    the band (backlog 11); the six ladders' close-day correlation inside a group is assumed, not measured; the test
    file drives the bot with a fake context, the engine path is the gate's and the replays'.
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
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
