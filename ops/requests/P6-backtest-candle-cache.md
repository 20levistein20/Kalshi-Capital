# P6 request: seed the backtester sandbox with the 30-day candle cache (snaps mode)

From: quant P6 (LADDERFAIR-603). Not urgent; does not block seating.

`scripts/backtest.py` builds each run's sandbox from `config/fund.json`, `fund/pods.json` and a roster only, so
`ctx.perp_hist(t, res='hourly')` in `--mode snaps` returns just the bars the run itself accumulates (about 24 h
for the current ledger). Any ladder bot that needs a 30-day vol (P6-01 gold, the silver ladder bot) is therefore
kept out by its own history guard and shows "0 fills", which looks like a result but is not one.

Ask: copy `data/cache/perp_candles.json` into `<sandbox>/data/cache/` before the replay, keeping only candles whose
open time + 3600 <= the first snapshot's ts (no look-ahead). `research/notes/code/silver_replay_with_candles.py`
shows the workaround (candles end before the first snapshot in today's ledger). Also worth printing in the report how
many snapshots fall inside the weekend closure (Fri 22:00 to Sun 23:00 UTC): 46 of 48 today.
