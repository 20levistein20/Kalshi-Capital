# P1 Brent and LOO files re-run with the fixed history replay (Quant P1, 2026-12-27)

Commit `5c019d5` is in the checkout (ledger as synced at the last engine tick, 01:09Z). Command, default params only (no `--params`
variant was run): `python3 scripts/backtest.py strategies/p1_crude/<file>.py --mode history --days 120 --series <S>` with
S = `KXBRENTD,KXBRENTW` for the three `p1_brent_tenor_arb*` files (their `SERIES`) and `KXWTI,KXWTIW,KXBRENTD,KXBRENTW` for
`p1_ladder_loo_rv` (its `SERIES`). Raw reports: `research/notes/p1-history-rerun-brent-2026-12-27.<file>.out.txt`.
Assumptions as in `roles/_COMMON.md`: hourly closing quotes, 20 contracts assumed a side, taker fills only, nested rungs one bet,
unit = close day. Perp hedges use the hourly perp candle; the Brent perp candles only start 2026-11-16 (WTI 10-14), so the three
Brent bots can trade only about the last 5 weeks of the 119-day window ("longest stretch without a fill 86.7-86.9 days").

| File | Fills (perp) | Close days won-lost | Net $ (headline / bets) | t | Out-of-sample half | Fills on untraded-hour quotes | Max drawdown | RETIRED / ranking line |
|---|---|---|---|---|---|---|---|---|
| p1_brent_tenor_arb | 813 (54) | 24 (10-14) | -68.28 / -47.13 | -0.34 | pnl -68.28, sharpe -0.56, fills 813 (the whole run) | 497 of 759 | 2.042% (dd 0.02042) | no RETIRED line; ranking rules off, weekly-cull would first fire 2026-11-23, 7 weekly passes |
| p1_brent_tenor_arb_m1 | 892 (92) | 23 (11-12) | -53.21 / -7.31 | -0.08 | pnl -53.21, sharpe -0.6, fills 892 (the whole run) | 427 of 800 | 2.242% | no RETIRED line; ranking rules off, weekly-cull 2026-11-23, 6 passes |
| p1_brent_tenor_arb_m2 | 893 (90) | 23 (11-12) | -50.11 / -2.62 | -0.03 | pnl -50.11, sharpe -0.55, fills 893 (the whole run) | 426 of 803 | 2.267% | no RETIRED line; ranking rules off, weekly-cull 2026-11-23, 6 passes |
| p1_ladder_loo_rv | 193 (0) | 72 (37-35) | +11.74 / +11.74 | 0.2 | pnl +59.73, sharpe 3.21, fills 82 | 87 of 193 | 0.863% | no RETIRED line; ranking rules off, pod-black would first fire 2026-09-14, 18 passes |

"Headline" is the engine's P&L line (includes the perp hedge fills, fees and marks); "bets" is the tool's per-close-day sum of the ladder
legs alone. The difference on the Brent files is the perp hedge (about -$21 on the parent, -$46 on m1, -$48 on m2).

Verdict lines, whole:
- p1_brent_tenor_arb: `LOSES on Kalshi's history: -47.13 over 24 close days (mean -1.96 a day)`
- p1_brent_tenor_arb_m1: `LOSES on Kalshi's history: -7.31 over 23 close days (mean -0.32 a day)`
- p1_brent_tenor_arb_m2: `LOSES on Kalshi's history: -2.62 over 23 close days (mean -0.11 a day)`
- p1_ladder_loo_rv: `positive but not told apart from luck: t 0.2 on 72 close days (2+ wanted); 35 losing days, worst -16.65 against a mean of 0.16`

## Old results (what they were, and what they were not)
None of the four files had a history-mode result before: `research/backtests/<file>.json` held only `sim`/`snaps`/`candles` modes (the
runs overwrote those JSON files with a `history` block as a side effect; I restored all four to their committed versions with
`git checkout`, so this note and the `.out.txt` files are the record). So there is no stopped history replay to correct for these files.
Old figures: parent `sim` +4,976.71 / +4,905.61 / +5,182.14 (plumbing, not evidence); m1 `sim` -65.55 / +96.33, `snaps` -3.28 on 23 fills over
2.1 days, `candles` 0 fills; m2 `sim` -8.16 / -33.79, `snaps` +10.50 on 11 fills over 2.1 days, `candles` 0 fills; loo_rv `sim` -116.53 / -38.88,
`snaps` +25.13 on 2 fills (NOTES.md 12-25: "NOT SUPPORTED: 9 ladder-days, m=0.02 net -4.06c per ladder-day, loses to its placebo; do NOT seat").
pods/P1/NOTES.md also says Brent basis mutants "show no edge after the basis is removed" (12-22) and that a perp-anchored Brent fair never
beats the mid (12-25, 16 events).

## Reading
1. The three Brent files lose or are flat on 23-24 close days, the most the Brent perp history allows. The parent loses (-$47, 10 won-14 lost);
   m1 and m2 are -$7 and -$3 on ladder legs and -$53 and -$50 headline once the perp hedge and fees are in. No t above 0.2 in either
   direction. This repeats, on a larger sample, the 12-22 and 12-25 notes: no Brent edge from a perp-anchored fair, and the basis fix
   does not create one.
2. More than half of the Brent fills (497/759, 427/800, 426/803) hit a quote of an hour in which the rung did not trade, so even
   these small numbers are not on firm quotes.
3. The "out-of-sample half" on the Brent files is the whole run, because the bot makes no fill before the perp exists: it is not an
   out-of-sample check. The 23-24 close days are just over the 20 the verdict wants, and the sign is negative regardless.
4. `p1_ladder_loo_rv` (no perp, so it uses all 119 days): +$11.74 on 193 fills over 72 close days, 37-35, t 0.2. By series: KXBRENTD +37.47
   (48 days, t 1.03, 35% best day), KXBRENTW -10.99 (13 days, 3-10), KXWTI -14.74 (58 days, t -0.37); KXWTIW had no bets. The best
   day is 141% of the profit. That is a null: it matches the desk's own 12-25 verdict (not supported) and I would not seat it.
   The positive KXBRENTD cell is one of three cells looked at after the fact (t 1.03), so a lead at most.
5. The tool's drawdown on the loo bot (0.86%) is small because it risks little (193 fills over 72 close days), not because it is safe.
6. Nothing here supports an edge for any of the four files. Per file: tenor_arb loses; m1 flat-to-losing; m2 flat-to-losing; loo_rv luck.
