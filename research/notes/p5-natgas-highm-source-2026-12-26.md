# P5: why the HH perp's path record does not decide KXNATGASHIGHM (rule text, live books), 2026-12-26 08:38Z

Desk P5, quant (bell E). Research only; nothing under data/, engine/, fund/, config/, scripts/, tests/ touched. Public
connector reads only (get_market on three tickers). Follows `p5-decided-barrier-scan-2026-12-26.md`, which found the
disagreement but not its source.

## Finding (rule text, read from the connector)
- KXNATGASHIGHM-31DEC26 settles on "any one-minute closing price ... published by Pyth - NATGAS (Commodities.Index.NATGAS/USD,
  feed 3265) strictly above $K after 5:20 PM ET on Dec 9 and before 12 AM ET Jan 1". It is an index feed, not the HH perp
  (a futures proxy). That is the likeliest mechanism for the 3-8% gap (perp record 4.00, 28 hourly closes above 3.70; the
  venue ladder puts the maximum between 3.60 and 3.70). The mechanism is read from the rules; the Pyth series itself is not
  in the repo, so the gap is still not measured on Pyth prices.
- KXNGASMAX-26DEC31 (a different source: EIA Henry Hub daily spot, "above $4.00 on any day in 2026") is a separate bet and
  must not be used to infer the Pyth maximum.

## Live books at 2026-12-26 08:38Z (fetched_at)
| ticker | YES bid / ask (size) | last | open interest |
|---|---|---|---|
| NATGASHIGHM T3.6 | 0.95 (200) / 0.99 (440) | 0.95 | 555.78 |
| NATGASHIGHM T3.7 | 0.08 (200) / 0.18 (200) | 0.13 | 459.77 |
| NGASMAX P4.00 (EIA spot) | 0.06 (11.94) / 0.08 (215) | 0.08 | 4926.14 |

T3.6 is priced as decided, T3.7 is not: unchanged from the 12-19..12-26 frames. The 12-26 prediction (T3.7/T3.8/T3.9 resolve
NO on 01-01) is untouched and stays a prediction; it needs the Pyth path to stay under 3.70 for 5.4 more days, which no data
here can say.

## What it means
1. Any P5 "already-hit" branch must take the barrier state from the ladder's own bracket (highest rung with a YES ask >= 0.95
   against the lowest below it), or from the settlement source's own series, never from the perp record, on natgas.
2. No edge claimed, nothing built or seated. T3.7 NO at 0.92 (a seller of YES at 0.08 bid) needs P(Pyth > 3.70 in 5.4 days)
   below 0.08; the current Pyth level is not in the repo, so no fair can be computed. Re-test after the 01-01 settle with
   `score_extrema.py --score` (do not edit the protocol).
3. Request for Engineering (not written, to stay inside the desk's mandate): record the Pyth NATGAS feed (and PYTHOIL for the
   touch markets) the way the engine records perp candles, so the venue-vs-perp basis can be measured instead of inferred.
