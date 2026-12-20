---
id: CROSSTENOR-102
title: Brent daily/weekly ladders - perp-implied fair plus same-close tenor coherence
family: crosstenor
desk: P1
mandate: P1
author: "quant P1 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXBRENTD and KXBRENTW settle on the same Pyth Brent 1-minute close whenever their close times coincide, so same-close rungs are one random variable. (a) YES at strike K1 plus NO at K2 >= K1 pays at least $1; if both asks cost < $1 after fees the profit is locked. (b) Outside that identity rungs are priced from the Brent perp level and an EWMA vol.

## Mechanism (why the edge exists and who is on the other side)
The two tenors are quoted by different flow with separate books; one side is stale while the other reprices, so the sum of asks occasionally dips under $1. Model-side counterparties: anchored retail and stale quotes vs the live Brent perp index.

## Markets and data
- KXBRENTD, KXBRENTW (Pyth Brent feed, 5pm ET), perp KXBRENTFUTURE (ref/cs level, `ref` 30-min bars).
- Clock: slow.

## Model
arb_scan: group rungs by close (120 s bucket); for lo.floor <= hi.floor buy YES(lo)+NO(hi) if 1 - (ask costs incl. fees) >= 1c, qty = min(150, 40% of each displayed size). Model: spot=ref/cs; vol = max(25%, 0.5*EWMA(half-life 16 bars) + 0.5*30%); fair = average at vol*(1+-0.15); rank rungs with edge >= 3.5c by Kelly, top 3 per event, size min($80, 0.25*Kelly*equity, book room $600). Exit at bid >= fair - 1.2c. 40% delta hedge in KXBRENTFUTURE (band $300, cap $800). Guards as in LADDERFAIR-101 (perp spread cap 80 bps, basis 1.2%).

## Expected edge net of fees and spread, and capacity
Arb legs: edge = 1 - sum of cost_per (fee 1.75c per leg at p=0.5) >= 1c, riskless if settlement sources match (verify via ctx.rules; same Pyth feed). Model rungs: >= 3.5c net of fee over ask. Capacity small: Brent ladders hold ~1k vol24.

## Backtest numbers (sim = plumbing only)
Gate: full SHIP; smoke fills 70/100/110, pnl +82/-12/-128, edge@fill 0.8-1.7c.
Sim (3 seeds, ret includes capital flows):
- default: ret 0.501/0.494/0.510, dd 2.3/2.9/1.3%, fills 323/306/233, fees 116/133/113, edge@fill 0.007/0.006/0.005
- margin=0.05: ret 0.497/0.496/0.511, dd 1.6/1.7/2.1%, fills 284/210/177, fees 75/80/75
- hedge_ratio=0: ret 0.504/0.495/0.517, dd 2.3/3.2/1.5%, fills 286/219/147, fees 102/98/72, edge@fill 0.014/0.023/0.026
- vol_unc=0: ret 0.498/0.491/0.518, dd 2.5/2.3/1.0%, fills 335/313/239
Snaps: 0 fills (no Brent ladder snapshots in ledger yet). Candles: skipped (no cached perp candles). The sim has no KXBRENTW, so the cross-tenor scan only exercised monotonic pairs within KXBRENTD; same-close D/W pairs are untested.
Development note: initial arb legs were logged with fair 1/0 (inflated edge@fill); fixed to model fair. Same mid-vs-ref vol fix and exposure cuts as LADDERFAIR-101.

## Kill condition (pre-declared)
Any arb pair that settles with total payout < $1 kills the arb leg (sources do not match). Model rungs: after 50 settled trades realised edge below +1c per contract, or net negative after fees in 21 days.

## Risks and failure modes
Weekly and daily may not share a close time/source in practice (live strikes: D $0.50, W $2); partial fills can leave one leg open (50%-of-level fill cap) - an unhedged leg is a directional rung bet. Brent perp is wide outside hours (hundreds of bps): spread filter blocks trading then. Hedge costs fees (sim favours hedge-off slightly).

## Sources
- engine/sdk.py, STRATEGY_GUIDE.md section 5 (crosstenor), research/notes/commodity-universe-2026-12-19.md (KXBRENTD/W: Pyth Brent feed 3446, 5pm ET).
- [Kalshi help center](https://help.kalshi.com/) - contract rules and fee schedule the fee arithmetic relies on
