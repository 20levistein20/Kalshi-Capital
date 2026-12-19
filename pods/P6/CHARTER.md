# P6 Precious metals — desk charter (gen 1, opened 2026-12-19)

**PM:** Aurelio Matsumoto-Grant. **Strategies:** `strategies/p6_metals/`. **Files:** `pods/P6/`.

## Mandate
Gold, silver, platinum and palladium: KXGOLDD/W/MON, KXSILVERD/W/MON and event ladders against the KXGOLDPERP/KXSILVERPERP distributions; gold/silver ratio mean reversion on the perps; KXGOLDVSSILVER priced off the ratio.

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
