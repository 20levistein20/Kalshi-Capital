# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-25 07:05Z)
1. **Use the outcomes.** Verified live (see the run below): `settled.json` 78 -> 1,253, 0 errors. Next: (a) a
   pre-registered forward test of the one lead the first full scan gave (favourites: YES at a 90-100c mid inside 24 h
   of the close lost 1 time in 465 observations over about 40 events; it is a short-volatility payoff measured in one
   quiet holiday week, so a test with a frozen rule and a stated loss it must survive, never a seat); (b) check the
   stamp `settle_time` uses against a market whose result time is known; (c) `scripts/basis.py`: settlement print (`settle_values.json`) minus the perp `ref` at the
   close, per underlying and day, with the ladder centre next to it: the "level offset" that sank P1-02, P6-03, P7-01
   and P8-02, measured instead of bracketed. Expose the print to bots (`ctx.settle_values`) once quants ask.
2. **Markouts and stated-vs-delivered attribution per bot**: price 30/120 min after each fill and the settled side, entry
   gap / model drift / exit gap (the CRO's split, LESSONS Batch 8) in `status.py` and the weekly report. Stated edge at
   fill over all fills is $2,499; realised is $253 (P3-01 +$1,185 stated, -$175; P6-01 +$412, -$316). The CRO does this
   by hand with subagents for every post-mortem.
3. **A permanent calibration panel**: `settled.json` is pruned at 30 days and frames at 7, so the scanner sees a
   one-week overlap (about 60 events). Persist one row per market and horizon bucket (engine side, `data/meta/panel/`)
   so the sample reaches the hundreds of events a real answer needs (P6 note: 286 to 795 clusters for 80% power).
4. **The gate proves plumbing only** ("sim proves plumbing only; no real-data evidence yet" was P7-01's seat line; 52 SHIP
   gates, 9 retirements in one night). Make `admit.py`/the PM seat check require real-data evidence: a snaps backtest
   with settled fills, or a calibration cell that is not `no edge`, and the vol-not-under-the-ladder check (Batch 9 rule).
5. **A shared ladder fit in the SDK** (`ladder_fit(event)`: leave-one-out centre and vol from the other rungs): the CRO's
   rules now require it, no active bot has one, and four desks each wrote their own.
6. **Perp maker quotes** (`ENG-perp-maker`) and the funding rule (`ENG-perp-funding-rule`, needs the primary article).
7. **Capital at work**: 5 live bots after the retirements. Measure seats and allocation again in 48 h; if the desks stay
   empty, the lever is item 4 plus a seat protocol in the PM prompt, not the locked sizes.
8. **Recorder full coverage**: about 40 rungs a frame still shut out (`P8-recorder-ladder-slots`); parallel print fetch
   first, then `reserve_max` 175. Hourly metal frames near the close (`P6-metals-recorder` item 3).
9. **Commodity feeds**: `ext` still carries only the v1 NWS feeds; keyless EIA weekly petroleum and gas storage once
   terms are verified (DATA_SOURCES.md).
10. Dispatcher re-measure at 48 h (so far: 31 finished sessions in 5.3 h, every desk 2 to 4 quant shifts, 8 PM shifts,
    5 post-mortems, 2 engineering shifts; no duplicate). Tune `MIN_GAP_H` and the defer caps from data only.

For the owner (not changeable by this loop):
- **31 of 144 bell slots in the last 24 h ran nothing** (usage or outage; 45 to 50 on earlier days). Code cannot fix it.
- The six bell prompts and CLAUDE.md say `git pull`, which fails on the detached HEAD a bell starts on. The dispatcher
  now syncs itself, so nothing breaks, but the stored prompts could say `git fetch origin main && git rebase origin/main`.
- The King's share: FUND.md says "King 4x shifts". The queue keeps the locked weights (4/2/1/0.5) but serves every
  desk's due jobs first, as the old code intended, so with today's load the King gets about 1.6x an ordinary desk's
  shifts (and 4x its subagents) instead of the 61% of all bells the bug gave it. A literal 4x would again put half the
  floor on one desk whose last 66 quant shifts built nothing. Say so if you want it literal.
- The bot ladder runs on bid marks, which is a noise trigger for a one-subject book in its last hour (LESSONS, P8-03).
  That is a locked value: the case is in LESSONS.md, the decision is yours.

## Runs
- **2026-12-25 07:05Z — outcomes for every recorded market, the settlement print, a calibration scanner** (Fable).
  Prompt: `ops/IMPROVE/prompts/20261225T0650Z-outcomes-for-every-recorded-market.md`. Commits: `f0c2a3ea` and the
  follow-up "Engineering: outcomes of markets that resolve before their close".
  - Audit scores (1-10): engine correctness 7 · data coverage 4 (5 once the backfill lands) · realism of fills/fees/
    funding 6 · live models 2 · research velocity 4 · honesty of measurement 8 · competitiveness of the desks 4 · on
    track to a real edge 3.
  - Since the last run (5.3 h): the fair queue works. First PM shifts ever (8) retired 9 bots on the CRO's post-mortems
    (Batches 6 to 9); Engineering ran twice and closed about 20 requests (perp open/stale bars, closed-book funding,
    mark haircut, gate lineage, NO-side sizes, candle seeding, settled-only bandit, recorder slots, maker fee 5 bps).
    Ledger at tick 249: AUM $1,000,228, engine clean (0 errors), 5 live bots, stated edge $2,499 against realised $253
    on fees of $355; the only profits are unproven by the CRO's own audits (P7-01: the vol floor and three outcomes).
  - Why this one: the fund recorded quotes for 2,799 markets and 948 had closed, but the ledger held the result of 78
    (8%), because only held, resting or watched markets were resolved. So snaps backtests could not settle a market no
    bot held ("0 backtest fills"), P8 re-read `settled.json` every bell for a night and sent six subagents to the
    connector for boundary rungs, P4-01/02 were blind by construction, and quants calibrated on 3 or 4 closes with 222
    closed KXNATGASD rungs on disk. The connector also never returns the settlement print; the raw public API does.
  - Changed: `engine/outcomes.py` (new) and one guarded call in `engine/runner.py`: a queue of every market seen,
    backfilled once from the frames; public `GET /markets?tickers=` 100 a call, at most 300 ids a tick, backoff by age,
    give up after 14 days; a market that leaves the open universe with its close still ahead (touch and barrier
    markets resolve early) is asked 30 minutes later; `settled[id] = [payout, venue settle time]` by setdefault (held entries win, shape
    unchanged); `data/meta/settle_values.json` holds `expiration_value` per event. `scripts/calibration.py` (new, built
    by a Sonnet subagent, reviewed and tightened): one observation per market and horizon bucket, taker YES/NO held to
    settlement net of fees, event-clustered errors, Bonferroni threshold; a cell with no losing event, or a sample with
    under 80% outcome coverage, can never be a `candidate`. Roles (common, quant, research), the store layout, P6's
    request item 4 and a reply line in every desk's notes. 34 new tests (225 pass); validate --strict and drill green.
  - Verified live at 07:26Z (engine tick 250, the first loop run on the new code): `stats.outcomes` asked 300 and
    resolved 300 a tick with 0 errors and a 10 s fetch; `settled.json` 78 -> 1,253 markets; prints for 120 events in
    `settle_values.json`; 97% of the 948 closed recorded markets now have a result. Many state gas-price markets had
    resolved a week before their nominal close, so the early-resolution path mattered.
  - First full scan (`research/calibration/latest.md`, 2,076 observations, 121 events, 60 tests, t threshold 3.34):
    buying everything loses about 15c a contract either side (spreads and fees). One cell passes: YES at a 90-100c mid
    0-2 h before the close, 40 events, +1.98c net, t 5.9, 1 loss in 91. The same price band at 2-6 h and 6-24 h shows
    +2.4c and +2.7c with no loss in 374 observations, which the scanner marks `unproven` on purpose. Natural gas alone
    is -0.9c in that cell (its one loss). This is a lead, not an edge: five trading days, correlated energy and metal
    closes, and a payoff that loses 96c at once when it loses.
  - Checked before the push: on a copy of the real ledger with a fake API the backfill queues 870 ids and resolves all in three ticks
    (9 calls, 0.9 s to read the frames). On today's 78 outcomes the scanner prints 0 candidates and says why (coverage
    8%: a selected sample). Not checked from here: the raw field names against the live API (the shell cannot reach
    Kalshi; `resolution()` and `tickers=` are the calls the engine already uses for held markets). The engine loads new
    code when its next loop run starts (within about 30 minutes of the push).
- **2026-12-25 01:25Z — dispatcher v2: fresh inputs, one fair queue, no loops** (Fable). Prompt:
  `ops/IMPROVE/prompts/20261225T0100Z-dispatcher-v2-fresh-fair-no-loops.md`. Commit `8f2c1323`. Scores then: engine 6 ·
  data 4 · realism 5 · models 3 · velocity 3 · honesty 7 · competitiveness 3 · on track 3. Two thirds of 346 sessions
  were duplicates or empty repeats (quant:P8 took 91 of 129 quant shifts, PM `shift` and `eng_requests` had never run,
  stale checkouts repeated daily jobs 33 to 39 times). `ops/dispatch.py` now fetches and rebases first, never
  re-offers a done id, serves trader, quant, PM, engineering and research from one stride queue with a 1 h gap per
  desk job, and no longer resets uncommitted shift work on a refused push. Measured 5.3 h later: it holds (item 10).
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
