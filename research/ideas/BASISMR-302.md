---
id: BASISMR-302
title: HH perp basis reversion with HDD tilt
family: basismr
desk: P3
mandate: P3
author: "quant P3 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXHHGASFUTURE mid deviates from its reference index on thin-book flow; funding and arbitrage pull it back.

## Mechanism (why the edge exists and who is on the other side)
Impatient takers paying the spread move the perp off the index; we fade it. Basis = (mid-ref)/ref on 30-min bars, rolling mean/sd over 96 bars. Enter when |z| >= 1.5 and |dev| >= round-trip cost (2x10bp + spread) + funding allowance (max(2bp, signed funding)) + 8bp margin. Fair = ref*(1+mean basis). Size tilted by NWS (NYC, Chicago) 5-day forecast HDD vs its slow EMA: tilt = 1 + side*1.5*anomaly in [0,1.5] (cold -> no short of a premium, more long of a discount).

## Markets and data
KXHHGASFUTURE perp, perp_hist bars 'basis', ctx.ext nws_nyc/nws_chi. Slow clock.

## Expected edge net of fees and spread, and capacity
Needs deviations of roughly 35-50 bp to clear costs. $2,500 notional per trade. Exits: |z| back inside 0.4, stop at z 4, 36h time stop, flat from Friday 19:30 UTC (no entries after Friday 16:00 UTC); never holds the weekend close.

## Kill condition (pre-declared)
After 40 round trips net P&L after fees and funding < 0, or measured basis half-life > 3 days.

## Results
- Gate (full): SHIP. Backtest sim: default (z_in 1.5, margin 8bp) sim#0 +5049 / sim#1 +5008 (71/42 fills); z_in 2.0: +5030 / +5017 (31/37); margin 15bp: +5067 / +5009 (71/36). Sim plants OU basis, so it proves plumbing only. The +5000 offset appears to be a harness baseline artifact (the idle snaps run shows -5000), so true sim P&L is ~tens of dollars. Snaps: 0 fills; candles: skipped (no cached perp candles).

## Risks and failure modes
Basis may be a persistent structural premium (roll/contango) so the rolling centre lags; HDD tilt unvalidated; funding units of q.fr assumed per-interval.

## Sources
- research/notes/commodity-universe-2026-12-19.md (HH perp ref/cs, funding cap 0.01).
