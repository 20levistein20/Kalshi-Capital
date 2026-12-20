---
id: LADDERFAIR-101
title: WTI daily/weekly ladder priced from the WTI perp level and vol
family: ladderfair
desk: P1
mandate: P1
author: "quant P1 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
KXWTI (daily) and KXWTIW (weekly) rungs are quoted off last prints and round-number vols; the WTI perp's reference index carries the live front-month level and 30-min bars give realised vol. P(settle > K) from a lognormal with that level and a floored, blended vol should differ from the ladder on stale rungs.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: casual takers and stale resting quotes that anchor to the previous print and ignore intraday moves in the futures; longshot buyers overpay for far rungs. The perp is a different venue/market (continuous futures index), so fair is not Kalshi's own mid restated. Basis (perp mid vs index, ICE settle vs index) is a risk, guarded by max_basis and spread filters.

## Markets and data
- Series: KXWTI, KXWTIW (strike_type greater, ICE front-month settle); perp KXWTIFUTURE (ref/cs = level; 30-min `ref` bars for vol).
- Clock: slow; daily ladders reprice slowly enough and fast would churn fees.

## Model
spot = q.ref/cs; vol = max(25%, 0.5*realised(96 bars of ref) + 0.5*32%); fair = mean of P at vol*(1-0.15) and vol*(1+0.15); fair clipped [0.01,0.99]. Buy side whose ask cost (price + fee) is below fair by margin 3c (taker) or a post-only bid a tick inside when spread >= 3c with 2c margin. Exit when bid >= fair - 1c. Delta of held rungs hedged at 50% in KXWTIFUTURE (band $300, cap $800). Skips: perp closed, perp spread > 60 bps, |mid-ref|/ref > 1%, < 45 min to close, |fair - mid| > 0.30. Sizing: $60/rung, $180/event, $450 book (times size_mult), chosen so a one-day 2-sigma adverse move stays well under the 10% 24h freeze.

## Expected edge net of fees and spread, and capacity
Taker fee ~ 0.07*p*(1-p) = 1.75c at p=0.5; margin 3c over cost -> >= 3c net of fee before spread (ask already paid). Maker bid at 2c margin pays maker fee only on series that charge it. Perp hedge: 20 bps round trip plus funding. Capacity: ~$450 of ladder risk per desk bot; liquid rungs hold hundreds of contracts.

## Backtest numbers (sim = plumbing only; sim P&L is not evidence)
Gate: full SHIP; smoke fills 137/146/175, pnl -9/-116/-98 (3 worlds), edge@fill +1.2c..1.7c.
Sim backtest (3 seeds, 10 days, rookie 5000 alloc, ret figures include capital flows so only dd/sharpe are comparable):
- default: ret +0.503/+0.477/+0.506, dd 5.0%/4.8%/1.2%, fills 380/288/268 (perp 65/96/86), fees 165/102/82, edge@fill 0.013/0.006/0.005
- variant margin=0.05: ret 0.502/0.485/0.513, dd 4.6/4.8/0.9%, fills 292/231/233, fees 111/86/68
- variant hedge_ratio=0: ret 0.505/0.486/0.513, dd 4.9/4.0/1.0%, fills 315/192/182, fees 134/67/48, edge@fill 0.040/0.046/0.041
- variant vol_unc=0: ret 0.489/0.486/0.510, dd 7.0/5.3/1.2%, fills 365/217/228
Snaps mode: 0 fills (ledger has no WTI ladder snapshots yet). Candles mode: skipped (no cached perp candles).
Pre-final development note (not variants of the shipped file): realised vol on perp *mid* bars (basis noise inflates vol) lost 10%+ in sim and froze the bot; switched to `ref` bars. Book/event caps were cut from $1500/$400 to $450/$180 after a freeze.

## Kill condition (pre-declared)
After 60 settled rung trades: realised edge at settlement below +1c per contract, or net P&L < 0 after fees over 21 days. Kill the hedge leg alone if hedge fees exceed 25% of ladder gross edge.

## Risks and failure modes
Perp is a "1M" index, ladder settles on a named ICE contract: roll weeks carry basis. Vol is symmetric lognormal (no jumps/EIA Wednesdays). Rung exposure is one correlated bet (all rungs of an event move with S). Hedge has fee drag (sim says hedge-off is marginally better). Weekend: ladders held over perp close are unhedged; no new entries when perp is closed.

## Sources
- engine/sdk.py, STRATEGY_GUIDE.md section 5 (ladderfair cookbook), research/notes/commodity-universe-2026-12-19.md (KXWTI rules: ICE daily settle, $0.50 strikes).
- [Kalshi help center](https://help.kalshi.com/) - contract rules and fee schedule the fee arithmetic relies on
