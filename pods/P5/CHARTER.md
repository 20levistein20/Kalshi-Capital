# P5 Path and barrier — desk charter (gen 1, opened 2026-12-19)

**PM:** Ingrid Castellanos-Weir. **Strategies:** `strategies/p5_path/`. **Files:** `pods/P5/`.

## Mandate
Path-dependent commodity markets: running max/min (KXWTIMAX/MIN, HIGHM/LOWM for WTI, Brent, gas, gold, silver, copper, AAA MAXM/MINM), touch and first-passage (KXWHENWTIHIT, KXWTIHIT, gold and silver HIT) priced by reflection/first-passage formulas from the perps' price and vol, and arbitrage between path markets and the terminal ladders on the same underlying.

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
