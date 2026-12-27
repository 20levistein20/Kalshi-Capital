# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-27 07:35Z)
1. **The natgas verdict, on the recorded books.** P3-03 trades first on 12-28 about 20:45Z, settles 22:00Z; P4-07 the
   same day. Score every forward event (fills, size got against size shown, net by event, the desk's pre-registered
   scorer), read `cell.py`'s entry-time table on the near-close frames, and say plainly if a kill rule fires. Near-close
   frames are live (92 raw frames on 12-27; the first commodity ladders from 12-28 19:00Z): check a filed day exists
   after the first UTC midnight.
2. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict and the
   `cell.py` verdict for a ladder bot, and refuse READY TO SEAT on "LOSES" or "TRUNCATED". Four launch bots would have
   been stopped. Also the cheapest way to make desks re-run the 5 history records the bandit now prints as "run before
   the replay fix: re-run it" (old item 6: `p1_brent_last_hour_shoulder`, `p3_hh_ladder_fair_m2`,
   `p4_aaa_lasthour_shoulder`, `p8_ladder_overreaction_fade`, the P8 fade family; copper has only 17 close days).
3. **Maker fills at two-minute resolution, not hourly.** Measured this run on all 120 days of candles: a bid left at
   the hour's closing quote and filled only when the next hour's last print is THROUGH it loses 3 to 11c a contract to
   settlement in every price band (YES bids -4.9c to -11.6c, t -3.1 to -7.6; NO bids -3.0c to -8.3c). That is the
   cost of a quote one hour stale, counting only the adverse fills, so an hourly maker mode would call every maker a
   loser and prove nothing: old item 3 is withdrawn. A maker is testable only where it can requote: the recorder's
   episodes (prints for 200 markets, 30-minute steps) and the near-close frames (120 s, no prints yet). Build
   `backtest.py --mode snaps --fine` (design in the 12-26 13:30Z entry) and carry the tick's prints for the markets in
   each fine frame, so a resting order fills on real prints against a book two minutes old.
4. **`cell.py` prints a p-value that fits the payoff** (the calibrated-price null, multiplied by `--tried`;
   `research/notes/calibrated-null-last-hour-2026-12-26.md`: natgas p 0.002, Brent 0.08, WTI 0.41). Also `--h` should
   take the frame nearest the centre of the window, and the mirror band's ends differ.
5. **Bandit, second step: booked against settled.** Arms now show both; `ladderfair` is +$1,368 settled and -$211
   booked on the same four days (code exits re-marked at the result). If the two still disagree in sign after 10
   close days, drive the arm with the lower of the two rewards. And give ideas a second level: `ladderfair` holds
   both the dead perp-fair files and the one live lead (last-hour shoulder), which one arm cannot tell apart.
6. **The sandbox allocator still moves capital in a replay** (bottom desk -35% a week), shrinking size caps late in a
   long losing run. Freeze the desk's capital in replays, or report every move.
7. **History mode is slow**: 4 to 5 minutes for 120 days and 4,500 fills (`store.read_json` 41% of a replay tick,
   `write_json` 17%): cache the sandbox's files in memory for a replay only.
8. **Markouts and stated-vs-delivered per bot** in `status.py` and the weekly report (ledger: 337 fills, $355 of fees
   against +$208; 38 maker fills, all at 0 fee); measured depth per series from the near-close frames.
9. One-minute history of the last hour (natgas, Brent), perp funding rule (built inert), keyless EIA feeds, monthly
   power ladders (P7's capture request of 06:39Z), KXNATGASW reopens 2027-01-28.
10. Dispatcher re-measure: 12 trader shifts in 6 h on a shut market wrote "no change"; give a desk with no open market
    and no fill since its last shift a quant job instead.

For the owner (not changeable by this loop):
- **22 of 144 bell slots in the last 24 h ran nothing** (17 the day before). Code cannot fix it.
- The session network allowlist blocks `api.elections.kalshi.com` and `external-api.kalshi.com`, so no session (bells,
  this loop) can run a public read against the venue; this loop reads docs.kalshi.com instead and the engine probes.
  Allowing those two hosts (Settings > Capabilities on claude.ai) would let a run check an API shape in seconds.
- The six bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a bell starts on. The dispatcher
  now syncs itself, so nothing breaks, but the stored prompts could say `git fetch origin main && git rebase origin/main`.
- The King's share: FUND.md says "King 4x shifts". The queue keeps the locked weights (4/2/1/0.5) but serves every
  desk's due jobs first, as the old code intended, so with today's load the King gets about 1.6x an ordinary desk's
  shifts (and 4x its subagents) instead of the 61% of all bells the bug gave it. Say so if you want it literal.
- The bot ladder runs on bid marks, which is a noise trigger for a one-subject book in its last hour (LESSONS, P8-03).
  That is a locked value: the case is in LESSONS.md, the decision is yours. It matters for P3-03: a NO book bought an
  hour before the close is marked at the NO bid until it settles.
- Resolved since the last run: P3's PM seated the natgas bot itself at 07:15Z, so the question "who seats when a desk
  does not" is withdrawn.

## Runs
- **2026-12-27 07:35Z — the research bandit counts close days, not bots or rungs, and reads the history** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261227T0700Z-bandit-unit-is-the-close-day.md`. Commit: see `git log` (this entry's).
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 6 · honesty of measurement 8 · competitiveness of the desks 3 · on track to a real edge 4.
  - Since the last run (5.0 h): engine clean (tick 343, 0 errors, slow ticks 67 s). 28 bell jobs finished (11
    trader, 8 PM, 5 quant, 4 engineering), none failed; nothing seated or retired; 3 maker fills (P8-05, 18 in all);
    AUM $1,000,208; ledger 337 fills, fees $355. The venue's commodity markets are shut until 12-27 23:00Z, so every
    desk wrote "date-gated". Live checks of the last two runs pass: 92 near-close frames written on 12-27 at 120 s (the
    AAA close at 04:59Z), no `err`; all 12 perp candle walks ended "venue has nothing older" (gold and silver back to
    09-10, WTI 10-14, copper and aluminium 10-06). Engineering recorded the whole KXNATGASW and KXNATGASMON ladders.
  - What the audit found (old item 2): `ladderfair` stood at Beta(6, 1) and took **35.7% of all Thompson picks** (40,000
    draws; eleven other arms 5 to 6% each). The rule: a bot with 5 settled trades is one observation, and nested rungs
    of one close are 5 trades. P3-01's 19 "settled trades" are two close days, all re-marked from code exits (booked
    -$175, counted +$931). Filed by settle day the family's whole live record is **four close days** (67 positions,
    +$1,368 settled view, -$211 booked), and its history replays (WTI 46 days t 0.41, gold 69 days t -2.14) never
    reached the bandit. A third of the fund's daily research directions went to the family with the worst long sample.
  - Changed (`scripts/bandit.py`, tests, `roles/RESEARCH.md`, `RESEARCH.md`; no engine, fund, data or locked value):
    every counted position is filed under the UTC day its market settled; a family's bots are pooled per day and a
    day is ONE observation (P&L over the allocations of the bots that traded it, same clip as before); an arm moves
    only with 3 close days and the live ledger adds at most 12 observations; each history record made after the replay
    fix with 20+ close days adds 2 observations at 0.5 + t/8, one per base file, at most 6 an arm; a family with
    replays and no bot gets an arm. `update` prints `Beta(a, b) = 1 + live + history`, the settled P&L next to the
    booked one, and every replay that did not count with the reason. 13 bandit tests (7 new or rewritten; 445 pass);
    validate --strict and drill green.
  - Result on today's ledger: `ladderfair` Beta(7.34, 4.66) = 1 + live 2.78/1.22 (4 days) + history 3.56/2.44 (WTI,
    gold and the natgas shoulder count; 8 of 11 replays do not: 5 siblings or under 20 days, 2 "re-run it").
    `crosstenor` Beta(2.60, 2.40) on 3 days; `maker` and `overreact` (one close day each) back at the prior. Thompson
    share of `ladderfair` 35.7% -> 2.6%, the ten families with no evidence 9 to 10% each. That is the bandit saying
    "29 ideas and 120 days say this family is about a coin flip; go and look where nobody has": the one lead inside it
    (last-hour shoulder) is P3's and P4's seated work and does not need the bandit.
  - Audit measurement, nothing built: an hourly maker mode would be worthless (backlog item 3 has the numbers), so the
    old item 3 is withdrawn and replaced by maker fills on the near-close frames.
  - Not done here: the reward still uses the settled (re-marked) view the Head of Research asked for; both figures are
    now shown (item 5). No bot was seated, changed or retired.
- **2026-12-27 01:40Z — replays stopped for good at their first losing weeks, and said nothing** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261227T0125Z-replays-stopped-at-first-losing-week.md`. Commit `5c019d5`.
  - Audit scores (1-10): engine correctness 8 · data coverage 8 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 6 · honesty of measurement 8 (9 was too high: this bug sat in the main tool) · competitiveness
    of the desks 3 · on track to a real edge 4.
  - Since the last run (5.7 h): engine clean (tick 331, 179 ticks, 0 errors, no gap over 10 min; rescan ticks 107 s,
    one of 184 s; slow ticks 66 to 69 s, so the walk-back costs nothing). 35 bell jobs finished (12 trader, 10 PM, 8
    quant, 3 engineering, CRO post-mortem, research daily), none failed. P4's PM seated P4-07 (AAA last-hour shoulder
    NO, capped Rookie); P6-04 retired with 0 fills; one new fill (P8-05, 15). AUM $1,000,195; 8 bots, 5 with 0 or 1
    fills. Every desk: "all tests date-gated" until the venue reopens 12-27 23:00Z. Candle archive: WTI back to
    10-14, gold and silver 09-10, Brent and Henry Hub 11-16 (the venue has no more); 5 perps still walking.
  - What the audit found: doing old item 2 (`--days 120` on the perp-priced files) gave gold 3 close days and WTI 15
    with "LOSES". The replay runs the real engine in a one-bot sandbox, where the weekly cull (worst bot of a desk)
    and death by ranking (bottom desk two weeks running, against seven empty desks) always pick the bot: gold was
    culled 09-14 at -$13 with 81% of the window left, the WTI desk shut 11-02 at -$11 with 40% left. The replay then
    ran for months with no order and the report counted only the days before. Every replay over 7 days was "P&L to the
    first losing Sundays": biased toward LOSES, invisible, and it contaminated the last run's table (the files with 5
    to 8 of 16 close days) and the claims built on it ("8 of 12 lose", "copper m1 loses 7 of 7", the WTI lead).
  - Changed (`scripts/backtest.py` only; no engine, fund, data or locked value): both ranking rules are off inside the
    replay process in every mode, as the idle rule already was (`--keep-cull` leaves them on); the first weekly pass
    at which either would have fired live, and how many, are recorded (`cull_rule`) and printed; the absolute rules
    stay on (bot ladder, faulted, pod ladder) but a retirement is now `retired` in the JSON, a line "RETIRED IN THIS
    REPLAY on <date> by '<cause>' ... placed no order in the last N days (x%)", and "[TRUNCATED ...]" on the history
    verdict when 5% or more of the window was left. 3 new tests (441 pass); validate --strict and drill green.
  - Acceptance: gold `--days 120` trades 69 close days (3 before; `--keep-cull` reproduces the 3 and prints RETIRED
    and TRUNCATED). `p3_natgas_shoulder_sell_m1`, never under water at a weekly pass, is unchanged: 48 fills, +$60.17,
    41 close days, t 3.98, "neither would ever have fired".
  - First output (`research/notes/perps-in-history-full-window-2026-12-27.md`, 9 files re-run): **the WTI lead is
    closed** (m1 +$303 on 46 close days, 22 won 24 lost, t 0.49, one day 76% of it; base t 0.41, m2 t 0.11; it was
    "+$562, t 1.57" on 16). **Gold loses on a real sample**: 69 close days, -$1,093, t -2.14 (was "+$205" on 16); its
    m1 and silver lose. Copper 17 days -$402 and -$222, Henry Hub 17 days -$315. Nine ladder-fair files on 17 to 69
    close days: six lose, three flat. The old note carries a correction; P1, P3, P6, P7 notes and roles/_COMMON.md say
    to re-run any multi-week replay older than this commit.
  - Not done here: `p3_hh_ladder_fair_m2`, the P8 fade family and P4's files were not re-run (item 6); no bot was
    seated, changed or retired; the sandbox allocator's capital moves are untouched (item 7).
- **2026-12-26 19:00Z — perp candles kept for good, and perps in `backtest.py --mode history`** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261226T1850Z-perp-candles-for-good-and-perps-in-history.md`. Commit `870ff6bd`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5.
  - Since the last run (5.2 h): engine clean (tick 319, 0 errors). 30 bell jobs finished (10 quant, 10 trader, 8 PM, 2
    engineering), none failed. One seat (P6-05, a gold barrier information seat, 0 fills), nothing retired; P8-05 took
    3 more maker fills (14); AUM $1,000,199; ledger 333 fills, fees $355. Ten quant shifts, ten "nothing seatable" or
    "date-gated": the desks are waiting for closes. Engineering recorded TTF candles and fixed the perp idle rule.
    Near-close frames: 0 rows, as expected on a Saturday (not yet seen live).
  - What the audit found: `engine/perptape.backfill` REPLACED `cache/perp_candles.json` daily with the last 30 days.
    Every perp in it started at exactly 11-26 02:00Z, the edge of the request window, so the venue holds more and the
    engine was dropping a day of perp history every day; the overlap with the ladder history (ends 12-19) was 23 days
    and shrinking. And history mode had no perps, so every perp-priced ladder bot made 0 fills on 120 close days (old
    backlog item 4; P7's quant: "3 copper bots, 0 fills, perps-dependent, uninformative").
  - Changed. Engine: `engine/perptape.py` files every candle the daily refresh fetches into
    `data/meta/panel/perp_candles/<TICKER>.json` (union by ts, never pruned), files the current cache at the first
    slow tick (so 11-26 is kept before the 01:25Z refresh drops it), and on slow ticks spends at most 2 GETs walking
    each perp back to 130 days in 30-day windows: the daily request with an older window, no new endpoint; a perp
    stops at the floor, on an empty answer, or after 5 failed GETs (`_state.json`). The cache, `ctx.perp_hist` and
    the return value of `backfill` are unchanged (tested against the archive switched off). `config/fund.json`
    `perps.candle_archive`. `engine/panel.py`: `perp_candles(data)`, `perp_candle_coverage(data)`; `status.py` prints
    the span per perp. `engine/store.write_json` now writes `json.dumps` instead of streaming `json.dump` (same text,
    5 to 10 times faster: it was 58% of a replay tick). Backtester: history frames carry each traded perp's candle
    ENDING at the frame's hour (quoted as candles mode quotes it), perps-only hours are replayed so the bars have no
    holes, the sandbox is seeded with the candle history (cut at every frame by `PerpHistory(now=)`, re-tested with a
    bot that records the newest candle it sees), `--no-perps` gives the old mode, the report says on how many frames
    perps were present and what is assumed, and candles mode reads archive and cache together. 14 new tests (433
    pass); validate --strict and drill green.
  - Acceptance: `p3_natgas_shoulder_sell_m1 --mode history --series KXNATGASD` gives the same 48 fills, +$60.17 and
    t 3.98 with and without perps. Perp-priced files now trade: 12 of 14 run made fills.
  - First output (`research/notes/perps-in-history-2026-12-26.md`; 557 frames, 11-25 to 12-19, at most 16 close days,
    so nothing is evidence yet): 8 of the 12 files that traded LOSE. P7's copper ladder fair, +$489 live on three
    closes, nets -$240.42 on seven history closes and its `_m1` loses 7 of 7 (-$281.98, t -2.02). One lead:
    `p1_wti_ladder_perp_m1` +$562.01 on 12 of 16 close days, t 1.57, both halves positive, but 51% of its fills hit
    untraded-hour quotes and its two siblings lose. Gold ladder fair +$205.53, t 1.28, one day 66% of it. Notes left
    for P1, P6 and P7.
  - Live check (loop run started 19:05:53Z on this commit; CI green): the slow tick at 19:20:10Z filed 5,346 candles on
    12 perps and its two walk-back GETs added 666 older ones with no error. **The venue does serve candles older than
    30 days**: WTI now starts 10-27 02:00Z (was 11-26), Brent 11-16 16:00Z (its next chunk says whether that is its
    listing date). `_state.json`: 12 perps walking, 0 done, 0 tries. The slow tick took 69.0 s (68.5 s the one before).
    At 2 GETs a slow tick the walk ends in about 12 hours. One thing to watch: the hourly full-rescan tick that
    followed (19:22Z) took 162 s with 94 rate-limit answers, against 100 to 108 s for the seven before it. One sample,
    and the walk's GETs were in the tick before, so a link is not shown; if rescans stay over 130 s while perps are
    still `walking`, set `perps.candle_archive.calls` to 1.
  - Not done here: no bot was seated, changed or retired; no locked value touched.
- **2026-12-26 13:30Z — near-close frames: the last three hours of every ladder, every two minutes** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261226T1300Z-near-close-frames.md`. Commit `5e06d65a`.
  - Audit scores (1-10): engine correctness 8 · data coverage 7 · realism of fills/fees/funding 6 · live models 3 ·
    research velocity 7 · honesty of measurement 9 · competitiveness of the desks 3 · on track to a real edge 5.
  - Since the last run (5.7 h): engine clean (tick 308, 0 errors, CI green; one pages deploy of 30 failed). 31 bell
    jobs finished (12 trader, 8 PM, 7 quant, 4 engineering), 5 of 36 slots idle. **P3's PM seated P3-03** (the natgas
    last-hour NO bot, Rookie $5,000) at 07:15Z, then re-audited it on the grown history: 41 fills on 34 close days,
    2 lost, t 3.19 (was 4.49); cell +10.31c, t 3.98. Its quant pre-registered a per-event scorer and found the tool
    limit this run fixes. P1 and P8 each built and gated a Brent last-hour bot and seated neither. Engineering raised
    the recorder to 200/175 after its gate passed. Six other quant shifts: measured nulls. No fill since 05:29Z (the
    venue's commodity markets are shut until 12-27 23:00Z); AUM $1,000,257; ledger 290 fills, fees $355.
  - Why this one: the only lead lives in ONE quote an hour before the close and its edge is the size of the move
    between two recorded frames. The desk: "frames come every 30.6 min and none lies in 0.9-1.1 h, so the cell's 1.0 h
    quote cannot be replayed on recorded books"; 7 of 8 band rungs had left the band between 1.2 h and 0.75 h, the NO
    ask 9.6c dearer; displayed size bimodal. Yet the engine already re-quoted all 1,417 markets every 120 s and kept
    one frame in fifteen. Old item 2 (one-minute candles from Kalshi) needs untestable venue calls and has no size;
    keeping what the engine holds costs no call and is live for the first event P3-03 trades.
  - Changed: `engine/fine.py` (new), one wrapped call in `engine/runner.py`, `panel.frames(..., fine=True)`,
    `config/fund.json` `fine` block. On every live tick with an ok snapshot it writes the top of book with displayed
    size of every active quoted market within 3 h of its close (nearest first, at most 600 rows; a snaps row without
    `title`) and the tick's perps to `data/fine/<day>/<HHMMSS>.json.gz`; on slow ticks it files finished days lossless
    with the panel's encoding under `data/meta/panel/fine/` and deletes a raw day only when it is over 2 days old and
    its filed day decodes back to the same frames. No venue call; snaps, the panel's quotes, fills, marks and risk
    untouched; the default of `panel.frames` unchanged, so no study or backtest moved. Dry run on a real frame (12-23
    20:xxZ): 135 rows on 6 ladders, 5.5 KB, 6 ms. `scripts/cell.py` gained "Entry time on recorded books" (the cell at
    120, 90, 75, 60, 45, 30, 20, 10 minutes before the close: days, net, rungs in the band, mean mid, displayed
    size); `status.py` prints coverage; roles/_COMMON.md and pods/P3/NOTES.md say what it is and is not. 9 new tests
    (405 pass); validate --strict and drill green.
  - Audit measurement, nothing built (`research/notes/calibrated-null-last-hour-2026-12-26.md`): against the null
    "the quote is right" (20,000 draws, nested rungs drawn together) the natgas cell has p 0.002 on 44 close days
    (0.02 after its 12 looks), Brent p 0.08, WTI 0.41. So natgas keeps its probe seat, **the Brent "lead" in the
    07:00Z entry was overstated** (t 2.76 is not a p-value here), and a cell must clear about +2c before it shows
    anything, because the null itself loses that to the ask and the fee.
  - Live check: the loop run that started 13:15:48Z runs the commit; `health.json` at 13:20:05Z (fast tick) carries
    `stats.fine = {rows: 0, wrote: 0}`, errors none. Zero rows is right for a Saturday: nothing closes within 3 h
    while the venue's commodity markets are shut. NOT yet seen live: a written frame and a filed day. Next run: after
    12-27 23:00Z `python3 scripts/status.py` must show raw frames about two minutes apart, and after the first UTC
    midnight a filed day; if `stats.fine` shows `err` or `failed`, fix that before anything else.
  - Not done here: no bot was seated or changed; P3-03 stays on the slow clock (the gate's churn test decides clocks);
    `backtest.py` cannot replay the fine frames yet (item 3, with the design).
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
