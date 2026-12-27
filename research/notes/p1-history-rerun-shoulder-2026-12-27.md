# P1 history re-run on the fixed replay: Brent shoulder, month-end wings, EIA year-end tail (2026-12-27)

Desk P1 quant. Measurement only: no strategy file, `data/`, engine, fund, config, scripts or tests were edited, no Kalshi
account tool was called. Replay fixed in commit 5c019d5 (ranking rules off). Command, default params:
`python3 scripts/backtest.py <file> --mode history --days 120 --series <series>`. Raw outputs sit beside this note as
`p1-history-rerun-shoulder-2026-12-27.*.out.txt`. Assumptions as in `perps-in-history-full-window-2026-12-27.md`: hourly
closing quotes, 20 contracts assumed a side, taker fills only, nested rungs one bet, unit = close day.

## Table

| File (series) | Fills | Close days won-lost | Net $ | t | Out-of-sample half | Fills on untraded-hour quotes | Max drawdown | RETIRED / ranking-rules line | Tool verdict (whole) | Before |
|---|---|---|---|---|---|---|---|---|---|---|
| p1_brent_last_hour_shoulder (KXBRENTD) | 19 | 19 (17-2) | +11.80 | 0.87 | pnl +6.08, sharpe 1.52, 10 fills | 0 of 19 | 0.00089 (0.09%) | no RETIRED line; "ranking rules off in this replay ... neither would ever have fired" | `positive on only 19 independent close days: not evidence yet (20+ wanted)` | +18.03, 17 days (16-1), t 1.74, OOS -0.98 |
| p1_month_end_wings (KXWTIDIRY, KXBRENTMON) | none (0 steps) | none | none | none | none | 0 of 0 | none | no RETIRED line; none printed | `no closed bet: nothing shown` | sim only, 0 fills, status retired |
| p1_eia_yearend_tail (KXEIACRUDEW) | none (0 steps) | none | none | none | none | 0 of 0 | none | no RETIRED line; none printed | `no closed bet: nothing shown` | snaps: 1 fill, -108.24 |

The tool's own history header for the shoulder: `Kalshi history 2026-08-22 00:00Z to 2026-12-19 04:00Z: 2759 hourly frames, 1351 rungs on 64 events (series KXBRENTD)`.
For the other two: `0 hourly frames, 0 rungs on 0 events`. The wings file also printed `this strategy's source reads perps, a ref or ext feeds: ... 0 fills here says nothing about it`.

## Param variants (3 of 3 allowed, shoulder only; the same three as the 12-26 note, for comparison)

| Params | Fills | Close days won-lost | Net $ | t | OOS half | Untraded-hour fills | Verdict (whole) |
|---|---|---|---|---|---|---|---|
| `{"shrink": 0.5}` | 32 | 31 (29-2) | +26.00 | 1.9 | +12.81, 16 fills | 0 of 32 | `positive but not told apart from luck: t 1.9 on 31 close days (2+ wanted); 2 losing days, worst -8.59 against a mean of 0.84` |
| `{"h_hi": 1.0}` | 19 | 19 (17-2) | +11.80 | 0.87 | +6.08 | 0 of 19 | identical to default (the knob changes nothing on these frames) |
| `{"max_spread": 0.03}` | 17 | 17 (15-2) | +8.22 | 0.61 | +2.50, 8 fills | 0 of 17 | `positive on only 17 independent close days: not evidence yet (20+ wanted)` |

Max drawdown 0.00089 in all four runs. These are three looks at one sample, so the `shrink 0.5` row is a selection, not a finding.

## Cell check (Brent shoulder)

`python3 scripts/cell.py --series KXBRENTD --band 10-25 --side no --placebo KXWTI --tried 6` (saved as `...cell.md`, `...cell.out.txt`):

**Verdict (pool by close day): holds on candle quotes: +7.98c a contract, t 2.01, 2 losing of 34 close days, worst -85.9c, halves +8.24c / +7.73c. A lead to confirm on recorded books, not a seat on its own.**

Mirror (YES 75-90c): +5.31c, t 0.94, 24 days. WTI placebo: +1.55c, t 0.26. Other horizons: 2 h +8.22c (t 2.44), 3 h +3.70c (t 0.96), 6 h -3.31c. Recorded books: 0 events (no recorded-day sample yet).
Sibling P3 natgas shoulder, from the saved cell run (`last-hour-shoulder-2026-12-26.natgas.cell.md`, read only; I did not re-run it): +12.39c, t 12.22, 1 losing of 35 close days, worst -19.8c, mirror +1.58c (t 0.30), tried 12. The fund note's figure for the natgas bot replay is 41 close days, 39 won, t 3.98.

## Reading

1. **The lead did not strengthen; it got smaller.** Same bot, same defaults: +18.03 on 17 days (t 1.74) became +11.80 on 19 days (t 0.87). The fix is not the cause: the tool says the ranking rules "would never have fired", and the 17 earlier days are unchanged. The old run began at 09-15; the 120-day window starts 08-22 and adds two close days, 09-01 (+1.60) and 09-08 (-7.83). One loss of -8.59 and one of -7.83 cost $16.42 against $28.22 of small wins.
2. **Still under the 20 close days the verdict wants, and not told apart from luck** (t 0.87). Out-of-sample half is now +6.08 (it was -0.98), but 10 fills on a half is little. 0 of 19 fills hit an untraded-hour quote, so the quotes were real prints of the hour; size is the 20-lot assumption.
3. **No variant rescues it.** `h_hi` changes nothing, `max_spread` 0.03 is worse (t 0.61), `shrink` 0.5 reaches t 1.9 on 31 days by taking more fills, a hand-picked best of three. It would have to be pre-registered and tested on days it has not seen.
4. **Brent is a one-sided-ish, thinner version of the natgas result.** Natgas: t 12, 1 loss in 35, worst -19.8c, no payout on the mirror side. Brent: t 2.01, 2 losses in 34 at -85.9c each, and the mirror cell also pays (+5.31c), which fits a ladder-width error as much as a longshot premium (the 12-26 leave-one-out validator found -4.17c per contract against the ladder's own fit). The cell weakens at 3 h and flips at 6 h, as natgas did.
5. **Do not call it an edge.** The cell verdict is "a lead to confirm on recorded books", the replay verdict is "not evidence yet". It trades a 6% longshot for about 8c per contract, and a single losing day costs about 8 wins. The live record starts only when near-close frames accumulate (0 recorded days today).
6. **Wings and EIA tail cannot be tested here.** The history holds only KXWTI, KXWTIW, KXBRENTD and KXBRENTW; there is no month-end ladder (KXWTIDIRY, KXBRENTMON) and no KXEIACRUDEW, so zero frames and zero fills. This is no result about the bots, not a null. Their old numbers (sim 0 fills; snaps 1 fill, -108.24) are unchanged and rest on days, not months. The EIA tail is a one-event-a-year probe by its own THESIS (n_eff 1 to 2) and can only be read from the live ledger after the 12-30 and 01-06 prints.

## Housekeeping

`backtest.py` rewrites `research/backtests/<file>.json` on every run. I restored the three P1 files I ran to their committed versions (`git checkout`) so this note stands as the only record of the re-run; the four other modified `p1_brent_tenor_arb*` / `p1_ladder_loo_rv` JSON files belong to another session's runs and I left them alone.
