---
id: LADDERFAIR-701
title: Copper daily/weekly ladders priced from the copper perp index and floored realised vol
family: ladderfair
desk: P7
mandate: P7
author: "quant P7 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXCOPPERD and KXCOPPERW rungs are quoted thinly and re-quoted slowly; the copper perp trades continuously and gives the index level and realised vol. A lognormal P(YES) from that level, robust to +-15% vol, identifies rungs whose ask is cheaper than fair by more than fees plus a model-error margin.

## Mechanism (why the edge exists and who is on the other side)
Retail counterparties anchor to the last print or to the day's open and do not re-price a thin ladder as the perp moves; market makers are absent on a series with tiny volume. We take the other side only where the edge survives both a low-vol and a high-vol fair, and rest patient post-only bids where the book is wide.

## Markets and data
- KXCOPPERD, KXCOPPERW (Pyth copper 1-minute close at the stated time); KXCOPPERPERP level (q.ref / cs, falling back to mid) and 30-min bars for realised vol (7 days, floor 18%). Weekend perp closure (Fri 22:00 to Sun 23:00 UTC) is removed from time-to-close.
- Clock: slow (30 min); a daily ladder does not need faster re-pricing and thin books punish churn.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07*C*P*(1-P)): about 1.7c at P=0.5, ~0.5c at 0.1. Entry needs worst-case-vol fair minus (ask + fee) >= 5c; maker bids need >= 4c after maker fee. Capacity is small: risk $120 per rung, $400 per event, thin books (vol24 about 50 contracts live on the daily). Perhaps a few dollars a day if the edge is real.

## Kill condition (pre-declared)
After 40 settled rungs, realised edge at fill versus outcome below +1c per contract, or net P&L after fees negative; or perp-index basis to the Pyth settle shows a persistent bias above 1%.

## Risks and failure modes
Pyth feed versus perp index basis; lognormal tails too thin (rungs priced under 6c or over 94c are skipped); weekend/holiday vol; thin books mean fills are rare and the 5-day idle rule may bite; the Kalshi mid may already be right (in the synthetic world the model's Brier score was 0.0378 against the market's 0.0384, i.e. nearly identical, so any live edge must come from quote staleness, not from a better model).

## Results (as shipped)
- Gate full: SHIP (smoke 3 worlds, no exceptions). Quick smoke fills 67-106 per world, edge at fill 3.6-4.7c versus our own fair.
- Sim backtest (plumbing only; 5 days, 2 seeds): default params: both seeds retired by the bot ladder (-15% from HWM) in the synthetic world, harness P&L about -5000 (the retirement artifact), fills 65 and 89, fees 79 and 83. Variants tried: min_edge 0.08 (fills 94 / 63, same retirement), vol_floor 0.25 (fills 93 / 38, same), min_edge 0.03 with vol_band 0.25 (second seed fills 75, same). All variants lose in the sim, whose ladder quotes are near-fair by construction, so no variant is evidence of anything.
- Snaps mode: 318 steps, 0 fills (the ledger holds no copper ladders yet). Candles mode: skipped (no perp candles cached).
- No live evidence yet; seat only at rookie size and judge on the kill condition.

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/commodity-universe-2026-12-19.md (repo) — settlement sources, strike spacing and thin volumes for copper; opened and used.
- [Pyth price feeds](https://docs.pyth.network/price-feeds) — NOT opened by the author (fetch was blocked); cited only because the universe note names Pyth as the copper/gold settlement feed. Reviewer: verify.
