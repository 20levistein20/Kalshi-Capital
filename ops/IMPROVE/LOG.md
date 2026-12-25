# Fable improvement loop — log (newest first)

Each Fable run (every ~6 h, scheduled task "Kalshi Capital: Fable improver") audits the whole fund — code,
ledger, desks, bots, research, schedules' output — picks the ONE improvement with the highest expected
contribution to net paper P&L or to the speed of finding real edges, writes a detailed prompt to
`ops/IMPROVE/prompts/<UTC>-<slug>.md`, carries it out with tests, and records it here with a ranked backlog.

## Backlog (ranked; updated 2026-12-25 01:25Z)
1. **Perp session awareness in the engine** (one job, five requests: `P2-perp-bars-open-flag`, `P3-perp-bars-open-flag`,
   `P4-perp-closed-guard`, `P2-perp-next-close`, `P3-candles-basis-and-stale-open`, plus `ENG-perp-funding-rule`): an
   open flag and last-real-quote age on every perp quote and bar, `next_close_ts`/reopen, closed-hours bars kept out of
   realised vol and OU fits, funding only on open books at the real rate (the paper rule runs 3x). Evidence: 7 of 11
   perps were shut at the audit and bots read the frozen quote as live; P3-02 three losing trips; P7-02 fitted 46 of
   126 frozen bars. Needs the live fields checked against docs/PERPS_SPEC.md with the connector's public perps reads.
2. **Markouts and settle-vs-fill attribution**: price 30/120 min after each fill and the settled side, in fills,
   `status.py` and the weekly report; fix the bandit reward (`HoR-bandit-unsettled-reward`). Edge at fill summed over
   all fills is about $2,550; realised is $248 (P3-01: +$1,185 claimed, -$175 realised; P6-01: +$412, -$316).
3. **Snaps backtest realism**: record `nbs`/`nas` so NO-side takers can fill (`P5-snaps-no-side-sizes`,
   `P8-snaps-nbs-nas`), seed the candle cache (`P6-backtest-candle-cache`, `P2-candle-backtest-seeding`).
4. **Gate lineage for declared mutants** (`P4-gate-mutant-lineage`, `P6-gate-mutant-similarity`, `P8-gate-mutant-chain`):
   three desks cannot ship a second-generation fix to a live bot; P8's m5/m6 are waiting.
5. **Recorder coverage**: silver, natgas and copper rungs, platinum/palladium hourly ladders, two AAA series, the
   prefix budget (`P8-recorder-ladder-slots`, `P6-metals-recorder`, `P4-recorder-series`, `P7-record-annual-eia-ladders`).
6. **Perp fees then maker quotes**: tier-0 maker is 5.0 bps, config charges 2.0 (`HoR-perp-maker-fee-5bps`); then
   post-only perp orders from the public tape (`ENG-perp-maker`).
7. **Capital at work**: about $62k of $1M is allocated to bots (14 live, most at the $5,000 Rookie half), 20 fills a
   day. After a week of PM shifts actually running, measure seats and allocation again; if still under 15%, change
   the PM/allocator prompts (not the locked sizes).
8. **Commodity feeds**: `ext` still carries only the v1 NWS weather feeds; add keyless EIA weekly petroleum and gas
   storage files once terms are verified (DATA_SOURCES.md).
9. Re-measure this run after 48 h: `ops/sessions.jsonl` by kind and desk, duplicates, "nothing built" count,
   `--defer-hours` use. Tune `MIN_GAP_H`, the engineering period and the defer caps from that, not from taste.
10. `Broker.mark` compounding haircut and the closed-unsettled mark (`P4-broker-mark-decay`), `P5-hourly-hilo`.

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
- **2026-12-25 01:25Z — dispatcher v2: fresh inputs, one fair queue, no loops** (Fable; first run of this loop to ship).
  Prompt: `ops/IMPROVE/prompts/20261225T0100Z-dispatcher-v2-fresh-fair-no-loops.md`. Commit: "Dispatcher v2" (this one).
  - Audit scores (1-10): engine correctness 6 · data coverage 4 · realism of fills/fees/funding 5 · live models 3 ·
    research velocity 3 · honesty of measurement 7 · competitiveness of the desks 3 · on track to a real edge 3.
  - Ledger at tick 237: AUM $1,000,216 after 6 days; realised +$248 on about $50k traded, fees $354; fills per day
    67, 200, 22, 15, 14; 14 live bots, 9 of 28 ever seated never filled. The two largest wins are unproven by the
    CRO's own post-mortems (P8-03 was wrong on the outcome; P7-01 is 3 effective observations). Engine clean
    (0 errors, 0 book errors), but 7 of 11 perps shut for the holiday and read as live.
  - Why this one: of 346 finished sessions, about two thirds were duplicates or empty repeats. quant:P8 took 91 of
    129 quant shifts and 61% of the last 24 h (66 ended "nothing built"), five desks got one quant shift a day, PM
    `shift` ran 0 times in 6 days (52 SHIP gates, nobody scheduled to seat or retire), `eng_requests` ran 0 times
    (25 open), `rework:P7` ran 91 times for a deleted file, and stale checkouts repeated research_daily 39 times,
    cro_daily 33, cio_weekly 7.
  - Changed (`ops/dispatch.py`, 10 new tests, 99 pass; validate --strict and drill green): `next` fetches, rebases
    (detached HEAD too), re-executes a stale dispatcher and plans from origin's sessions; done ids never re-offered;
    1 h minimum gap per desk job; trader, quant, PM, engineering requests and research backlog in ONE stride queue
    (overdue first, then hours / period x locked weight; short desks get a 3 h quant period instead of the +6 h
    boost); rework only for files that exist, one item per failed admission; `done --defer-hours`; `done` closes this
    checkout's own claim; a refused push no longer runs `git reset --hard` over uncommitted shift work (it did, on
    every `done` that raced another bell). Role files and CLAUDE.md updated; three request files closed.
  - Expected: replaying today's real queue through 113 bells gives quant 42, trader 41, PM 19, engineering 9; every
    desk 10 to 17 shifts (was 1 to 3 for six desks and 69 for P8); first six picks are engineering and five PM shifts.
- 2026-12-19 relaunch (Opus, owner session): commodities-only v2, perps desk, quant/trader/PM roles, six Sonnet
  bells, weekly PDF report, this loop.
