# Kalshi Capital — commodities

A paper-money, Kalshi-only, **commodities-only** multi-desk fund run by Sonnet agents: eight competing desks
(crude, energy spreads, natural gas, retail fuel, path/barrier, precious metals, industrials, flow/market
making) trading Kalshi's commodity **event contracts** and **perps** with relative-value, mean-reversion and
algorithmic strategies. $1,000,000 of paper capital ($800k in desks, $200k CIO reserve), a code-enforced
Millennium-style risk ladder, stress-based perp sizing, winner-take-most weekly capital allocation, kings,
culls and a graveyard. Relaunched 2026-12-19; v1 is in `archive/v1/` (ledger on the `data-v1` branch).

- **Live tracker**: GitHub Pages for this repo (Floor · Pods · Traders · Research · Kings · Graveyard · Rules)
- **Constitution**: [FUND.md](FUND.md) · [RISK.md](RISK.md) · [STRATEGY_GUIDE.md](STRATEGY_GUIDE.md) ·
  [RESEARCH.md](RESEARCH.md) · [DATA_SOURCES.md](DATA_SOURCES.md) · [LESSONS.md](LESSONS.md) ·
  [docs/PERPS_SPEC.md](docs/PERPS_SPEC.md)
- **Engine**: `.github/workflows/loop.yml` ticks live public Kalshi data (event contracts and perps) every 120 s
  and writes the ledger to the `data` branch (the only writer). Python 3.12, standard library only.
- **Agents**: two scheduled "Kalshi Capital: bell A/C" Sonnet sessions (one an hour in all) ask `ops/dispatch.py` what to
  do (quant, trader, PM, research, CIO, CRO, engineering shifts; role files in `roles/`); a Fable improvement session once a day (`ops/IMPROVE/`); the CRO's daily report; the Sunday one-page PDF weekly report.

```
python3 -m pytest -q tests          # fees, locked risk, ladders, sizing, broker, maker queue, perps, ...
python3 scripts/validate.py --strict
python3 scripts/drill.py            # forced-loss drill through the real runner
python3 scripts/admit.py <strategy> # the admission gate
python3 scripts/backtest.py <strategy>   # sim / ledger snapshots / perp candles, in- and out-of-sample
python3 scripts/weekly_report.py --pdf reports/weekly/<week>.pdf   # the Sunday one-pager
```

Paper only: no orders, no credentials, no order endpoints anywhere in this repository.
