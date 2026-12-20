---
id: BARRIER-501
title: Running max/min markets priced by the reflection principle on the perp's level and vol
family: barrier
desk: P5
mandate: P5
author: "quant P5 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
Monthly high/low (KXWTIHIGHM/LOWM, Brent, gold, silver, copper, natgas) and yearly KXWTIMAX/MIN markets are priced as lottery tickets on far barriers. The barrier-touch probability is a closed form of the matching perp's level, realised vol and the running extreme already printed, so far-barrier YES is usually overpriced and an already-breached barrier is sometimes still cheap.

## Mechanism (why the edge exists and who is on the other side)
Retail buys YES on round-number far barriers ("oil to 100 this month") for the payoff shape, and market makers are thin (spreads 6-10c, near-zero volume on LOWM). They pay for the story, not for sigma*sqrt(T). The model: P(max > B) = N(-(b + s^2/2)/s) + (S/B) N((-b + s^2/2)/s), b = ln(B/S), s = vol*sqrt(T), martingale lognormal; min is the mirror. Discrete monitoring is handled by the Broadie-Glasserman shift 0.5826*vol*sqrt(dt) (1 min for Pyth closes, 1 day for ICE settles). Running extreme: per-day high/low of the perp's index (field ref) from 30 days of bars plus live ticks, stored in ctx.memory; a barrier already exceeded by a 0.4% buffer prices YES at 0.97, one touched but inside the buffer is ambiguous (no trade) because the settlement source (Pyth/ICE) is not the perp. Vol is +-20% bracketed: we buy NO only if the edge survives the higher-vol probability, YES only if it survives the lower.

## Markets and data
- Series: KXWTIHIGHM, KXWTILOWM, KXWTIMAX, KXWTIMIN, KXBRENT/GOLD/SILVER/COPPER/NATGAS HIGHM+LOWM. Strike from m.strike (floor for greater, cap for less). Perps: KXWTIFUTURE, KXBRENTFUTURE, KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP, KXHHGASFUTURE.
- Data: perp ref and bars (336 x 30 min for vol), event quotes. No rule text is parsed (the window start is the calendar month of the close; yearly markets use whatever history exists).
- Clock: slow; barriers move on days, not minutes.

## Expected edge net of fees and spread, and capacity
Event taker fee ceil(0.07*C*P*(1-P)): ~1.7c at P=0.5, ~0.4c at P=0.05. Entry needs model edge >= 5c after fee-inclusive cost with spread <= 15c. Example: a barrier whose model P(YES) is 3% (vol-high case 5%) with NO ask 0.88... (1-0.05) - 0.88 - 0.01 = 6c. Capacity is tiny: $40 per market, max 4 open; these books trade $0-6k/day (KXWTIHIGHM vol24 111 contracts). Perp hedge not used.

## Kill condition (pre-declared)
After 30 settled path trades, the realised hit rate of barriers we sold exceeds the model's mean P(YES) by more than 5 points, or net P&L after fees < 0 after 21 days.

## Risks and failure modes
- Settlement source is not the perp: Pyth 1-min close max, ICE settle max. The perp index (WTI1M continuous, Brent1M, HHGAS1M) can differ from the settled contract (Feb contract vs generic 1M, natgas HH futures vs Pyth NATGAS, EIA spot for the NGAS markets which are NOT traded). Basis is a risk, not an edge.
- 1-min intrabar extremes are invisible in 30-min bars: understated running max; ambiguous zone and 0.4% buffer mitigate. A NO bought on a barrier already breached earlier in the window and missed (yearly markets: only 30 days of history) is the worst case; yes_cap 0.6 limits it.
- Vol is realised, not implied, and constant; event days (EIA, OPEC, FOMC) fatter tails. Funding/weekend gaps: perp closed at weekends means nothing is traded then.
- Sim limitation: the synthetic world has no HIGHM/LOWM/MAX/MIN markets, so the gate's "never traded" warning is expected. Plumbing was proven offline with an injected harness (/tmp, not committed): 4 injected path markets in the sim produced 3 NO buys and 1 already-hit YES buy, 0 errors, 0 rejects.

## Results (all numbers I got)
- Gate full run: SHIP, warning "never traded in three synthetic worlds".
- backtest.py: sim#0/#1 480 steps 0 fills errors 0; snaps 318 steps 0 fills errors 0; candles skipped (no perp candles cached). The -5000 "pnl" printed with zero fills is a baseline artefact of the backtester (equity vs the 10k flow), not a loss.
- Parameter variants tried: none run through the backtester, because every mode produced zero fills; defaults are theory values (vol_mult 1.15, vol_unc 0.2, min_edge 0.05, yes_cap 0.6, hit_buf 0.004, size 40). Untuned.
- Model check: gambler/reflection formulas were compared against Monte-Carlo (touch prob 0.30 model vs 0.27 MC at 400 discrete steps; the gap is the discrete-monitoring effect the shift term handles).

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md — settlement sources and strike spacing of the path series; STRATEGY_GUIDE.md section 5 — reflection-principle cookbook entry (P(max) ~ 2 x P(S_T > B)).
- [Kalshi: How high will oil (WTI) get](https://kalshi.com/markets/kxwtimax/wti-oil-high/kxwtimax-26dec31) — the yearly max market: "reach X" thresholds from 115 in 5-dollar steps, settled on ICE front-month settles.
