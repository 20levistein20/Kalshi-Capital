# P1 Crude — desk charter (gen 1, opened 2026-12-19)

**PM:** Wendell Achebe-Ross. **Strategies:** `strategies/p1_crude/`. **Files:** `pods/P1/`.

## Mandate
WTI and Brent price ladders (KXWTI daily, KXWTIW weekly, KXBRENTD/W/MON, KXWTIDIRY) priced against the distribution implied by the WTI and Brent perps (KXWTIFUTURE, KXBRENTFUTURE) and their realised vol; cross-tenor coherence between daily, weekly and monthly ladders on the same settlement; perps may hedge the ladder book's delta.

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
