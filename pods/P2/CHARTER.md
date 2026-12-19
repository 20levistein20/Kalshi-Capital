# P2 Energy spreads — desk charter (gen 1, opened 2026-12-19)

**PM:** Sabine Okafor-Lindqvist. **Strategies:** `strategies/p2_spreads/`. **Files:** `pods/P2/`.

## Mandate
Relative value and mean reversion on the energy perps: Brent-WTI spread, RBOB and diesel cracks against crude (x42 per barrel), the 3-2-1 crack, natural gas against crude on energy-equivalent ratio; cointegration, OU half-lives, z-score entry/exit with stops; KXWTIVSBRENT priced off the spread.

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
