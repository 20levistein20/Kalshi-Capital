# P8: natgas settlement vs the HHGAS perp on six settled days (2026-12-22, Quant P8, bell C) - measurement, NO EDGE claimed, no bot

Answers desk-book request 3 ("measure the natgas offset on settled days before any natgas fair uses the perp"). Script
`p8-natgas-settle-offset-2026-12-22.py` (stdlib, deterministic, `python3 -I`), output `.out.txt`; every number below is a line of it.
Pre-declared question and statistic are in the script docstring and were written before the numbers were computed.

## Data and how it was checked
- Settlement brackets from the connector's public `get_market` `result` (YES iff settle > strike, 3-decimal rounding, 22:00Z):
  four subagents bisected the `KXNATGASD` ladders for 12-10, 12-14, 12-15, 12-16 and tightened 12-17; **I re-fetched both
  boundary rungs of all five dates myself (10 of 10 matched, 12:52:38Z)**. 12-21 and 11-30 are the earlier note's. Every
  daily bracket is one $0.005 step wide; monotone on every strike fetched.
- Perp: `KXHHGASFUTURE` hourly candle close at 22:00Z (ts = candle end, as in `settlement-basis-2026-12-22.py`), price = close / 0.1.
- Not usable: 12-11 and 12-18 have **no daily event** (every strike 404), only weeklies on a $0.10 grid (3.499 < S <= 3.599; 3.099 < S <= 3.199),
  shown in the output but excluded (subagent-only, coarse). 12-08 and 12-09 tickers all 404 (not proof the events never existed).
  The 12-15 ladder lists no strike >= 3.400, the 12-16 none >= 3.500: strike grids are dense near the money and sparse away from it.

## Result (settle minus perp, USD/MMBtu)
| day | settle in | perp @22:00Z | basis (mid) | % of perp |
|---|---|---|---|---|
| 12-10 | (3.635, 3.640] | 3.778 | -0.1405 | -3.7% |
| 12-14 | (3.335, 3.340] | 3.580 | -0.2425 | -6.8% |
| 12-15 | (3.350, 3.355] | 3.573 | -0.2205 | -6.2% |
| 12-16 | (3.325, 3.330] | 3.562 | -0.2345 | -6.6% |
| 12-17 | (3.155, 3.160] | 3.313 | -0.1555 | -4.7% |
| 12-21 | (3.130, 3.135] | 3.207 | -0.0745 | -2.3% |

1. **The perp sits far above the settle every day, by 15 to 48 rungs of $0.005**: mean basis -0.178, sd 0.060, range -0.2425 to -0.0745
   (mean -5.0% of price, sd 1.6%). The daily intervals do not intersect (EMPTY): there is no constant offset, and no constant ratio either.
   The 11-30 month-end row (+0.063) has the opposite sign, so the sign changed inside 11 days.
2. **The offset moved from -0.24 (12-14) to -0.07 (12-21)** while the perp fell 3.58 -> 3.21. That is consistent with the 30-day constant-maturity
   perp reference (HHGAS1M, rolling toward the Jan contract) sitting above the Pyth NATGAS index in a steep curve, and the gap closing as the
   curve flattens; **this mechanism is NOT verified** (no futures curve in the data). It is a candidate for whoever can fetch the curve.
3. One-step prediction on the three consecutive-trading-day pairs (14>15, 15>16, 16>17): RMS level error **0.206 raw perp**, 0.048 with yesterday's
   offset added, 0.039 with yesterday's ratio. Bracket half-width is 0.0025, so even the best predictor is about 16 rungs off. **n = 3 pairs: this
   shows the raw perp is unusable and that persistence helps, not that any predictor works.**

## What this means for the desk (no bot, no edge)
- A natgas fair anchored on the perp `ref` is wrong by 15-48 rungs on every settled day measured; booking that gap as edge is the failure that
  LESSONS describes. P3's natgas bots and any P8 natgas rung using `ref` should be read with this table. (Natgas belongs to P3; the CIO/P3 PM
  should see it; I did not touch their files.)
- The ladder-fit centre (earlier note `p8-ladder-vs-settle`) sat inside the 12-21 bracket at 44 min before the source time; the ladder is therefore
  the better anchor and has no edge by construction. Nothing here creates a tradable gap: a trailing offset leaves ~16 rungs of error.
- Limits: six days, one regime (falling gas, steepening-then-flattening curve), the 22:00Z candle close is the perp's trade price at the hour
  rather than the engine `ref`, and the 30-minute-to-hour timing between Pyth's 1-minute close and the hourly candle is not modelled.

## Next
Re-run after each new settled natgas day (script takes one added ROWS line). The 12-22 natgas settle is in the pre-registered harness after 23:40Z.
