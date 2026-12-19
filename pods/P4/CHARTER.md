# P4 Retail fuel — desk charter (gen 1, opened 2026-12-19)

**PM:** Marisol Vance-Iheanacho. **Strategies:** `strategies/p4_fuel/`. **Files:** `pods/P4/`.

## Mandate
AAA retail gasoline and diesel markets (KXAAAGASD/W/M, MAXM/MINM, yearly MAX/MIN, state series, KXDIESELD/W/MON) — the fund's most liquid books — priced from the wholesale RBOB and diesel perps with the measured pass-through lag; settlement on AAA's published national averages.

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
