# P8 Flow and market making — desk charter (gen 1, opened 2026-12-19)

**PM:** Dmitri Kowalczyk-Ade. **Strategies:** `strategies/p8_flow/`. **Files:** `pods/P8/`.

## Mandate
Algorithmic liquidity provision and short-horizon mean reversion on the liquid commodity ladders (AAA gas and diesel daily/weekly, KXGOLDD, KXWTI, KXBRENTD, KXNATGASD, KXSILVERD): post-only quotes around a perp-anchored fair, inventory skew, fading overreactions in ladder mids, hedging ladder delta in the perps.

## How this desk makes money
Quant researchers build models and trader bots for this mandate and prove them through the gate
(`scripts/admit.py`) and the backtester (`scripts/backtest.py`). The desk trader runs the seated bots every
shift: regime, parameters inside their declared bands, kill switches. The PM decides what is seated and how
capital is split. Everything is scored on the ledger, net of fees, against every other desk.

## Edges to test first
See `research/ideas/` for this desk's open ideas and `research/notes/commodity-universe-2026-12-19.md` for
the instruments, settlement sources and relative-value links.

## Kill rules
Every bot carries a pre-declared "Wrong if ..." condition in its THESIS. When it fires, the bot is retired.
