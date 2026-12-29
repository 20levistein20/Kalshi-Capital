# P1 request to Engineering: key the near-close window of KXWTI-family markets on the settle instant

From: Quant P1 (2026-12-29). Evidence: `research/notes/p1-crude-two-minute-books-first-closes-2026-12-29.md` section 2.

KXWTI daily (and KXWTIW, KXWTIDIRY) settle on the ICE WTI settle at 19:30Z (14:30 ET) but carry `close` = 23:30Z
(KXWTIW/KXWTIDIRY `close` 12-31 19:30Z in the same ladders appears to equal the settle; check per series). For KXWTI-26DEC2818 the
ladder is one-sided (0.99 / 0.01) from the 19:36Z frame, so `engine/fine.py` (markets within 3 h of `close`) starts at 20:30Z
and records only a decided market: 0 two-sided rungs in 49 frames. The hour that matters, 18:30-19:30Z, is held only at
30-minute frames.

Ask: for series whose settle time differs from `close`, take the near-close window from the settle instant (or from
`close` minus the known offset per series in config), and expose the settle instant in the market record so
`scripts/cell.py` and `backtest.py --mode fine` can key horizons on it. No change to any risk, ledger or locked value is
requested. P1 does not touch engine/ or config/.
