# A maker on the recorded two-minute books: `backtest.py --mode fine --prints volume|strict`

Role: Head of Engineering (Fable improvement run, 2026-12-29 13:00Z). Paper only; no data/, no locked value, no
strategy file, no live-engine code is touched: this is `scripts/backtest.py` and its tests.

## Goal and why (audit evidence)
- The only lane without a taker fee is the maker lane, and it is the only one that fills often: of the 6 live bots,
  P8-05 (post-only, fast clock) has 25 of the 28 fills the six have made, realised +$17.20 with $0 of fees; the taker
  bots beside it made 3 fills (P3-03 and P3-04: 0; P4-07: 1; P5-02: 2). The fund has $17.5k of $1M at work.
- No replay mode can fill a resting order. `--mode fine` passes `trades: {}` to the broker, so every post-only file
  shows 0 fills there. P8's own notes, three times since 12-27: "`--mode fine` fills takers only so it cannot score a
  post-only bot: the only test is live fills" (P8-06 seated blind and found to be a clone of P8-05 by the broker's
  tie-break; MAKER-821 "READY TO SEAT" with no replay; MAKER-820 waits for 01-01 with a hand-written fill sim).
  At about 8 maker fills a day a 30-fill read takes four days per mutant.
- The frames already hold what a fill simulation needs. Every fine row keeps `vol` and `last`: between two frames of one
  market the step in `vol` is the contracts that traded and `last` the price of the last trade. 14,017 volume steps
  sit in the frames of 12-27 to 12-29 (about a third of them between frames at most 200 s apart).
- It can be checked against real prints: the episode tape (`data/episodes/*/steps.jsonl.gz`) holds 48,761 real prints
  on 765 markets. On the 281 two-minute intervals where the tape is complete (its contracts equal the volume step
  within 2%): 45% of intervals hold prints at more than one price or side (median 3 prints); the frame's `last` is the
  last print's price in 249 of 281; the side read from `last` against the previous book is the last print's side in 228
  of 279. For a bid that JOINS the previous best bid, the contracts that could really hit it against the two rules:
  YES bid real 50,561, volume rule 58,053 (115%), strict rule 32,006 (63%); NO bid real 53,400, volume 86,290 (162%),
  strict 47,572 (89%). So the two rules bracket the truth in contracts on both sides. In intervals with any hit the
  volume rule finds 112 of 151 (YES) and 158 of 191 (NO) with 4 and 3 false; strict 30 and 53.

## Exact behaviour
`python3 scripts/backtest.py <file> --mode fine --prints off|volume|strict` (default `off`: today's behaviour, byte for
byte; the option is refused outside fine mode).
- For each market, remember the previous replayed observation (ts, vol, yb, ya). When a later frame shows a larger
  `vol`, make ONE print for the tick: `n` = the step, `ts` = the frame's ts (so only orders resting since an earlier
  tick can be filled, as live), price and side from `last` and the PREVIOUS book:
  `last <= yb0` -> a taker sold YES (side "no"); `last >= ya0` -> a taker bought YES (side "yes");
  inside the previous spread -> the side of the mid it is on (volume rule, gap <= 300 s only), else no print.
- `volume`: the print is at `last`. A resting order at that price waits behind the displayed queue (the broker's
  `q_ahead`), better-priced orders are hit first, the fund gets `execution.maker_print_fraction` of the step.
- `strict`: trade-through only. The print is moved half a tick against the maker (`last + tick/2` for a "no" print,
  `last - tick/2` for a "yes" print), so an order is hit only when the last trade went THROUGH its price, in which
  case price-time priority says it was filled; prints inside the previous spread are dropped.
- Steps between frames more than 300 s apart (a market outside its last 3 h, seen every 30 minutes) are trade-through
  only in both modes: the previous book is too old to name a side, but a last trade through a resting price still
  means the order was hit.
- A market's first observation, a missing `last`, a step <= 0: no print. The broker is not changed.
- Report: a `prints` line (mode, prints made, contracts, trade-through-only steps, dropped as ambiguous, maker fills and
  contracts) with the measured calibration above, the REAL/NOT THERE line corrected, and a verdict suffix: a positive
  `volume` run with maker fills is `[UPPER BOUND ON FILLS: ... count it only if --prints strict is positive too]`.

## Files
- `scripts/backtest.py`: `volume_print()` (pure), `fine_replay(..., prints="off")`, `run_fine(..., prints=)`,
  `prints_lines()`, `fine_lines`, the docstring, `--prints`.
- `tests/test_backtest_fine.py`: new tests (below). `research/notes/code/synthetic_prints_vs_tape.py`: the check
  against the real tape, importing `volume_print` so the note and the tool cannot drift apart.
- `roles/_COMMON.md`, `STRATEGY_GUIDE.md` (one paragraph each), `ops/IMPROVE/LOG.md`.
Contracts: the snap's `trades` is `{market id: [{"ts", "yp", "n", "side"}]}` (engine/runner.py view, engine/broker.py
`_hits` / `process_resting`); a print fills the fund's orders once (`print_left`); nothing under engine/ or fund/ changes.

## Edge cases
One-sided previous book; `last` equal to the mid; vol falling (a restated field); a market absent from fine frames for
a while (gap rule); the full+fine merge of one tick (one observation, not two); `--series` filter (state only for
replayed markets); `--perp-lag` unchanged; default run identical to before.

## Acceptance
1. pytest, `validate.py --strict`, `drill.py` green; new tests: the pure rule (sides, strict shift, gap, ambiguous,
   no step), a post-only test bot gets a maker fill at 0 fee in `volume` and none with `off`, `strict` fills only on a
   trade-through, default output has no `prints` line.
2. P4-07's file with and without `--prints volume`: the same single fill (takers are not affected).
3. P8-05's file (`p8_fastclock_flat_maker.py`) on 12-27 to 12-29: maker fills > 0 in `volume`, `strict` <= `volume`,
   and the count beside its 25 live fills written down, whatever it is.
4. The note with the tape comparison and the first maker replays in `research/notes/`.
