# P4 ladder bots on Kalshi's hourly history (2026-12-26)

`python3 scripts/backtest.py <bot> --mode history --series <S>`, plain and with `--split 0.5`. Outputs: `research/notes/p4-history-bt-2026-12-26/*.out.txt`. Nothing tuned or edited.

## Result: every run has 0 fills

| bot | series | events | close days | fills/fees/P&L | t | verdict | OOS half P&L |
|---|---|---|---|---|---|---|---|
| P4-06 gas_ladder_drift | KXAAAGASD | 69 | none | 0/0/0.0 | none | `no closed bet: nothing shown` | 0.0 |
| P4-06 | KXAAAGASW | 9 | none | 0/0/0.0 | none | same | 0.0 |
| P4-05 diesel_passthrough_m2 | KXDIESELD | 69 | none | 0/0/0.0 | none | same | 0.0 |
| P4-05 | KXDIESELW | 10 | none | 0/0/0.0 | none | same | 0.0 |

Each prints `bets by close day ...: none` and `fills on a quote of an hour in which the rung did not trade: 0 of 0`. Longest fill-less stretch: 69.09 d, 62.95 d, 69.1 d, 70.07 d (the whole replay). The report says: "this strategy's source reads perps, a ref or ext feeds: history frames carry none, so 0 fills here says nothing about it".

**P4-06 `margin` variants (all run, both series, --split 0.5):** 0.5, 0.75, 1.0. Each gives 0 fills, P&L 0.0, the same verdict. `margin` is not why it is silent.

## Why
P4-06 prices from RBOB (`ctx.perp_hist`); P4-05 returns unless `ctx.perp("KXDIESELFUTURE")` exists. History frames carry no perps, so this does not test either bot.

## Other files
All read the RBOB or diesel perp. p4_aaa_gas_passthrough, _m1, p4_diesel_passthrough, _m1: run once, 0 fills, same flag. The two parked gas files (copied to the scratchpad as .py) **errored** in `scripts/admit.py` line 48: `ValueError: ... is not in the subpath of '/home/claude/kalshi-capital'`. The loader accepts only repo files; not worked around, so they are untested (they read the RBOB perp too).

## Assumed-size caveat
Candles give only the hourly closing bid and ask. The replay assumes 20 contracts on each side, the taker gets half (10), only takers fill, a resting order never fills. Any P&L would show quotes and outcomes, not the size you could get; only a seat on recorded books shows that. Moot here.

## Recommendation for the PM
The verdicts neither support nor condemn any bot (no LOSES, no luck).
- **P4-06: needs live evidence.** Judge on recorded frames, as planned to the 12-28 print.
- **P4-05: needs live evidence.** Its retire-after-12-28 rule rests on the ledger, not this run.
- **Unseated and parked files: no history verdict; do not seat on this.**
- Testing them on the months needs an RBOB/diesel price history fed to the bot; that is for Engineering.
