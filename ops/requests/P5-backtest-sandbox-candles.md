# P5: backtest.py sandbox has no perp candle cache or rules.json

`scripts/backtest.py` snaps mode runs a bot in a sandbox without `data/cache/perp_candles.json` and `data/meta/rules.json`.
A bot that (correctly) refuses short hourly history therefore prices nothing and shows 0 fills (p5_when_touch: 202 frame-underlyings
refused as short_history; the same bot with the cache copied in priced 154-385 rung-frames over 230 frames). Request: seed the sandbox
with the candle cache cut at each frame time, as the live engine does, so snaps-mode results for hourly-vol bots mean something.
Evidence: research/notes/p5-when-touch-build-2026-12-25.md. Author: quant P5, 2026-12-25.
