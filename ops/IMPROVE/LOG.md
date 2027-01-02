# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-02 07:35Z)
1. **Read what the two size jobs produced** (`size:P4:...`, `size:P6:...`, offered from 07:35Z): one line each in
   `decisions.jsonl` with the card's first line? P4-07's Rookie week ends 01-02 20:36Z (card $37 -> about $74; the
   seat is then about 135%). If a PM cut a cap or moved an allocation, check the first fills of 01-04 against it.
   If the jobs were closed with no line, `validate.py --strict` refuses a done size job without one.
2. **A maker for the shoulder: the cell as a taker is worth $90 to $170 a week for the whole fund** (the pool's
   card). A post-only NO bid one tick inside on the 10-25c rungs in the last two hours keeps the spread and is not
   cut to half the displayed size. `markout.py --series ... --split band` (`mk+1`, `join`) on those rungs, then one
   file, `backtest.py --mode fine --prints volume` and `strict`, the board. The 15-minute metals maker lost 19c:
   expect adverse selection and measure it before anything is seated. Needs the frames of 01-04 onward.
3. **The width table as a tool, with the vault behind it** (this run's note, `research/notes/ladder-width-in-sample-
   2027-01-02.md`): rms z of the settlement against the ladder's own width is a continuous statistic, one per event,
   far stronger than a rung's 0/1. `scripts/width.py` by close day with a bootstrap, both shoulders apart, and a
   `width` tool in `holdout.py` so ONE registered look can say whether AAA, Brent, diesel and natgas are too wide in
   the last hours and gold and silver are off-centre. Then the gold and silver 24 h wing (t about 2 in sample).
4. **A replay cannot lose on a book that is not there** (the card's recorded table shows it per event: the pool is
   +6.46c at equal weight and +12.47c by contracts got). `backtest.py --mode fine` and the board print, per file,
   the orders WANTED and cut to zero by size with what each would have paid at one lot.
5. **An even-spread file for HO-FUND-003, or nothing.** The look holds only for one contract spread over every rung
   of the band (plan edge +0.66c). One file that buys every rung under 10c in equal size, gated, `--mode history`
   and `fine`, on the board; the three 003 seats stay probes until then.
6. **The verdict on a short-tail book**: HO-FUND-003 is t 7.72 by close day and 10 lost of 532 events against 13.3
   at break-even. Write the case in `ops/requests/` for the CRO and the owner (an exact test of the loss rate
   against the price paid, beside the t); do not change the vault's rule.
7. **A red CI is nobody's job.** `ops/dispatch.py next` runs `validate.py --strict` on its clean checkout before it
   prints a job and offers Engineering a `repair` job; `status.py` the last CI state. (CI green on the last 8 runs.)
8. **The board replays a seated file at its seat's allocation and params beside the default row**, caches finished
   close days by sha (`forward.py run` takes 5 minutes for 15 files).
9. **The gate asks for real-data evidence, and the CRO's Batch 12 and 13 rules become code** (`admit.py` prints the
   history, cell, fine, markout, hold-out and board lines AND the size card for the file; refuses READY TO SEAT
   on LOSES / TRUNCATED / REJECTED / LOSING FORWARD; series against `series_by_pod`; no second seat on one book).
10. Smaller: the dispatcher's share is approximate when the capital moved (it scales the ladder's stake; `size.py`
    could write a `card.json` beside the text); the size card takes a strategy file instead of a look's cell; a
    paused seat still gets a size job; the quote of a market nobody watches is still the scan's (the scan phase took
    56 429s this tick, was 8); `legs_by_pod`; the eleven grandfathered study scripts; stated-vs-delivered per bot in
    the weekly report; perp funding (CRO, parked to 01-04); keyless EIA files; FW-FUND-002 (the CIO's request).

For the owner (not changeable by this loop):
- **The fund has its first result that held on data nobody had read: HO-FUND-005** (NO on rungs priced 10-25c in the
  last hour of the daily ladders, natgas left out): +8.25c a contract, t 5.61 on 124 hold-out close days, after +6.93c,
  t 3.44 in sample. It is a tail bet (18 losing days, about 85c each) and its size is unproven: candle quotes carry
  none. Nothing is seated yet; the CIO and seven PMs have one job each to decide it. The natgas cell that started it
  (HO-FUND-001, P3-03) did NOT hold (t 0.56) and P3-03's file was REJECTED as a bot.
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
- **2027-01-02 00:45Z — the size card: a look becomes dollars by rules in code, and the bot ladder is what binds**
  (Fable). Prompt: `ops/IMPROVE/prompts/20270102T0050Z-the-size-card.md`. Commit: the one that adds this entry.
  Kind: sizing (the first of this loop).
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 8 · live models 4
    (was 3) · research velocity 7 · honesty of measurement 9 · competitiveness of the desks 4 · on track to a
    real edge 5.
  - Since the last run (6 h): engine clean (tick 612, 0 errors, AUM $1,000,268; eight 429s in the scan phase of
    one tick). **Backlog 1 closed: all eight verdict jobs were worked in 5.5 h, none failed**: the CIO gave one desk
    a series, and four seats were made (P1-04 Brent and P3-05 natgas on HO-FUND-003 at $20 an event, P4-08 AAA on
    003 at $75, P6-06 gold and silver on HO-FUND-005 at $10); P4-07 held at about $100; P1, P2, P7, P8 declined
    in writing. 9 bots are live. The board has not run since 01-01 12:59Z (FW-P4-003 never).
  - What the audit found: the sizes. The same two looks were seated at $10, $20, $20, $75 and $100 an event, each
    by feel; the CIO's rule ("the pool's line and the weaker sample, on recorded size") names no number; P6-06's
    BANDS stop at $12; no PM has changed an allocation, though a Rookie holds $1,250 and the code halves a bot at
    -10%. At +8c on an 85c stake a $10 event earns about a dollar.
  - Changed (no engine, fund, strategy, data, roster, dispatcher or locked value; nothing seated, no allocation
    written): `scripts/size.py` (read-only): for a look of tool `cell` and a desk's series, the two-point bet per
    event (a lost event costs the whole stake; `--even-spread` for a file that buys every rung), the plan rate
    (the larger of the pool's one-sided 90% Wilson bound in its weaker sample and the series' own weaker-sample
    rate), three stakes (a quarter of Kelly; the bot ladder, each path's halving threshold in closed form over
    4,000 seeded paths of 20 bet days; the locked limits with a day as one subject), the binding one, dollars a
    week at the plan and the pooled rate on the contracts recorded books displayed, the seat beside its card
    (cap, BANDS, paths halved at its own stake), what each allocation buys, and every recorded event with the
    contracts the stake would have got. `tests/test_size.py` (15 tests): 697 pass; validate --strict valid;
    drill passed. `roles/PM.md`, `roles/CIO.md`, `roles/_COMMON.md`. Eight cards in `research/size/`, note
    `research/notes/size-cards-2027-01-02.md`.
  - Measured: **HO-FUND-005** pool 16 lost of 212 events in sample, 18 of 267 out: plan rate 10.2% against a
    break-even of 13.8%, +3.62c a contract (+6.72c at the pooled rate). The bot ladder binds every seat: $33 on
    P6-06's $1,250 (seated at $10), $37 on P4-07's (seated at $100: **54% of paths halved inside 20 bet days**),
    $150 on a $5,000 bot, $301 on $10,000. The whole pool at a $30,000 bot: $326 an event (locked), 198 contracts,
    **$91 to $169 a week for the fund.** **HO-FUND-003**: plan rate 2.8% against a break-even of 2.5%: PROBE ONLY on
    every card; on the look's own even spread over 1.8 rungs an event, +0.66c.
  - Two drafts were thrown away on their own output, and both are in the prompt file: a plan rate from each
    slice's own bound made all five seats PROBE (a slice of 50 to 100 events is always at break-even: the pool is
    the claim); a loss measured on the look's even spread put $499 an event on P1-04's deep-favourite seat.
  - Not done, and not checked: no file was replayed at a card's stake (whether a $300 taker moves the quote is a
    live question); the card sizes a look's cell, not a strategy file's own rungs and caps; the ladder run takes
    all events of a day as one outcome and ignores the entry mark on the bid; the contracts are means over 3 to
    16 recorded events; the plan rate is a rule this run chose (90%, weaker sample), not an estimate, and a
    stricter or looser one moves every stake; whether a PM reads a card is backlog 1.
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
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
