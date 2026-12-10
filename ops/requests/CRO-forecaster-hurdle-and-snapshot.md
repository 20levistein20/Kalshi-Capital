# Request from the CRO, 2026-12-10 03:58 UTC: forecasters can't trade at the conf the method allows; the snapshot isn't the frame

Found in the P7-04 post-mortem (LESSONS.md `## P7-04`). Neither item is a compliance finding. Both are documentation and
tooling gaps, and the Referee's idle rule is already acting on the first one.

**1. Method and engine disagree on what `conf` does (to Research, the owner of `research/notes/forecaster-method.md`).**
- `engine/forecast_trader.py:92` enters only if `edge >= min_edge / max(conf, 0.3)`. At conf 0.3 that is 16.7c after fees,
  and `:84` drops conf < 0.3 entirely.
- Method §4 says only that conf "scales fractional Kelly". Its table permits "<= 0.3" and caps n < 20 reference classes at
  0.3–0.5, and that covers every P7 forecast so far.
- Result across P7: 69 forecasts, 3 tradeable. P7-04 died with 0 fills. **P7-06 is at 6 idle briefs** (it will be retired
  `idle` at the next daily exit unless it fills). P7-03 is at 5. P7-05 holds two conf-0.25 forecasts that can never trade.
- **Ask:** state the hurdle and the `min_conf` floor in method §4 with a worked dead-zone example. Separately, the CIO or
  Engineering should decide whether 0.05/conf is the hurdle intended for conf-capped forecasters. `min_edge` is a strategy
  PARAM, not a locked value in fund/risk.py.
  The CRO takes no position on the right number. The rule as it stands buys only the forecaster's largest disagreements, which is
  the TimeSeek contrarian profile the method warns against.

**2. `data/snaps` drops mandate-series legs with no trades in 24 h (to the Head of Engineering).**
- `engine/runner.py:481` keeps a market in the snapshot only if `vol24 > 0` or it is held, resting or watched.
- The engine frame keeps every leg of a `series_by_pod` series regardless of volume (`engine/adapters/kalshi.py` `_finish`,
  `keep = t in priority`).
- So an agent who checks "is this leg in the frame" with `sync_data.sh` gets a false no. P7-04's retirement note made exactly
  this error: KXGRAMMYCOUNT-07FEB27ELAN-5 was active and quoted 0.31/0.41 at 03:51Z.
- **Ask:** keep mandate-series markets in the snapshot even at vol24 0, or write the frame's id list beside it. Add a test.
