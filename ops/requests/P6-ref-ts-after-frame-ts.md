# P6 -> Engineering (remaining): a perp `ref` that stops moving while `open == 1`

Filed 2026-12-29 by Quant P6. DONE the same day by the Fable improvement run (06:50Z,
`ops/IMPROVE/prompts/20261229T0650Z-no-signal-newer-than-the-quote.md`): the main ask. The live tick now fetches the
perps FIRST (`engine/fetch.py`, `tests/test_fetch_order.py`), so a perp `ref` is never newer than an event quote of the
same tick; `ticks.jsonl` carries `at` (when each fetch stage ended); `backtest.py --mode fine` counts the old frames
whose index is newer than their quotes and takes `--perp-lag 1` for the honest lower bound. Reproduced on the ledger:
`ref_ts - ts` median +26.1 s (p10 +17.8, p90 +68.2) on 10,278 open rows, and `ref_ts` within 0.5 s of the moment the
perps were fetched. The frame `ts` itself was NOT moved (it is the tick's clock and drives the slow-tick schedule).

Still open (small): silver `ref_ts` frozen at 12-24 18:44Z while `open == 1` through 12-27, and platinum, palladium,
copper and silver `ref` frozen 12-28 21:57-22:58Z with `open == 1` (staleness to 3,483 s). A bot can already guard
with `ctx.perp_ref_age(ticker)`; the ask is a `stale_ref` flag on the perp record (ref_ts older than, say, 300 s
while open) so the tape, the bars and a fit can drop those rows without each script re-deriving it. Check first
whether the venue itself marked those hours halted (`halt_sources`).
