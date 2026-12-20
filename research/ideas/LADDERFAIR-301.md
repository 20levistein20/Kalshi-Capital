---
id: LADDERFAIR-301
title: Henry Hub daily/weekly ladders priced off the HH perp (fat tails + storage jump)
family: ladderfair
desk: P3
mandate: P3
author: "quant P3 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXNATGASD/KXNATGASW rungs are priced by retail flow anchored to the last print; they underprice gas's vol (>=50%) and the Thursday EIA storage jump. A perp-implied fat-tailed distribution gives a fair that Kalshi's ladder did not set.

## Mechanism (why the edge exists and who is on the other side)
Price-insensitive directional/retail traders buying cheap tails. Fair: perp reference/cs (index level), realised vol from 30-min bars (blend of 2-day and 10-day, floored at 50%), jump sd 2.5% when a Thursday 15:30 UTC release falls before close, 0.4% basis sd (perp index vs Pyth settle), variance-matched two-component normal mixture (20% weight, 1.45x sd) for tails.

## Markets and data
- KXNATGASD, KXNATGASW (Pyth NATGAS 5pm ET); KXHHGASFUTURE bars (ref). Slow clock. No-op when the perp is closed.

## Expected edge net of fees and spread, and capacity
Buys only when P_side - (ask + 0.07*p*(1-p) fee) >= 0.08; maker bids (ttl 2 ticks) when spread >= 4c and maker edge >= 0.04. Exits when bid net of fee >= model value - 1c. Caps: $400/market, $900/event, $2,500 total, 3 rungs/event. Thin volume (ladders ~tens of contracts/day in the universe note): capacity is low.

## Kill condition (pre-declared)
After 60 settled fills realised edge vs outcome < +1c/contract, or net P&L < 0 after fees.

## Results
- Gate (full): SHIP. Smoke worlds P&L -778 / -469 / +236 (sim ladders are near-efficient; synthetic, not evidence).
- Backtest sim: variants tried (all, none hidden):
  1. defaults min_edge 0.05 (original): sim#0 -4922, sim#1 +5957 (fills 58/86). Snaps: 0 fills (the -5000 is the no-trade/no-history artifact). Candles: skipped.
  2. min_edge 0.08: sim#0 +4410, sim#1 +5136 (69/48 fills). Adopted as default.
  3. min_edge 0.08, vol_floor 0.6, notional 250: sim#0 +4549, sim#1 +4905 (58/33 fills).
- Sim P&L is plumbing only; no real-data evidence exists yet.

## Risks and failure modes
Perp index vs Pyth settle basis; correlated rungs in one event (capped); stale-data weekends; DST shift of release hour (param release_utc).

## Sources
- research/notes/commodity-universe-2026-12-19.md (KXNATGASD/W settle on Pyth feed 3265; HH perp cs 0.1).
