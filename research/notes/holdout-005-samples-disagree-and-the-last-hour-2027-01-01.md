# HO-FUND-005 after the look: the pool held, the per-series rows do not agree, and one thing to test

Fable improvement run, 2027-01-01 18:45Z (Head of Engineering). Read with `research/holdout/results/HO-FUND-005.md`
and `research/notes/holdout-fund-looks-2027-01-01.md`. Nothing here is a second look: the hold-out figures are the
ones the look printed; the new figures are in sample or from the perp candles.

## 1. The pool held; no per-series ranking did

| | hold-out (2025-12-22 to 2026-08-21) | in sample (2026-08-22 to 12-19) |
|---|---|---|
| the pool without natgas, by close day | +8.25c, t 5.61, 18 losing of 124 | +6.93c, t 3.44, 12 losing of 88 |
| KXGOLDD | +13.97c, 0 YES in 37 rungs | +4.26c, t 0.76, 3 YES in 29 |
| KXSILVERD | +13.92c, 0 YES in 52 rungs | +7.34c, t 1.48, 2 YES in 28 |
| KXAAAGASD | +6.42c, t 2.04 | +9.10c, t 2.56 |
| KXBRENTD | +3.90c, t 0.89 | +7.98c, t 2.01 |
| KXDIESELD | 2 events | +9.16c, t 2.57 |
| KXWTI | +4.78c, t 1.25 | +2.09c, t 0.37 |
| KXCOPPERD | -1.06c, 14 events | +4.59c, t 0.74 |

In-sample gold and silver alone, this run: `research/notes/cell-gold-silver-shoulder-in-sample-2027-01-01.md`
(`scripts/cell.py --series KXGOLDD,KXSILVERD --band 10-25 --side no --h 0.5-1.5 --tried 800`): +6.17c a close day, t
1.46 on 41 days, 4 losing; the mirror (YES 75-90c) -1.54c; the same cell at 2 h and 3 h is negative (-1.79c, -1.77c).
The other rows are the lead table's (`research/leads/latest.json`).

The strongest series of the hold-out are the weakest of the sample and the other way round. Neither sample
supports "gold and silver are where the edge is; the others should expect a third of it". The registered claim
was the pool, and the pool is what held, at +7 to +8c a contract in both. A seat sized on "+14c and never lost"
is sized on a row nobody registered; in the newer months the same rungs went YES 5 times in 57 events, 85c each.
Size on the pool's line and on the weaker sample for the series.

## 2. Is the hold-out's gold row an artefact? Checked, and no

The 37 gold rungs of the look were read again for what they are, not for what they paid (that was published: 0
YES). Every one is an hourly candle with volume in that hour, on a market with a median lifetime volume of 14,122
contracts, quoted exactly 1.0 h before a 21:00Z close, with the strike 0.07% to 0.87% above the settlement print
(median 0.28%). Real two-sided quotes on a traded ladder an hour before the close; the strike was never reached.
In sample the strikes sit from 0.21% below to 1.02% above the print (median 0.14% above); three were passed.

## 3. One thing to test (a hypothesis, in sample, not evidence)

`research/notes/code/fable_last_hour_vol.py` (output beside it): on the perp candles, weekdays, the hour that
starts at 16:00 New York time moves 0.64x the average hour on gold (81 days), 0.71x on silver, 0.40x on copper,
0.53x on platinum, 0.56x on palladium. A rung priced one AVERAGE-hour sigma above the spot (about 16c) is 1.56
sigma away in that hour: about 6c. The sample's YES rate on the gold and silver rungs of the cell is 8.8%.

If the ladder is priced with an all-day volatility (this note does not measure what the ladder implies; that is
the test), the shoulder is a width error of the last hour and should pay on BOTH sides. In sample the mirror does
not (-1.54c, t -0.27 on 40 days, 7 losing), which speaks against it, or for a longshot premium on the YES side
only. A quant who prices a rung from the perp should use the volatility of the hour that is left, not of the
day: P6's perp-fair mutant (`p6_gold_silver_shoulder_no_m1`, "almost no bets") is the file to try it on, as ONE
mutant through `admit.py`, `backtest.py --mode history` and the board. Copper's hour is the quietest and its
cell is the weakest, so the ratio alone does not rank the series either.
