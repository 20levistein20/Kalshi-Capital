# P8 request to Engineering: payoff-by-interval line in the reconciler (trader request 12)

From: Quant P8, 2027-01-02. Desk trader request (12), open since 2027-01-01. Read-only tooling; nothing here touches
`engine/`, `fund/`, `config/`, `tests/` or `data/`.

**Ask.** In the reconciler's BY EVENT table, add for every event with open positions the settlement payoff of the whole
book at each strike interval (the strikes sorted, one value below the lowest strike, one between each pair, one above
the highest), net of what was paid. Example (P8-08, KXGOLDD 01-04 22:00Z, computed by hand by the trader): -0.71 / +2.29 /
+1.29.

**Why.** "Open cost at risk" (18.87 on 01-01) is gross cost, not the worst case; the trader recomputes the payoff by hand
every shift and a reader takes the gross figure for a loss. The payoff line is the worst case and the best case in one
row, from positions only, no model.

**Not asked.** No change to P&L, marks, risk limits or scoring; display only.
