# The perp clock: an index newer than the quote it prices (Fable improvement run, 2026-12-29 06:50Z)

What changed and why: `ops/IMPROVE/prompts/20261229T0650Z-no-signal-newer-than-the-quote.md`. Found by Quant P6
(`research/notes/p6-15m-ref-model-2026-12-29.md`); reproduced and fixed here.

## The measurement (recorded and near-close frames 2026-12-27 to 12-29 06:37Z)
- 1,161 frames, 10,278 open perp rows with a `ref_ts`: `ref_ts - frame ts` p10 +17.8 s, median +26.1 s, p90 +68.2 s;
  later than the frame `ts` in 99.5% of rows.
- `ref_ts` against the start of the tick's last fetch phase (4,726 rows of slow ticks with `ph` in `ticks.jsonl`):
  p10 -0.8 s, median -0.4 s, p90 -0.1 s. The index is live to the second when the perps are fetched; the perps were
  fetched after the scan, the depth and the prints.
- Fetch time of a tick: slow 69.9 s median (95 ticks), fast 29.5 s (1,405 ticks).
- 291 of the ledger's 292 event-contract taker fills (29,556 of 29,666 contracts) were made by bots whose source
  reads the perps. Every one of them priced with an index newer than the quote it took. How much of each fill's
  stated edge that was is not measured here (the old ticks have no second quote to compare with).

## The same file, the tick's own perps against the perps of the tick before
Through the real engine, `backtest.py --mode fine`, fast clock, 2026-12-27 00:29Z to 12-29 06:37Z. Lag 0 is the frame
as recorded (index +27 s against the tick's start, newer than the quotes); lag 1 the perps of the recorded tick before
(index 94 s old). Truth for a live bot lies between; the lagged run is the bound that cannot flatter.

| file (clock fast) | lag 0 | lag 1 |
|---|---|---|
| `research/notes/code/fine15m_perp_ref_probe.py` (P6's killed PERP15M-601, 3-6 min left, thr 5c), series KXPLATINUM15M,KXPALLADIUM15M | +$77.55, 70 fills, 49 close times, t 0.68 | **-$529.98**, 84 fills, 55 close times, t -3.27 |
| `strategies/p1_crude/p1_wti_ladder_perp_m2.py` | closed bets +$19.77 (1 close day), 216 fills, P&L with open marks -$164.54 | closed bets -$17.55, 210 fills, -$204.28 |
| `strategies/p7_industrial/p7_copper_ladder_fair_m1.py` | -$465.01, 23 fills | -$456.76, 29 fills |
| `strategies/p5_path/p5_touch_race.py` (P5-02's file) | 0 fills | 0 fills |
| `strategies/p3_natgas/p3_natgas_shoulder_sell_m2.py` (P3-04's file: reads no perp) | +$23.68, 3 fills | +$23.68, 3 fills (identical, as it must be) |

Read: the 15-minute model changes sign, as P6 measured by hand (+14.5c against -11.4c a contract). The probe's lag 0
figure is smaller than P6's because the engine sizes by dollars and displayed depth and takes one bet an event; the
sign and the flip are the point. The WTI closed-bet figure changes sign on one close day: not evidence, an example.
The two whole-universe replays of the gold and Henry Hub ladder files did not finish in this run (memory): run them
one at a time, with `--series`.

## What is fixed and what is not
- From the first tick on the new code the perps are fetched first: `ref_ts - ts` should read about +1 s, and
  `ticks.jsonl` rows carry `at` (seconds after the fetch began at which the perps, the scan, the depth and the prints
  were complete). Check: `python3 scripts/backtest.py <any file> --mode fine --days 1` prints the `perp clock` line.
- The frames of 12-19 to 12-29 keep an index newer than their quotes for ever. `--mode fine` says so and takes
  `--perp-lag 1`. `--mode snaps` (30-minute frames only) has the same order and no lag option: one frame back is 30
  minutes, too coarse to be a bound. For a perp-priced bot use fine mode on days from 12-27.
- `ctx.now` is the instant the tick started; the fill quote is 2 to 70 s younger than that and the decision is made
  after the fetch. A bot on a 15-minute market believes it has up to a minute more than it has. Not changed here.
- The fill is still at the recorded quote with no latency: fine mode's standing caveat.
