# P4 live-bot audit: P4-03 (gas M1) and P4-05 (diesel M2), 2026-12-21

Question: are the two live P4 bots working end to end on the live ledger, or blind/inert for a second plumbing reason?
Read-only audit. Ledger synced at tick 53 (2026-12-21T02:28:41Z). Nothing in `data/`, `engine/`, `fund/`, `config/`,
`scripts/`, `tests/`, `strategies/` was edited. Scratch scripts live outside the repo. I called the strategies' own
methods (`parse`, `split`, `read_prints`, `hindcast`, `forecast`, `centre`, `ladder_anchor`, ...) and replayed all 53 recorded
frames through the real `engine.runner.run_tick` in a temp sandbox (what `scripts/backtest.py --mode snaps` does, without its
`research/backtests/` write). Two public `get_market` reads (Kalshi connector) were used to see how finalised AAA markets look.
Hypothetical inputs are labelled HYPOTHETICAL; everything else is recorded data or code output.

## Verdict
**P4-03 (gas) is blind and will stay blind: its `ID_RE` requires a `-T` before the strike, and live KXAAAGAS ids have none
(`K:KXAAAGASD-26DEC21-3.3350`). Zero settled ids will ever parse, so `st` stays empty and `on_tick` returns at line 203.
That is the second plumbing reason (the first, no `ctx.watch`, is fixed). P4-05 (diesel) parses fine and its watch
plumbing is correct, but it has not run a tick yet, has zero prints (settled.json is empty), and by design can only trade a
later-dated event than the nearest daily ladder, and none is listed.**

## Findings, ranked

### 1. BUG (blocker, gas): `ID_RE` never matches a live KXAAAGAS id
- `strategies/p4_fuel/p4_aaa_gas_passthrough_m1.py:32`: `...\d*-T(\d+(?:\.\d+)?)$` demands a literal `T`. `parse()` (line 44-48) returns `None`,
  so `read_prints()` (line 61-75) is empty, `update_memory()` (77-95) leaves `mem["lvl"] = {}`, and `on_tick` exits at `if not st` (line 203).
- Evidence, all 53 snapshots (`data/snaps`), bot's own `parse`:

| series | distinct ids | parsed | sample id -> result |
|---|---|---|---|
| KXAAAGASD | 26 | **0** | `K:KXAAAGASD-26DEC21-3.3800` -> None (also None without the `K:`) |
| KXAAAGASW | 15 | **0** | `K:KXAAAGASW-26DEC21-3.3700` -> None |
| KXDIESELD | 17 | 17 | `K:KXDIESELD-26DEC21-T5.040` -> (1797811200.0 = 2026-12-21 00:00Z, 5.04) |
| KXDIESELW | 9 | 9 | `K:KXDIESELW-26DEC21-T5.08` -> (1797811200.0, 5.08) |

- Live confirmation: `data/accounts/P4-03.json` mem = `{"wat":[6 ids],"off":18000.0,"lvl":{}}`. `lvl` exists, so `update_memory` ran
  (bars >= 48 passed) but nothing parsed; `off` is still the 18000 default, whereas P4-04 (diesel) learned `off` = 17940 from the same code path.
- Why every earlier check passed: `engine/sim.py:106` builds ids as `K:{ev}-T{k:g}`, so the sim self-check ("66 AAA results captured, 7 prints inferred, 25 fills")
  exercised ids that do not exist on Kalshi. Real ladders: gas `-3.3350`, diesel `-T5.020`. Same string in parent `p4_aaa_gas_passthrough.py:31`
  and in the unseated `p4_aaa_gas_passthrough_m2.py:38`, so seating gas M2 as is would be blind too.
- With the regex patched (class override in my scratch script, not the repo), all 26 + 15 gas ids parse, e.g. `K:KXAAAGASD-26DEC21-3.3350` ->
  `('KXAAAGASD', 1797811200.0, 3.335)`.
- **Fix (one line):** line 32 `-T(\d+` -> `-T?(\d+`. Test it against a real id, not the sim's.
- Nothing is lost by a late fix: `settled.json` keeps results 30 days (engine/runner.py:508) and `read_prints` rebuilds from it every tick, as long as the rungs stay watched (they are).
  A roster-hash change means the PM has to decide re-seat vs in-place.

### 2. Finding (1) answer: the watch -> settled.json plumbing works, but nothing has settled yet
- `data/meta/settled.json` = `{}` (0 entries) at tick 53. Expected: the earliest watched event is DEC21 (close 2026-12-21T04:59Z, about 2.5 h away).
  P4-03 was born 2026-12-20T23:27Z, after DEC20 closed (04:59Z Dec 20); P4-05 was seated 02:26:41Z and has not had a slow tick.
- Watched ids now. P4-03 (`data/accounts/P4-03.json` watch): `K:KXAAAGASD-26DEC21-3.3300 / 3.3350 / 3.3400 / 3.3450` and `K:KXAAAGASW-26DEC21-3.3400 / 3.3500`.
  All six are real live ids (they are copied from `m.id`, so the regex bug does not affect watching). P4-05: watch `[]`, mem `{}` (never ticked). Its predecessor
  P4-04 held `K:KXDIESELD-26DEC21-T5.020/5.025/5.030`, `K:KXDIESELW-26DEC21-T5.02`; the replay shows P4-05 picks the same.
- Mechanism (code): `runner.py:217` watch -> `fetch.py:51` `must` -> `kalshi.fetch` `need = [t[2:] ...]` -> `_by_tickers` (no status filter) -> `_finish` resolves
  `resolution(m)` for every `need` ticker (`kalshi.py:286-291`) -> `runner.py:224-225` `settled.setdefault(mid,[pay,now])` -> written `runner.py:536`.
  I ran `_finish` on fabricated finalised raw markets: `{'K:KXAAAGASD-26DEC21-3.3350': 1.0, 'K:KXAAAGASD-26DEC21-3.3450': 0.0}`; a still-`closed` market comes back `stale`, not resolved.
  (Synthetic raw, but it proves the code path, ids and the `K:` prefix.)
- When: public `get_market` on the DEC20 twins shows `status finalized`, `result yes`, `metadata_updated_at` 2026-12-20T15:05:33Z (gas) and 15:15:23Z (diesel). So DEC21 ids should
  appear in `settled.json` on the first tick after about **2026-12-21 15:05-15:15Z**; slow bots see them at the first slow tick after that (about 15:20-15:50Z).
- Fragility (low): the watch only takes two-sided rungs (diesel `watch_brackets` line 198-199). Diesel W-21 has 1 two-sided rung of 9 now, so its watch is a single id
  (`T5.02`, the paying side). The date's bracket still completes from the D ladder (same AAA number, same date; rules text confirms), but a W-only date would not bracket.

### 3. DESIGN/BUG (medium): `und=True` is not "underlying"; the bot reads the book mid, and weekend bars are 8c stale
- Names: `KXRBOBFUTURE` and `KXDIESELFUTURE` exist in both `data/meta/perp_bars.json` and `perp_tape.json` (tape 725 rows, 24 h). Quote `ctx.perp(...)` is live (RBOB bid 2.4738 / ask 2.4761, ref 2.4746, cs 1.0; diesel 3.3703 / 3.3764, ref 3.374, cs 1.0).
- Bar shape: file rows `[slot_ts, mid, ref, spread, open]`; `ctx.perp_hist(..., res="bars")` returns 2-tuples `(ts, value)`, so `for t, v in bars` is right.
- `und=True` only divides by `cs` (`engine/sdk.py:224-226`, `perp_mid` 214) and the field defaults to `"mid"` (`perptape.py:92`). cs = 1.0 for both, so it is a no-op. **The bots read the book mid, not `ref`.**
- Effect: RBOB bars while the market was closed (46 of 54 bars, 12-19 23:30Z to 12-20 22:00Z) all hold mid 2.3847 vs ref 2.4641: -7.94c, constant. Open bars: mid-ref within -0.02..+0.06c. Diesel closed bars +0.88c, open -0.17..+0.19c.
  Consequences in the gas bot: `realized_vol(bars[-480:])` = 0.625 vs 0.244 from open bars only (0.30 from hourly candles); the stale block sits in the 30-day window and also feeds the lagged-RBOB lookups for prints near it (date+off-5d in Dec 19-20, i.e. DEC25's margin observation). It recurs every weekend.
- Today `last` is fine (mid 2.4749 vs ref 2.4746).
- **Fix (one line each):** `ctx.perp_hist("KXRBOBFUTURE", field="ref", res="bars", und=True)` and `last = ctx.perp("KXRBOBFUTURE").ref / cs` (diesel: same with `KXDIESELFUTURE`).

### 4. DESIGN (medium, gas, self-heals about 2026-12-24/25): 5-day lag but only 27 h of bars
- `PARAMS.lag_days = 5.0` but `res="bars"` starts 2026-12-19 23:30Z (54 bars at tick 53). `rbob_at` (line 50-59) returns None for a lookup before the first bar, and `walk` (line 112-113)
  then substitutes spot (`last`). So until `tn - 5d >= first bar - 12h` (about 2026-12-24 11:30Z) the "lagged RBOB" is spot RBOB, and `update_memory` stores margin obs `None` for every print
  before DEC25. So margin = prior 0.95 until about DEC25-26 (n >= 1), and `msd` stays 0.05/0.04 until n >= 4 margin obs (about DEC28).
- The prior 0.95 was fitted against 5-day-lagged RBOB (1.00); against spot RBOB, AAA 3.3375 - 2.475 = 0.86. Walk target 2.475 + 0.95 = 3.425 vs AAA 3.3375 is +8.8c of fake drift in the walk
  (offset only partly by the hindcast bias term). `research/notes/p4-ladder-anchor-eligibility-2026-12-21.md` reaches the same margin sensitivity.
- **Fix:** stitch `ctx.perp_hist("KXRBOBFUTURE", res="hourly", und=True)` candles (149 rows, 12-10 to 12-21, `data/cache/perp_candles.json`) in front of the bars (or use `res="hourly"` and then `field="ref"` bars after the last candle).
- Diesel's EMA (tau 6 d) has the same warm-up issue on 27 h of bars, but it starts from the first bar so the effect is small; margin obs are learned against that truncated EMA (low).

### 5. Gate order, with live values (item 4). Replay of all 53 frames: 0 fills, 0 errors, 0 log lines in every frame (`notes` is `[]` live too)

Gas P4-03 (`p4_aaa_gas_passthrough_m1.py`), in order:

| # | gate (line) | live value | status |
|---|---|---|---|
| 0 | `watch_rungs` (193) | 6 ids watched | ok |
| 1 | `ctx.perp("KXRBOBFUTURE")` (194) | quote present | pass |
| 2 | `len(bars) < 48 or not last` (199) | 54 bars (48th bar slot 12-20 23:00Z, so met since then); last 2.4749 | pass |
| 3 | `not st` (203) | `lvl` {} (regex bug + settled empty) | **BLOCKS** |
| 4 | `ctx.limits.blocked` (203) | False | pass |
| 5 | `fc = forecast()` None (221-223): `st` empty (136), age > 6 d or settle <= t0 (141), hindcast errors < `min_err` 2 (150), rmse > 0.04 (153) | st empty | blocks |
| 6 | `insane = imp is None or abs(imp - mu) > 0.04` (227) | imp None: **0 of 12 rungs two-sided** in D-21 and in W-21 | would block |
| 7 | `close - now < 900 or > horizon` (240) | D-21/W-21 close 04:59Z | blocks from 04:44Z |
| 8 | ask in [0.2, 0.8] (242) | | open rungs only |
| 9 | `shift >= 0.02`, `edge >= 0.08`, side-held (246) | | |

Diesel P4-05 (`p4_diesel_passthrough_m2.py`), in order:

| # | gate (line) | live value | status |
|---|---|---|---|
| 0 | `watch_brackets` (215) | not run yet (first slow tick about 02:50Z) | pending |
| 1 | `ctx.perp("KXDIESELFUTURE")` and `blocked` (216) | quote ok; blocked False | pass |
| 2 | `len(bars) < 48` (219) | 54 | pass |
| 3 | `refresh` (221) | `prints` {} | book empty |
| 4 | `centre()` returns None: book empty (131) | replay: "centre None (book 0, errs 0)" for both events | **BLOCKS** |
| 5 | in `centre`: age/`settle <= t0` (139), `tg` None (143), errs < 2 (148), rmse > 0.06 (151) | | |
| 6 | `usable = anchor and abs(mu - anchor) <= 0.05 and 900 < settle - now <= span` (246) | anchor 5.0224 (D-21 two-sided: 25 of 26 frames); W-21 median None | |
| 7 | ask in [0.2, 0.8] (259); side-held (261); `shift >= 0.025` and `edge >= 0.08` (265) | | |

### 6. DESIGN (diesel M2, by construction): no listed event can currently be traded
- `centre()` line 136-139: the anchor replaces `t0` with the nearest open KXDIESELD close. For that event, and for any event with the same close (W-21 closes at the same 1797829140 as D-21),
  `settle <= t0` -> `None`, so it is never priced. Listings observed so far: D-n and W-n of the same date only, and D events never co-listed (D-21 appeared about 12-20 12:49Z after D-20 closed;
  `p4-ladder-anchor-eligibility-2026-12-21.md`). So every D event is untradable and only a W event dated later than the current D qualifies. Today there is none (only W-26DEC21 exists across all 53 frames).
- That W-28 (diesel and gas) listing is my inference from W-21 appearing on 12-14 (market metadata 2026-12-14T13:21Z) the day W-14 closed. `get_market` for `KXAAAGASW-26DEC28-3.3400` and `KXAAAGASD-26DEC22-3.3400` returned 404 at 02:33Z, so I could not see them; treat as unconfirmed.
  The bot is therefore effectively a weekly-ladder-only bot; say so in the thesis or accept it.

### 7. WAITING FOR DATA / GATE NARROWNESS (both): what could ever pass
- Hindcast needs `min_err = 2` errors = 3 consecutive date prints with gaps <= 4 d, each with a bar within 12 h of its close. Prints come one per date from watched D/W rungs. Earliest: DEC21 (ingested about 15:05-15:50Z Dec 21), DEC22 (about 15:20Z Dec 22, if D-22 lists about 13:00Z and is watched), DEC23 (about 15:20Z Dec 23).
  **First tick at which either bot can have a forecast: the first slow tick after about 2026-12-23 15:10Z** (about 15:20-15:50Z). Gas only if the regex is fixed first (not needed before then: settled.json keeps it). Any day with no print or a missed bracket delays this by a day.
- Margin: n obs = 0 for gas until DEC25 (finding 4); diesel margin obs exist from the first print but against a truncated EMA. Either way both run on priors (gas 0.95, diesel 1.70 vs AAA 5.0224 - 3.37 = 1.65) for the first days.
- Trade window, HYPOTHETICAL (no real prints exist; flat RBOB 2.475 extended, prints 3.3375, 3.3365, 3.3355 on Dec 21-23, engine bars as the bot would see them, now = 12-23 16:00Z, patched regex):
  hindcast errs 2 (-0.75c, -0.98c), margin 0.95, forecast D-24 mu 3.3401 sd 0.0504; W-28 mu 3.3511 sd 0.0518. That is shift +0.5c and +1.6c vs last print: **below `min_shift` 0.02**.
  With candle-stitched history: D-24 3.3387 / W-28 3.3481, sd 0.041-0.042. So with RBOB flat it still would not trade; it would need an RBOB move of order 10c+ over a week (shift per day = 0.10 x gap up, 0.05 x down) and shift must also stay under `max_gap` 4c. Plausible, not impossible. The earlier note counted 0 of 52 frames in 2-4c.
- Gas imp gate: gas ladders are near-certain (0.98/0.02 at 0.5c strikes), so `implied_median` (two-sided straddle of 0.5) is defined in only part of the frames (D-21 17 of 26, W-21 9 of 53, D-20 1 of 11; none in the last frame). `insane = imp is None` then blocks. Diesel D-21 25 of 26, W-21 30 of 53.

### 8. Observability (process, LESSONS "log in-window and eligible counts each tick")
- Gas logs one line only after a forecast exists (`on_tick` line 228); diesel never logs. Live `notes` = `[]` for both, and in 53 of 53 replay frames. A blind bot (finding 1) and a patient bot look identical.
- **Fix:** at the top of `on_tick`: `ctx.log(f"win {len(events)} prints {len(st)} errs {n_errs} imp {imp} bars {len(bars)}")` for each bot.

## Dated expectation
| time (UTC) | what | bot |
|---|---|---|
| 12-21 about 02:50 | P4-05 first slow tick: watches D-21/W-21 brackets; replay says it stops at "book empty" | P4-05 |
| 12-21 04:59 | DEC21 D/W rungs close | both |
| 12-21 about 15:05-15:15 | DEC21 rungs finalise; ids appear in settled.json on the next tick (first real test of finding 2) | both |
| 12-21 about 15:20-15:50 | first slow tick with a print: gas still `st` empty (bug); diesel book = 1 print | |
| 12-22 / 12-23 same hour | prints 2 and 3 (needs D-22, D-23 listed and watched) | |
| 12-23 about 15:20-15:50 | earliest `forecast`/`centre` non-None (min_err 2 hindcasts met) | gas only if regex fixed; diesel yes |
| 12-24 about 11:30 | 5-day lag becomes real (gas) | gas |
| 12-25/26, 12-28 | first gas margin obs; n >= 4 | gas |
| any time W-28 lists | first diesel event that can price (finding 6); until then diesel cannot trade | P4-05 |

## Bugs (bot code) vs waiting-for-data
- Bugs: (1) gas `ID_RE` `-T` (blocker); (3) mid not ref, weekend stale bars; (4) lag history shorter than lag, margin prior mismatched to spot; (8) no counters. Diesel by-design: (6).
- Waiting for data: settled.json empty until 12-21 about 15:10Z; 3 prints for min_err (12-23 about 15:20Z); a later-dated W listing for diesel; margin obs (gas about 12-25..28); two-sided straddle in the gas ladders.

## Housekeeping
- Untouched by me but present in the working tree: modified `research/gate/p4_aaa_gas_passthrough_m2.json` (already modified when I started) and untracked `research/notes/p4-ladder-maker-economics-2026-12-21.md` (not mine).
- My only repo file: this note. `bash scripts/sync_data.sh` was run as instructed.
