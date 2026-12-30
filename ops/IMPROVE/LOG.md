# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-30 01:40Z)
1. **One markout tool instead of a 600-line script a desk.** Within 5 h of the step rows going live, Research
   (MAKER-823: a quote one tick inside the touch on the AAA and diesel ladders -1.12c at +5 min, 18 units; one post-hoc
   lead frozen to 2027-01-06) and P4 (counts only, 0 completed close days) each wrote their own, with different sides,
   marks and units. `scripts/markout.py --series X [--side maker|taker] [--h ...]` on the step rows AND the near-close
   frames (4 days, about 14,500 steps), marks at +2, +10, +30 min, the next full frame and settlement, net of the fee,
   unit the close day, verdict fixed in code (as `cell.py` did for calibration). The first maker bot only where it is
   positive in both print modes.
2. **Finish the live check, then keep the tick's REAL prints.** Seen at 19:05 to 19:09Z: 10 to 19 step rows a tick,
   `pv` 120 s old. Still to see: `data/cache/fine_prev.json.gz` exists after the first process that ends on the new
   code (about 19:30Z) and the FIRST tick of the process after it has step rows; `steps_cut` stays absent; re-run P8-05's file with `--prints volume` on a
   window that starts after 12-29 19Z and compare with its live fills (before: 7 of 10). Then the second half of the
   old item 1: the tick fetches real prints for 22 markets (200 on slow ticks); keep them in a sidecar and let
   `--prints real` use them where the tape is complete.
3. **The 15-minute platinum and palladium markets, taker side, on honest clocks.** Maker side closed (-19c a contract,
   t -8.7, 77 close times). P6's post-fix re-test is inconclusive on 9 close times (+38.9c, t 2.16, against +3.3c
   lagged): re-run `fine15m_perp_ref_probe.py` and P6's Brier script at 6+ minutes left on 500+ events (about 12-31),
   and measure with `at` how long the quote takes to follow the index.
4. **Check the tool against the ledger at the next closes.** P3-04's first window: live 3 fills and -$31.89 at its
   seated cap of 75, the replay at the file's default cap loses the same close (-$149.15, same rungs); re-run with
   the seated params and compare fill by fill. Still open: the "perp ahead" share falling from 07:26Z; the first WTI close recorded with `st` (12-29 19:30Z).
5. **The gate asks for real-data evidence.** `admit.py` and the PM seat check print the history verdict, the `cell.py`
   verdict and the fine verdict, refuse READY TO SEAT on "LOSES" or "TRUNCATED", want the `--perp-lag 1` run positive
   for a file that reads the perps, and for a post-only file both `--prints` runs.
6. **A fast bot in a replay sees only the markets near their close.** Live, a fast tick shows the whole universe. The
   step rows are served hidden (`stale`) for that reason. If a desk wants a fast bot far from the close, the replay
   has to carry the last full frame's rows forward with their age, and say so in the verdict.
7. **Make the quote younger, and measure its age.** A tick scans the ladders for 79 s (42 of 211 requests answered 429,
   tick 471) and the bots run at +103 s, so a taker takes a quote 10 to 100 s old (this run bounds it, it does not
   shorten it). Fetch the markets inside their last 3 h LAST (they are 580 of 2,234 rows), stamp each row with its
   fetch time, give `ctx` the decision instant, and spend the 429 budget there. Then run the one-tick-later line on a
   large sample: the 15-minute platinum and palladium taker probe (hundreds of fills) and every `--mode fine` verdict
   quoted in a desk note since 12-29.
8. **Capital at work.** Six bots hold $17.5k of $1,000,000. Per desk, the capacity of what it has proven (displayed
   size x fill share x closes a day); the dispatcher sends quant shifts to the series with the most volume and no
   model (KXAAAGASM 306k contracts a day, KXAAAGASW 250k, KXAAAGASD 244k, KXDIESELW 73k, KXGOLDD 73k) before another
   null on a 3,000-contract ladder. Eight quant shifts in the last 6 h all ended "date-gated, nothing seatable".
9. **Stated-vs-delivered per bot** in the weekly report (373 fills): Engineering booked `edge_pos`, `edge_ev` and
   `edge_cover` on 12-29 (independent bets behind edge@fill); add the `late.py` line per bot to `status.py --pod`; the broker drops a resting order at its expiry tick before
   reading that tick's prints (LESSONS, P6-05); `cell.py` p-value that fits the payoff.
10. Smaller: if the filed near-close days grow past 1 MB, give `pv` its own run group in `engine/panel.py` (now 50
    bytes a step row, about +0.5 MB a day); bandit second step; replay speed; dispatcher job kinds per seat; sandbox
    allocator in a replay; perp funding rule (waits for the CRO); keyless EIA feeds; KXNATGASW reopens 2027-01-28.

For the owner (not changeable by this loop):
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
- **2026-12-30 01:40Z — a taker fill, one tick later: the other end of every "recorded books" verdict** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261230T0115Z-taker-fills-one-tick-later.md`. Commit: see `git log --grep "one tick later"`.
  - Audit scores (1-10): engine correctness 8 · data coverage 9 · realism of fills/fees/funding 6 before, 7 after ·
    live models 3 · research velocity 7 · honesty of measurement 8 · competitiveness of the desks 3 · on track to a
    real edge 4.
  - Since the last run (5.6 h): engine clean (tick 471, 0 errors; the step rows work: 10 to 19 a tick, the memory file
    is handed between processes, no `steps_cut`). 12 bell jobs, none failed: 7 quant shifts (no seat; P8's MAKER-822
    mutant is ready for its PM), 3 trader, 1 PM, Engineering (`edge_pos`/`edge_ev`/`edge_cover`: old backlog 9, half
    done), research daily (3 ideas, all rejected). **The fund's one lead lost its first live window**: P3-04 bought NO
    on three natgas rungs at 20:48Z and 21:20Z on 12-29, the print landed between 2.790 and 2.795, -$31.89 (now 3
    losers in 50 close days; break-even is 1 in 6). P4-07 +$10.30 on its first. 6 bots on $17.5k of $1M; AUM
    $1,000,178. Backlog 1 (who is paid, maker or taker) was taken by the desks themselves within hours: no maker edge
    on the AAA ladders, the mid moves the aggressor's way.
  - What the audit found: every taker result in the fund is made at the quote's own instant, and live that quote is 10
    to 100 s old when the bot decides (`at.scan` 91 s, bots at +103 s). P3-04's three live fills cost 0.76, 0.96 and
    0.91 at the next tick against 0.78, 0.87 and 0.88 paid: +3.2c a contract, $2.90 of the $6.48 edge booked at the
    fill (45%). P3's notes say the band rungs flip between two quote states every other frame. No replay line said
    how much of a verdict rests on quotes that did not last; the maker side has `--prints strict`, the perp-priced
    side `--perp-lag 1`, the taker side had nothing.
  - Changed (scripts/backtest.py, new scripts/late.py, tests, roles/_COMMON.md; no engine, broker, runner, frame,
    strategy or locked value): `late_fills` re-prices every event-contract taker fill at its market's next recorded
    row (first row more than 1 s and at most 200 s later, full frames, near-close frames and step rows): same, cheaper,
    dearer, gone (a buy with no quote left leaves the result with its whole P&L), unseen. `--mode fine` prints the
    line `one tick later` with the bets by close day re-added, and a positive verdict ends `[one tick later: net X,
    t Y]` or `[QUOTE-AGE BOUND ... count nothing]`. `python3 scripts/late.py [--bot] [--days]` does the same for the
    live ledger. 4 new tests (546 pass); validate --strict and drill green.
  - First output: `late.py`: P3-04 as above; P4-07's one fill at the same price a tick later; P5-02's 3 fills have no
    row within 200 s (far from a close, not traded again). P3-04's file on the 2 recorded natgas closes (default cap):
    5 fills, 359 contracts, 2 cheaper and 3 dearer a tick later, -2.10c a contract (+$7.55): -$125.47 as booked,
    -$117.92 a tick later, so on this sample the flicker is noise in both directions, not a harvest. P4's and P6's
    shoulder files: 1 fill each (same price; 4c dearer on 6 contracts). Too few taker fills anywhere to call it.
  - Not done: the quote is not made younger (backlog 7); the size shown a tick later is not checked; `--mode snaps`
    and `history` have no such line (30-minute and hourly frames); nothing was run on a large sample (the 15-minute
    probe, backlog 3 and 7). No bot was seated, changed or retired.
- **2026-12-29 19:05Z — a two-minute book before every trade, for every market** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261229T1850Z-two-minute-book-before-every-volume-step.md`. Commit `646a971e`.
  - Audit scores (1-10): engine correctness 8 · data coverage 8 before this run, 9 after · realism of
    fills/fees/funding 6 · live models 3 · research velocity 7 · honesty of measurement 8 · competitiveness of the
    desks 3 · on track to a real edge 4.
  - Since the last run (5.6 h): engine clean (tick 459, 0 errors, longest tick gap 149 s in the last 400). 8 bell jobs
    finished, none failed: 6 quant shifts (all "no seat": P2's maker markout on 78k real energy-perp prints is -3.81 bp
    a round trip, 0 of 5 tickers positive; P6's post-fix 15-minute re-test inconclusive on 9 close times; the rest are
    freezes before the 12-30 and 12-31 prints) and 2 trader shifts. 3 new fills (P5-02 bought 20 YES silver and 5 YES
    gold on a stale-book gap, n_eff 1); P4-07's first settlement +$10.30. 6 bots live on $17.5k of the $1M; AUM
    $1,000,206; 370 fills, fees $356.
  - What the audit found: the fund records, replays and researches the LAST THREE HOURS of a market and the venue
    trades somewhere else. On the full frames of 12-28 (a lower bound: recorded markets only), 4,460 of the 4,812
    half-hour intervals with a trade (93%) and 1,207,942 of 1,465,761 contracts (82%) were in 928 markets more than
    3 h from their close; KXAAAGASM, W and D are 800k of the 1.44M commodity contracts a day (56%) at a 1c spread, and
    the fund has one seat and one fill there. In the maker replay, 9,375 of P8-05's 14,557 volume steps (64%) fell
    under the 30-minute "trade-through only" rule, and that is where all 10 of its live fills in the window were
    made (the replay found 7).
  - Changed (engine/fine.py, engine/panel.py, scripts/backtest.py, scripts/loop.py, scripts/status.py,
    config/fund.json, tests, roles/_COMMON.md, STRATEGY_GUIDE.md; no venue call, no data file by hand, no strategy, no
    locked value): the engine remembers every market's book from tick to tick and, when a market outside its last 3 h
    traded since the tick before, writes its row into that tick's near-close frame with `pv` = [ts, vol, yb, ya, ybs,
    yas, last] of the tick before (biggest step first, at most 400 a tick; `stats.fine.steps`). The memory is handed
    from one 27-minute loop process to the next through `data/cache/fine_prev.json.gz`, written once when a process
    ends. `fine.frames()` and `panel.frames(fine=True)` hide these rows unless called with `steps=True`, so `cell.py`
    and every desk script read what they read before. `--mode fine` reads them: with `--prints` a resting order far
    from the close is filled against the two-minute-old book (ordinary rule, counted as `pre_book` in the `prints`
    line); volume the recorder missed before `pv` is still a print on the old rule; a bot is never shown such a row
    on a fast tick (served `stale`: in the broker's book for fills and marks, not in `ctx.markets`), so no bot trades
    two rungs of a twenty-rung ladder. Filed days stay lossless (`pv` rides in the row). 7 new tests (536 pass);
    validate --strict and drill green.
  - Checked: P8-05's file with `--prints volume` on the existing frames gives the same output as before the change
    (14,557 steps, 7 maker fills, 36 contracts) apart from the new words in the `prints` line. On the real frames of
    12-28 fed through `fine.step` as ticks: 4,420 step rows, 8 ms a tick, 68 bytes a row raw and 50 filed (about
    +0.5 MB a day at two-minute resolution).
  - Seen live the same hour: the loop process that started 19:03:35Z runs the new code. Its first tick wrote 0 step
    rows (no memory yet: the process before it ran the old code), the next three 10, 19 and 17, each `pv` 120 s older
    than its row, 0 errors, no `steps_cut`; the default reader shows none of them. About 15 rows a tick, so about
    11,000 a day (gold monthly and weekly, AAA gasoline daily and monthly, EIA crude in the first 46).
  - Not done: nothing is measured on the new rows yet (backlog 1 and 2); the
    real print tape per tick (backlog 2); a fast bot far from the close still cannot be replayed (backlog 6). No bot
    was seated, changed or retired.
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
