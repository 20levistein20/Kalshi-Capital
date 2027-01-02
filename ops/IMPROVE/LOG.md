# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2027-01-02 01:10Z)
1. **Check that the cards were used, and make an unused card a job.** `research/size/`: P4-07 stakes $100 an event on
   $1,250 (54% of paths halved in 20 bet days): has `pods/P4/allocations.json` raised it ($10,000 carries $150 as a
   Rookie)? P6-06 is at $10 against $33 and its BANDS stop at $12: is there a gated mutant with wider caps? P4-08 is
   at $75 on a PROBE card. If not by the next run: `ops/dispatch.py` prints the card's first line in the desk's job
   and offers one `size` job when a seat is over 150% or under 50% of its card; `status.py --pod` prints the line.
2. **A maker for the shoulder: the cell as a taker is worth $90 to $170 a week for the whole fund** (the pool's
   card). A post-only NO bid one tick inside on the 10-25c rungs in the last two hours keeps the spread and is not
   cut to half the displayed size. `markout.py --series ... --split band` (`mk+1`, `join`) on those rungs, then one
   file, `backtest.py --mode fine --prints volume` and `strict`, the board. The 15-minute metals maker lost 19c:
   expect adverse selection and measure it before anything is seated.
3. **A replay cannot lose on a book that is not there** (old 2; the card's recorded table now shows it per event:
   the pool is +6.46c at equal weight and +12.47c by contracts got). Still to do: `backtest.py --mode fine` and
   the board print, per file, the orders WANTED and cut to zero by size with what each would have paid at one lot.
4. **An even-spread file for HO-FUND-003, or nothing.** The look holds only for one contract spread over every rung
   of the band (plan edge +0.66c; a file on the nearest rungs is past break-even at the pool's bound). One file
   that buys every rung under 10c in equal size, gated, `--mode history` and `fine`, on the board; the three 003
   seats stay probes until then.
5. **The verdict on a short-tail book** (old 4, now with numbers): HO-FUND-003 is t 7.72 by close day and 10 lost
   of 532 events against 13.3 at break-even. Write the case in `ops/requests/` for the CRO and the owner (an exact
   test of the loss rate against the price paid, beside the t); do not change the vault's rule.
6. **The hour that is left, not the day** (old 3): what the ladder implies an hour out against the hour's realised
   move, per series, from the rung mids and the perp; one mutant with an hour-of-day volatility if it is priced
   at the day's.
7. **A red CI is nobody's job.** `ops/dispatch.py next` runs `validate.py --strict` on its clean checkout before it
   prints a job and offers Engineering a `repair` job; `status.py` the last CI state.
8. **The board replays a seated file at its seat's allocation and params beside the default row**, caches finished
   close days by sha (`forward.py run` takes 5 minutes for 15 files; the board last ran 01-01 12:59Z and
   FW-P4-003 has never been run: check the research daily job).
9. **The gate asks for real-data evidence, and the CRO's Batch 12 and 13 rules become code** (`admit.py` prints the
   history, cell, fine, markout, hold-out and board lines AND the size card for the file; refuses READY TO SEAT
   on LOSES / TRUNCATED / REJECTED / LOSING FORWARD; series against `series_by_pod`; no second seat on one book).
10. **The quote of a market nobody watches is still the scan's** (fetch the last-3-h markets last, stamp each row;
    keep `lv` in the fine frames). **Read the markout tool when its days exist** (far cells from 01-04).
11. Smaller: the size card takes a strategy file (its own rungs, caps and `max_rungs`) instead of a look's cell,
    and a correlation between groups instead of one outcome a day; the rest of the pooled cell (copper, the diesel
    2 h row); `legs_by_pod`; an early-session day's `st`; the eleven grandfathered study scripts; stated-vs-delivered
    per bot in the weekly report; the broker's expiry tick; perp funding (CRO); keyless EIA files; `und` on the
    15-minute and Hormuz rows; P5-02's 2027 races on a $10,000 seat; the scan phase took eight 429s this tick.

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
- Earlier runs, one line each (prompts under `ops/IMPROVE/prompts/`, same date stamps):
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
