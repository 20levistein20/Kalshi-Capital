# ENG request: candles-mode backtest cannot test a basis bot; one open flag is set while the quote is frozen (from P3 quant, 2026-12-22)

Measured read-only (scripts/backtest.py, data/meta/perp_bars.json; no repo script edited). Related, not duplicate:
`ops/requests/P3-perp-bars-open-flag.md` (expose the open flag), `ops/requests/P2-candle-backtest-seeding.md` (empty bar history, idle retire).

1. `scripts/backtest.py` `candle_snaps` quotes every perp with `ref = mark = last = close` and bid/ask = close +- half the median
   spread, so for Henry Hub the basis `(mid - ref) / ref` is 0.0000 bp on all 488 candle steps that carry an HH candle (min and max printed
   by `candle_snaps`), and the engine's funding (mid-over-ref premium) is therefore 0 as well. A basis bot (P3-02 and its m1) reports
   "0 fills" in candles mode whatever its logic: the mode proves nothing for it, in either direction.
   Ask: either carry a real index series into the candle quotes (if Kalshi's candlestick endpoint has the underlying index, store it beside the
   close in `cache/perp_candles.json`), or make the backtest print "basis not testable in candles mode" for any bot that reads
   `field='basis'` or `q.ref` (grep the source) instead of a silent 0-fill row. Test: a planted constant 30 bp premium in the candle ref must
   give a nonzero funding charge to a held position.
2. In `data/meta/perp_bars.json` the Henry Hub bars for 12-21 21:30Z, 22:00Z and 22:30Z carry `open = 1` with a quote identical to the previous
   bar's (same mid, ref and spread), while the Brent perp shows `open = 0` for the same slots (daily break). The Henry Hub open flag was therefore
   set during a stretch in which neither the quote nor its reference moved. m1 drops such rows by identity (frozen quote), so it is not blocked,
   but any bot that trusts the flag alone keeps 3 stale bars. Ask: when exposing the flag (existing request), also set it to 0, or add a `stale`
   field, for bars whose quote did not change across the slot. Test: replay those three bars and expect `open = 0` or `stale = 1`.
