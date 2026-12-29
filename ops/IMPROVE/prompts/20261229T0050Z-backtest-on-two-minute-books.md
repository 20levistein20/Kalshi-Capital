# A bot on the recorded two-minute books: `backtest.py --mode fine`

Run of 2026-12-29 00:42Z (Fable improvement loop). Role for every commit: Head of Engineering.

## Goal and why (audit evidence)
The fund's one lead and its busiest markets live inside the last minutes before a close, and no tool can replay a bot there.

- **The lead.** P3-03 (natgas last-hour shoulder NO, slow clock) made 0 fills in its first live window on 12-28: the
  30-minute clock gave it ONE tick inside its 39-minute window (21:09Z, "in-window 1 eligible 0"). The PM then seated
  P3-04 (the same file on the fast clock) on a replay done BY HAND on the near-close frames ("9 of about 20 frames hold
  a passing rung; mine 19 frames, the subagent 20 at the boundary"), with the note "`--mode history` is hourly frames,
  so it says nothing about the clock". On those frames every band rung of the 12-28 close settled NO (print 2.750,
  T2.750 not above), so the first forward event was a win nobody collected.
- **The tools.** `--mode snaps` replays 30-minute frames and ticks every bot on every frame (no fast clock).
  `--mode history` is one closing quote an hour with an ASSUMED 20 contracts. `engine/fine.py` has recorded the top of
  book with real displayed size of every market within 3 h of its close on every live tick since 12-27: 874 frames,
  3 days, read today only by hand-written scripts (P8's fill sim, P3's replay).
- **The markets nobody can test.** The near-close frames hold 89 KXPLATINUM15M and 87 KXPALLADIUM15M events in 1.5
  trading days (about 190 a day): 15-minute up/down markets on the Pyth print, median spread 1c, median displayed
  size 20 at the thinner touch (hundreds to thousands near the end), up to 53,634 contracts traded in ONE event
  (KXPLATINUM15M-26DEC271830). That is more volume than the whole natgas daily ladder and 20 independent closes
  arrive in under three hours, yet a 15-minute market shows up in at most one 30-minute frame, so no mode can run a
  bot on it. P6's quant (12-25): "the one corner with enough independent closes could not be tested today".
  A first scan this run (one bet per event, 176 events): buying the favourite at 90-97c inside the last 5.5 minutes
  wins 66 of 70 at a mean price of 94.1c, net -0.19c: calibrated. So there is no free cell; it needs a model, and a
  model needs a replay.
- **Usage.** The owner halved the bells on 12-28 ("use less usage"): one session an hour. A hand replay costs a shift
  and a subagent; a command costs 20 seconds.

## Exact behaviour
`python3 scripts/backtest.py <file> --mode fine [--days N] [--series P1,P2] [--clock fast|slow]`

1. Frames: `engine.panel.frames(data, start, end, fine=True, with_source=True)`: the full 30-minute frames and the
   near-close frames merged in time order. The window is the last `--days` days (default 14) of the near-close
   coverage; it starts at the first FULL frame inside it (fine frames before it are dropped, so the first tick is a
   real slow tick).
2. A full frame and the fine frame of the same tick (same ts within 1 s) become ONE snapshot: the full frame's
   markets, plus the fine rows of markets the full frame does not hold (the recorder keeps traded or watched markets;
   the fine frame keeps every quoted market near its close). A fine-only frame is a snapshot of its own rows:
   PARTIAL, as live fast ticks are not, and the report says so.
3. Clock: `run_tick(..., fast="auto")`, the live loop's own call, so the engine decides slow against fast as it does
   live: a slow bot ticks on the full frames only, a fast bot on every frame, resting orders age in slow ticks. The
   sandbox roster carries `cadence` = `--clock` or the file's `CADENCE` (other modes keep "slow", unchanged). So that
   a slow bot can never tick on a partial frame, the replay writes the sandbox's own `tick_state.json` `slow_ts`
   before a tick only when the engine's rule would decide differently from the recorded frame kind (full = slow,
   fine-only = fast) and counts how often (`clock_forced`). No engine file changes.
4. Results: each market's result appears once, in the first replayed frame at or after its settle time
   (`panel.outcomes`), and only for markets seen in a replayed frame; a closing frame reveals what is left.
5. Sizes: recorded `ybs`/`yas`; `nas`/`nbs` derived as snaps mode does (`derive_no_sizes`). Perps: the frame's own.
   Seed: the whole perp candle history (the runner cuts it at each frame's time), the 30-minute perp bars cut at the
   first frame, `rules.json`. No prints (a resting order never fills), no ext feeds: stated in the report.
6. `--series`: keep markets whose series starts with a prefix; a fine-only frame left with no market is skipped; full
   frames are always replayed (the engine's clock and weekly passes stay regular).
7. Report (`fine_lines`): window, frames by kind, markets, events, series; the clock and how many frames the bot
   ticked on; what is real and what is missing; bets by event, by close TIME (events closing at the same instant are
   one bet: nested rungs, and platinum with palladium in the same 15 minutes), by close day, per series; taker fills
   with contracts got against contracts displayed at the fill; a verdict line fixed in code. The verdict's unit is the
   close day, or the close time when every series the bot traded closes more than once a day on average (hourly and
   15-minute markets); it says which. Same bars as history mode: 20 units, t 2, no single unit over half the profit;
   never "proof".
8. `research/backtests/<stem>.json` gains `modes.fine`; `--mode all` is unchanged and prints a hint when fine frames
   exist.

## Files
- `scripts/backtest.py`: `fine_replay`, `fine_events`, `fill_sizes`, `fine_verdict`, `fine_lines`, `force_clock`;
  `_sandbox(cadence=)`, `_run(fast=, cadence=, pre_tick=)`; CLI. No behaviour change in sim, snaps, candles, history.
- `tests/test_backtest_fine.py` (new). `roles/_COMMON.md`, `roles/QUANT.md` if it lists the modes, `pods/P3/NOTES.md`,
  `pods/P6/NOTES.md`, `research/notes/` (first output). No engine, fund, data, strategy or locked value.

## Plan
1. `_sandbox`/`_run` parameters (defaults keep today's behaviour). 2. `fine_replay` generator + info. 3. `force_clock`.
4. Event table, sizes, verdict, lines. 5. CLI + docstring. 6. Tests. 7. Run on P3's m1 (slow) and m2 (fast) for the
12-28 close and compare with the desk's hand replay; time a whole-universe replay. 8. Docs, note, log.

## Edge cases
- No fine frames, or none inside the window: `skipped`, not an exception.
- A fine frame before the first full frame: dropped. A day with fine frames and a missing full frame: fine-only
  frames stay fast (forced), counted.
- A market in a fine frame and absent from the next: the broker carries the old mark (engine/broker `_mark_ref`).
- A market that settles after the last frame: revealed by the closing frame; an event with an open rung is "open",
  not counted.
- A slow file with `--clock fast` (and the reverse): allowed, printed, so a desk can compare clocks without a mutant.
- Results never before their settle time (test with a bot that records what `ctx` shows).

## Acceptance
- New tests green; `python3 -m pytest -q tests`, `validate.py --strict`, `drill.py` green.
- `p3_natgas_shoulder_sell_m1 --mode fine --series KXNATGASD`: 0 fills on the 12-28 close (as live).
  `..._m2` (fast): fills inside h 1.25-0.6 on that close, every one settled NO.
- snaps and history output of an existing file unchanged (same fills and P&L as before the change).
- The whole-universe replay time per day is measured and written in the log.
