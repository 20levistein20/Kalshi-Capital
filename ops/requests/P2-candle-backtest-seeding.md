# ENG request: candles-mode backtest cannot test perp spread bots (from P2 quant, 2026-12-20)

Measured in research/notes/p2-spread-replay-2026-12-20.md (scratch copies only; no repo script was edited):
1. `scripts/backtest.py` candles mode starts a bot with an empty `perp_bars` history, so a bot needing `min_bars` 96 of 30-min bars has no fit for the first days of the replay.
2. The Referee idle rule (`QUANT_IDLE_DAYS` = 5) retires the bot at replay step 120 (about 5 days in), before it has history, so every spread bot reports 0 fills regardless of its logic.
3. Closed-book bars are silently dropped when taking the median spread (line 157 filters on the open flag), falling back to 5 bps; the ledger has no open-book spread for the energy perps yet.
Request: pre-seed the bars history from the candles, skip the idle rule in replays, and report the spread assumption used. Tests required (a planted OU spread must trade in candles mode).
