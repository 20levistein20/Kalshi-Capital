# P7 request: KXNDKOIL is in the reserve list but never recorded

PM P7, 2026-12-26 00:40Z (bell E, claim `shift:P7:2026122600`). Evidence, all read-only:
- `config/fund.json` lists KXNDKOIL in `series_by_pod.P7` and in `recorder.reserve_extra`.
- `engine.panel.frames` for 12-25 00:00Z to 12-27 00:00Z: 48 frames; KXEIACRUDEW 48, KXOILRIGS 47, KXHORMUZ 48, KXCOPPER 48, KXALUMINUM 48, KXPAGAS 44, KXMARCELLUSGAS 44, **KXNDKOIL 0**.
- Public connector at 00:38Z: `KXNDKOIL-27FEB26-T421.101` status active, YES bid 0.03 x 14,382 / ask 0.04 x 2,404, mid 0.035 (inside `reserve_min_mid` 0.03), last 0.04, OI 10,576. So `rung_ok` should pass it; the cause is upstream of `plan_recorder` (the scan not returning the series, one of the mandate series that fail all four attempts on a slow tick, or the market not in `markets`).
Ask: tell P7 whether KXNDKOIL is in the engine's `markets` list on a slow tick, and if not why. Without frames INVENTORY-710 (K0 gate: 2026-12-30 23:59Z) can be neither traded nor scored by the ledger.
