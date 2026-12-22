# ENG request: expose 'high' and 'low' on `ctx.perp_hist(..., res="hourly")` (from P5 quant, 2026-12-22)

`PerpHistory.series(res="hourly")` (`engine/perptape.py`) returns `(row[0], row[4])` only, the candle CLOSE. The cache
`data/cache/perp_candles.json` holds `[ts, o, h, l, c, vol]` per hourly candle, so the engine already has the hourly high
and low and the SDK hides them. A barrier ("running max / min") strategy needs the extreme, not the close. P5-03's mutant M3
seeds its per-day extremes memory from the hourly closes (`strategies/p5_path/p5_reflect_extremum_m3.py`) and therefore sees
a window high / low that is understated by the intra-hour excursion.

Measured read-only on the cache (perp price / contract size, UTC days from 2026-12-09 to the last candle; per-day max high
against per-day max close, and the mirror for lows; 6 perps with a known contract size, silver and the rest not computed):

| perp | days | median gap day-high vs highest close | median gap day-low vs lowest close | largest day gap high / low | window max high vs max close | window min low vs min close |
|---|---|---|---|---|---|---|
| Brent | 10 | 0.178% | 0.331% | 1.07% / 0.48% | 90.640 vs 90.510 | 81.980 vs 82.240 |
| gold | 14 | 0.153% | 0.154% | 0.49% / 0.75% | 3855.8 vs 3851.5 | 3605.1 vs 3619.1 |
| WTI | 10 | 0.328% | 0.454% | 1.15% / 1.67% | 82.770 vs 82.620 | 75.160 vs 75.390 |
| HH gas | 10 | 0.555% | 0.396% | 9.08% / 0.89% | 4.000 vs 3.798 | 3.131 vs 3.131 |

Example: the Brent perp's 2026-12-10 15:00 UTC candle is `o 89.68, h 90.17, l 89.68, c 90.01` (divided by contract size): the
close read 90.01 and the high 90.17. The barrier markets settle on one-minute closes, which lie between the hourly close and
the hourly high, so the closes are a strict subset (a lower bound on the touch) and the highs an upper bound; a model that can
see both can say "touched for sure / possibly touched / not touched" instead of guessing from one of them.

Request: in `PerpHistory.series`, for `res="hourly"` accept `field` in `{"mid" (default, the close), "high", "low", "open"}` and return
`(row[0], row[2])` for `"high"`, `(row[0], row[3])` for `"low"`, `(row[0], row[1])` for `"open"`; `ctx.perp_hist(..., und=True)` already
divides by the contract size. Keep the stitching of the engine's own 30-minute bars after the last candle (for those, high/low
can be the max/min of the bar's mid and ref, or be omitted). Test: with a candle `[t, 1, 3, 0.5, 2, 10]`, `series(..., "high",
"hourly")` returns `[(t, 3)]` and `"low"` returns `[(t, 0.5)]`; the default call is unchanged (`[(t, 2)]`). A replay frame must
still show only candles with `ts + 3600 <= frame ts` (no look-ahead; the backtest harness cuts them so).
