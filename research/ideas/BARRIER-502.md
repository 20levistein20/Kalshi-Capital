---
id: BARRIER-502
title: Touch and first-passage races (hit B by a deadline; hit A before B) from the perp's level and vol
family: barrier
desk: P5
mandate: P5
author: "quant P5 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXWHENWTIHIT / KXWHENGOLDHIT / KXWHENSILVERHIT (one YES per monthly deadline) and KXWTIHIT / KXGOLDHIT / KXSILVERHIT (hit $A before $B) are priced on narratives about round-number targets. Their fair values are closed forms: reflection for a single barrier, gambler's ruin with a deadline for a race.

## Mechanism (why the edge exists and who is on the other side)
Retail pays for stories ("oil to 90 before spring") and the books are one market per event with wide spreads and no hedgers. Single barrier: P = N(-(b + s^2/2)/s) + (S/B) N((-b + s^2/2)/s) with s = vol*sqrt(T) to the deadline (up or down by side of S). Race, driftless walk in log space: P(upper first) = ln(S/L)/ln(U/L) with infinite time; with a deadline P(exit at the upper barrier by T) = x/w + (2/pi) sum (-1)^n/n sin(n pi x/w) exp(-n^2 pi^2 vol^2 T / (2 w^2)), x = ln(S/L), w = ln(U/L), and the same with x -> w - x for the lower. YES in the race series is the first-named barrier ("$73 first" in 73V81), parsed from the ticker; it needs neither barrier already touched, since an open market means neither has printed, so no path history is needed. Vol is shrunk toward a long-run prior (30% weight beyond 3 months) and bracketed +-25%.

## Markets and data
- Series: KXWHENWTIHIT, KXWTIHIT, KXWHENGOLDHIT, KXGOLDHIT, KXWHENSILVERHIT, KXSILVERHIT. Barriers parsed from the event ticker ("<A>V<B>" or the numeric segment of KXWHEN*); deadline = m.close.
- Data: perp ref + 336 bars for vol; quotes. Settlement is Pyth (WTI feed, candle closes within CME hours) vs the perp's 1M index: basis risk, with a 1% band around either barrier where the bot stands aside.
- Clock: slow.

## Expected edge net of fees and spread, and capacity
Fee ceil(0.07*C*P*(1-P)) about 1.7c at P=0.5. Entry needs >= 6c model edge (low/high over the vol bracket) after fees, spread <= 15c, and the side's YES bid <= 0.7 for NO buys. Capacity: $30 per market, max 4 open; these books trade a few hundred to ~2.8k contracts a day (the race is one market).

## Kill condition (pre-declared)
After 30 settled touch trades the realised frequency of what we sold exceeds the model's mean P(YES) by more than 5 points, or net P&L after fees < 0 over 21 days.

## Risks and failure modes
- Horizons are months to a year: realised 30-day vol is a poor forecast (shrinkage helps, not cures); drift and skew matter (oil jump risk, gold trend); a 5c edge is inside model error at those horizons, so treat as a small diversifier, not a core book.
- Deadline resolution (does "neither hit" resolve NO?) is assumed; the YES = first-named barrier convention comes from the market subtitle ("$73 first").
- Perp index vs Pyth feed basis; a spot outside the (L, U) band at listing means the contract's feed differs from the perp, and the bot skips it.
- Sim limitation: the synthetic world has no touch markets; the gate warns "never traded". Plumbing proven with an injected harness (not committed): WHEN/race markets injected into the sim gave 3 NO buys with edge at fill about +8c against the model's fair, 0 errors. Math check: the race formula agrees with the infinite-horizon gambler's ruin exactly and with Monte-Carlo within 0.6 point (0.405 vs 0.400).

## Results (all numbers I got)
- Gate full run: SHIP, warning "never traded in three synthetic worlds".
- backtest.py: sim#0/#1 480 steps 0 fills; snaps 318 steps 0 fills; candles skipped (no perp candles cached). The -5000 "pnl" at zero fills is the backtester's baseline artefact.
- Parameter variants tried: none run (zero fills in every mode); defaults min_edge 0.06, vol_w 0.3, vol_unc 0.25, band_buf 0.01, size 30. Untuned.

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md — touch series, Pyth feed and deadline structure; Kalshi search result for the WTI hit series — event titles "Will WTI crude oil hit $73 before $81?" with YES subtitle "$73 first", and "Before <date>" deadline outcomes.
- [Kalshi: Which WTI oil price will be hit first](https://kalshi.com/markets/kxwtihit/which-wti-oil-price-will-be-hit-first/kxwtihit-30dec272359-73v81) — one YES market, "$73 first" before $81, period to Dec 30 2027.
- [Kalshi: When will WTI oil hit a price](https://kalshi.com/markets/kxwhenwtihit/when-will-wti-oil-hit-a-price/kxwhenwtihit-90-14dec261700) — "At least $90 per barrel", one market per monthly deadline.
