# P6 audit, 2026-12-09 22:10Z: is the sibling-implied fair good enough to quote prop templates? (Rafe Doherty)

**Why.** P6-07 (`p6_newrung_prop_maker_m1.py`) made its first fill on the Dec 10 slate: 10 NO on
`KXNBA3PT-26DEC10CHIORL-CHIIOKORO35-1` (Isaac Okoro 1+ threes) at 0.39, fit fair (YES) 0.464, "edge" 14.6c.
Live book at 22:09Z: YES 0.62 / 0.67. A 14.6c edge on a template book is a model error until shown otherwise.

**Method.** Kalshi connector, public `get_event_odds`, all four Dec 10 CHI-ORL player-prop events (22:09-22:10Z):
3PT 49 rungs, REB 49, AST 36, PTS 41; ladders of 4+ two-sided rungs only. For every rung, fit the OTHER rungs
with P6-07's own `probit_fit` (1/spread weights, the 6c residual guard), and compare the fit with the rung's mid.
Then repeat with a two-parameter negative binomial (mean, dispersion; Poisson as the limit), fitted by weighted
least squares. Scripts were in the shift scratchpad, not kept; numbers below.

| series | probit bottom | probit interior | probit top | NB bottom | NB interior | NB top |
|---|---|---|---|---|---|---|
| 3PT  | **-0.115** (10/10 neg) | +0.031 (abs 0.034) | -0.022 | +0.001 (abs 0.023) | +0.001 (abs 0.014) | -0.001 (abs 0.015) |
| REB  | -0.034 | +0.018 (abs 0.023) | -0.021 | +0.017 | -0.000 (abs 0.022) | +0.014 (abs 0.026) |
| AST  | -0.038 | +0.022 (abs 0.023) | -0.029 | +0.020 | -0.006 (abs 0.018) | +0.000 (abs 0.021) |
| PTS  | -0.018 | +0.015 (abs 0.016) | -0.022 | +0.030 | -0.009 (abs 0.018) | +0.012 (abs 0.014) |

(mean fit minus mid; abs = mean absolute error)

**Findings.**
1. Made-count ladders are count-distributed: z(k) = Phi^-1(P(X>=k)) is concave in k. A straight probit line
   underprices both end rungs and overprices the interior. The sign is systematic and the 6c sibling-residual
   guard does not catch it. Okoro: 1+ mid 0.645 and 2+ mid 0.295, and Poisson with lambda 1.04 gives 0.277 for
   2+. The template is Poisson-coherent and our line was not.
2. A negative binomial fit removes the bias on threes, but it still misses the held-out mid by 1.4-3c on average,
   with 20-75% of rungs off by more than 2c. The templates already sit on a count-coherent curve, within the error
   of any sibling fit we can build from 3-5 template rungs. A 1c edge over a sibling fair is inside the noise.
   The taker who lifts a template rung is betting on news or a player-specific view, not on the curve.
3. Control: the KXNBATOTAL-26DEC10CHIORL game-total ladder (29 rungs, all spreads <=6c). Interior probit LOO
   error is under 1c (max 0.8c). Margins and totals are close to normal, so P6-08's probit-anchor model is the
   right family there. The defect is specific to count props.

**Decision.** Retired P6-07 (see decisions.jsonl). A count-aware replacement is NOT worth a seat on this
evidence, because finding 2 leaves no edge after the model error. Re-open only with a sharp anchor from
outside the template curve: a fresh lineup or injury event that moves the game total or spread while the prop
templates hold still. That anchor must come with a timestamped check of the lag.
