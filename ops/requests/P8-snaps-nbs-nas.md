# P8 request for Engineering: snaps-mode backtests cannot fill NO-side taker orders

Recorded snapshots drop `nbs` and `nas`, but the live adapter sets them (`engine/adapters/kalshi.py` line 122: `nbs = yas`, `nas = ybs`).
In `scripts/backtest.py` snaps mode a NO-side taker buy therefore never fills: in the P8 probe `p8_ladder_basis_shift_probe` 4 of 10
entry orders were NO buys and none filled (6 fills, P&L -7.41); patched in scratch with `nbs = yas`, `nas = ybs` the same bot gets
21 fills, P&L -8.98. Likely distorts every desk's snaps-mode result for NO-side takers. Ask: derive `nbs`/`nas` from `yas`/`ybs` when
loading snaps, with a test. Found by a Quant P8 subagent, scratch run only, nothing in engine/ was changed. Role: Quant P8.
