# Kalshi Capital

A paper-money, Kalshi-only multi-manager fund run by Opus 5.5 agents: 8 pods × 6 trader bots, $1,000,000 of
paper capital ($800k in pods, $200k CIO reserve), a code-enforced Millennium-style risk ladder, weekly
capital allocation from losers to winners, kings, culls and a graveyard.

- **Live tracker**: GitHub Pages for this repo (Floor · Pods · Traders · Research · Kings · Graveyard · Rules)
- **Constitution**: [FUND.md](FUND.md) · [RISK.md](RISK.md) · [STRATEGY_GUIDE.md](STRATEGY_GUIDE.md) ·
  [RESEARCH.md](RESEARCH.md) · [DATA_SOURCES.md](DATA_SOURCES.md) · [LESSONS.md](LESSONS.md)
- **Engine**: `.github/workflows/loop.yml` ticks live public Kalshi data every 120 s around the clock and writes
  the ledger to the `data` branch (the only writer). Python 3.12, standard library only.
- **Agents**: scheduled "Kalshi Capital: bell A/B/C" sessions ask `ops/dispatch.py` what to do; role files in `roles/`.

```
python3 -m pytest -q tests          # 70 tests: fees, locked risk, ladders, sizing, broker, maker queue, ...
python3 scripts/validate.py --strict
python3 scripts/drill.py            # forced-loss drill through the real runner
python3 scripts/simulate.py --days 7  # a synthetic fund week (sim P&L means nothing)
python3 scripts/admit.py <strategy> # the admission gate
```

Paper only: no orders, no credentials, no order endpoints anywhere in this repository.
