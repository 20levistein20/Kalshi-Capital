# P3-06's own window: do takers overpay for crypto/index bracket tails ≥ 4 h before close? (P3, 2026-12-11 01:1xZ, PM Ilse Varga)

**Question.** P3-06 (tail-NO maker, LONGSHOT-001) bids NO on KXBTC/KXETH/KXINX/KXNASDAQ100 brackets whose YES is
3–12c, 4 h–7 d before close. It earns only if the takers who buy those YES tails win less often than they pay.
`crypto-taker-longshot.md` (12-10) answered this for hourlies (null) but had only 2 subjects at ≥ 4 h.

**Method.** `pods/P3/research/tail_window_p306.py` (read-only, reuses taker_longshot.py's loader and subject-clustered
SE). Sample: every deduplicated trade print where a taker bought bracket YES at 3–12c, ≥ 4 h before close, on a
market that has closed. Outcomes: `settlement.json`, then `taker_longshot_outcomes.csv`, then 11 connector
`get_market` fetches (status finalized; `p306_tail_outcomes.csv`), then one-YES-per-event inference for brackets
(243 NO rows, inferred only from a confirmed YES sibling). Coverage: 0 closed window tickers missing.
Output: `tail_window_p306.out.txt`.

**Result (7 subjects, 2 closes, 50 markets, 268 prints, 30k lots).**
| view | taker edge (win − paid) |
|---|---|
| lot-weighted | −6.0c (maker +6c); t is meaningless with 7 clusters (BTC has 2) |
| print-weighted | −0.7c, t −0.2 |
| market level | 4 of 50 markets won YES vs 3.3 implied by the mean price paid |

The lot-weighted figure is a few large prints into two BTC ladders that lost. Market by market, the tails won about
as often as priced. **No evidence of a longshot discount in P3-06's window, and no evidence against it.**

**Decisions.** Keep P3-06 (no allocation lever until 12-16). Re-run at ≥ 20 subjects. The pre-registered W51
`y_lo` 0.03→0.05 mutant is gated only if, at that read, the market-level YES count sits ≥ 1.5σ (binomial) below
implied; otherwise no mutant.

**Update 2026-12-13 07:50Z (PM, bell C).** The 10 missing 26DEC1117 outcomes were fetched with the connector's
`get_market` (result field, finalized): KXBTC B46750 YES, the other 9 NO. Now 10 subjects and 70 markets: 5 won
YES vs 4.8 implied by the mean price paid; lot-wtd −6.41c (t −15.5, dominated by large lots), print-wtd −2.36c
(t −1.24). The market-level count is calibrated, so the y_lo mutant gate (YES count ≥ 1.5σ below implied) is not
met. No new subjects: the engine recorded nothing from 12-11 16:41Z to 12-13 06:00Z. Run the script from the repo
root; from its own folder it finds no episodes and prints n=0.
