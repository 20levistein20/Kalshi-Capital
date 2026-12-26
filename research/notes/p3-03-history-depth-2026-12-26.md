# P3-03 (p3_natgas_shoulder_sell_m1) on Kalshi's history: does the sign depend on the assumed size? (Quant P3, 2026-12-26 22:40Z)

Command: `python3 scripts/backtest.py strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py --mode history --series KXNATGASD --days 45 --hist-depth D`
(default params, hourly closing quotes 2026-11-05 to 12-19, 22 events, 1,297 rungs; taker fills only; the displayed size is ASSUMED = D).

| D (contracts shown per side) | fills | close days (won-lost) | net $ | mean $/day | t | worst day |
|---|---|---|---|---|---|---|
| 3 | 16 | 14 (13-1) | +1.67 | +0.12 | 1.64 | -0.80 |
| 5 | 16 | 14 (13-1) | +3.45 | +0.25 | 1.69 | -1.59 |
| 10 | 16 | 14 (13-1) | +8.77 | +0.63 | 1.72 | -3.97 |
| 20 (default) | 16 | 14 (13-1) | +17.65 | +1.26 | 1.73 | -7.93 |
| 40 | 16 | 14 (13-1) | +35.39 | +2.53 | 1.74 | -15.85 |

Tool verdict at every D: "positive on only 14 independent close days: not evidence yet (20+ wanted)". 0 of 16 fills on an untraded-hour quote.

Reading (what this does and does not say):
- The same 16 fills, the same 13 wins and the one loss at every size: the sign, win count and t (1.64-1.74) do not depend on the assumed depth. P&L scales with D, so dollars are a size claim and nothing else. The size assumption is therefore not what could break this result.
- It does not add days. 14 close days is the same sample the 12-26 `cell.py` note already used (one losing event); it is not a second test of the cell, and 20 days wanted is not reached. The loss day costs 7.93 against a mean win of about 1.7 at D = 20: break-even loss rate about 18%, observed 1 of 14 (7%), 95% upper bound on the loss rate with 1 loss in 14 about 30%, so the data cannot yet exclude a loss rate above break-even.
- The Wrong-if "fills average under 5 contracts a rung" is the thing history cannot check; only recorded near-close books can (first close with them is 12-28).
- Variants tried: 5 depths of one file, no parameter changes. Looks added: 5 (same cell).

Not changed: P3-03, its file, clock or allocation.
